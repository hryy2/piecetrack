# -*- coding: utf-8 -*-
"""拍得够不够清楚 —— 在**读之前**判断,不行就让人重拍。

鲁棒性实验(truth/robust.py)的结论很干脆:
  无所谓  旋转(20° 还有 74%)、JPEG 压缩(质量 6 还有 67%)
  要命    模糊、分辨率、光线暗

而这三样致命的,在识别之前就量得出来:
  清晰度   拉普拉斯方差,标准的对焦指标
  纸面亮度 灰度 85 分位(prep 里本来就拿它当「纸」)

门槛按实测曲线定(truth/gate.json),取在「准确率开始塌下去」之前:
  通过的 25 个扰动档里,最低 66.9%
  拦下的全部在 65% 以下
误拦几张(压暗 0.5 其实还有 64.9%)是故意的 ——
**重拍一张的代价,比算错一次工钱小得多。**
"""
import numpy as np, cv2

SHARP_MIN = 45.0      # 低于此:模糊或分辨率不够
PAPER_MIN = 115.0     # 低于此:太暗

# 量之前先缩到和识别一样的尺度(grid.load 的长边)。
#
# **拉普拉斯方差跟图有多少像素强相关**,所以不固定尺度的话,这道门槛
# 考的是手机多少像素,不是照片糊没糊。实测同一张纸:
#     原图 4000×3000 -> 43.4(拦下)     缩到 1600×1200 -> 206.3(放行)
# **差 5 倍,只因为尺寸不同。**
#
# 而门槛 45 是在 `truth/gate.py` 里标出来的,那里喂的是 `grid.load(path)`
# —— 缩过的图。api.py 却拿它去量**用户上传的原图**:
# 门槛在一个尺度上标,用在另一个尺度上,于是像素越高的手机越容易被判「糊了」。
#
# 这是教训 5 的又一例:**凡是以比例写的参数,先问分母会不会变。**
# 这里的分母是像素密度,它随手机而变。
LONG_SIDE = 1600

def _norm(img):
    s = LONG_SIDE / max(img.shape[:2])
    if s >= 1: return img
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)

def check(img):
    img = _norm(img)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    sharp = float(cv2.Laplacian(g, cv2.CV_64F).var())
    paper = float(np.percentile(g, 85))
    why = []
    if sharp < SHARP_MIN: why.append("糊了或者离太远,拿稳一点、靠近一点再拍")
    if paper < PAPER_MIN: why.append("太暗了,找个亮一点的地方")
    return (not why), dict(清晰度=round(sharp,1), 纸面亮度=round(paper,0), 建议=why)
