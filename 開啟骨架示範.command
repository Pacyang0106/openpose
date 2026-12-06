#!/bin/zsh
cd -- "${0:A:h}"
print '請開啟 http://127.0.0.1:8766/，此模式使用合成骨架。'
exec python3 server.py --mode demo
