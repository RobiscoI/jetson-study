// specgpu_bench: 블록을 차례로 넣으면서 GPU 라이브러리가 블록 하나에 쓰는 시간을 재고, 결과를 JSON 한 줄로 낸다.
//
//   specgpu_bench --nfft 4096 --overlap 50 --fs 25600000 --blocks 2000 --skip 10
//
// 재는 것: 블록마다 sg_push(와 그 블록에서 한 sg_take)에 걸린 시간. 실시간 비율은 그 시간을 블록의 샘플이
// 들어오는 시간으로 나눈 것이다. 1보다 작으면 들어오는 속도를 따라간다. 옵션은 USAGE에, JSON의 칸은 README에 있다.
#include "specgpu.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;

const double FULL_SCALE = 2048.0;          // 보드의 12비트 값에 맞춘 0 dBFS
const int POOL_BLOCKS = 64;                // 입력을 이만큼 만들어 돌려 쓴다. 블록 하나만 되풀이하면 캐시 덕에 실제보다 빨라 보인다

const char *USAGE =
    "쓰는 법: specgpu_bench [옵션]\n"
    "  --nfft N          FFT 크기: 1024, 4096, 16384 (기본 4096)\n"
    "  --overlap P       겹침(%): 0, 50, 75 (기본 50)\n"
    "  --fs HZ           샘플 속도 (기본 25600000)\n"
    "  --block-bytes B   블록 크기, 4의 배수 (기본 262144)\n"
    "  --blocks N        재는 블록 수 (기본 2000)\n"
    "  --skip N          앞에서 빼는 준비 블록 수 (기본 10). 이 동안은 블록마다 결과도 꺼냄\n"
    "  --period-ms T     결과를 꺼내는 주기 (기본 50)\n"
    "  --input FILE      int16 IQ 파일. 주지 않으면 합성 톤(+fs/16, -6.02 dBFS)과 잡음\n"
    "  --copy            입력을 GPU 메모리로 복사해 읽음. 주지 않으면 호스트 메모리를 바로 읽음\n"
    "  --pace            블록을 실제로 들어오는 간격으로 넣음. 주지 않으면 쉬지 않고 넣음\n";

struct BadOption : std::runtime_error { using std::runtime_error::runtime_error; };

struct Options {
    int nfft = 4096, overlap = 50, blocks = 2000, skip = 10;
    int fs = 25600000, block_bytes = 262144;
    double period_ms = 50.0;
    std::string input;
    bool copy = false, pace = false;
};

int integer(const std::string &name, const std::string &text, int least)
{
    char *end = nullptr;
    const long value = std::strtol(text.c_str(), &end, 10);
    if (text.empty() || *end || value < least || value > 1 << 30) throw BadOption(name + "의 값이 잘못됨: " + text);
    return (int)value;
}

Options parse(int argc, char **argv)
{
    Options o;
    for (int i = 1; i < argc; ++i) {
        const std::string name = argv[i];
        if (name == "--copy") { o.copy = true; continue; }
        if (name == "--pace") { o.pace = true; continue; }
        const bool known = name == "--nfft" || name == "--overlap" || name == "--fs" || name == "--block-bytes" ||
                           name == "--blocks" || name == "--skip" || name == "--period-ms" || name == "--input";
        if (!known) throw BadOption("모르는 옵션: " + name);
        if (++i == argc) throw BadOption(name + "의 값이 없음");
        const std::string text = argv[i];
        if (name == "--nfft") o.nfft = integer(name, text, 1);
        else if (name == "--overlap") o.overlap = integer(name, text, 0);
        else if (name == "--fs") o.fs = integer(name, text, 1);
        else if (name == "--block-bytes") o.block_bytes = integer(name, text, 4);
        else if (name == "--blocks") o.blocks = integer(name, text, 1);
        else if (name == "--skip") o.skip = integer(name, text, 0);
        else if (name == "--input") o.input = text;
        else {
            char *end = nullptr;
            o.period_ms = std::strtod(text.c_str(), &end);
            if (text.empty() || *end || !(o.period_ms > 0.0) || o.period_ms > 1e6) throw BadOption(name + "의 값이 잘못됨: " + text);
        }
    }
    if (o.nfft != 1024 && o.nfft != 4096 && o.nfft != 16384) throw BadOption("--nfft는 1024, 4096, 16384 가운데 하나");
    if (o.overlap != 0 && o.overlap != 50 && o.overlap != 75) throw BadOption("--overlap은 0, 50, 75 가운데 하나");
    if (o.block_bytes % 4) throw BadOption("--block-bytes는 4의 배수(샘플 하나가 4바이트)");
    return o;
}

void check(int code)
{
    if (code != SG_OK) throw std::runtime_error(std::string(sg_strerror(code)) + " (오류 " + std::to_string(code) + ")");
}

// 샘플 count개. 파일이 짧으면 되풀이한다.
std::vector<int16_t> make_input(const std::string &path, size_t count)
{
    std::vector<int16_t> iq(count * 2);
    if (path.empty()) {
        std::mt19937 generator(1);
        std::normal_distribution<double> noise(0.0, 4.0);
        for (size_t i = 0; i < count; ++i) {
            const double phase = 2.0 * M_PI * (i % 16) / 16.0;
            iq[2 * i] = (int16_t)std::lrint(1024.0 * std::cos(phase) + noise(generator));
            iq[2 * i + 1] = (int16_t)std::lrint(1024.0 * std::sin(phase) + noise(generator));
        }
        return iq;
    }
    std::FILE *f = std::fopen(path.c_str(), "rb");
    if (!f) throw std::runtime_error("파일을 열 수 없음: " + path);
    const size_t have = std::fread(iq.data(), 4, count, f);
    std::fclose(f);
    if (!have) throw std::runtime_error("샘플이 없음: " + path);
    for (size_t i = have; i < count; ++i) {
        iq[2 * i] = iq[2 * (i - have)];
        iq[2 * i + 1] = iq[2 * (i - have) + 1];
    }
    return iq;
}

double us(Clock::duration d) { return std::chrono::duration<double, std::micro>(d).count(); }

// numpy.percentile의 기본과 같은 방법(이웃한 두 값 사이를 곧게 이음)
double percentile(const std::vector<double> &sorted, double p)
{
    const double at = p / 100.0 * (sorted.size() - 1);
    const size_t low = (size_t)at;
    const size_t high = std::min(low + 1, sorted.size() - 1);
    return sorted[low] + (sorted[high] - sorted[low]) * (at - low);
}

std::string summary(std::vector<double> values, double scale, const char *format)
{
    if (values.empty()) return "{\"count\": 0, \"median\": null, \"p95\": null, \"max\": null}";
    std::sort(values.begin(), values.end());
    char numbers[3][48], text[256];
    const double picked[3] = {percentile(values, 50.0), percentile(values, 95.0), values.back()};
    for (int i = 0; i < 3; ++i) std::snprintf(numbers[i], sizeof numbers[i], format, picked[i] * scale);
    std::snprintf(text, sizeof text, "{\"count\": %zu, \"median\": %s, \"p95\": %s, \"max\": %s}", values.size(), numbers[0],
                  numbers[1], numbers[2]);
    return text;
}

std::string quoted(const std::string &text)
{
    std::string out = "\"";
    for (const char c : text) {
        if (c == '"' || c == '\\') out += '\\';
        out += (unsigned char)c < 0x20 ? ' ' : c;
    }
    return out + "\"";
}

long peak_rss_kb()
{
    long kb = -1;
    char line[256];
    std::FILE *f = std::fopen("/proc/self/status", "r");
    while (f && std::fgets(line, sizeof line, f))
        if (std::sscanf(line, "VmHWM: %ld", &kb) == 1) break;
    if (f) std::fclose(f);
    return kb;
}

int run(const Options &o)
{
    const int samples = o.block_bytes / 4;
    const int hop = o.overlap == 0 ? o.nfft : o.overlap == 50 ? o.nfft / 2 : o.nfft / 4;
    const int64_t period = std::max<int64_t>(1, std::llround(o.fs * o.period_ms / 1000.0));
    const double block_us = 1e6 * samples / o.fs;
    const int pool = std::min(POOL_BLOCKS, o.skip + o.blocks);
    const std::vector<int16_t> iq = make_input(o.input, (size_t)pool * samples);

    sg_handle h = 0;
    check(sg_create(o.nfft, hop, samples, FULL_SCALE, o.copy ? SG_INPUT_COPY : SG_INPUT_MAPPED, &h));
    std::vector<float> avg(o.nfft, -200.0f), peak(o.nfft);               // sg_take는 프레임이 없으면 건드리지 않는다: 늘 마지막 결과
    std::vector<double> push_us, take_us, both_us, with_take_us;
    push_us.reserve(o.blocks);
    both_us.reserve(o.blocks);
    double skipped_max_us = -1.0, total_us = 0.0;
    int64_t frames = 0, waiting = 0;
    const Clock::time_point start = Clock::now();
    for (int b = 0; b < o.skip + o.blocks; ++b) {
        if (o.pace) std::this_thread::sleep_until(start + std::chrono::nanoseconds(std::llround(1e3 * block_us * b)));
        const Clock::time_point t0 = Clock::now();
        check(sg_push(h, &iq[(size_t)(b % pool) * samples * 2], samples));
        const Clock::time_point t1 = Clock::now();
        waiting += samples;
        const bool warming = b < o.skip;                                // 넣기와 꺼내기의 첫 준비를 재는 값에서 뺀다
        const bool due = warming || waiting >= period;
        if (due) {
            check(sg_take(h, avg.data(), peak.data(), &frames));
            waiting = 0;
        }
        const Clock::time_point t2 = Clock::now();
        const double both = us(t2 - t0);
        if (warming) {
            skipped_max_us = std::max(skipped_max_us, both);
            continue;
        }
        push_us.push_back(us(t1 - t0));
        both_us.push_back(both);
        total_us += both;
        if (due) {
            take_us.push_back(us(t2 - t1));
            with_take_us.push_back(both);
        }
    }
    const double elapsed_s = us(Clock::now() - start) / 1e6;
    check(sg_take(h, avg.data(), peak.data(), &frames));                 // 주기를 못 채운 나머지. 재는 값에 넣지 않는다
    sg_counters_t c;
    check(sg_counters(h, &c));
    check(sg_destroy(h));

    const int top = (int)(std::max_element(avg.begin(), avg.end()) - avg.begin());
    const uint64_t expected = c.samples_in >= (uint64_t)o.nfft ? (c.samples_in - o.nfft) / hop + 1 : 0;
    const std::string name = o.input.empty() ? "tone" : o.input.substr(o.input.find_last_of('/') + 1);
    std::printf("{\"program\": %s, \"input\": %s, \"input_mode\": \"%s\", \"nfft\": %d, \"overlap\": %d, \"fs_hz\": %d, "
                "\"block_bytes\": %d, \"block_samples\": %d, \"block_ms\": %.6g, \"period_ms\": %.6g, \"paced\": %s, "
                "\"blocks\": %d, \"skipped\": %d, ",
                quoted(sg_version()).c_str(), quoted(name).c_str(), o.copy ? "copy" : "mapped", o.nfft, o.overlap, o.fs, o.block_bytes,
                samples, block_us / 1e3, o.period_ms, o.pace ? "true" : "false", o.blocks, o.skip);
    std::printf("\"push_us\": %s, \"take_us\": %s, \"block_us\": %s, \"ratio\": %s, \"ratio_with_take\": %s, \"ratio_total\": %.5f, ",
                summary(push_us, 1.0, "%.1f").c_str(), summary(take_us, 1.0, "%.1f").c_str(), summary(both_us, 1.0, "%.1f").c_str(),
                summary(both_us, 1.0 / block_us, "%.5f").c_str(), summary(with_take_us, 1.0 / block_us, "%.5f").c_str(),
                total_us / (block_us * o.blocks));
    if (o.skip) std::printf("\"skipped_max_us\": %.1f, ", skipped_max_us);
    else std::printf("\"skipped_max_us\": null, ");
    std::printf("\"elapsed_s\": %.3f, \"samples_in\": %llu, \"frames_done\": %llu, \"frames_expected\": %llu, "
                "\"samples_unused\": %llu, \"peak_hz\": %.10g, \"peak_dbfs\": %.3f, \"rss_peak_kb\": %ld}\n",
                elapsed_s, (unsigned long long)c.samples_in, (unsigned long long)c.frames_done, (unsigned long long)expected,
                (unsigned long long)c.samples_unused, (double)(top - o.nfft / 2) * o.fs / o.nfft, avg[top], peak_rss_kb());
    return 0;
}

}  // namespace

int main(int argc, char **argv)
{
    try {
        return run(parse(argc, argv));
    } catch (const BadOption &error) {
        std::fprintf(stderr, "%s\n%s", error.what(), USAGE);
        return 2;
    } catch (const std::exception &error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
}
