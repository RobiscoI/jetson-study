// specgpu: 모든 프레임을 cuFFT로 계산해 합치는 라이브러리. 함수의 설명은 ../include/specgpu.h에 있다.
//
// sg_push 한 번의 차례:
//   호스트 버퍼 [꼬리 | 새 샘플] --(window_frames)--> 묶음 [batch x nfft] --(cuFFT, 제자리)--> 묶음
//     --(accumulate)--> GPU에 남는 합(double)과 최댓값(float) [nfft]
// sg_take는 합과 최댓값을 가져와 CPU에서 나누고, 0 Hz를 가운데로 돌리고, dBFS로 바꾼다.
//
// cuFFT의 인자는 설치된 cufft.h(11.2.6)와 NVIDIA cuFFT 문서를 보고 썼다: inembed와 onembed가 NULL이면
// 나머지 간격 인자는 무시되고 프레임이 빈틈없이 이어진 배열로 본다. 결과는 나누지 않은 값이다.
#include "specgpu.h"

#include <cuda_runtime.h>
#include <cufft.h>

#include <chrono>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <mutex>
#include <new>
#include <vector>

namespace {

const int LIBRARY_VERSION = 1;
const int THREADS = 256;                   // 커널의 스레드 묶음. nfft(1024 이상의 2의 거듭제곱)를 나누어떨어지게 한다
const double FLOOR_POWER = 1e-20;          // -200 dBFS

// ---- GPU에서 도는 것 ----

// 프레임마다 hop만큼 밀어 읽어(겹치는 샘플은 여러 프레임이 함께 읽는다) 창을 곱한다. 남는 자리는 0으로 채운다.
__global__ void window_frames(const short2 *iq, const float *window, cufftComplex *out, int log2n, int hop, int frames)
{
    const unsigned i = blockIdx.x * blockDim.x + threadIdx.x;
    const int frame = (int)(i >> log2n);
    const int n = (int)(i & ((1u << log2n) - 1u));
    cufftComplex v = {0.0f, 0.0f};
    if (frame < frames) {
        const short2 s = iq[frame * hop + n];
        v.x = s.x * window[n];
        v.y = s.y * window[n];
    }
    out[i] = v;
}

// 칸(k)마다 묶음 전체의 전력을 더하고 최댓값을 구해, 앞에서 쌓은 것에 합친다. 0으로 채운 자리는 전력이 0이라
// 합도 최댓값도 바꾸지 않는다.
__global__ void accumulate(const cufftComplex *spectrum, double *sum, float *peak, int log2n, int batch)
{
    const int k = (int)(blockIdx.x * blockDim.x + threadIdx.x);
    double total = 0.0;
    float largest = 0.0f;
    for (int frame = 0; frame < batch; ++frame) {
        const cufftComplex v = spectrum[((unsigned)frame << log2n) + k];
        const float power = v.x * v.x + v.y * v.y;
        total += power;
        largest = fmaxf(largest, power);
    }
    sum[k] += total;
    peak[k] = fmaxf(peak[k], largest);
}

// ---- 오류: 안에서는 던지고, 밖으로 나가는 함수(guarded)에서 번호로 바꾼다 ----

struct Fail { int code; };

void cuda(cudaError_t error) { if (error != cudaSuccess) throw Fail{SG_ERR_CUDA + (int)error}; }
void fft(cufftResult error) { if (error != CUFFT_SUCCESS) throw Fail{SG_ERR_CUFFT + (int)error}; }

template <class F> int guarded(F body)
{
    try {
        body();
        return SG_OK;
    } catch (const Fail &fail) {
        return fail.code;
    } catch (const std::bad_alloc &) {
        return SG_ERR_MEMORY;
    } catch (...) {
        return SG_ERR_INTERNAL;
    }
}

// ---- 저절로 없어지는 CUDA 자원 ----

struct FreeDevice { void operator()(void *p) const { cudaFree(p); } };
struct FreeHost { void operator()(void *p) const { cudaFreeHost(p); } };
template <class T> using DeviceArray = std::unique_ptr<T[], FreeDevice>;
template <class T> using HostArray = std::unique_ptr<T[], FreeHost>;

template <class T> DeviceArray<T> device_array(size_t count)
{
    void *p = nullptr;
    cuda(cudaMalloc(&p, count * sizeof(T)));
    return DeviceArray<T>(static_cast<T *>(p));
}

template <class T> HostArray<T> host_array(size_t count, unsigned flags)
{
    void *p = nullptr;
    cuda(cudaHostAlloc(&p, count * sizeof(T), flags));
    return HostArray<T>(static_cast<T *>(p));
}

struct Stream {
    cudaStream_t id = nullptr;
    Stream() { cuda(cudaStreamCreate(&id)); }
    ~Stream() { cudaStreamDestroy(id); }
    Stream(const Stream &) = delete;
    Stream &operator=(const Stream &) = delete;
};

struct Plan {
    cufftHandle id = 0;
    Plan(int nfft, int batch, cudaStream_t stream)
    {
        fft(cufftCreate(&id));
        try {
            int n[1] = {nfft};
            size_t work = 0;
            fft(cufftMakePlanMany(id, 1, n, nullptr, 1, nfft, nullptr, 1, nfft, CUFFT_C2C, batch, &work));
            fft(cufftSetStream(id, stream));
        } catch (...) {
            cufftDestroy(id);
            throw;
        }
    }
    ~Plan() { cufftDestroy(id); }
    Plan(const Plan &) = delete;
    Plan &operator=(const Plan &) = delete;
};

// ---- 핸들 하나 ----

class Spectrum {
public:
    Spectrum(int nfft, int hop, int max_push, int batch, double full_scale, bool copy)
        : nfft_(nfft), hop_(hop), max_push_(max_push), batch_(batch), plan_(nfft, batch, stream_.id)
    {
        while ((1 << log2n_) < nfft) ++log2n_;
        work_ = device_array<cufftComplex>((size_t)nfft * batch);      // 가장 큰 것부터. 모자라면 여기서 바로 실패한다
        const size_t samples = (size_t)nfft - 1 + max_push;            // 가장 긴 꼬리 + 가장 큰 블록
        host_ = host_array<short2>(samples, copy ? cudaHostAllocDefault : cudaHostAllocMapped);
        if (copy) {
            copy_ = device_array<short2>(samples);
            input_ = copy_.get();
        } else {
            void *p = nullptr;
            cuda(cudaHostGetDevicePointer(&p, host_.get(), 0));
            input_ = static_cast<short2 *>(p);
        }
        window_ = device_array<float>(nfft);
        sum_ = device_array<double>(nfft);
        peak_ = device_array<float>(nfft);
        host_sum_ = host_array<double>(nfft, cudaHostAllocDefault);
        host_peak_ = host_array<float>(nfft, cudaHostAllocDefault);

        std::vector<float> window(nfft);
        double window_sum = 0.0;
        for (int n = 0; n < nfft; ++n) {
            const double w = 0.5 - 0.5 * std::cos(2.0 * M_PI * n / nfft);
            window[n] = (float)w;
            window_sum += w;
        }
        reference_ = (window_sum * full_scale) * (window_sum * full_scale);
        cuda(cudaMemcpy(window_.get(), window.data(), nfft * sizeof(float), cudaMemcpyHostToDevice));
        clear();
        cuda(cudaStreamSynchronize(stream_.id));
    }

    ~Spectrum() { cudaStreamSynchronize(stream_.id); }                  // 오류로 도중에 나왔어도 버퍼를 놓기 전에 기다린다

    void push(const int16_t *iq, int count)
    {
        if (count < 0 || count > max_push_) throw Fail{SG_ERR_SIZE};
        if (count == 0) return;
        if (!iq) throw Fail{SG_ERR_ARG};
        const auto begin = std::chrono::steady_clock::now();
        std::memcpy(host_.get() + kept_, iq, count * sizeof(short2));
        const int total = kept_ + count;
        const int frames = total >= nfft_ ? (total - nfft_) / hop_ + 1 : 0;
        if (frames) {
            compute(total, frames);
            const int done = frames * hop_;
            kept_ = total - done;
            kept_used_ = nfft_ - hop_;
            std::memmove(host_.get(), host_.get() + done, kept_ * sizeof(short2));
            frames_ += frames;
            counters_.frames_done += frames;
        } else {
            kept_ = total;
        }
        counters_.samples_in += count;
        counters_.push_ns += std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now() - begin).count();
    }

    void gap()
    {
        counters_.samples_unused += kept_ - kept_used_;
        kept_ = kept_used_ = 0;
    }

    int64_t take(float *avg_db, float *max_db)
    {
        if (!frames_) return 0;
        cuda(cudaMemcpyAsync(host_sum_.get(), sum_.get(), nfft_ * sizeof(double), cudaMemcpyDeviceToHost, stream_.id));
        cuda(cudaMemcpyAsync(host_peak_.get(), peak_.get(), nfft_ * sizeof(float), cudaMemcpyDeviceToHost, stream_.id));
        clear();
        cuda(cudaStreamSynchronize(stream_.id));
        for (int k = 0; k < nfft_; ++k) {
            const int to = (k + nfft_ / 2) % nfft_;                     // 0 Hz가 가운데 오게
            avg_db[to] = dbfs(host_sum_[k] / frames_);
            max_db[to] = dbfs(host_peak_[k]);
        }
        const int64_t frames = frames_;
        frames_ = 0;
        return frames;
    }

    sg_counters_t counters() const { return counters_; }

private:
    void compute(int total, int frames)
    {
        if (copy_) cuda(cudaMemcpyAsync(copy_.get(), host_.get(), total * sizeof(short2), cudaMemcpyHostToDevice, stream_.id));
        const unsigned groups = (unsigned)nfft_ / THREADS;
        cudaGetLastError();                   // 앞서 다른 곳에서 난 오류가 남아 있으면 지운다. 아래에서 이 커널의 오류로 읽지 않게
        window_frames<<<groups * batch_, THREADS, 0, stream_.id>>>(input_, window_.get(), work_.get(), log2n_, hop_, frames);
        cuda(cudaGetLastError());
        fft(cufftExecC2C(plan_.id, work_.get(), work_.get(), CUFFT_FORWARD));
        accumulate<<<groups, THREADS, 0, stream_.id>>>(work_.get(), sum_.get(), peak_.get(), log2n_, batch_);
        cuda(cudaGetLastError());
        cuda(cudaStreamSynchronize(stream_.id));
    }

    void clear()
    {
        cuda(cudaMemsetAsync(sum_.get(), 0, nfft_ * sizeof(double), stream_.id));
        cuda(cudaMemsetAsync(peak_.get(), 0, nfft_ * sizeof(float), stream_.id));
    }

    float dbfs(double power) const
    {
        return (float)(10.0 * std::log10(std::fmax(power / reference_, FLOOR_POWER)));
    }

    const int nfft_, hop_, max_push_, batch_;
    int log2n_ = 0;
    double reference_ = 1.0;                  // 0 dBFS의 전력: (창의 합 x full_scale)^2
    Stream stream_;                           // 아래의 계획과 버퍼보다 나중에 없앤다
    Plan plan_;
    HostArray<short2> host_;                  // [꼬리 | 새 샘플]
    DeviceArray<short2> copy_;                // 복사하는 방식에서만
    const short2 *input_ = nullptr;           // GPU가 읽는 주소
    DeviceArray<cufftComplex> work_;
    DeviceArray<float> window_, peak_;
    DeviceArray<double> sum_;
    HostArray<double> host_sum_;
    HostArray<float> host_peak_;
    int kept_ = 0;                            // 꼬리의 샘플 수(nfft보다 적다)
    int kept_used_ = 0;                       // 그 앞부분에서 이미 앞 프레임이 쓴 샘플 수(겹침)
    int64_t frames_ = 0;                      // 다음 sg_take에 들 프레임 수
    sg_counters_t counters_ = {0, 0, 0, 0};
};

// ---- 핸들 번호 -> Spectrum. 없앤 번호를 다시 쓰지 않으므로 옛 핸들은 언제나 오류가 된다 ----

std::mutex g_lock;
sg_handle g_last = 0;

std::map<sg_handle, std::shared_ptr<Spectrum>> &opened()
{
    // 일부러 없애지 않는다. 프로그램이 끝날 때 CUDA가 먼저 정리된 뒤 버퍼를 놓으려 하지 않게 한다.
    static auto *table = new std::map<sg_handle, std::shared_ptr<Spectrum>>();
    return *table;
}

std::shared_ptr<Spectrum> find(sg_handle h)
{
    std::lock_guard<std::mutex> hold(g_lock);
    const auto it = opened().find(h);
    if (it == opened().end()) throw Fail{SG_ERR_HANDLE};
    return it->second;
}

}  // namespace

int sg_create(int nfft, int hop, int max_push_samples, double full_scale, int flags, sg_handle *out)
{
    if (!out) return SG_ERR_ARG;
    *out = 0;
    return guarded([&] {
        if (nfft != 1024 && nfft != 4096 && nfft != 16384) throw Fail{SG_ERR_NFFT};
        if (hop != nfft && hop != nfft / 2 && hop != nfft / 4) throw Fail{SG_ERR_HOP};
        if (max_push_samples <= 0 || !(full_scale > 0.0) || std::isinf(full_scale)) throw Fail{SG_ERR_ARG};
        if (flags != SG_INPUT_MAPPED && flags != SG_INPUT_COPY) throw Fail{SG_ERR_ARG};
        const long long batch = (max_push_samples - 1) / hop + 1;       // 가장 긴 꼬리(nfft - 1개)가 붙었을 때의 장 수
        if (batch * nfft > INT_MAX / 2) throw Fail{SG_ERR_ARG};         // 커널과 cuFFT가 int로 세는 범위
        auto spectrum = std::make_shared<Spectrum>(nfft, hop, max_push_samples, (int)batch, full_scale,
                                                   flags == SG_INPUT_COPY);
        std::lock_guard<std::mutex> hold(g_lock);
        opened()[++g_last] = spectrum;
        *out = g_last;
    });
}

int sg_push(sg_handle h, const int16_t *iq, int n_samples)
{
    return guarded([&] { find(h)->push(iq, n_samples); });
}

int sg_gap(sg_handle h)
{
    return guarded([&] { find(h)->gap(); });
}

int sg_take(sg_handle h, float *avg_db, float *max_db, int64_t *frames)
{
    return guarded([&] {
        const auto spectrum = find(h);
        if (!avg_db || !max_db || !frames) throw Fail{SG_ERR_ARG};
        *frames = spectrum->take(avg_db, max_db);
    });
}

int sg_counters(sg_handle h, sg_counters_t *out)
{
    return guarded([&] {
        const auto spectrum = find(h);
        if (!out) throw Fail{SG_ERR_ARG};
        *out = spectrum->counters();
    });
}

int sg_destroy(sg_handle h)
{
    return guarded([&] {
        const auto spectrum = find(h);                                  // 잠금을 푼 뒤에 없앤다
        std::lock_guard<std::mutex> hold(g_lock);
        opened().erase(h);
    });
}

const char *sg_strerror(int code)
{
    static thread_local char text[256];
    switch (code) {
    case SG_OK: return "성공";
    case SG_ERR_HANDLE: return "만든 적이 없거나 이미 없앤 핸들";
    case SG_ERR_NFFT: return "nfft는 1024, 4096, 16384 가운데 하나여야 함";
    case SG_ERR_HOP: return "hop은 nfft, nfft / 2, nfft / 4 가운데 하나여야 함";
    case SG_ERR_ARG: return "잘못된 인자";
    case SG_ERR_SIZE: return "샘플 수가 음수이거나 max_push_samples보다 많음";
    case SG_ERR_MEMORY: return "호스트 메모리 부족";
    case SG_ERR_INTERNAL: return "예상하지 못한 오류";
    }
    if (code >= SG_ERR_CUFFT)
        std::snprintf(text, sizeof text, "cuFFT 오류 %d (cufft.h의 cufftResult)", code - SG_ERR_CUFFT);
    else if (code >= SG_ERR_CUDA)
        std::snprintf(text, sizeof text, "CUDA 오류 %d: %s", code - SG_ERR_CUDA, cudaGetErrorString((cudaError_t)(code - SG_ERR_CUDA)));
    else
        std::snprintf(text, sizeof text, "모르는 오류 번호 %d", code);
    return text;
}

const char *sg_version(void)
{
    static thread_local char text[384];
    int cufft = 0;
    cudaDeviceProp device;
    const bool found = cudaGetDeviceProperties(&device, 0) == cudaSuccess;
    if (cufftGetVersion(&cufft) != CUFFT_SUCCESS) cufft = 0;
    std::snprintf(text, sizeof text, "specgpu %d, cuFFT %d.%d.%d, GPU %s", LIBRARY_VERSION, cufft / 1000, cufft / 100 % 10,
                  cufft % 100, found ? device.name : "없음");
    return text;
}
