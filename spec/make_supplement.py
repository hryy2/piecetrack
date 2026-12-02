# -*- coding: utf-8 -*-
"""补写页 —— 模型缺的字,印成一张让人抄,收回来能直接进现成的切字流程。

要收哪些字,不是拍脑袋,是两道检查算出来的:
  truth/vocabcover.py  账本上真写过的东西,词表收全了没有
  e2e/charcover.py     词表要的字,模型认不认得

**必须和原来那 16 份采集页同一套版式**,否则 pt/bin/warp_cells.py 切不出来:
  * 四角印黑块(边长 30 模板单位),右上角缺一块 —— 四个点定一个单应变换,
    一步消掉透视和缩放;缺角用来判断照片有没有拍反。
  * 页面尺寸、四角位置必须和 template_model.json 的第 1 页一致 ——
    warp() 永远把图摆到第 1 页的画布上。
  * 格子坐标写进 template_model.json;页号由 page_score 比对印刷边框自动认。
  * 格子大小照搬原版(约 60×57 模板单位),这样切出来的字和训练集取景一致。

**谁来写**:写过那 5 页真实账本的人不能写 —— 那 5 页是全项目唯一的
「没见过的人」测试集,笔迹一旦进训练,分数就虚高且说不清虚高多少。
所以每张页都要填写字人编号:训练/测试是按人划分的,没编号就没法划。
"""
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'e2e'))
from paths import on_path, model as _model, out as _out; on_path()
import sys, os, json, copy
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

import torch
from charcover import need

FONT  = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
TPL   = Path(__file__).resolve().parent.parent / "pt" / "bin" / "template_model.json"
OUT   = str(SPEC_DIR / "supplement.png")

MODEL = json.loads(TPL.read_text())
PW, PH = MODEL[0]["pw"], MODEL[0]["ph"]
FID    = MODEL[0]["fid"]
FSIDE  = 30.0                      # 实测原版黑块边长(模板单位)
S      = 3.175                     # 模板单位 -> 打印像素,和 warp_cells 的 K 一致
CW, CH = 53.0, 56.6875             # 格子大小,尽量贴原版(60.25 x 56.69)
LAB    = 13.0                      # 参照字那一条,在格子**上方**
COLS   = 12

DROP = set("保温桶")               # 按用户的决定,保温桶这个品类不支持
ALSO = "0123456789"                # 数字也顺手收:四列用它,错得也最多

def missing_chars(model=str(_model("zh_mild"))):
    want, _ = need()
    have = set(torch.load(model, map_location="cpu", weights_only=False)["classes"])
    return [c for c in sorted(want - have) if c not in DROP]

def px(v): return int(round(v*S))

def draw_fiducials(d):
    """四角黑块,右上角缺一块。缺角那块的实心度明显最低,用来定方向。"""
    for k, (cx, cy) in FID.items():
        x0, y0 = cx-FSIDE/2, cy-FSIDE/2
        x1, y1 = cx+FSIDE/2, cy+FSIDE/2
        if k == "tr":
            # 缺角做成「L」形:从**朝页内的那个角**切掉一块方的,和原版一致。
            # 不能挖中间 —— find_fiducials 正是拿方块正中间有没有墨
            # 来区分「实心角标」和「空心的印刷格子」,挖了中间就被当成格子扔掉。
            d.rectangle([px(x0), px(y0), px(x1), px(y1)], fill=0)
            m = FSIDE*0.52
            d.rectangle([px(x1-m), px(y1-m), px(x1), px(y1)], fill=255)
        else:
            d.rectangle([px(x0), px(y0), px(x1), px(y1)], fill=0)

def build(groups, page_no, path=OUT):
    img = Image.new("L", (px(PW), px(PH)), 255)
    d = ImageDraw.Draw(img)
    draw_fiducials(d)
    f_big = ImageFont.truetype(FONT, px(13))
    f_mid = ImageFont.truetype(FONT, px(8.5))
    f_sm  = ImageFont.truetype(FONT, px(7))
    f_lab = ImageFont.truetype(FONT, px(9))      # 格子上方的参照字

    x0 = 56.0                                 # 左边界(避开黑块)
    d.text((px(x0), px(62)), "手写字样采集 · 补页", font=f_big, fill=0)
    d.text((px(470), px(66)), "写字的人(编号):", font=f_sm, fill=60)
    d.line([(px(575), px(80)), (px(700), px(80))], fill=0, width=2)
    for i, t in enumerate([
        "照着每个格子**上方**那个淡字,在格子里写一遍。写平时的字,不用工整。",
        "用平时写字的笔。写坏了整格划掉,接着写下一格 —— 划掉的会自动跳过。",
        "一个人写一整张,不要几个人合写。写完拍一张照片,四个黑角都要拍进去。",
    ]):
        d.text((px(x0), px(84 + i*11)), "· " + t, font=f_sm, fill=70)
    d.text((px(x0), px(119)), "（说明只写在这里;格子里一个多余的记号都不要加）", font=f_sm, fill=135)

    cells, y = [], 140.0
    for g in groups:
        d.text((px(x0), px(y)), g["title"], font=f_mid, fill=0)
        y += 14
        k = 0
        for ch in g["chars"]:
            for _ in range(g["per"]):
                r, c = divmod(k, COLS); k += 1
                cx = x0 + c*CW
                cy = y + r*(CH+LAB) + LAB          # 格子下移一条,上面那条放参照字
                # 教训 23:参照字必须印在格子**外面**。
                # 印在格子里会被一起切进训练字块 —— 那是把正确答案
                # 印在输入上,模型学会去读那个淡印刷字就行了,
                # 训练分数好看,真账本上一塌糊涂。原版就是印在格子上方的。
                d.text((px(cx+CW/2-5), px(cy-LAB+0.5)), ch, font=f_lab, fill=150)
                d.rectangle([px(cx), px(cy), px(cx+CW), px(cy+CH)], outline=0, width=2)
                cells.append({"label": ch, "x": cx, "y": cy, "w": CW, "h": CH})
        y += (-(-k // COLS))*(CH+LAB) + 12
    d.text((px(x0), px(PH-46)), f"PieceTrack · 字样采集补页 (page {page_no})", font=f_sm, fill=150)
    img.save(path)
    return cells, y

def install(cells, page_no):
    """把这一页登记进 template_model.json —— 页号由 page_score 自动认出来。"""
    m = [x for x in MODEL if x["page"] != page_no]
    m.append({"page": page_no, "pw": PW, "ph": PH,
              "fid": copy.deepcopy(FID), "cells": cells, "lines": []})
    m.sort(key=lambda x: x["page"])
    TPL.write_text(json.dumps(m, ensure_ascii=False))
    return len(cells)

if __name__ == "__main__":
    miss = missing_chars()
    groups = [
        {"title": f"一、每字 12 遍（{'、'.join(miss)}）", "chars": miss, "per": 12},
        {"title": "二、数字,每个 6 遍（月/日/数量/单价四列都用它,错得也最多）",
         "chars": list(ALSO), "per": 6},
    ]
    page_no = 9
    cells, bottom = build(groups, page_no)
    n = install(cells, page_no)
    print(f"收:{''.join(miss)} + 数字   {n} 格   内容到 y={bottom:.0f}(页高 {PH:.0f})")
    print(f"图 -> {OUT};已登记为 template_model.json 的 page {page_no}")
