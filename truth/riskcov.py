# -*- coding: utf-8 -*-
"""风险-覆盖:置信度到底能不能当「可以不看」的依据。

十一月在**模板**数据上量过一次,结论是 conf≥0.90 时数字零错误,
那个数字后来一直被当成「自动放过门槛」。这里在**真实页**上重新量。
如果真实页上任何门槛都做不到零错误,那条结论就得撤掉 —— 而且必须说出来,
因为「看起来很确定的错答案」比「说不确定」危险得多。
"""
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'e2e'))
from paths import on_path, model as _model, out as _out; on_path()

try:
    import pages, family          # noqa: F401
except ModuleNotFoundError:
    import sys as _s
    _s.exit("缺少标准答案(truth/pages.py、truth/family.py)。\n"
            "那是真实账本的逐格转录,属于作坊的经营数据,没有放进公开仓库 —— "
            "见 truth/README.md。")

import sys
import numpy as np
import pages as P1, family as P2
from pipeline import parse_page

def cells(src):
    out = []
    for path, schema, truth in src:
        recs, err = parse_page(path, schema)
        if err or len(recs) != len(truth): continue
        for k, t in enumerate(truth):
            for n in schema:
                if n in t["_跳过"]: continue
                g, e = recs[k][n], t[n]
                if not g and not e: continue
                out.append((recs[k]["_置信度"][n], g == e, n))
    return out

def curve(cs, name):
    print(f"\n{name}  共 {len(cs)} 格")
    print(f"{'门槛':>6} {'放过':>6} {'覆盖':>7} {'放过部分准确':>12} {'放过里错几格':>12}")
    for t in (0.0, 0.5, 0.80, 0.90, 0.95, 0.99, 0.999, 0.9999):
        hi = [c for c in cs if c[0] >= t]
        if not hi: continue
        acc = sum(ok for _, ok, _ in hi)/len(hi)
        print(f"{t:>6} {len(hi):>6} {len(hi)/len(cs):>6.0%} {acc:>12.1%} {sum(1 for _,ok,_ in hi if not ok):>12}")
    perfect = [t for t in np.arange(0.5, 1.0, 0.001)
               if (h := [c for c in cs if c[0] >= t]) and all(ok for _, ok, _ in h)]
    if perfect:
        t = min(perfect); h = [c for c in cs if c[0] >= t]
        print(f"  -> 零错误门槛 {t:.3f},能自动放过 {len(h)} 格({len(h)/len(cs):.0%})")
    else:
        print("  -> **任何门槛都做不到零错误**:最高置信度的格子里也有错的")
        worst = sorted(cs, key=lambda c: -c[0])
        bad = [c for c in worst if not c[1]][:5]
        print("     置信度最高的错答案:", [(round(c[0],4), c[2]) for c in bad])

if __name__ == "__main__":
    curve(cells(P2.pages()), "家人 5 页(没见过的笔迹)")
    curve(cells(P1.pages()), "用户 14 页")
