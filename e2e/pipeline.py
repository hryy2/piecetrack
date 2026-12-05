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
from grid import vcols, hspan, anchor, load, binar, skew, rot, vlines, table_box, strip_lines, solid_v
from cells import struck_rows, boxes, columns, columns_by_gaps, chars_in, chars_from, rows_of_page, pick_columns
from recognise import Model, prep, snap

from rates import (RATE, ITEMS, SIZE_OF, UNIT_OF, ALL_SIZES, PRICES, PRICE_KEY, UNITS,
                   CODES, ITEM_OF_CODE, rate_of, unit_priced_items)   # 工价表 = 唯一事实来源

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

def _pos_allow(kind, n, allow):
    """月和日按位置能出现哪些数字。不是这两个字段就返回 None。

    月份只能是 1~12,所以两位数的月份只有 10、11、12 —— 第一位必须是 1,第二位只能 0/1/2。
    日期是 1~31,两位数的第一位只能是 0~3。

    这是**世界本来的样子**,不是可调的参数。品类、规格、颜色、单价全都有词表
    兜着,唯独月和日一直当自由数字串读:实测账上写 11 的月份,读出来有
    19、17、61、5 —— 这些根本不是月份。限住之后,第二位的 9 连出现的机会都没有。
    (读完再纠正不行:到那时模型已经把 9 当成最优解输出了,别的候选丢了。)
    """
    if kind not in ("MONTH", "DAY") or n < 1 or n > 2: return None
    if n == 1: return [allow]                      # 一位数:1~9 都可能
    # 两位数的月份只有 10、11、12 —— **第一位必须是 1**,第二位只能 0/1/2。
    # (只限第二位不够:61 的两位都「合法」,可 61 不是月份。)
    if kind == "MONTH": return ["1", "012"]
    return ["0123", allow]                         # 日:第一位 0~3


def read_cell(gray, clean, cell, kind, bxs, minh=0.0, row=None, lang="zh"):
    """一个格子读成一串字符 + 最低置信度。

    row 是这一行已经读出来的部分 —— SIZE 要用它拿到 ITEM 来选词表。
    列的顺序(ITEM 在 SIZE 前面)是格式定死的,所以这个依赖是成立的。"""
    use, allow, vocab = SPEC[kind]
    if kind == "ITEM" and lang == "en":
        # 英文账上品类写成大写短码(MAT / SNOW / DOG / BUCKET),
        # 词表从工价表的「码」列来,和中文品类是同一批东西的两种写法。
        use, allow, vocab = "en", _chars(CODES), CODES
    if vocab is not None:
        vocab = readable(vocab, use)
        if allow is None: allow = _chars(vocab)
    if kind == "SIZE":
        # 续行(月日品类都省掉、承上一行的那种)没有 ITEM,于是规格词表没法收窄,
        # 退回全部规格 —— 「L」在那张大词表里被读成「1」、「S」读成「5」。
        # 所以品类读不出来时,拿**上一行**的品类来选词表。
        #
        # 这和被否掉的「同上」填值是两回事:这里不往格子里填任何东西,
        # 只是把候选从几十个收到三五个。承错了,格子吸不上、转人工;
        # 不收窄,格子就悄悄变成一个**合法但错的**规格 —— 而改了规格就是改了工钱。
        it = (row or {}).get("ITEM", "") or (row or {}).get("_上行ITEM", "")
        sp = size_spec(it)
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
        crops = [prep(framed(gray, b, mask=clean)) for b in chs]
        pa = _pos_allow(kind, len(chs), allow)
        if pa is None:
            out = model(use)(crops, allow=allow)
        else:
            # 按位置限字符集:月和日的取值范围是**世界本来的样子**,不是参数。
            # 一位一位读、每位只许出现可能的数字,比读完再去纠正可靠 ——
            # 纠正的时候信息已经丢了。
            out = []
            for cr, al in zip(crops, pa):
                out += model(use)([cr], allow=al)
            # **限住会凭空制造把握。** 概率是在限住之后重新归一的:两位数月份
            # 的第一位只许是「1」,归一完就是 1.0 —— 哪怕纸上写的根本不是 1。
            # 原来 96 这种无效月份会被日期组装挡下来转人工,限住之后变成
            # 10,合法、好看、而且错 —— 把一个显眼的失败换成了一个像真的错误,
            # 这正是这个项目最不该干的事。
            # 所以再不限字符集读一遍:**模型的第一选择根本不是个可能的值**,
            # 这件事本身就是不确定的证据,把置信度压到和「吸附纠正过」同一档。
            free = model(use)(crops, allow=allow)
            if [c for c, _ in free] != [c for c, _ in out]:
                out = [(c, min(p, 0.5)) for c, p in out]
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
        if kind == "ITEM" and lang == "en":
            # 码换回中文品类。**只在这一处换**,再往下所有东西 ——
            # SIZE 按 ITEM 选词表、查工价、算工钱、存档 —— 都只认中文品类。
            # 英文账于是只是「同一本账的另一种写法」,不是另一条通路。
            text = ITEM_OF_CODE.get(text, text)
        if kind == "PRICE" and d != 99: text = PRICE_KEY.get(text, text)   # 纠正过的也要查回去
        if kind == "COLOR" and len(text) == 1: text += "色"   # 统一成两字形式再往下走
        if d: conf = min(conf, 0.5)      # 纠正过的,置信度压下来让人复核
    return text, conf, len(chs)

# ---------------------------------------------------------------- 版式
#
# 一本账 = 一串列名。**按名字记,不按列数记。**
#
# 原来这张表是拿列数当键的(`{6: [...], 5: [...]}`),那等于断言「列数能决定
# 是哪本账」。它撑不住:Tilly 写的第三张英文页去掉了 PRICE 列,于是有了
# 第二本五列的账 —— 和颜色账列数相同、列名完全不同。按列数记,这两本撞在
# 一起,键只能留一个;按列名记,它们天然分得开。
#
# (这也正是她先前问的那句:「同样 5 列、表头内容不一样,是不是就不行了」。
#  数列数只知道「5」;读列名知道是哪一本。)
#
# 加一本新账,就在这儿加一行:只要列名都在 FIELD_WORDS 里,
# 识别、判版式、查价、结算全都跟着走,别处一行不用改。
LAYOUTS = {
    "product": {
        "cols": ["MONTH", "DAY", "ITEM", "SIZE", "QTY", "PRICE"],
        "zh": "产品账", "en": "Product ledger",
        "zh_note": "月 日 品类 规格 数量 单价",
        "en_note": "date, product, size, quantity, rate",
    },
    # 同一本产品账,但不写单价。厂里现在的本子是写的,**建议继续写** ——
    # 那个数不参与算钱(工钱一律查工价表),它是**校验位**:
    # 账上写 6、表里 L 是 4,对不上就转人工。去掉它,品类和规格读错了
    # 就没有任何东西接得住,工钱会悄悄算错。
    # 但人实际写成什么样,就得读得出什么样 —— 支持不等于推荐。
    "product_norate": {
        "cols": ["MONTH", "DAY", "ITEM", "SIZE", "QTY"],
        "zh": "产品账(不写单价)", "en": "Product ledger (no rate)",
        "zh_note": "月 日 品类 规格 数量",
        "en_note": "date, product, size, quantity",
    },
    "colour": {
        "cols": ["MONTH", "DAY", "QTY", "UNIT", "COLOR"],
        "zh": "颜色账", "en": "Colour ledger",
        "zh_note": "月 日 数量 单位 颜色;整本一个品类,行里不写",
        "en_note": "date, quantity, unit, colour",
    },
}


def layout_name(cols):
    """这串列名是哪本账。认不出来返回 None。"""
    for k, v in LAYOUTS.items():
        if v["cols"] == list(cols): return k
    return None


def layout_label(key, lang="zh"):
    v = LAYOUTS.get(key)
    if not v: return key
    return v["en"] if lang == "en" else v["zh"]

# ---------------------------------------------------------------- 表头判版式
#
# 版式本来就**印在纸上**:每页第一行写着 MONTH DAY ITEM SIZE QTY PRICE
# 或者 MONTH DAY QTY UNIT COLOR。先前是从手写内容倒推版式 —— 答案写在
# 第一行,却绕开它去猜。
#
# 一个要紧的细节:这些表头是**手写**的(厂里在横格本上自己画表、照着模板
# 把列名抄上去),所以这是手写识别,不是模板匹配。好在 en_noaug 正是拿
# 手写字母训的,而且列名只有八个词。
#
# 逐格问「这格是哪个词」不行 —— 一格读坏就坏了(COLOR 读成 EOR,离 5 个
# 字母的词差 3,snap 不敢纠,也不该纠)。改成整行一起问「**这一页是哪本账**」:
# 五六格证据摆在一起,坏一两格还站得住。实测 19 张模板页,最高分候选的
# 列数 19 张全对。
FIELD_WORDS = ["MONTH","DAY","ITEM","SIZE","QTY","UNIT","COLOR","PRICE"]
# 词表留空 = read_cell 不吸附,原样返回字母串 —— 判断留给 _header_score 整行去做,
# 不在一格之内下结论。allow 从列名推,不手打:手打的字符集和词表迟早对不上,
# 这个项目已经栽过两次(ITEM 的 allow 漏了「雪」「挡」是其中一次)。
SPEC["HEADER"] = ("en", _chars(FIELD_WORDS), None)

# 判定门槛。实测分数分布:
#   旧账本(没有表格、没有表头)  0.08 ~ 0.17
#   模板页                      0.17 ~ 0.83
# 两头只在 0.17 擦了一下。取 0.20:19 张模板页判对 18 张、1 张问人、
# 0 张判错,21 张旧账 0 张误收。
# 门槛低了会把旧账收进来 —— 那是最坏的一种错:读不了的页被当成账读,
# 吐一页假数据出来,比问一句话糟得多。
# 两道线,不是一道 —— 因为「读不了这张纸」和「这张纸是哪本账」是两个问题,
# 得给人两句不同的话。旧账本(自由记，没有表格)分数 0.04~0.17;
# 模板页 0.17~0.83。只在 0.17 擦了一下,中间那段留给「拿不准」。
# 低于这条线的格子要人看一眼。**只此一处**。
#
# 原来这个 0.90 抄在四个地方:通路里记 `_需复核` 用它、adapter 的
# `review_below` 默认值是它、死掉的 _fit 里还有一份。adapter 那份是**可以
# 由调用方改的**,另外几份写死 —— 调用方把门槛调到 0.80,界面跟着松,
# 通路记下的 `_需复核` 和 payroll 看到的却纹丝不动。同一个问题两个答案,
# 而且不一致的时候没人会发现。
#
# (前端那边今天早些时候也是同一种病:服务端说要复核,界面按自己的
#  置信度算,把标了的行显示成干净的。)
CONF_REVIEW = 0.90

HEADER_MIN  = 0.40    # 到这条线就定版式
# 0.30 -> 0.40:Tilly 写的第三张英文页去掉了 PRICE 列(五列的产品账),
# 那时它还不在版式表里,本该被拒,却以 0.33 擦着 0.30 过线、被当成六列账读。
# 已知判对的页最低 0.50(fam3),所以抬到 0.40 不伤它们。
# 这不是调参调出来的 —— 是出现了第三种版式,而阈值本来就只挡得住
# 「像」和「不像」,挡不住「像另一本我们还不认识的账」。真正的解法是
# 真正的解法是把那本账教给它 —— 已经教了(LAYOUTS 里的 product_norate),
# 阈值只是在那之前别出错。
HEADER_SHEET = 0.18   # 低于这条线:这压根不是模板纸,别问人「哪本账」—— 他答不上来


def _lev(a, b):
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (ca != cb))
    return d[-1]


def _header_score(cells, words):
    """读出来的一行 vs 一个版式的列名,0~1。

    按**字母总数**归一,不按格数 —— 这样 MONTH 读错三个字母的代价
    比 DAY 读错三个字母大,本来就该这样。

    每格的分母取「列名」和「读出来那串」里较长的那个。原来是封顶在列名长度,
    于是**格子里多出来的字母几乎不要钱**:六列的表被切成五列、QTY 和 PRICE
    并进一格读成 QTYPRICE,对上 QTY 的代价和完全读不出来一样 ——
    family 页因此把「不写单价的产品账」判到 0.89,压过了真正的六列版式。
    少读一列是漏掉信息,多并一列是**把两列的内容当成一列**,后者更糟,
    不能更便宜。
    """
    if not words: return 0.0
    tot = sum(max(len(w), len(c)) for c, w in zip(cells, words))
    if not tot: return 0.0
    err = sum(_lev(c, w) for c, w in zip(cells, words))
    return max(0.0, 1.0 - err / tot)


def read_header(path, img=None):
    """读第一行的列名,返回 (得分, 列数, 读出来的那几串)。

    每种列数都试一遍切法,每种切法把表头那一行逐格读成字母串(**不吸附**),
    再整行和每个已知版式比。得分最高的那个就是答案。

    不吸附是故意的:逐格吸附会把 EOR 这种残缺串硬纠成某个词,或者因为
    差得太远干脆放弃 —— 两种都是在一格之内下结论。整行比对不需要任何
    一格读对,只要整体像。
    """
    img = img if img is not None else (_FORCE if _FORCE is not None else load(path))
    img = rot(img, skew(binar(img)))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bw = binar(img); H, W = bw.shape
    gray = degrid(gray, bw)
    xs0 = vlines(bw); b0 = table_box(bw, xs0)
    xs = solid_v(bw, xs0, b0[1], b0[3])
    xs_seg = vcols(bw, b0[1], b0[3])      # 分段找的那一套,见 vcols 的注释
    # 表格框也要用同一套线算。只把分段的线用在「切列」上、框还按老线算,
    # 两者就对不上了 —— 老线为空的页上,框由 xs0(混着文字列)定出来,
    # 列却按真线切,行band 和列对不到一起,表头读成一串乱码。
    box = table_box(bw, xs_seg or xs or xs0)
    wide = (0, box[1], W, box[3])
    clean, hys = strip_lines(bw, wide)
    bxs = boxes(clean, wide)
    # 框的横向范围改由**横线**定 —— 漏一条竖线就会把框截短,而后面每一步
    # 都在短框里自洽地跑完,不报错。见 hspan 的注释。
    sp = hspan(bw, hys)
    if sp: box = (sp[0], box[1], sp[1], box[3])
    rows_all, _ = rows_of_page(hys, bxs, wide)
    if not rows_all: return 0.0, None, []
    page_h = char_height(bxs)
    xs_seg = anchor(xs_seg, sp, page_h, bw, box[1], box[3])   # 两端对齐到边框,见 anchor
    best = (0.0, None, [])
    for key, spec in LAYOUTS.items():
        words = spec["cols"]; n = len(words)
        use_xs = xs_seg if len(xs_seg) == n + 1 else xs
        cols, _how = pick_columns(use_xs, bxs, wide, n)
        if not cols or len(cols) != n: continue
        # 选中的列必须盖住**整张表**。
        # 不要这一条的话,五列的切法可以只圈住六列表格的前五列,把 PRICE
        # 整列扔在外面不算 —— 前五个词于是读得漂漂亮亮,family 页上
        # 「不写单价的产品账」拿到 0.89,高过真正的六列版式。
        # 一个版式要是只解释了半张纸,它就没有解释这张纸。
        span_tol = max(12, int((box[2] - box[0]) * 0.06))
        if cols[0][0] > box[0] + span_tol or cols[-1][1] < box[2] - span_tol: continue
        # 表头字母可能比数据格里的字小,两档都试,让分数去选
        for frac in (0.45, 0.25):
            minh = page_h * frac
            def used(r):
                return sum(1 for ca, cb in cols
                           if chars_from(bxs, (ca, r[0], cb, r[1]), minh=minh))
            rows = [r for r in rows_all if used(r) >= 2] or rows_all
            if not rows: continue
            y0, y1 = rows[0][0], rows[0][1]
            got = [read_cell(gray, clean, (ca, y0, cb, y1), "HEADER", bxs, minh=minh)[0] or ""
                   for (ca, cb) in cols]
            sc = _header_score(got, words)
            if sc > best[0]: best = (sc, key, got)
    return best

def detect_schema(path, img=None):
    """两本账,自己认出来是哪一本 —— **问这张纸,不猜它的内容**。

    先前是把两种版式各完整解一遍,看哪一遍读出来的东西更像一本账
    (词表吻合度)。那招能用,但它在回答一个它答不了的问题:
    「读不出东西」既可能是纸不对,也可能是字难认。24 张模板页里它判了
    17 张、问人 7 张,而且**把 2 张旧账本当模板收了** —— 那是最坏的错:
    读不了的页被当成账读,吐一页假数据出来。

    现在改成读第一行的列名。版式本来就写在那儿,每页都写着
    MONTH DAY ITEM SIZE QTY PRICE 或者 MONTH DAY QTY UNIT COLOR。
    同一批页上:判 19 张、问人 5 张、**判错 0 张**,21 张旧账**一张没收**。

    还有两个顺带的好处,都是「读词」比「数列数」强的地方:
      - 列数自己就出来了,不用先假定几列
      - 再来一本同样 5 列但列名不同的账,词不一样,天然分得开;
        数列数就只知道「5」,两本会撞在一起
    新模板只要列名还在 FIELD_WORDS 里,代码一行不用改。

    返回 (schema, 说明, 吻合度)。认不出就返回 (None, 原因, 吻合度) —— 不猜。
    吻合度要带出去:调用方据此分辨「这不是模板纸」和「拿不准是哪本」,
    不用把最贵的那一步再跑一遍。
    """
    sc, key, got = read_header(path, img=img)
    seen = "|".join(g or "?" for g in got) if got else "(没读出表头)"
    if sc >= HEADER_MIN:
        return LAYOUTS[key]["cols"], f"{layout_label(key)} · 表头读作 {seen}(吻合度 {sc:.2f})", sc
    if sc < HEADER_SHEET:
        # 这张纸上压根没有我们那一行列名。别问人「这是哪本账」——
        # 他拿着的要么是旧账本、要么是随手拍的别的东西,这个问题他答不上来,
        # 答了也没用:版式对了内容照样读不出来。
        return None, (f"第一行不像这两本账的表头({seen})。"
                      f"这可能不是 PieceTrack 的表格纸 —— 旧账本要先抄到模板纸上再拍"), sc
    return None, f"表头读作 {seen},两本都不太像(吻合度 {sc:.2f}),拿不准", sc


def page_lang(gray, clean, cols, rows, bxs, minh, schema, probe=4):
    """这一页的品类列是中文还是英文码。

    两本账的**表头一模一样**(都是 MONTH DAY ITEM SIZE QTY PRICE),所以
    版式判断帮不上忙 —— 区别在内容:写「狗罩」还是写「DOG」。

    办法和判版式同一个形状:两种词表各读几行,看哪一种读出来的更像一本账。

    数的是「**落在工价表里的品类**」有几格。两种词表读完都归一到中文品类
    (英文那边读出 MAT 立刻换成「防潮垫」),所以这个计数两边同义,可比。

    不能拿置信度去比:两种词表走的是**两个不同的模型**,分数不同源。
    第一版就是栽在这儿 —— 定了条「≥0.90 才算数」的线,结果两边都够不着,
    0 比 0 打平退回中文,于是第一张英文页上的 MAT 被中文词表吸成了「狗罩」。
    实测那页英文读到 0.35~0.56、中文 0.23~0.38:**英文明明每行都更高**,
    却因为一条绝对门槛全被判成不算数。门槛要卡在「读没读出东西」上,
    不是卡在「读得够不够漂亮」上。

    平手退回中文:中文账是现有的全部真数据,拿不准就站在有数据的那一边。
    """
    if "ITEM" not in schema: return "zh"
    ci = schema.index("ITEM")
    ca, cb = cols[ci]
    hit, conf = {"zh": 0, "en": 0}, {"zh": [], "en": []}
    for (ra, rb, _n) in rows[:probe]:
        for lang in ("zh", "en"):
            t, c, _k = read_cell(gray, clean, (ca, ra, cb, rb), "ITEM", bxs, minh, None, lang)
            if t in ITEMS:                 # 吸附成了一个真品类
                hit[lang] += 1; conf[lang].append(c)
    if hit["en"] != hit["zh"]:
        return "en" if hit["en"] > hit["zh"] else "zh"
    # 格数一样多,才退而比分数 —— 同样是「读成了合法品类」,谁更有把握
    mz = sum(conf["zh"]) / len(conf["zh"]) if conf["zh"] else 0.0
    me = sum(conf["en"]) / len(conf["en"]) if conf["en"] else 0.0
    return "en" if me > mz else "zh"


def parse_page(path, schema, img=None, review_below=None):
    # 鲁棒性实验用:_FORCE 不为空就用它替掉从磁盘读的图(见 truth/robust.py)
    img = img if img is not None else (_FORCE if _FORCE is not None else load(path))
    img = rot(img, skew(binar(img)))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bw = binar(img); H,W = bw.shape
    gray = degrid(gray, bw)
    xs0 = vlines(bw); b0 = table_box(bw, xs0)
    xs = solid_v(bw, xs0, b0[1], b0[3])
    xs_seg = vcols(bw, b0[1], b0[3])      # 分段找的那一套,见 vcols 的注释
    # 表格框也要用同一套线算。只把分段的线用在「切列」上、框还按老线算,
    # 两者就对不上了 —— 老线为空的页上,框由 xs0(混着文字列)定出来,
    # 列却按真线切,行band 和列对不到一起,表头读成一串乱码。               # 滤掉「一列对齐的字」冒充的竖线
    box = table_box(bw, xs_seg or xs or xs0); wide = (0,box[1],W,box[3])
    clean, hys = strip_lines(bw, wide)
    bxs = boxes(clean, wide)
    rows, struck_ys = rows_of_page(hys, bxs, wide)
    # 教训 15:minh 不能按行高算。行高 = 字 + 留白,留白多少因人而异 ——
    # 我自己写得满,家人写得小而疏,同样的 0.32*行高 在他们页上
    # 等于 41px,比他们大半数字还高,整页数字被当成线痕筛掉。
    # 同一页的字大小是一致的,所以标尺应该是「本页字高的中位数」。
    MINH = char_height(bxs) * 0.45
    xs_seg = anchor(xs_seg, hspan(bw, hys), char_height(bxs), bw, box[1], box[3])   # 同 read_header
    # 分段找出来的线**正好凑成一张完整格子**(n 列要 n+1 条)时才用它。
    # 实测它能把漏掉的线找回来(一页 5 条->7 条,另一页 1 条->10 条),
    # 但线不全的时候反而更糟:切点挪了几像素,邻格的墨被吃进来,
    # 家人页上 67 读成了 671 —— 数量错就是工钱错,而且错得看不出来。
    # 所以要么拿到完整的格子,要么老老实实走老路。
    use_xs = xs_seg if len(xs_seg) == len(schema) + 1 else xs
    cols, _how = pick_columns(use_xs, bxs, wide, len(schema))
    if cols is None or len(cols) != len(schema):
        return None, f"检测到 {0 if cols is None else len(cols)} 列,表头说有 {len(schema)} 列"
    # 表头行要去掉。表头格子里是 MONTH / COLOR 这种 3~6 个字母的词,
    # 数据格子只有 1~3 个字 —— 按字块数就能认出来,不用调模型。
    # (不能简单「去掉第一行」:有的页表头在表格框外面,本来就没被当成行。)
    #
    # ⚠️ **这条判断很脆,而且暂时没找到更好的。** 它悬在一两个字块上:
    # r5-3 表头 18 块、其余中位数 11、门槛 17.6 —— 多 0.4 过关;那一页
    # 第 2 行也有 17 块,和表头一样多。教训 28 里把透视校正的净亏记在
    # 「重采样」头上,查下来至少有一部分是这条判断翻的车。
    #
    # 试过换成「读第 0 行写的是什么,和列名比编辑距离」—— 就是 read_header
    # 判版式用的同一套,顺便消掉「同一个问题两个出处」(教训六)。
    # 量出来的分离度确实好看得多:真表头 0.30~0.83,数据行 0.04~0.12,差 5~10 倍。
    # **但两头挨上了**:real4_update/9 的表头在表格框外面,第 0 行是数据行,
    # 偏偏拿到 0.25 —— 比最淡的真表头(0.30)只低一点点。用绝对线(0.40)会
    # 漏掉四张表头潦草的页;用「≥ 本页数据行中位数的 2 倍」又会把那行数据
    # 当表头剔掉。她那 12 页上 9 对变 8 对,**少读一行就是少发一行工钱**,回退。
    #
    # 「看每一格而不是看平均」也量过了,两条都不成立:
    #   * 取**最低**那一格 —— 真表头里经常有一格读成空(real3/1、real3/4、
    #     fam3 的第 0 行都有 0.00 的格),「每格都要对上」是假的
    #   * 数**有几格对得好**(>=0.5)—— 最淡的两张真表头只有 1/5,
    #     和数据行的 1/6 挨在一起,照样分不开
    # 结论:**光看第 0 行写了什么,判不了它是不是表头。** 字块数那条虽然脆,
    # 但用的是另一个互补的信号(表头的词比账上的字长)。要换,得找第三个信号,
    # 不是把这两个的阈值再调一遍。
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

    thr = CONF_REVIEW if review_below is None else review_below
    lang = page_lang(gray, clean, cols, rows, bxs, MINH, schema)
    out = []
    prev_item = ""
    struck_idx = struck_rows(bw, rows, min(c[0] for c in cols), max(c[1] for c in cols))
    for ri, (ra, rb, _n) in enumerate(rows):
        rec, low, conf = {}, [], {}
        rec["_上行ITEM"] = prev_item     # 只给 size_spec 收窄词表用,不进结果
        for name,(ca,cb) in zip(schema, cols):
            t, c, n = read_cell(gray, clean, (ca,ra,cb,rb), name, bxs, MINH, rec, lang)
            rec[name] = t; conf[name] = c
            if t and c < thr: low.append(name)
        if rec.get("ITEM"): prev_item = rec["ITEM"]
        rec.pop("_上行ITEM", None)
        rec["_置信度"] = conf
        rec["_需复核"] = low
        rec["_y"] = (ra, rb)
        rec["_cols"] = cols        # 画框要用;放在记录里而不是全局,免得并发串台
        # 作废:这一行的字当中有一道横贯的墨。
        # struck_ys 是老办法(靠横线检测)的结果,留着当补充 —— 它漏得多,
        # 但画得工整的划线它能抓到,两个取并集只会多标不会少标。
        # 这个方向是对的:多标一行,人多看一眼;少标一行,作废的工钱发出去了。
        rec["_作废"] = (ri in struck_idx) or any(ra+4 <= y <= rb-4 for y in struck_ys)
        out.append(rec)
    return out, None

def fill_down(records, carry):
    """空格 = 同上。这是格式里明写的规矩,不是猜。

    搬值的时候**把来源的把握一起搬过来**。

    空格读出来是 `("", 1.0)` ——「我确定这格是空的」。原来只搬值、不搬
    置信度,那个 1.0 就留在原地,于是「我确定这格是空的」变成了
    「我确定这格是 3 月 8 日」。**搬来的值顶多和它的来源一样可靠。**

    实测后果:演示页上有一行月份读错(置信 0.616),跨年规则把它推到
    去年 7 月;下面三行写的是「同上」,于是三行都拿到**去年 7 月、
    置信度 1.0、没有任何记号**。四行活一起掉出本期结算,悄悄不发钱。

    和「读空返回 1.0」是同一个病的第三次:**一个推导出来的值,
    声称了它没挣来的确定性。**
    """
    last, last_c, last_low = {}, {}, {}
    for r in records:
        conf = r.setdefault("_置信度", {})
        low = r.setdefault("_需复核", [])
        for k in carry:
            if r.get(k):
                last[k], last_c[k], last_low[k] = r[k], conf.get(k, 0.0), k in low
            elif k in last:
                r[k] = last[k]
                conf[k] = last_c[k]
                if last_low[k] and k not in low: low.append(k)
    return records
