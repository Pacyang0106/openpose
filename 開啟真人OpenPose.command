#!/bin/zsh
cd -- "${0:A:h}"
export OPENBLAS_NUM_THREADS=4
print '正在啟動真人 OpenPose，網頁就緒後會自動開啟。'
exec .runtime/bin/python launch.py
