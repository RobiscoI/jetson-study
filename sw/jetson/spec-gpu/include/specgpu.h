/* specgpu: 받은 IQ의 모든 프레임을 GPU(cuFFT)로 FFT하고 평균과 최대 유지로 합친다.
 *
 * 계산의 정의는 기준 구현 sw/shared/spec/allframes.py와 같다:
 *   프레임(nfft개, hop개씩 밀림) -> 주기형 Hann 창 -> FFT -> 크기의 제곱 -> 칸마다 합과 최댓값
 *   -> (창의 합 x full_scale)^2으로 나눔 -> dBFS(바닥 -200). 0 Hz는 nfft / 2 자리에 온다.
 *
 * - 모든 함수는 오류 번호를 돌려준다(SG_OK = 0). 글은 sg_strerror로 얻는다.
 * - 1000 이상의 오류(CUDA, cuFFT)가 난 핸들은 어디까지 합쳤는지 알 수 없다. sg_destroy로 없애고 새로 만든다.
 * - 핸들 하나는 한 번에 한 스레드에서만 쓴다(sg_counters도 마찬가지). 서로 다른 핸들은 다른 스레드에서 써도 된다.
 * - C에서도 C++에서도 쓸 수 있다.
 */
#ifndef SPECGPU_H
#define SPECGPU_H

#include <stdint.h>

#define SG_API __attribute__((visibility("default")))

#ifdef __cplusplus
extern "C" {
#endif

typedef int32_t sg_handle;    /* sg_create가 주는 번호. 0은 언제나 잘못된 핸들이고, 없앤 번호는 다시 쓰지 않는다 */

enum {
    SG_OK = 0,
    SG_ERR_HANDLE = 1,        /* 만든 적이 없거나 이미 없앤 핸들 */
    SG_ERR_NFFT = 2,          /* nfft가 1024, 4096, 16384가 아님 */
    SG_ERR_HOP = 3,           /* hop이 nfft, nfft / 2, nfft / 4가 아님 */
    SG_ERR_ARG = 4,           /* 그 밖의 잘못된 인자(빈 포인터, 0 이하이거나 너무 큰 max_push_samples, 0 이하의 full_scale,
                               * 모르는 flags) */
    SG_ERR_SIZE = 5,          /* sg_push의 샘플 수가 max_push_samples보다 많거나 음수. 아무것도 넣지 않았다 */
    SG_ERR_MEMORY = 6,        /* 보통 호스트 메모리 부족. GPU 메모리와 고정 호스트 메모리가 모자라면 1002다 */
    SG_ERR_INTERNAL = 7,      /* 예상하지 못한 오류 */
    SG_ERR_CUDA = 1000,       /* 1000 + CUDA의 오류 번호(cudaError_t). 예: 1100 = GPU가 없음 */
    SG_ERR_CUFFT = 2000       /* 2000 + cuFFT의 오류 번호(cufftResult) */
};

enum {
    SG_INPUT_MAPPED = 0,      /* GPU가 고정(pinned) 호스트 메모리를 바로 읽는다(기본) */
    SG_INPUT_COPY = 1         /* GPU 메모리로 복사한 뒤 읽는다 */
};

typedef struct {
    uint64_t samples_in;      /* 누적: 넣은 샘플 */
    uint64_t frames_done;     /* 누적: 계산한 프레임 */
    uint64_t samples_unused;  /* 누적: 끊긴 자리에서 버린 꼬리 가운데 어느 프레임에도 들지 못한 샘플 */
    uint64_t push_ns;         /* 누적: sg_push에 걸린 시간(ns) */
} sg_counters_t;

/* 계획과 버퍼를 만든다. max_push_samples는 sg_push 한 번에 넣을 가장 많은 샘플 수.
 * 한 번에 FFT하는 묶음의 크기가 이것으로 정해진다: (max_push_samples - 1) / hop + 1장. 실패하면 *out은 0이다. */
SG_API int sg_create(int nfft, int hop, int max_push_samples, double full_scale, int flags, sg_handle *out);

/* int16 IQ(I, Q 번갈아) n_samples개를 넣는다. 앞에서 남은 꼬리와 이어 만들 수 있는 프레임을 모두 계산하고,
 * GPU가 끝날 때까지 기다린 뒤 돌아온다. iq는 돌아온 뒤에 바로 다시 써도 된다. */
SG_API int sg_push(sg_handle h, const int16_t *iq, int n_samples);

/* 샘플이 빠졌거나 스트림이 새로 시작했을 때, 다음 sg_push 앞에 부른다. 남은 꼬리를 버린다
 * (끊긴 자리를 넘는 프레임을 만들지 않음). 이미 합친 결과는 그대로 둔다. */
SG_API int sg_gap(sg_handle h);

/* 앞에서 꺼낸 뒤로 합친 결과를 꺼내고 비운다. avg_db, max_db는 float nfft개(dBFS).
 * *frames는 합친 프레임 수이고, 0이면 avg_db와 max_db를 건드리지 않는다. 꼬리는 남는다. */
SG_API int sg_take(sg_handle h, float *avg_db, float *max_db, int64_t *frames);

SG_API int sg_counters(sg_handle h, sg_counters_t *out);

SG_API int sg_destroy(sg_handle h);

/* 오류 번호의 뜻. 돌려준 글은 같은 스레드에서 다시 부를 때까지 쓸 수 있다. */
SG_API const char *sg_strerror(int code);

/* "specgpu 1, cuFFT 11.2.6, GPU Orin" 같은 한 줄. 이것도 같은 스레드에서 다시 부를 때까지 쓸 수 있다. */
SG_API const char *sg_version(void);

#ifdef __cplusplus
}
#endif

#endif
