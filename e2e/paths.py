# -*- coding: utf-8 -*-
"""项目里所有路径的唯一出处。

原来各脚本都写死 `/home/claude/...`,克隆下来一行都跑不起来,
而且「同一个事实只能有一个出处」这条又被破坏了一遍。

目录结构是 ROOT/{seg2,e2e,pt,truth,spec},本文件在 ROOT/e2e 下,
所以往上两级就是 ROOT —— 放在哪台机器上都成立。
"""
import sys
from pathlib import Path

ROOT  = Path(__file__).resolve().parent.parent
SEG2  = ROOT / "seg2"
E2E   = ROOT / "e2e"
PT    = ROOT / "pt"
RUNS  = PT / "runs"
TRUTH = ROOT / "truth"
SPEC  = ROOT / "spec"
OUT   = ROOT / "out"          # 调试图、实验结果,不进仓库

def on_path():
    """把本项目的几个目录加进 sys.path —— 脚本开头调一次。"""
    for p in (SEG2, E2E, TRUTH, PT / "bin"):
        s = str(p)
        if s not in sys.path: sys.path.insert(0, s)

def model(name): return RUNS / f"{name}.pt"
def out(name):
    OUT.mkdir(exist_ok=True)
    return OUT / name
