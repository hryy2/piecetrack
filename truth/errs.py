# -*- coding: utf-8 -*-
"""某一列的错误,按「错成什么」归类 —— 不看错在哪一页。"""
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

import sys, collections
import pages as P1, family as P2
from pipeline import parse_page

WANT = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else {"SIZE","PRICE"}
tally = collections.Counter(); ok = collections.Counter(); tot = collections.Counter()
for src, who in ((P1.pages(), "我"), (P2.pages(), "家人")):
    for path, schema, truth in src:
        recs, err = parse_page(path, schema)
        if err or len(recs) != len(truth): continue
        for k, t in enumerate(truth):
            for name in schema:
                if name not in WANT or name in t["_跳过"]: continue
                got, exp = recs[k][name], t[name]
                if not got and not exp: continue
                tot[name] += 1
                if got == exp: ok[name] += 1
                else: tally[(name, exp, got)] += 1
for n in sorted(tot): print(f"{n}: {ok[n]}/{tot[n]}")
print()
for (n, exp, got), c in tally.most_common(40):
    print(f"  {n:6s} 应「{exp}」-> 读成「{got}」   x{c}")
