"""照片 -> 结构化记录 -> 工资。

设计要点:
 * 列的词表决定用哪个模型、允许哪些字符 —— 「限制输入」在识别这一步的兑现
 * 单价以对照表为准,账上写的价格只做校验(小数点粘连,读不可靠)
 * 读不出来不是故障,是转人工 —— 低置信度的格子标出来,不猜
"""
import sys, os, json, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import on_path, model as _model, out as _out; on_path()
from grid import load, binar, skew, rot, vlines, table_box, strip_lines, solid_v
from cells import boxes, columns, columns_by_gaps, chars_in, chars_from, rows_of_page, pick_columns
from recognise import Model, prep, snap

from rates import RATE, ITEMS, SIZE_OF, UNIT_OF, ALL_SIZES, PRICES, PRICE_KEY, UNITS, rate_of, unit_priced_items   # 工价表 = 唯一事实来源

DIGITS = "0123456789"
# 教训 22:这张颜色表是我手打的,只有十个 —— 可账上还写「米色」(9 次)和
# 「卡其黄」(5 次)。词表漏了的词,吸附会把它硬吸到最近的那个上去,而且理直气壮。
# 配置对不对,不能靠我记性,要拿真实账本去对(truth/vocabcover.py)。
_C = ["黑","白","灰","红","黄","蓝","绿","紫","粉","咖","米","卡其黄"]
# 两种写法都收:账上「黄」和「黄色」是一回事,不该因为少写一个字就压低置信度
COLORS = [c+"色" for c in _C] + _C
# UNITS 也从工价表来 —— 这是最后一张手打的词表

# 列类型 -> (用哪个模型, 允许的字符, 词表)
# PRICE 的 allow 原来漏了小数点 —— 模型被禁止输出「.」,
# 「0.4」只能读成「04」,再去吸附。单价全靠蒙,根子在这一个字符上。
_READ = {}
def readable(vocab, use="zh"):
    """从词表里剔掉**模型根本写不出来的词**。

    教训 25:工价表里加了「保温桶」「毛垫」,可模型没有 保/桶/毛/温 这几个类 ——
    这两个词永远不可能被读出来,留在词表里只多几处可以吸错的地方(ITEM 32→31)。
    和 SIZE 那条是同一个形状:**不要给它一个不可能对的选项。**

    注意这不是「忽略这个产品」:charcover.py 会把缺的字报出来,
    补写页收回那几个字之后,它自己就回到词表里了。"""
    key = (use, tuple(vocab))
    if key not in _READ:
        cls = set(model(use).classes)
        _READ[key] = [w for w in vocab if all(c in cls for c in w)]
    return _READ[key]

def _chars(vocab):
    """允许哪些字,由词表自己说了算 —— 不手打。

    原来 ITEM 的 allow 是手打的 "垫尘罩狗防潮条方",里面**没有「雪」和「挡」**,
    于是「雪挡」这个品类从一开始就不可能被读出来,只能错成别的字。
    手打的字符集和词表迟早会对不上,这类 bug 在这个项目里已经犯过两次
    (上一次是 Gemini 那份脚本里手打的码位,五个错四个)。"""
    return "".join(sorted(set("".join(vocab))))

SPEC = {
    "MONTH": ("zh", DIGITS, None),
    "DAY":   ("zh", DIGITS, None),
    "QTY":   ("zh", DIGITS+"+", None),
    "PRICE": ("zh", DIGITS, list(PRICE_KEY)),   # 只认数字串,读完查回真正的单价
    "ITEM":  ("zh", None, ITEMS),      # allow/词表运行时按模型能写出什么过滤,见 readable()
    "COLOR": ("zh", _chars(COLORS), COLORS),
    "UNIT":  ("zh", _chars(UNITS), UNITS),
    "SIZE":  ("en", _chars(ALL_SIZES), ALL_SIZES),   # 真词表按同一行的 ITEM 现选,见 size_spec
}

def size_spec(item):
    """SIZE 这一列用哪个词表,由同一行的 ITEM 决定。

    狗罩只有 S/M/L/X,防潮垫只有那五个尺寸,雪挡只有 002/003 或不写。
    原来一律拿 ["S","M","L","X","T"] 去吸附,「110×190」被吸成「S」——
    不是模型认不出来,是我们给了它一个不可能对的选项。
    读不出 ITEM 时退回全部规格,不猜。"""
    vocab = [s for s in SIZE_OF.get(item, ALL_SIZES) if s]
    if not vocab: return None                       # 这个品类本来就不写规格
    chars = "".join(sorted(set("".join(vocab))))
    use = "en" if all(len(v) == 1 and v.isalpha() for v in vocab) else "zh"
    return use, chars, vocab

import os as _os
_FORCE = None      # 见 parse_page
MODELS = {}
# 哪个模型认哪些字。
# 教训 19:给基础模型硬加 5 个只有 4~10 个样本的新类,ITEM 列确实从
# 21/35 涨到 28/35(「雪挡」从读不出变成读得出),但**数字反而变差了** ——
# 留人测试 93.1% -> 90.3%,我自己那 14 页从 45.1% 掉到 36.2%。
# 几个样本撑不起一个类,还把共享的表示搅乱了。
# 所以不整体换,只在**真正需要这些字的那一列**用扩充模型:
# 一列用哪个模型,看它的词表需要哪些字。这是权宜之计,
# 正解是把补写页(spec/supplement.png)收回来,每个字收够 80 个再重训一次。
# 2026-12-02 晚:补写页收回来了(其/卡/挡/米/雪 各 48 个,一个写者四张)。
# 重训出 zh_sup(41 类,模板留人 92.5%),**双模型的权宜之计撤掉**。
# 两个种子在家人页上 84.5% / 83.4%,比原来的 79.5% 高出的部分远大于种子波动。
_PT = {"zh":     _os.environ.get("ZH_MODEL", "zh_sup"),
       "zh_ext": _os.environ.get("ZH_EXT_MODEL", "zh_sup"),   # 同一个了,留着键免得改调用处
       "en":     "en_noaug"}
def model_name(kind="zh"):
    """当前用的是哪个模型 —— 别处要显示就问这里,不要各写一份默认值。"""
    return _PT[kind]

def model(kind):
    if kind not in MODELS:
        MODELS[kind] = Model(str(_model(_PT[kind])))
    return MODELS[kind]

def char_height(bxs):
    """本页「一个字」有多高。

    教训 18:不能直接取所有字块高度的中位数。减掉表格线以后,
    左右结构的字(防=阝+方、潮、垫)会碎成两三块,碎块也混在里面
    把中位数往下拉;minh 跟着变松,于是更多碎块通过 —— 越错越错。
    真字和碎块是两堆,高度上分得开,用 Otsu 自动找分界,不手定分位数。"""
    if not bxs: return 0.0
    h = np.array([b[3]-b[1] for b in bxs], np.float32)
    if len(h) < 8 or h.max() <= h.min(): return float(np.median(h))
    # 把高度当成一维「灰度」,直接对它做 Otsu
    v = ((h - h.min())/(h.max()-h.min())*255).astype(np.uint8)
    cut, _ = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    big = h[v >= cut]
    return float(np.median(big)) if len(big) >= 3 else float(np.median(h))

def degrid(gray, bw):
    """把表格线从灰度图上抹掉,填成纸的颜色。

    训练裁剪是「干净纸面上的一个字,没有线」。带着线喂进去,
    模型会塌到某一类 —— 它看到的主要是线,不是字。"""
    H, W = gray.shape
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15,int(W*0.12)), 1))
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15,int(H*0.05))))
    lines = cv2.bitwise_or(cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk),
                           cv2.morphologyEx(bw, cv2.MORPH_OPEN, vk))
    lines = cv2.dilate(lines, np.ones((5,5), np.uint8))
    out = gray.copy()
    out[lines > 0] = int(np.percentile(gray, 85))
    return out

def framed(gray, b, ratio=1.9, mask=None):
    """按训练时的取景裁剪 —— 这一步不补就全错。

    训练用的裁剪是整个格子(约 158x169),字只占宽 20% 高 36%,
    也就是「空格子中间一个小字」。直接喂字的紧贴外接框,
    模型看到的是完全不同的东西:字糊满了画面。
    所以要把字放回一块空白里,比例对上训练时的取景。

    教训 16(这个代价最大):把比例补对了,却忘了「只放**这一个**字」。
    原来的做法是以字为中心在原图上挖一块 1.9 倍字高的方块 ——
    方块比一个数字宽得多,旁边那个数字整个被一起挖了进来。
    于是「54」的两个字块各自都是一张「54」,标签一个写 5 一个写 4:
    训练数据从根上是错的,模型只能在两个数字里赌一个,
    所以读出来常是同一个数字重复两遍(63->66、56->66、98->99)。
    微调一直不涨,不是笔迹没见过,是喂的本来就不是单个字。

    现在改成:只把这个连通域自己的像素搬到空白画布中间,
    旁边的字由 mask 挡掉 —— 取景比例不变,内容只剩一个字。"""
    x0,y0,x1,y1 = b
    side = max(8, int(ratio * (y1-y0)))
    H, W = gray.shape
    paper = int(np.percentile(gray, 85))
    out = np.full((side, side), paper, gray.dtype)
    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(W, x1), min(H, y1)
    if sx1 <= sx0 or sy1 <= sy0: return out
    patch = gray[sy0:sy1, sx0:sx1].copy()
    if mask is not None:
        m = mask[sy0:sy1, sx0:sx1]
        # 稍微放粗一点,笔画边上的灰过渡要留着,不然成了硬邦邦的二值图
        m = cv2.dilate(m, np.ones((3,3), np.uint8))
        patch = np.where(m > 0, patch, paper).astype(gray.dtype)
    ph, pw = patch.shape
    if ph > side or pw > side:
        s = min(side/ph, side/pw)
        patch = cv2.resize(patch, (max(1,int(pw*s)), max(1,int(ph*s))))
        ph, pw = patch.shape
    oy, ox = (side-ph)//2, (side-pw)//2
    out[oy:oy+ph, ox:ox+pw] = patch
    return out

def best_split(gray, clean, b, use, allow, depth=0):
    """粘连的数字怎么切 —— 不靠几何猜切点,让模型自己挑。

    试几个切法,每个切法把各块的置信度做几何平均(就是联合概率),
    哪种切法模型最有把握就用哪种。模型比像素投影更懂什么叫一个完整的数字:
    把 54 当成一个字,它只能勉强猜一个;切对了,5 和 4 各自都很确定。
    """
    x0,y0,x1,y1 = b
    w,h = x1-x0, y1-y0
    whole = model(use)([prep(framed(gray, b))], allow=allow)
    if not whole: return "", 1.0
    best = (whole[0][1], [whole[0]])
    if depth < 2 and w > h*0.95 and h >= 20:
        prof = (clean[max(0,y0):y1, max(0,x0):x1] > 0).sum(0).astype(float)
        lo, hi = int(w*0.30), int(w*0.70)
        cands = sorted(range(lo,hi), key=lambda k: prof[k])[:5] if hi>lo else []
        for cut in cands:
            L = best_split(gray, clean, (x0, y0, x0+cut, y1), use, allow, depth+1)
            R = best_split(gray, clean, (x0+cut, y0, x1, y1), use, allow, depth+1)
            if not L[0] or not R[0]: continue
            score = (L[1]*R[1]) ** 0.5          # 几何平均 = 两块都认得准才算好
            if score > best[0]: best = (score, [(L[0], L[1]), (R[0], R[1])])
    return "".join(t for t,_ in best[1]), best[0]

def force_split(clean, cell, n, minh):
    """已知这格有 n 个字 -> 强制切成 n 份。

    造训练数据时我们**知道** n(答案里有几个字),
    所以不用靠连通域猜 —— 在墨迹竖直投影的谷底切就行。
    (识别的时候不知道 n,那才是难的;这里不难。)"""
    x0,y0,x1,y1 = cell
    sub = clean[max(0,y0):y1, max(0,x0):x1]
    if sub.size == 0: return []
    ys, xs_ = np.where(sub > 0)
    if len(xs_) < 20: return []
    lo, hi = int(xs_.min()), int(xs_.max())+1
    ty, by = int(ys.min()), int(ys.max())+1
    if by-ty < minh or hi-lo < 6: return []
    if n == 1: return [(x0+lo, y0+ty, x0+hi, y0+by)]
    prof = (sub[ty:by, lo:hi] > 0).sum(0).astype(float)
    W = hi-lo
    if W < n*5: return []
    cuts = []
    for k in range(1, n):
        c = int(W*k/n); r = max(2, int(W*0.16))
        a, b = max(1, c-r), min(W-1, c+r)
        if b <= a: return []
        cuts.append(a + int(np.argmin(prof[a:b])))
    e = [0] + sorted(cuts) + [W]
    out = []
    for i in range(n):
        if e[i+1]-e[i] < 4: return []
        colp = prof[e[i]:e[i+1]]
        nz = np.flatnonzero(colp > 0)
        if len(nz) == 0: return []
        out.append((x0+lo+e[i]+int(nz[0]), y0+ty, x0+lo+e[i]+int(nz[-1])+1, y0+by))
    return out

def read_cell(gray, clean, cell, kind, bxs, minh=0.0, row=None):
    """一个格子读成一串字符 + 最低置信度。

    row 是这一行已经读出来的部分 —— SIZE 要用它拿到 ITEM 来选词表。
    列的顺序(ITEM 在 SIZE 前面)是格式定死的,所以这个依赖是成立的。"""
    use, allow, vocab = SPEC[kind]
    if vocab is not None:
        vocab = readable(vocab, use)
        if allow is None: allow = _chars(vocab)
    if kind == "SIZE":
        sp = size_spec((row or {}).get("ITEM", ""))
        if sp is None: return "", 1.0, 0        # 这个品类不写规格,空着才对
        use, allow, vocab = sp
        vocab = readable(vocab, use) or vocab
        allow = _chars(vocab)
    cx0,cy0,cx1,cy1 = cell
    sub = clean[max(0,cy0):cy1, max(0,cx0):cx1]
    # 空格子要当空的,不能硬认 —— 否则噪点会被读成 0 或 1,
    # 再经「同上」往下填,一个噪点能污染整列
    if sub.size == 0 or sub.mean() < 2.0: return "", 1.0, 0
    digits = kind in ("QTY","MONTH","DAY","PRICE")
    # 教训 21:试过**整词解码**(按候选词的长度强制切块,再算整词联合概率),
    # 想法是对的 —— 块数由词表给,不靠连通域猜,碎字粘字都不怕。但实测三次都更差:
    #   * 几何平均对词长不公平:一个字的候选只有一项,不会被第二个字拖低,
    #     「咖色」永远输给「咖」—— COLOR 从 21/22 掉到 0/22
    #   * 只留长度一致的列(ITEM、SIZE 尺寸)也不行:强制切点落在均分位置附近找谷底,
    #     可「防潮垫」三个字宽窄差很多,切出来 29px + 125px,两边都不成字 —— 
    #     ITEM 28/35 -> 16/35,SIZE 27/35 -> 9/35
    # 要让它成立,得先有个靠谱的切点模型(按字宽先验搜切点,而不是均分附近找谷底),
    # 那是另一件事。先撤回「一个字一个字读 + 词表吸附」。
    chs = chars_from(bxs, cell, merge=not digits, minh=minh)
    # 教训 24:「我什么都没找到」不等于「我很确定」。
    # 这里原来也返回 conf=1.0 —— 于是格子里明明有字、只是被筛子滤掉的情况,
    # 被报成**最高**置信度的空值。真实页上置信度 0.999 以上的格子全是错的,
    # 根子就在这。有墨却读不出来,是读失败,不是确定为空。
    if not chs: return "", 0.0, 0
    # 粘连数字的切分先关掉 —— 切点估不准,切完反而更差(见 split_wide 注释)
    # if kind in ("QTY","MONTH","DAY","PRICE"):
    #     chs = [p for b in chs for p in split_wide(clean, b)]
    if False:                                     # 递归切分先关掉:在噪点上会失控
        parts = [best_split(gray, clean, b, use, allow) for b in chs]
        text = "".join(t for t,_ in parts)
        conf = min((c for _,c in parts), default=1.0)
    else:
        out = model(use)([prep(framed(gray, b, mask=clean)) for b in chs], allow=allow)
        text = "".join(c for c,_ in out)
        conf = min((p for _,p in out), default=1.0)
        # 同一个道理:没被任何字块盖住的墨 = 很可能漏了一个字。
        # 「63」只找到「6」的时候,模型对那个「6」确实很有把握 ——
        # 可它根本没看见另一半。漏掉的墨还留在格子里,拿它把置信度压下去。
        ink = float((sub > 0).sum())
        if ink > 0:
            seen = np.zeros(sub.shape, bool)
            for (bx0, by0, bx1, by1) in chs:
                seen[max(0,by0-cy0):max(0,by1-cy0), max(0,bx0-cx0):max(0,bx1-cx0)] = True
            conf *= min(1.0, float(((sub > 0) & seen).sum()) / ink)
    if vocab:
        text, d = snap(text, vocab)
        if kind == "PRICE" and d != 99: text = PRICE_KEY.get(text, text)   # 纠正过的也要查回去
        if kind == "COLOR" and len(text) == 1: text += "色"   # 统一成两字形式再往下走
        if d: conf = min(conf, 0.5)      # 纠正过的,置信度压下来让人复核
    return text, conf, len(chs)

SCHEMAS = {
    6: ["MONTH","DAY","ITEM","SIZE","QTY","PRICE"],   # 产品账
    5: ["MONTH","DAY","QTY","UNIT","COLOR"],          # 颜色账
}

def _fit(recs, schema):
    """这一页按这个 schema 解出来,有多像一本账。

    对的 schema 会让每一列都落在自己的词表里;错的 schema 读出一堆
    不在词表里的东西。这正是封闭词表的副产品 —— 它不只能纠错,还能判别。
    """
    if not recs: return 0.0
    good = tot = 0
    for r in recs:
        for name in schema:
            v = r.get(name, "")
            if not v: continue
            tot += 1
            # 只数「落在词表里 **而且是干干净净读出来的**」。
            # 光看落没落在词表里不行:UNIT 只有四个词,什么都能吸附进去,
            # 于是 5 列解法在 6 列的页上也拿满分 —— 量的是吸附成没成,
            # 不是读得准不准。置信度里有这个信息(吸附纠正过的压到 0.5)。
            if r.get("_置信度", {}).get(name, 0.0) < 0.90: continue
            if name in ("MONTH","DAY","QTY"): good += v.replace("+","").isdigit()
            elif name == "PRICE": good += v in PRICES
            elif name == "ITEM":  good += v in ITEMS
            elif name == "SIZE":  good += v in ALL_SIZES
            elif name == "UNIT":  good += v in UNITS
            elif name == "COLOR": good += v in COLORS
    if tot < 6: return 0.0
    # 填得太空的解法不算好解法:错的列数常常整列读空
    return good/tot * min(1.0, tot / (len(recs)*len(schema)*0.5))

def detect_schema(path, img=None):
    """两本账,自己认出来是哪一本。

    到今天为止「有几列」一直是调用方告诉通路的(评估脚本里写死的),
    真用起来没人会告诉它。

    先试过纯几何的办法(6 列和 5 列各切一次,看哪种列宽更匀)——
    **17 页只认对 9 页,和抛硬币差不多**:两种切法在几何上都「说得通」。
    改成把两种都**完整解一遍**,看哪一遍的内容更像一本账:
    对的 schema 会让每列落进自己的词表,错的读出一堆词表外的东西。
    贵一点(解两遍),但这正是封闭词表白送的判别力。

    返回 (schema, 说明)。两种都不像就返回 (None, 原因) —— 不猜。"""
    best, out = None, {}
    for n, sch in SCHEMAS.items():
        recs, err = parse_page(path, sch, img=img)
        sc = 0.0 if err else _fit(recs, sch)
        out[n] = round(sc, 3)
        if best is None or sc > best[1]: best = (sch, sc, n)
    sch, sc, n = best
    other = max(v for k, v in out.items() if k != n)
    # 两道判据,都有具体含义,不是调出来的:
    #   绝对分 < 0.10 = 整页十格里读不干净一格 -> 这页本来就读不了,别再猜版式
    #   赢得不够明显   = 两种解法一样说得通 -> 宁可问人
    if sc < 0.10:          return None, f"这页读不出东西,版式也就无从判起(得分 {out})"
    if sc < other * 1.3:   return None, f"两种版式都说得通,拿不准(得分 {out})"
    return sch, f"{n} 列(词表吻合度 {out})"
def parse_page(path, schema, img=None):
    # 鲁棒性实验用:_FORCE 不为空就用它替掉从磁盘读的图(见 truth/robust.py)
    img = img if img is not None else (_FORCE if _FORCE is not None else load(path))
    img = rot(img, skew(binar(img)))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bw = binar(img); H,W = bw.shape
    gray = degrid(gray, bw)
    xs0 = vlines(bw); b0 = table_box(bw, xs0)
    xs = solid_v(bw, xs0, b0[1], b0[3])               # 滤掉「一列对齐的字」冒充的竖线
    box = table_box(bw, xs or xs0); wide = (0,box[1],W,box[3])
    clean, hys = strip_lines(bw, wide)
    bxs = boxes(clean, wide)
    rows, struck_ys = rows_of_page(hys, bxs, wide)
    # 教训 15:minh 不能按行高算。行高 = 字 + 留白,留白多少因人而异 ——
    # 我自己写得满,家人写得小而疏,同样的 0.32*行高 在他们页上
    # 等于 41px,比他们大半数字还高,整页数字被当成线痕筛掉。
    # 同一页的字大小是一致的,所以标尺应该是「本页字高的中位数」。
    MINH = char_height(bxs) * 0.45
    cols, _how = pick_columns(xs, bxs, wide, len(schema))
    if cols is None or len(cols) != len(schema):
        return None, f"检测到 {0 if cols is None else len(cols)} 列,表头说有 {len(schema)} 列"
    # 表头行要去掉。表头格子里是 MONTH / COLOR 这种 3~6 个字母的词,
    # 数据格子只有 1~3 个字 —— 按字块数就能认出来,不用调模型。
    # (不能简单「去掉第一行」:有的页表头在表格框外面,本来就没被当成行。)
    def nglyph(r):
        return sum(len(chars_from(bxs,(ca,r[0],cb,r[1]),minh=MINH)) for ca,cb in cols)
    # 一行账至少横跨两列(就算「同上」省了月日,数量+单位+颜色也还在)。
    # 只占一列的带子不是行 —— 是扫描边上的脏点,或者没减干净的线头。
    # 修好 boxes 的坐标以后这些东西才浮出来:以前它们被整体下移,
    # 正好落到表格外面,看着像没有。
    def ncol_used(r):
        return sum(1 for ca,cb in cols if chars_from(bxs,(ca,r[0],cb,r[1]),minh=MINH))
    rows = [r for r in rows if ncol_used(r) >= 2] or rows
    if len(rows) >= 4:
        cnt = [nglyph((a,b)) for a,b,_ in rows]
        med = float(np.median(cnt[1:]))
        if med > 0 and cnt[0] >= med*1.6: rows = rows[1:]

    out = []
    for (ra, rb, _n) in rows:
        rec, low, conf = {}, [], {}
        for name,(ca,cb) in zip(schema, cols):
            t, c, n = read_cell(gray, clean, (ca,ra,cb,rb), name, bxs, MINH, rec)
            rec[name] = t; conf[name] = c
            if t and c < 0.90: low.append(name)
        rec["_置信度"] = conf
        rec["_需复核"] = low
        rec["_y"] = (ra, rb)
        rec["_cols"] = cols        # 画框要用;放在记录里而不是全局,免得并发串台
        # 作废:有一条横贯的划线压在这一行的文字上(不是落在两行之间)
        rec["_作废"] = any(ra+4 <= y <= rb-4 for y in struck_ys)
        out.append(rec)
    return out, None

def fill_down(records, carry):
    """空格 = 同上。这是格式里明写的规矩,不是猜。"""
    last = {}
    for r in records:
        for k in carry:
            if r.get(k): last[k] = r[k]
            elif k in last: r[k] = last[k]
    return records
