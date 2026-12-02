# -*- coding: utf-8 -*-
"""照片质量 -> 准确率。

厂里是随手拍的:手抖、光线暗、离得远、微信压过。
这条曲线回答「对拍摄条件有多敏感」,进而回答一个产品问题:
**什么时候该让人重拍一张,而不是硬读。**

它证明不了「在真实作坊里能用」—— 这 5 页仍然是按模板抄的,
只是被我人为弄坏。但「弄坏」这部分是真实的。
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

import sys, io, json
import numpy as np, cv2
import family as FAM
import pipeline as P
from grid import load as _load   # 和通路同一个入口:长边缩到 1600 之后再弄坏

def jpeg(im, q):
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, int(q)])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)

def blur(im, s):
    k = int(s*4)|1
    return cv2.GaussianBlur(im, (k,k), s)

def small(im, f):
    h, w = im.shape[:2]
    d = cv2.resize(im, (max(8,int(w*f)), max(8,int(h*f))), interpolation=cv2.INTER_AREA)
    return cv2.resize(d, (w,h), interpolation=cv2.INTER_LINEAR)

def dim(im, f):
    """整体压暗 + 降对比度:暗处随手拍。"""
    g = im.astype(np.float32)
    mid = g.mean()
    return np.clip((g-mid)*f + mid*f + 20, 0, 255).astype(np.uint8)

def shadow(im, strength):
    """斜打过来的一道阴影 —— 手机挡住光最常见的样子。"""
    h, w = im.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = (xx/w*0.7 + yy/h*0.3)
    m = 1.0 - strength*g
    out = im.astype(np.float32) * m[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)

def rotate(im, deg):
    h, w = im.shape[:2]
    M = cv2.getRotationMatrix2D((w/2,h/2), deg, 1.0)
    return cv2.warpAffine(im, M, (w,h), borderValue=(255,255,255),
                          flags=cv2.INTER_CUBIC)

LEVELS = {
  "原图":      [("none", 0)],
  "模糊σ":     [("blur", s) for s in (1.5, 3.0, 5.0, 8.0)],
  "分辨率×":   [("small", f) for f in (0.5, 0.33, 0.25, 0.18)],
  "JPEG质量":  [("jpeg", q) for q in (50, 25, 12, 6)],
  "压暗×":     [("dim", f) for f in (0.7, 0.5, 0.35, 0.25)],
  "阴影":      [("shadow", s) for s in (0.3, 0.5, 0.65, 0.8)],
  "旋转°":     [("rotate", d) for d in (3, 7, 12, 20)],
}
FN = {"blur":blur, "small":small, "jpeg":jpeg, "dim":dim, "shadow":shadow,
      "rotate":rotate, "none":lambda im,_: im}

def score(tag, fn, arg):
    good = tot = rowok = pages = 0
    for path, schema, truth in FAM.pages():
        im = _load(path)
        P._FORCE = FN[fn](im, arg)                 # 让 load() 用弄坏之后的图
        recs, err = P.parse_page(path, schema)
        pages += 1
        if err or recs is None: continue
        if len(recs) != len(truth): continue
        rowok += 1
        for k, t in enumerate(truth):
            for n in schema:
                if n in t["_跳过"]: continue
                g, e = recs[k][n], t[n]
                if not g and not e: continue
                tot += 1; good += (g == e)
    P._FORCE = None
    return good, tot, rowok, pages

if __name__ == "__main__":
    rows = []
    for name, lv in LEVELS.items():
        for fn, arg in lv:
            g, t, r, p = score(name, fn, arg)
            acc = g/t*100 if t else 0.0
            lab = "原图" if fn == "none" else f"{name}{arg}"
            print(f"{lab:14s} 行数对 {r}/{p}   可比 {t:3d} 格   准确 {acc:5.1f}%")
            rows.append({"扰动": lab, "行数对": r, "页": p, "格": t, "准确": round(acc,1)})
    json.dump(rows, open(str(_out("robust.json")),"w"), ensure_ascii=False, indent=1)
