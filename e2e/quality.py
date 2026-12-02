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

def check(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    sharp = float(cv2.Laplacian(g, cv2.CV_64F).var())
    paper = float(np.percentile(g, 85))
    why = []
    if sharp < SHARP_MIN: why.append("糊了或者离太远,拿稳一点、靠近一点再拍")
    if paper < PAPER_MIN: why.append("太暗了,找个亮一点的地方")
    return (not why), dict(清晰度=round(sharp,1), 纸面亮度=round(paper,0), 建议=why)
