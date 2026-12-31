#!/usr/bin/env bash
# 라이브러리와 실행 파일을 build/에 만든다. 어느 폴더에서 불러도 된다. 새 패키지를 설치하지 않는다.
#   bash sw/jetson/spec-gpu/build.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export PATH="/usr/local/cuda/bin:$PATH"      # JetPack의 nvcc는 PATH에 없다. 없으면 CMake가 CUDA 컴파일러를 못 찾는다
command -v nvcc > /dev/null || { echo "nvcc가 없습니다. CUDA가 있는 젯슨에서 실행하세요." >&2; exit 1; }
cmake -S . -B build
cmake --build build --parallel
ls -l build/libspecgpu.so build/specgpu_bench
