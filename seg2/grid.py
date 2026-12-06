"""手画表格的行列检测。真实照片逼出来的六个教训都写在这里了。

通路:摆正 -> 找竖线 -> 定表格范围 -> 连通域取字块 -> 按中心聚成行
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'e2e'))
from paths import model as _model, out as _out
import cv2, numpy as np

# ---------- 基础 ----------
def load(path, long_side=1600):
    img = cv2.imread(path)
    s = long_side / max(img.shape[:2])
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)

def binar(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(g, (5,5), 0)
    return cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY_INV, 61, 10)

def skew(bw):
    """教训 1:纸只歪 1~2 度,但形态学的水平长核就完全失效了
    (350px 的核在 2.3° 下漂移 14px)。所以先用 Hough 量角度摆正。
    取中位数,作废的波浪线等离群段影响不到它。"""
    h, w = bw.shape
    segs = cv2.HoughLinesP(bw, 1, np.pi/720, 80, minLineLength=int(w*0.15), maxLineGap=12)
    if segs is None: return 0.0
    a = [d for x1,y1,x2,y2 in segs.reshape(-1,4)
         if abs(d := (np.degrees(np.arctan2(y2-y1,x2-x1))+90)%180-90) < 25]
    return float(np.median(a)) if a else 0.0

def rot(img, ang):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w/2,h/2), ang, 1.0)
    return cv2.warpAffine(img, M, (w,h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)

# 教训 28:**透视校正试过了,是净亏,别重做**(至少别照这个做法)。
#
# 症状是真的:站着俯拍摊在桌上的纸,梯形变形纠不掉。real5/1 的左边框
# 从上到下斜了 110px,整条线没有「一个 x」—— 找线、切列、行距全站不住,
# 表头吻合度 0.107,整页读不了。`skew` 只摆平面内的转动,管不了这个。
#
# 做法本身是成立的:表格是一个连通域(教训 7),取最大块、逼近成四边形
# 就是四个角,6 张页上 5 张找得出来,角的位置和肉眼看到的斜度对得上。
# 再加一条硬条件:**四个角只要有一个贴着画面边缘就不校正** —— 那说明
# 表格有一部分不在照片里(fam1、fam3 正是如此,它们本来读得好好的)。
#
# 量出来:
#   * real5/1  读不了 -> 读出 18 行          （救活了最差的一页）
#   * 家人 5 页 85.1% -> 85.1%,旧账本 0 误收  （守住了）
#   * real5/3  25 行 -> **23 行**,而且**表头被当成数据行读了进来**
#
# 最后一条就是不能留的理由。少两行 = 少发两行的工钱,**而且不报错**;
# 把一页本来读对的弄成读错,比多拒一页坏得多。
#
# ✅ 「为什么拉直之后表头行不像表头了」—— 查过了,**根本不是拉直的毛病**:
# 认表头靠「字块数 >= 其余行中位数的 1.6 倍」,r5-3 表头 18 块、中位数 11、
# 门槛 17.6,**只多 0.4 过的关**;拉直后表头少了一块变 17,差 0.6 就翻车。
# 判断本来就悬在一两个字块上(同一张纸第 2 行也有 17 块)。
# 换句话说,那次净亏里**至少有一部分是这条脆判断的账,不是透视校正的**。
# 详见 pipeline.py 里那段注释:换成「读表头写的是什么」试过,也没能赢。
#
# 所以重做透视之前,先把认表头那条换成不脆的。

# ---------- 竖线 ----------
def vlines(bw, min_frac=0.22):
    p = bw.sum(0).astype(float)
    p = p - cv2.GaussianBlur(p.reshape(-1,1),(1,101),0).ravel()
    thr, out, i = p.max()*min_frac, [], 0
    while i < len(p):
        if p[i] > thr:
            j = i
            while j < len(p) and p[j] > thr: j += 1
            out.append(int(i+np.argmax(p[i:j]))); i = j
        else: i += 1
    gap, m = int(bw.shape[1]*0.025), []
    for q in out:
        if m and q-m[-1] < gap: m[-1] = q if p[q] > p[m[-1]] else m[-1]
        else: m.append(q)
    return m

def solid_v(bw, xs, y0, y1, need=0.30):
    """真竖线 vs「一整列对齐的字」。
    用竖核开运算验:一列 套、一列 色 撑不过 75 像素的竖核,一条线能。
    (直接量连续度不行 —— 高分辨率缩图后笔画变细,二值化会把线打断,
     真线的连续度也只有 0.3~0.6,和字堆分不开。)"""
    H = y1 - y0
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(25, int(H*0.06))))
    vl = cv2.morphologyEx(bw[y0:y1], cv2.MORPH_OPEN, k)
    out = []
    for x in xs:
        if (vl[:, max(0,x-2):x+3].max(1) > 0).mean() >= need: out.append(x)
    return out

def table_box(bw, xs):
    """教训 2:表格范围要由竖线自己的 y 跨度定,不能靠亮度找纸 ——
    半边在阴影里时亮区只框到一半,会切掉真实的行。
    跨度用分位数,不用「最长连续段」:线淡的地方会断,连续段只取到一截。"""
    ex = []
    for x in xs:
        ys = np.flatnonzero(bw[:, max(0,x-3):x+4].max(1) > 0)
        # 教训 10:这里不能用 2%/98% 分位数裁 —— 手画的线断断续续,
        # 分位数会把两头裁掉,表格上下各少算一两行。取实际端点。
        ex.append((int(ys.min()), int(ys.max())) if len(ys) >= 20 else (0, bw.shape[0]))
    return (min(xs), int(np.median([e[0] for e in ex])),
            max(xs), int(np.median([e[1] for e in ex])))

# ---------- 去线 ----------
def hrules(sub, W, H, K=8, cover=0.6):
    """分段找横线。返回 (线的像素图, 线的 y 列表,相对 sub)。

    教训 17:照片里的纸是**弯的**。整幅宽度的横核,要求一条线在
    九百像素上都落在同一排像素里;可手机拍本子,中间平、上下翘 ——
    实测家人 3.jpg 十五条线全在纸上,中间几条起伏只有 3~7px,
    最上和最下的弯了 20~29px。于是只有中间五条被认出来,
    其余十条「不存在」,却又作为线头留在图上冒充文字:
    行距只好靠那五条外推,一路漂,第一行的「248」就被劈成两半。

    一段一百来像素里,线是直的。所以分段开运算,再把各段连成一条;
    跨过大部分段的才算一条表格线(一个字的横笔连不过两段)。
    """
    sw = max(40, W // K)
    k = max(15, int(sw*0.6))
    ker = cv2.getStructuringElement(cv2.MORPH_RECT, (k, 1))
    hl = np.zeros_like(sub)
    cand = []
    for s in range(K):
        a, b = s*sw, (s+1)*sw if s < K-1 else W
        # 窗口向两边各放宽一个核,免得开运算在段边上啃掉线头
        wa, wb = max(0, a-k), min(W, b+k)
        op = cv2.morphologyEx(sub[:, wa:wb], cv2.MORPH_OPEN, ker)
        hl[:, a:b] = op[:, a-wa:a-wa+(b-a)]
        prof = op.sum(1) / 255.0
        on = prof > (wb-wa)*0.55
        ys, i = [], 0
        while i < H:
            if on[i]:
                j = i
                while j < H and on[j]: j += 1
                ys.append((i+j)//2); i = j
            else: i += 1
        cand.append(ys)
    # 连链:同一条线在相邻段里的 y 不会差太多(弯也是慢慢弯的)
    tol = max(12, int(H*0.02))
    used = [[False]*len(c) for c in cand]
    out = []
    for s in range(K):
        for i, y in enumerate(cand[s]):
            if used[s][i]: continue
            chain = [y]; used[s][i] = True; cur = y
            for t in range(s+1, K):
                best, bj = None, None
                for j, y2 in enumerate(cand[t]):
                    if used[t][j]: continue
                    if abs(y2-cur) <= tol and (best is None or abs(y2-cur) < abs(best-cur)):
                        best, bj = y2, j
                if best is None: break
                used[t][bj] = True; chain.append(best); cur = best
            if len(chain) >= max(2, int(K*cover)):
                out.append(int(round(float(np.mean(chain)))))
    return hl, sorted(out)

def vcols(bw, y0, y1, K=6, cover=0.6, min_frac=0.22):
    """分段找竖线的 x 位置。

    教训 17 当初只学在横线上:「照片里的纸是弯的」。竖线一样弯,而且弯得
    一样多 —— 实测手画的竖线在整个表格高度上横向漂 14~28px,和当初量到的
    横线 20~29px 同一个量级。可 vlines 是在**整幅高度**上做列投影:线一漂,
    墨就摊在二十多列上,峰被抹平,这条线就「不存在」。

    代价不是报错,是**悄悄变差**:列找不够就退回按空白切,切歪了,
    「80×190」读成「8×9」、六列的页被判成五列。有退路顶着,所以一直没人发现 ——
    24 张模板页里 46% 走的是空白兜底,尽管纸上明明画着线。

    (先试过把 hrules 直接转置过来用,更差:3 条对 5 条。它内部那几道
     覆盖率阈值是按横线的几何定的,转过去不成立。所以这里只借它的**办法** ——
     分段、各段内找、再串成一条 —— 不借它的实现。)

    一段高度之内线是直的,所以在每一段里各做一次列投影找峰,
    再把相邻段里靠得近的峰串起来;串过大部分段的才算一条表格线。

    教训 27:**别拿这条轨迹去按行切格子。**试过三次,三次都是净亏。
    想法看着很顺:线既然漂十几二十像素,每一行就该按线在那一行的实际位置切,
    而不是按全页平均值。密页子上确实修好了三格(规格末尾的 0 不再漏进数量,
    095 -> 95),但颜色账那页反而坏了五格(56 -> 568、50 -> 5089)。
      - 在平均位置附近开窗找最浓的一列 —— 一列对齐的数字照样浓,边界被拽到字上
      - 改用这里记下的、solid_v 验过的轨迹插值 —— 列若是走了空白兜底,
        两套来源对不上,边界被吸到别的线上
      - 只在位移 >= 8px 时才动 —— 颜色账那页位移本来就大,照样坏
    漂移是真的,按行切的方向大概也是对的,但**错的地方不在这里**:
    平均位置能切对颜色账,说明问题出在某些页的线找得不准,
    而不是「用了平均值」。先把线找准,再谈按行切。
    """
    H = y1 - y0
    if H < 60: return []
    sh = max(30, H // K)
    cand = []
    for s_i in range(K):
        a = y0 + s_i*sh
        b = y0 + ((s_i+1)*sh if s_i < K-1 else H)
        band = bw[a:b]
        if band.size == 0: cand.append([]); continue
        # 段内先找峰,再用 solid_v 在**这一段里**验一遍。
        # 只分段不验,会把一整列对齐的数字当成线 —— 实测密的页上
        # 该找 6~7 条,找出来 13~16 条。solid_v 本来就是干这个的
        # (「一列套、一列色撑不过竖核,一条线能」),分段时不能把它绕过去;
        # 放进段里验,竖核就不要求这条线在整幅高度上都笔直,两头的好处都占上。
        pk = vlines(band, min_frac)
        cand.append(solid_v(band, pk, 0, b - a) or pk)
    tol = max(10, int(bw.shape[1]*0.02))
    used = [[False]*len(c) for c in cand]
    out = []
    for s_i in range(K):
        for i, x in enumerate(cand[s_i]):
            if used[s_i][i]: continue
            chain = [x]; used[s_i][i] = True; cur = x
            for t in range(s_i+1, K):
                best, bj = None, None
                for j, x2 in enumerate(cand[t]):
                    if used[t][j]: continue
                    if abs(x2-cur) <= tol and (best is None or abs(x2-cur) < abs(best-cur)):
                        best, bj = x2, j
                if best is None: break
                used[t][bj] = True; chain.append(best); cur = best
            if len(chain) >= max(2, int(K*cover)):
                out.append(int(round(float(sum(chain)/len(chain)))))
    # 同一条线可能被串成两段,靠得太近的并掉
    gap, m = max(8, int(bw.shape[1]*0.02)), []
    for q in sorted(out):
        if m and q - m[-1] < gap: continue
        m.append(q)
    return m


MIN_ENDPOINTS = 3      # 每侧至少要几个没被截断的端点,见 hspan

def hspan(bw, ys):
    """横线的左右端点 -> 表格的横向范围。

    教训:表格框的 x 原来只由**竖线**定(min(xs) 到 max(xs))。漏掉边上
    一条竖线,框就悄悄短一截 —— 而后面每一步都在这个短框里自洽地跑完,
    不报任何错。family 页上就这样:最右一条竖线没检出来,框的右边停在
    PRICE 列左侧,于是「不写单价的五列账」完整地解释了这张**残缺的表**,
    还比真正的六列版式分高。给它看半张纸,它当然答半张纸的答案。

    横线横贯整张表,而且检得准(这些页上十几条),用它定横向范围更直接。
    取各条线端点的中位数,不取极值:个别线会画出头或者没画到边。

    ⚠️ **跑到画面边上的端点要扔掉,不能算进中位数。**

    那种端点是**被画框截断的**,不是线在那里结束 —— 它关于表格有多宽
    一个字都没说。照片里纸没占满画幅时(桌面、阴影),暗背景会和横线连成
    一片,扫描一路跑到 x=0 或 x=W-1。

    real4_update/9.jpg:十条横线的右端点是
    `1199 1185 1188 1197 1199 1199 1199 | 1069 1081 1082`。
    后三条是纸上真正的右边框(~1075),前七条全是画面边缘(W=1200)。
    中位数取成 1192,于是:`vcols` 多认出一条"竖线",列数 8≠7,
    `pick_columns` 退回按空白切,整页列错位 —— 六个格子读成空、
    置信度 1.0,而纸上明明写着「雪挡」和单价。

    扔掉被截断的那几个,中位数回到 1081,一切归位。
    **中位数只和它的样本一样可靠;样本里混着截断值,它就是个被污染的数。**
    (这是「照片的边不是纸的边」第三次出现 —— 前两次在 anchor 和 rectify。)
    """
    if not ys: return None
    W = bw.shape[1]
    edge = max(2, int(W * 0.004))                     # 贴着画幅算截断
    L, R = [], []
    for y in ys:
        band = bw[max(0, y-2):y+3]
        if band.size == 0: continue
        col = band.max(0)
        nz = np.flatnonzero(col > 0)
        if len(nz) < W * 0.3: continue                # 太短的不是横贯线
        a, b = int(nz[0]), int(nz[-1])
        if a > edge:          L.append(a)             # 没被左边框截断才算数
        if b < W - 1 - edge:  R.append(b)
    # 门槛是「没被截断的端点够不够多」,不是「大多数线没被截断」。
    # 被截断的是**缺失数据**,不是反面证据 —— 要是按后者算,
    # 背景碰到了多数横线的页子就整个没有结论了(real4_update/9 正是:
    # 10 条里 7 条右端被截断,够用的只有 3 条,但那 3 条一致得很:1069/1081/1082)。
    # 三个足够取一个不被单点带偏的中位数;两个不够。
    #
    # (原来这里是「ys 的 60%」。改成绝对下限时我把两种写法揉在了一个表达式里,
    #  结果 frac 永远不参与计算 —— 一个摆在签名上、实际不起作用的参数。
    #  概念本身也已经不成立了:被截断的端点是缺失数据,
    #  要求「多数线没被截断」等于把缺失当成反对票。所以参数去掉。)
    if min(len(L), len(R)) < MIN_ENDPOINTS:
        return None
    return int(np.median(L)), int(np.median(R))


def has_rule(bw, x, y0, y1, K=6, cover=0.55, tol=None, need=0.6):
    """x 这个位置上**是不是真画了一条竖线**。

    这和 vcols「满图找峰」是两回事:找峰要在上千列里让一条漂了二三十像素
    的线自己冒出来,峰早被抹平了;**验一个已知位置**只要在它附近看一眼,
    而且可以分段看,漂移不碍事。所以 vcols 漏掉的线,这里验得出来。

    为什么需要它:`hspan` 量的是**横线的端点**,不是表格边框。纸拍得紧、
    或者横线画出了画面,端点就落在图片边缘上 —— 那里什么也没有。
    fam3 的 hspan 右端正好是 1199(图宽 1200),拿它当边框,整页列全挪了位,
    QTY 吃进邻格的墨:56 读成 568、50 读成 5089。
    **我把照片的边当成了纸的边。** 所以补边框之前,先问纸上有没有这条线。
    """
    H, W = bw.shape
    if not (0 <= x < W) or y1 - y0 < 60: return False
    tol = tol if tol is not None else max(6, int(W * 0.012))
    a0, a1 = max(0, x - tol), min(W, x + tol + 1)
    sh = max(30, (y1 - y0) // K)
    hit = 0
    for i in range(K):
        a = y0 + i*sh
        b = y0 + ((i+1)*sh if i < K-1 else (y1 - y0))
        band = bw[a:b, a0:a1]
        if band.size == 0 or b - a < 10: continue
        if (band.sum(0) / 255.0).max() >= (b - a) * cover: hit += 1
    return hit >= max(2, int(K * need))


def anchor(xs, sp, minw, bw=None, y0=0, y1=0):
    """竖线表的两端必须**就是**表格的左右边框。

    边框由横线定(hspan),竖线由列投影找 —— 这是对同一样东西的**两次
    独立测量**。一次漏了、一次多了,另一次还在。原来只有一次,结果:

      * `real5/1.jpg`:最左那条边框没检出来,六列的页只拿到 6 条线。
        于是 MONTH 整列落到了第二格,表头读成
        `['II','MONTH','MY','TEMSIZ','T','']`,吻合度 0.107 —— 看起来
        像「这不是模板纸」,其实纸没问题,是**线数错了一条**。
      * `real5/2.jpg`:右边框附近多出一条(1143 和 1173 只隔 30px),
        五列的页被当成六列,最后一列宽 30 像素。

    两件事是一条规则的两面,而正确答案两次都在 hspan 手里。

    `minw` 是「一列至少要多宽」,用**本页的字高**,不写死:一列装不下
    一个字,它就不是一列。同一条线描了两遍、或者纸边的阴影,都落在这里。

    ⚠️ 但 hspan 量的是横线的端点,**不保证那里有边框**(见 has_rule)。
    所以补一条边框之前要先去纸上验一眼;验不过就不补 —— 这一侧的边框
    不在画面里,或者根本没画,两种情况都不该拿一个想象出来的位置去切列。
    """
    if not sp or not xs: return xs
    lo, hi = sp
    real = (lambda x: True) if bw is None else (lambda x: has_rule(bw, x, y0, y1))
    out = []
    for x in xs:
        if x < lo - minw or x > hi + minw: continue   # 框外的不是列线
        if abs(x - lo) <= minw: x = lo                # 贴着边框的**就是**边框
        if abs(x - hi) <= minw: x = hi
        if out and x - out[-1] < minw:
            # 靠得太近的两条里,挨着边框的那条才是真的
            if out[-1] in (lo, hi): continue
            if x in (lo, hi): out[-1] = x
            continue
        out.append(x)
    if not out: return xs
    if out[0] != lo and real(lo): out.insert(0, lo)    # 纸上真有这条线才补
    if out[-1] != hi and real(hi): out.append(hi)
    return out


def _text_h(sub, hl):
    """这一页字大概多高 —— 在去线之前估,给竖核定长度用。

    先减掉横线(这一步此时已经算好了),再数连通域。竖线也在里头,
    但它们又长又少,按高度取中位数时压不过成百上千个字。
    超过表高八分之一的直接不算 —— 那只能是线。
    """
    x = cv2.bitwise_and(sub, cv2.bitwise_not(cv2.dilate(hl, np.ones((3, 3), np.uint8))))
    n, _lab, st, _c = cv2.connectedComponentsWithStats(x, 8)
    H = sub.shape[0]
    hs = [st[i, cv2.CC_STAT_HEIGHT] for i in range(1, n)
          if 4 < st[i, cv2.CC_STAT_HEIGHT] < H / 8]
    return float(np.median(hs)) if hs else 30.0


def vmask(sub, hl=None, K=6):
    """竖线的像素图 —— **分段开运算**,不是一根贯穿全高的直核。

    教训 17 第三次登场。原来这里是 `MORPH_OPEN` 配一根 0.06×表高 的竖核:
    表高 1500 就是 90 像素,要求这条线在 90 像素里一横一竖都不偏。
    手画的线整幅漂 14~28px,再加上笔尖抖,撑不过去。

    撑不过去的后果不是「线没去掉」这么简单 —— **它们留在图里被当成文字**。
    实测密页子上有 48 个又高又窄的块(高 45~53,同一条线在不同行差了 5px),
    稀页子上是 0 个。这些假「字」会把整页字高的中位数拉低(28 对 34)、
    混进列间空白的统计里,于是行、列、字高三样一起偏。

    分段之后核只要在一段里成立,段与段之间的漂移不用管。
    """
    H = sub.shape[0]
    if H < 40: return cv2.morphologyEx(sub, cv2.MORPH_OPEN,
                                       cv2.getStructuringElement(cv2.MORPH_RECT, (1, 15)))
    sh = max(40, H // K)
    out = np.zeros_like(sub)
    # 核长有两头约束:**要比最高的字高**(否则笔画也被当成线减掉),
    # **又要短到线在这一段里漂不出一个像素**(否则开运算打断,线留在图里当字)。
    # 所以按**这一页的字高**定,不按表高。原来是 0.06×表高:越密的页表越高、
    # 核越长、漂得越厉害 —— 正好反了。写死 45px 也不行:密页字小(31)够用,
    # en1 字大(39)就被啃掉笔画,准确率从 80.9% 掉到 74.5%。
    th = _text_h(sub, hl) if hl is not None else 30.0
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(25, int(th * 1.45))))
    for i in range(K):
        a = i * sh
        b = (i + 1) * sh if i < K - 1 else H
        if b - a < 10: continue
        # 窗口上下各放宽一个核,免得开运算在段边上啃掉线头
        wa, wb = max(0, a - k.shape[0]), min(H, b + k.shape[0])
        op = cv2.morphologyEx(sub[wa:wb], cv2.MORPH_OPEN, k)
        out[a:b] = op[a - wa:a - wa + (b - a)]
    return out


def strip_lines(bw, box):
    """教训 7(最要命的一个):整张表格是**一个**连通域 ——
    横线竖线连成骨架,所有碰到线的字都被吸进去。被划掉那行的字贴着线,
    于是跟着整块一起被滤掉,那一行凭空消失。

    所以连通域之前必须先减掉线。摆正之后形态学直核又能用了
    (当初失效就是因为纸歪 1~2 度)。

    返回 (去线后的图, 横贯线的 y 位置)。"""
    x0,y0,x1,y1 = box
    sub = bw[y0:y1, x0:x1]; W,H = x1-x0, y1-y0
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15,int(H*0.06))))
    hl, ys = hrules(sub, W, H)
    ys = [y0 + y for y in ys]
    vl = vmask(sub, hl)
    lines = cv2.dilate(cv2.bitwise_or(hl,vl), np.ones((3,3),np.uint8))
    clean = cv2.bitwise_and(sub, cv2.bitwise_not(lines))
    # 减线会把跨线的笔画切断,轻微闭运算接回来
    # 教训 11:这里只能用「竖向」的核。横线是竖向切断笔画的,竖核就能接回来;
    # 用 3x3 方核会把横向相邻的两个数字粘成一块 —— 54 变成一个连通域,
    # 再怎么切都切不准
    clean = cv2.morphologyEx(clean, cv2.MORPH_CLOSE, np.ones((5,1),np.uint8))
    full = np.zeros_like(bw); full[y0:y1, x0:x1] = clean   # 保持全图尺寸,
    clean = full                                           # 省得局部/绝对坐标搞混
    return clean, ys

# ---------- 字块 ----------
def glyphs(clean, box):
    """教训 3:按形状筛,别按墨量筛。淡线断成碎片后墨量很低,
    阈值滤不掉,但形状骗不了人。(线已在 strip_lines 里减掉,这里只剩收尾。)"""
    x0,y0,x1,y1 = box
    W, H = x1-x0, y1-y0
    n,_,st,_ = cv2.connectedComponentsWithStats(clean, 8)
    gs = []
    for i in range(1,n):
        x,y,w,h,a = st[i]
        if a < 25 or h < 10: continue
        if h > H*0.15: continue                 # 又细又高 = 没减干净的竖线
                                                # (不能按高宽比挡,会误杀数字 1)
        if w > W*0.30 and h < 22: continue      # 又扁又宽 = 没减干净的横线
        if w > 6*h: continue                    # 极扁 = 线段碎片
        gs.append((y0+y, y0+y+h))
    return gs

def rows_of(gs):
    """教训 5:按字块「中心」聚类。用区间上界做单链会串珠 ——
    簇的下边界被高字块一路顶下去,下一行就够得着,最后并成一行。

    教训 6:表格的两行不可能在竖直方向重叠。重叠就是同一行被劈开了,合回去。"""
    if not gs: return []
    mh = np.median([b-a for a,b in gs])
    gs = sorted(gs, key=lambda t:(t[0]+t[1])/2)
    ctr = lambda t: (t[0]+t[1])/2
    groups, cur = [], [gs[0]]
    for g in gs[1:]:
        if ctr(g)-ctr(cur[-1]) <= mh*0.80: cur.append(g)
        else: groups.append(cur); cur=[g]
    groups.append(cur)
    bands = [(min(a for a,_ in c), max(b for _,b in c)) for c in groups]
    out = []
    for b in bands:
        if out and b[0] < out[-1][1]: out[-1] = (out[-1][0], max(out[-1][1], b[1]))
        else: out.append(b)
    return out

def regular(rows):
    """教训 8:表格的行距是均匀的 —— 这是最硬的先验,拿来收尾。
    比中位行距近得多的两行,是同一行被劈开了,合回去;
    比中位行高矮得多的,是碎块,丢掉。"""
    if len(rows) < 3: return rows
    ctr = lambda r: (r[0]+r[1])/2
    pitch = float(np.median(np.diff([ctr(r) for r in rows])))
    out = [rows[0]]
    for r in rows[1:]:
        if ctr(r) - ctr(out[-1]) < pitch*0.35:
            out[-1] = (out[-1][0], max(out[-1][1], r[1]))
        else: out.append(r)
    mh = float(np.median([b-a for a,b in out]))
    return [r for r in out if r[1]-r[0] >= mh*0.50]

# ---------- 总入口 ----------
def analyse(path):
    img = load(path); img = rot(img, skew(binar(img))); bw = binar(img)
    xs  = vlines(bw)
    box = table_box(bw, xs)
    clean, hys = strip_lines(bw, box)
    rows = regular(rows_of(glyphs(clean, box)))
    # 作废判据:横贯线压在文字行上 = 作废;落在两行之间 = 表格线
    out = [(a, b, any(a+4 <= y <= b-4 for y in hys)) for a,b in rows]
    return dict(img=img, bw=bw, clean=clean, xs=xs, box=box, rows=out, hlines=hys)

if __name__ == "__main__":
    for p,name,exp in [("/mnt/user-data/uploads/6bd22ef8-image.jpg","狗罩(放平)",12),
                       ("/mnt/user-data/uploads/63fe29cb-image.jpg","英文版",11),
                       ("/mnt/user-data/uploads/c201b657-image.jpg","中文第四版",10)]:
        r = analyse(p)
        x0,y0,x1,y1 = r["box"]; h = r["bw"].shape[0]
        nv = sum(1 for *_ ,v in r["rows"] if v)
        vis = r["img"].copy()
        for x in r["xs"]: cv2.line(vis,(x,y0),(x,y1),(0,0,255),2)
        for a,b,void in r["rows"]:
            cv2.rectangle(vis,(x0,a),(x1,b),(0,0,230) if void else (255,120,0),3)
        cv2.imwrite(str(_out(f"final_{name}.png")), vis)
        n = len(r["rows"])
        print(f"{name:12s} {len(r['xs'])} 条竖线 -> {len(r['xs'])+1} 列"
              f"   行 {n}/{exp} {'✅' if n==exp else '❌'}   其中作废 {nv} 行")
