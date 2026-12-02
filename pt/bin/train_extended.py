# -*- coding: utf-8 -*-
"""在模板 36 类的基础上,**补上工价表要求但模板里没有的字**。

为什么要单独做这件事:
  工价表里写了「雪挡」,模型就必须认得「雪」和「挡」。模型没有这个类 ->
  那一列不是读得差,是**永远不可能对**,再好的切字、再准的词表都救不回来。
  coverage.py 查的就是这个,应该当成开机自检。

为什么只给缺的类喂真实字块:
  已有的 36 类继续用模板训(16 个人的笔迹,按人留出测试),保持「没见过的人」
  这个口径;三次实测,拿一个人的笔迹去微调已有的类不但不涨还略降。
  可缺的类手上只有真实页这一个来源 —— 在 0% 和「少量样本」之间没得选。
  所以:老类不动,只给新类补数据,「微调不迁移」那个结论就不受污染。

真正的解法还是去收字:把缺的字印成一张补写页让人抄,和那 16 份模板同源。
保/温/桶 连真实页上都没有(只出现在家人那 5 页,而那 5 页只能做测试),
所以在补写页收回来之前,「保温桶」这个品类读不了 —— 这是数据的事,不是模型的事。
"""
import sys, time
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin")); sys.path.insert(0, str(ROOT.parent / "e2e"))
import dataset as D
from train import Net, batches, evaluate
from charcover import need

import os
# 补写页切出来的字块(spec/supplement.png 收回来的)。
# 比真实页上刨出来的那 4~10 个干净得多,也多得多。
SUP   = Path(os.environ.get("SUP_CROPS", str(ROOT / "supcrops")))
REAL  = ROOT.parent / "realcrops" / "data"
WITH_DIGITS = os.environ.get("WITH_DIGITS", "0") == "1"
OUT   = ROOT / "runs" / (os.environ.get("OUT_NAME", "zh_ext") + ".pt")
EPOCHS, BATCH, LR = 60, 64, 2e-3

def main():
    sp, classes, who = D.split("zh")
    classes = list(classes)
    want, _ = need()
    missing = sorted(want - set(classes))
    print(f"模板 {len(classes)} 类;工价表还要 {''.join(missing)}")

    rows = list(sp["train"])
    added, still = [], []
    for ch in missing:
        # 优先用补写页的(干净、量足);没有再退回真实页里刨的
        fs, src = [], ""
        for d, tag in ((SUP / f"{ord(ch):05d}_{ch}", "补写页"),
                       (REAL / f"{ord(ch):05d}_{ch}", "真实页")):
            if d.is_dir() and len(list(d.glob("*.png"))) >= 3:
                fs, src = sorted(d.glob("*.png")), tag; break
        if not fs:
            still.append(ch); continue
        k = len(classes); classes.append(ch)
        # 写者从文件名前缀来(warp_cells.py --writer 写进去的),**不是硬编码**。
        # 补写页是用户本人写的,她就是模板里的 A5 —— 所以标成 A5,
        # 这样「按人留出」自己就成立:A5 在哪一折,这些块就在哪一折。
        # (标成一个新写者 ID 会埋雷:哪天重新划分,A5 跑去测试折,
        #  这 480 块还留在训练里,就是同一个人的笔迹横跨两边,分数虚高。)
        keep = [(f, k, f.name.split("_")[0]) for f in fs]
        in_test = {r[2] for r in sp["test"]} | {r[2] for r in sp["val"]}
        leak = sorted({w for _, _, w in keep} & in_test)
        if leak:
            print(f"  ⚠ {ch}: 写者 {leak} 在验证/测试折里,这些块不能进训练 —— 跳过")
            keep = [r for r in keep if r[2] not in in_test]
        if not keep:
            still.append(ch); classes.pop(); continue
        rows += keep
        added.append(f"{ch}×{len(keep)}({src},写者 {sorted({r[2] for r in keep})})")
    if WITH_DIGITS:
        # 补写页上的数字:已有 16 个写者,这是第 17 个,只进训练不进测试
        n = 0
        in_test = {r[2] for r in sp["test"]} | {r[2] for r in sp["val"]}
        for ch in "0123456789":
            d = SUP / f"{ord(ch):05d}_{ch}"
            if not d.is_dir() or ch not in classes: continue
            k = classes.index(ch)
            fs = [(f, k, f.name.split("_")[0]) for f in sorted(d.glob("*.png"))]
            fs = [r for r in fs if r[2] not in in_test]
            rows += fs; n += len(fs)
        print(f"  数字也加:{n} 块(第 17 个写者,只进训练)")
    print("  用真实页补上:", " ".join(added) or "(无)")
    print("  仍然缺:", "".join(still) or "(无)", "<- 要印补写页收字")

    seed = int(os.environ.get("SEED", "0"))
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    Xtr = np.stack([D.load(p) for p, _, _ in rows]).astype(np.float32)
    ytr = np.array([k for _, k, _ in rows], np.int64)
    Xva = np.stack([D.load(p) for p, _, _ in sp["val"]]).astype(np.float32)
    yva = np.array([r[1] for r in sp["val"]], np.int64)
    Xte = np.stack([D.load(p) for p, _, _ in sp["test"]]).astype(np.float32)
    yte = np.array([r[1] for r in sp["test"]], np.int64)
    print(f"训练 {len(Xtr)} 块 / {len(classes)} 类;测试 {len(Xte)} 块(留出的人)")

    m = Net(len(classes), 32)
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=1e-4)
    sch = torch.optim.lr_scheduler.OneCycleLR(
        opt, max_lr=LR, total_steps=EPOCHS * max(1, len(ytr)//BATCH + 1))
    best, state, t0 = -1.0, None, time.time()
    for ep in range(1, EPOCHS+1):
        m.train()
        xt = np.stack([D.augment(im, rng, True) for im in Xtr])
        for xb, yb in batches(xt, ytr, BATCH, rng, shuffle=True):
            opt.zero_grad()
            F.cross_entropy(m(xb), yb, label_smoothing=0.05).backward()
            opt.step(); sch.step()
        va = float((evaluate(m, Xva, yva) == yva).mean())
        if va > best: best, state = va, {k: v.clone() for k, v in m.state_dict().items()}
        if ep % 20 == 0: print(f"  ep {ep:3d}  val {va*100:5.1f}%  [{time.time()-t0:4.0f}s]")
    m.load_state_dict(state)
    acc = float((evaluate(m, Xte, yte) == yte).mean())
    print(f"没见过的人(模板测试集){acc*100:.1f}%   n={len(yte)}")
    torch.save({"state": m.state_dict(), "classes": classes, "width": 32}, OUT)
    print("存好", OUT)

if __name__ == "__main__": main()
