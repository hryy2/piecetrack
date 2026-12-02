# -*- coding: utf-8 -*-
"""用 60 条手打的标准答案,比 zh_mild 和 zh_aug_B。
看的指标是:**在零错误的前提下,能自动通过多少格**。
真实页上这个数字才算数;模板测试集上的准确率已经证明会误导。"""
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

import sys, os
from pages import pages
from pipeline import parse_page, fill_down

def cells():
    out = []
    for path, schema, truth in pages():
        recs, err = parse_page(path, schema)
        if err: print("  !", path.split('/')[-1], err); continue
        ok = len(recs) == len(truth)
        n = min(len(recs), len(truth))
        for k in range(n):
            for name in schema:
                if name in truth[k]["_跳过"]: continue
                got, exp = recs[k][name], truth[k][name]
                if not got and not exp: continue
                out.append((name, recs[k]["_置信度"][name], got == exp, ok))
        out.append(("_行数", 1.0, ok, ok))
    return out

if __name__ == "__main__":
    c = cells()
    cc = [x for x in c if x[0] != "_行数"]
    rows = [x for x in c if x[0] == "_行数"]
    best = None
    for t in [x/1000 for x in range(500,1000)]:
        hi = [x for x in cc if x[1] >= t]
        if hi and all(x[2] for x in hi): best = (t, len(hi)); break
    raw = sum(1 for x in cc if x[2])/len(cc)*100
    tag = __import__("pipeline").model_name("zh")
    line = f"{tag:10s} {len(cc)} 格   原始 {raw:4.1f}%   行数对的页 {sum(x[2] for x in rows)}/{len(rows)}"
    if best: line += f"   零错误门槛 {best[0]:.3f} -> 自动通过 {best[1]:3d} 格 ({best[1]/len(cc)*100:.0f}%)"
    else:    line += "   ** 任何门槛都做不到零错误 **"
    print(line)
    # 只看行数对上的页 —— 和家人那边的口径一致,否则错位的页把数字拖下去
    al = [x for x in cc if x[3]]
    if al:
        per = {}
        for name, _c, good, _ in al:
            a, b = per.get(name, (0,0)); per[name] = (a+good, b+1)
        br = "  ".join(f"{k}:{v[0]}/{v[1]}" for k,v in sorted(per.items(), key=lambda t:-t[1][1]))
        print(f"{'':10s} 行数对的页: {len(al)} 格   准确 {sum(x[2] for x in al)/len(al)*100:4.1f}%   {br}")
