# -*- coding: utf-8 -*-
"""配置要认的字,模型认不认得 —— 开机就该查的一件事。

工价表里加一个新产品(比如「保温桶」),就等于要求模型多认三个字。
模型没有这几个类,那一列不是「读得差」,是**永远不可能对**。
这种事不该等到对账时才发现,所以单独做成一个检查。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'e2e'))
from paths import model as _model, out as _out
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import torch
from rates import ITEMS, ALL_SIZES, PRICE_KEY

ZH_EXTRA = "黑白灰红黄蓝绿紫粉咖色米卡其套方条张"   # 颜色 + 单位
DIGITS = "0123456789"

def need():
    zh = set(DIGITS) | set("".join(ITEMS)) | set(ZH_EXTRA) | set("+")
    en = set()
    for s in ALL_SIZES:
        (en if (len(s) == 1 and s.isalpha()) else zh).update(s)
    zh |= {c for k in PRICE_KEY for c in k}
    return zh, en

def have(path):
    ck = torch.load(path, map_location="cpu", weights_only=False)
    return set(ck["classes"])

if __name__ == "__main__":
    zh, en = need()
    import pipeline as P
    for task, want, pt in (("zh", zh, str(_model(P.model_name("zh")))),
                           ("en", en, str(_model("en_noaug")))):
        got = have(pt)
        miss = sorted(want - got)
        print(f"{task}: 需要 {len(want)} 类,模型有 {len(got)} 类,"
              f"{'缺 ' + ''.join(miss) if miss else '全覆盖 ✓'}")
