# -*- coding: utf-8 -*-
"""比对 ONNX 和 torch 的输出 —— **导出跑通不算数,结果一致才算**。

为什么非比不可:置信度不只是个展示用的数,它决定**哪些格子转人工**。
差 0.001 就可能把一格从 0.9004 推到 0.8996,门槛是 0.90,
于是这一格从「自动通过」变成「要人看」,或者反过来。**那是会影响发钱的。**

所以这里比两样,标准不同:
  * 读出来的字   —— 必须**一个不差**。错一个就是读错了,没有容忍区间
  * 置信度       —— 允许浮点误差,但要把最大偏差报出来,别只说「差不多」

而且要带着**词表掩码**比。生产路径上几乎每一格都有 allow
(月份只许 0-9、品类只许那五个…),不带掩码比等于没比到真正在跑的那条路。

    python pt/bin/verify_onnx.py
"""
import sys, pathlib, shutil, tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT / "e2e"), str(ROOT / "seg2"), str(ROOT)]

import numpy as np                            # noqa: E402
import recognise, pipeline as P               # noqa: E402
from paths import RUNS                        # noqa: E402

# 真账本的页,不用随机噪声:随机图落在模型没见过的区域,
# 两个后端在那儿一致说明不了生产路径上也一致。
PAGES = [
    "/home/claude/incoming/real2/y/real2/4.jpg",
    "/home/claude/incoming/real3/z/real3/1.jpg",
    "/home/claude/incoming/en/en1.jpg",
]


def torch_twin(name):
    """同一份权重,强制走 torch —— 把 .pt 拷到没有 .onnx 的地方。"""
    d = pathlib.Path(tempfile.mkdtemp())
    shutil.copy(pathlib.Path(RUNS) / f"{name}.pt", d / f"{name}.pt")
    m = recognise.Model(d / f"{name}.pt")
    assert m.backend == "torch", m.backend
    return m


def crops_from(path):
    """从真页上切出送进模型的那些小图(和 read_cell 走同一条路)。"""
    from grid import load, binar, skew, rot, strip_lines, table_box, vlines, vcols, solid_v, hspan, anchor
    from cells import boxes, rows_of_page, pick_columns, chars_from
    import cv2
    img = load(path); img = rot(img, skew(binar(img)))
    bw = binar(img); H, W = bw.shape
    gray = P.degrid(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), bw)
    xs0 = vlines(bw); b0 = table_box(bw, xs0); xs = solid_v(bw, xs0, b0[1], b0[3])
    v = vcols(bw, b0[1], b0[3]); box = table_box(bw, v or xs or xs0)
    wide = (0, box[1], W, box[3])
    clean, hys = strip_lines(bw, wide); bxs = boxes(clean, wide)
    ph = P.char_height(bxs)
    v = anchor(v, hspan(bw, hys), ph, bw, box[1], box[3])
    rows, _ = rows_of_page(hys, bxs, wide)
    out = []
    for n in (6, 5):
        cols, _h = pick_columns(v if len(v) == n + 1 else xs, bxs, wide, n)
        if cols: break
    if not cols: return out
    for ra, rb, _ in rows:
        for ca, cb in cols:
            for (x, y, w, h) in chars_from(bxs, (ca, ra, cb, rb), minh=ph * 0.45):
                out.append(recognise.prep(gray[y:y + h, x:x + w]))
    return out


def main():
    bad = 0
    for name, lang in (("zh_sup", "zh"), ("en_noaug", "en")):
        onnx = P.model(lang)
        if onnx.backend != "onnx":
            sys.exit(f"{name}: 旁边没有 .onnx,先跑 export_onnx.py")
        torchm = torch_twin(name)
        assert onnx.classes == torchm.classes, "类名表对不上 —— 下标会翻错字"

        imgs = []
        for p in PAGES:
            try: imgs += crops_from(p)
            except Exception as e: print(f"  (跳过 {p}: {type(e).__name__})")
        if not imgs: sys.exit("一块字都没切出来")

        # 不带掩码,和生产路径上几种典型的 allow 各比一遍
        cases = [("无掩码", None)]
        for kind in ("MONTH", "ITEM", "SIZE", "QTY"):
            spec = P.SPEC.get(kind)
            if spec and spec[1]: cases.append((kind, spec[1]))

        for label, allow in cases:
            a = onnx(imgs, allow=allow)
            b = torchm(imgs, allow=allow)
            diff_ch = sum(1 for (c1, _), (c2, _) in zip(a, b) if c1 != c2)
            dmax = max(abs(p1 - p2) for (_, p1), (_, p2) in zip(a, b))
            # 置信度跨过 0.90 这条线的,是真正会改变行为的那种差异
            thr = P.CONF_REVIEW
            flip = sum(1 for (_, p1), (_, p2) in zip(a, b)
                       if (p1 >= thr) != (p2 >= thr))
            ok = (diff_ch == 0 and flip == 0)
            bad += not ok
            print(f"  {name:9s} {label:8s} {len(imgs):5d} 块  "
                  f"读错位 {diff_ch}  置信度最大差 {dmax:.2e}  "
                  f"跨过 {thr} 门槛 {flip}  {'✓' if ok else '**不一致**'}")

        pa = onnx.probs(imgs[:200]); pb = torchm.probs(imgs[:200])
        print(f"  {name:9s} probs    最大差 {np.abs(pa - pb).max():.2e}")
    print("\n" + ("全部一致" if not bad else f"**有 {bad} 项不一致,不能换**"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
