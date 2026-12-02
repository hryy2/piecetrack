# -*- coding: utf-8 -*-
"""账本上真实出现过的字,词表收全了没有。

charcover.py 查的是「配置要的字,模型认不认得」;
这里查的是上一层:「账本上写的东西,配置里有没有」。
配置漏了,模型再准也没用 —— 词表吸附会把一个它没听说过的词
硬吸到最近的那个上去,而且理直气壮。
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

import sys, collections
import pages as P1, family as P2
from pipeline import COLORS, UNITS, SPEC
from rates import ITEMS, ALL_SIZES, PRICES

seen = collections.defaultdict(collections.Counter)
for src in (P1.pages(), P2.pages()):
    for path, schema, truth in src:
        for t in truth:
            for name in schema:
                v = t.get(name, "")
                if v: seen[name][v] += 1

KNOWN = {"ITEM": set(ITEMS), "COLOR": set(COLORS), "UNIT": set(UNITS),
         "SIZE": set(ALL_SIZES), "PRICE": set(PRICES)}
for col in ("ITEM","SIZE","COLOR","UNIT","PRICE"):
    vals = seen[col]
    miss = {v: n for v, n in vals.items() if v not in KNOWN[col]}
    print(f"{col:6s} 账上出现 {len(vals):2d} 种,"
          f"{'词表缺: ' + ', '.join(f'{v}×{n}' for v,n in sorted(miss.items(), key=lambda t:-t[1])) if miss else '全覆盖 ✓'}")
print()
# 这些值要认,需要哪些字
need = set()
for col in ("ITEM","SIZE","COLOR","UNIT"):
    for v in seen[col]: need |= set(v)
import torch, os
have = set(torch.load(str(_model(os.environ.get('ZH_MODEL','zh_mild'))),
                      map_location="cpu", weights_only=False)["classes"])
have |= set("SMLXT")      # 尺码走英文模型
print("账本上的字,中文模型缺:", "".join(sorted(need - have - set("0123456789×"))) or "(无)")
