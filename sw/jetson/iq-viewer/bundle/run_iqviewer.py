"""묶음 안의 표시기를 실행한다:  python3 run_iqviewer.py [표시기 옵션...]

`python3 -m iqviewer`는 지금 폴더를 모듈을 찾는 첫 자리로 삼는다. 이 파일을 실행하면 이 파일이 있는
폴더(묶음)가 첫 자리가 되어, 어느 폴더에서 불러도 묶음의 iqviewer를 쓴다. 실행 스크립트 iq-viewer가 부른다.
"""
import runpy

runpy.run_module("iqviewer", run_name="__main__", alter_sys=True)
