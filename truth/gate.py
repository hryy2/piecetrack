# -*- coding: utf-8 -*-
"""能不能在**读之前**就判断「这张照片拍得够不够」。

鲁棒性曲线说:模糊、分辨率、光线会要命,旋转和 JPEG 压缩无所谓。
那么产品上该做的不是「提醒用户摆正」,而是**拍完先检一下,不行就让人重拍**。
前提是这三样东西在识别之前就量得出来 —— 这里验证这一点。

三个量,都不需要识别结果:
  清晰度  拉普拉斯方差(标准的对焦指标)
  字高    本页字块高度的中位数(通路本来就要算)—— 分辨率够不够的直接度量
  纸面亮度 灰度 85 分位(prep 里就是拿它当「纸」的)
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

import sys, json
import numpy as np, cv2
import family as FAM
import pipeline as P
from grid import load as _load, binar, skew, rot, vlines, table_box, strip_lines, solid_v
from cells import boxes
import robust as R

def metrics(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) if im.ndim == 3 else im
    sharp = float(cv2.Laplacian(g, cv2.CV_64F).var())
    paper = float(np.percentile(g, 85))
    try:
        d = rot(im, skew(binar(im))); bw = binar(d); H, W = bw.shape
        xs0 = vlines(bw); b0 = table_box(bw, xs0); xs = solid_v(bw, xs0, b0[1], b0[3])
        box = table_box(bw, xs or xs0); wide = (0, box[1], W, box[3])
        clean, _ = strip_lines(bw, wide)
        ch = P.char_height(boxes(clean, wide))
    except Exception:
        ch = 0.0
    return sharp, ch, paper

if __name__ == "__main__":
    out = []
    for name, lv in R.LEVELS.items():
        for fn, arg in lv:
            S, C, B = [], [], []
            for path, schema, truth in FAM.pages():
                im = R.FN[fn](_load(path), arg)
                s, c, b = metrics(im); S.append(s); C.append(c); B.append(b)
            g, t, r, p = R.score(name, fn, arg)
            acc = g/t*100 if t else 0.0
            lab = "原图" if fn == "none" else f"{name}{arg}"
            row = dict(扰动=lab, 清晰度=round(float(np.median(S)),1),
                       字高=round(float(np.median(C)),1), 纸面=round(float(np.median(B)),0),
                       行数对=r, 准确=round(acc,1))
            print(f"{lab:14s} 清晰度 {row['清晰度']:8.1f}  字高 {row['字高']:5.1f}px  "
                  f"纸面 {row['纸面']:3.0f}   行数对 {r}/{p}  准确 {acc:5.1f}%")
            out.append(row)
    json.dump(out, open(str(_out("gate.json")),"w"), ensure_ascii=False, indent=1)
