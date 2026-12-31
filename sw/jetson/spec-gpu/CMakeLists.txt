# specgpu: 라이브러리 libspecgpu.so와 속도 재는 프로그램 specgpu_bench. build.sh가 이 파일로 빌드한다(Jetson Orin Nano, JetPack 6.2.1).
cmake_minimum_required(VERSION 3.18)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
# GPU 코드의 대상. Orin은 8.7이다. 다른 장비에서는 -DCMAKE_CUDA_ARCHITECTURES=...로 바꾼다(확인하지 않음).
if(NOT DEFINED CMAKE_CUDA_ARCHITECTURES)
  set(CMAKE_CUDA_ARCHITECTURES 87)
endif()

project(specgpu LANGUAGES CXX CUDA)
set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CUDA_STANDARD 14)
set(CMAKE_CUDA_STANDARD_REQUIRED ON)
set(CMAKE_CUDA_RUNTIME_LIBRARY Shared)
find_package(CUDAToolkit REQUIRED)

add_library(specgpu SHARED src/specgpu.cu)
target_include_directories(specgpu PUBLIC include)
target_link_libraries(specgpu PRIVATE CUDA::cufft)
target_compile_options(specgpu PRIVATE "$<$<COMPILE_LANGUAGE:CUDA>:-Xcompiler=-Wall,-Wextra>")
set_target_properties(specgpu PROPERTIES CXX_VISIBILITY_PRESET hidden CUDA_VISIBILITY_PRESET hidden)   # SG_API만 내보낸다

add_executable(specgpu_bench src/bench_main.cpp)
target_link_libraries(specgpu_bench PRIVATE specgpu)
target_compile_options(specgpu_bench PRIVATE -Wall -Wextra)
