# -*- coding: utf-8 -*-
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

import sys, os, collections
from family import pages
from pipeline import parse_page
per = collections.defaultdict(lambda:[0,0]); kind = collections.Counter(); rowok=[]
tot=ok=0
for path, schema, truth in pages():
    recs,_ = parse_page(path, schema)
    n = len(recs) if recs else 0
    rowok.append((path.split('/')[-1], n, len(truth)))
    if n != len(truth): continue
    for k in range(len(truth)):
        for name in schema:
            got, exp = recs[k][name], truth[k][name]
            if not got and not exp: continue
            per[name][1]+=1; tot+=1
            if got==exp: per[name][0]+=1; ok+=1; continue
            if not got: kind["漏读"]+=1
            elif not exp: kind["多读"]+=1
            elif len(got)!=len(exp): kind["切字"]+=1
            else: kind["认字"]+=1
tag = __import__("pipeline").model_name("zh")
print(f"[{tag}] 行数: " + " ".join(f"{a}:{b}/{c}{'✓' if b==c else '✗'}" for a,b,c in rowok))
if tot:
    print(f"[{tag}] 可比 {tot} 格   准确 {ok/tot*100:.1f}%   " +
          " ".join(f"{n}:{a}/{b}" for n,(a,b) in per.items()))
else:
    print(f"[{tag}] 没有行数对得上的页,无法比较")
