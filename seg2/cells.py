"""把一页切成格子,再把格子里的字切出来。

列数由格式固定(6 列),所以不用猜 —— 这是「限制输入」换来的好处:
检测到几条竖线,就知道外框在不在。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'e2e'))
from paths import model as _model, out as _out
import cv2, numpy as np
import grid
from grid import load, binar, skew, rot, vlines, table_box, strip_lines, rows_of, regular

def boxes(clean, box):
    """字块的完整外接框(之前只留了纵向)

    教训 13(最贵的一个):strip_lines 为了保持坐标一致,返回的是**整张图**
    大小的 clean(见 grid.py 里 full = np.zeros_like(bw))。所以连通域给的
    坐标本来就是绝对的,这里再加一次 box 的左上角,整页字块就被往下推了
    y0 像素(y0 = 表格上边,这页是 56)。

    推下去以后:行带和字错开大半行,字被行界切断 —— 高度只剩二三十,
    被 minh 筛掉,整格读成空。而「推多少」等于表格上边距,所以拍得紧的页
    几乎没事,留白多的页全错。我自己那 14 页上边距小,家人那几页大,
    一直以为是「没见过的笔迹」,其实是这里。
    """
    x0,y0,x1,y1 = box
    W,H = x1-x0, y1-y0
    n,_,st,_ = cv2.connectedComponentsWithStats(clean, 8)
    out=[]
    for i in range(1,n):
        x,y,w,h,a = st[i]
        if a < 25 or h < 10: continue
        if h > H*0.15: continue
        if w > W*0.30 and h < 22: continue
        if w > 6*h: continue
        if not (x0 <= x and x+w <= x1 and y0 <= y and y+h <= y1): continue
        out.append((x, y, x+w, y+h))
    return out

def columns(xs, bxs, pad=8, ncol=None):
    """这几列的边界。竖线给的是内部分隔,最外侧两列没有框线 ——
    靠文字自己的横向范围补出来。

    `ncol` 必须给。原来写的是 `N = ncol or NCOL`,`NCOL` 是写死的 6 ——
    传不进来就**默默按六列解**。那是最坏的一种兜底:一张五列的账会被
    切成六列,读出一页看着像模像样的错数据,没有任何地方报错。
    版式现在是读表头读出来的,列数永远是知道的;不知道就该当场停下。
    """
    if not ncol or ncol < 2:
        raise ValueError("columns() 要知道有几列 —— 不能猜")
    N = ncol
    xs = sorted(xs)
    if len(xs) == N+1:            # 两侧外框都画了
        return list(zip(xs[:-1], xs[1:]))
    lo = min(b[0] for b in bxs) - pad
    hi = max(b[2] for b in bxs) + pad
    if len(xs) == N-1:            # 只画了 5 条内部分隔
        e = [lo] + xs + [hi]
    elif len(xs) == N:            # 画了一侧外框 —— 哪侧?离文字近的那侧是外框
        e = ([xs[0]] + xs[1:] + [hi]) if xs[0]-lo < hi-xs[-1] else [lo] + xs
    else:
        return None
    return list(zip(e[:-1], e[1:]))

def chars_in(clean, cell, pad=2, merge=True, minh=0.0):
    """一个格子里的字。按从左到右排;粘连的两个字这里不拆,交给后面。"""
    cx0,cy0,cx1,cy1 = cell
    sub = clean[cy0:cy1, cx0:cx1]
    if sub.size == 0: return []
    n,_,st,_ = cv2.connectedComponentsWithStats(sub, 8)
    cs=[]
    for i in range(1,n):
        x,y,w,h,a = st[i]
        if a < 20 or h < 8 or w < 3: continue
        # 真字的高度和「行高」成比例;残留的线痕碎片远小于此。
        # 行高是天然的标尺 —— 之前只用绝对尺寸筛,碎片全漏了进来,
        # 一个格子切出 '19999' 这种,切字错占了全部错误的 57%
        if minh and h < minh: continue
        cs.append((cx0+x-pad, cy0+y-pad, cx0+x+w+pad, cy0+y+h+pad))
    cs.sort(key=lambda b: b[0])
    # 横向重叠的两块合起来 —— 这是为了把「防」的左右两半接回去。
    # 但数字不需要:两个挨得近的数字外接框稍一重叠就会被并成一块,
    # 54 于是变成一个连通域,再也切不开。所以纯数字列要关掉(merge=False)。
    if not merge: return cs
    out=[]
    for c in cs:
        if out and c[0] < out[-1][2] - 2:
            out[-1] = (out[-1][0], min(out[-1][1],c[1]), max(out[-1][2],c[2]), max(out[-1][3],c[3]))
        else: out.append(c)
    return out

def chars_from(bxs, cell, pad=2, merge=True, minh=0.0):
    """和 chars_in 同样的结果,但**不重新切连通域** —— 从整页算好的字块里挑。

    教训 14:chars_in 是把 clean 按格子裁一刀再找连通域,
    所以压在行界上的字会被从中间切开:上半截归上一行、下半截归下一行,
    两边都矮过 minh,于是整格读成空(家人 3.jpg 的 248、70、69 就是这么丢的)。
    行界本来就是推算出来的,不可能刚好落在字与字之间 —— 那就别让它切字:
    一个字整个归中心落在哪个格子,就归哪个格子。
    """
    cx0,cy0,cx1,cy1 = cell
    cs=[]
    for (x0,y0,x1,y1) in bxs:
        mx, my = (x0+x1)/2, (y0+y1)/2
        if not (cx0 <= mx < cx1 and cy0 <= my < cy1): continue
        if (y1-y0) < 8 or (x1-x0) < 3: continue
        if minh and (y1-y0) < minh: continue
        cs.append((x0-pad, y0-pad, x1+pad, y1+pad))
    cs.sort(key=lambda b: b[0])
    if not merge: return cs
    out=[]
    for c in cs:
        if out and c[0] < out[-1][2] - 2:
            out[-1] = (out[-1][0], min(out[-1][1],c[1]), max(out[-1][2],c[2]), max(out[-1][3],c[3]))
        else: out.append(c)
    return out

def parse(path):
    img = load(path); img = rot(img, skew(binar(img))); bw = binar(img)
    xs  = vlines(bw)
    box = table_box(bw, xs)
    H, W = bw.shape
    # 去线时用表格范围(线在那里面),但找字块要放宽到整页宽度 ——
    # 最外两列没有框线,它们的边界要靠字块自己定,不能反过来被线限制住
    wide = (0, box[1], W, box[3])
    clean, hys = strip_lines(bw, wide)
    bxs = boxes(clean, wide)
    rows = regular(rows_of([(b[1],b[3]) for b in bxs]))
    cols = columns(xs, bxs)
    return dict(img=img, clean=clean, xs=xs, box=box, rows=rows, cols=cols, hlines=hys)

if __name__ == "__main__":
    for p,name in [("/mnt/user-data/uploads/6bd22ef8-image.jpg","狗罩"),
                   ("/mnt/user-data/uploads/63fe29cb-image.jpg","英文"),
                   ("/mnt/user-data/uploads/c201b657-image.jpg","中文v4")]:
        r = parse(p)
        if r["cols"] is None:
            print(f"{name}: 竖线 {len(r['xs'])} 条,定不出 6 列"); continue
        vis = r["img"].copy(); tot=0
        for (ra,rb) in r["rows"]:
            for (ca,cb) in r["cols"]:
                cv2.rectangle(vis,(ca,ra),(cb,rb),(0,160,0),1)
                for ch in chars_in(r["clean"], (ca,ra,cb,rb)):
                    cv2.rectangle(vis,(ch[0],ch[1]),(ch[2],ch[3]),(255,60,0),2); tot+=1
        cv2.imwrite(str(_out(f"cells_{name}.png")), vis)
        print(f"{name:8s} {len(r['rows'])} 行 x {len(r['cols'])} 列 = {len(r['rows'])*len(r['cols'])} 格"
              f"   切出字块 {tot} 个")

# ---------- 用行距拟合代替阈值聚类 ----------
def pitch_of(centers, y0, y1):
    """用自相关求行距。直接搜索 + 自拟代价会退化到最小行距 ——
    格子越密,每个点都越容易靠近某条格线,代价必然更低。
    自相关没有这个毛病:它找的是「真实重复周期」,是标准的周期估计。"""
    h = np.zeros(int(y1-y0)+1, np.float32)
    for c in centers:
        k = int(c-y0)
        if 0 <= k < len(h): h[k] += 1
    h = cv2.GaussianBlur(h.reshape(-1,1), (1,11), 0).ravel()
    h -= h.mean()
    ac = np.correlate(h, h, 'full')[len(h)-1:]
    lo = max(12, int(len(h)/30)); hi = int(len(h)/2.5)
    if hi <= lo+2: return None
    seg = ac[lo:hi]
    return int(lo + np.argmax(seg))

def lattice(centers, y0, y1):
    """行距由自相关定,相位由「让字块中心离格线最近」定。
    两个量都是从数据解出来的,没有我定的阈值。"""
    c = np.sort(np.asarray(centers, float))
    if len(c) < 4: return []
    P = pitch_of(c, y0, y1)
    if not P: return []
    ang = 2*np.pi*c/P                      # 相位用圆平均,跨越 0 点也不会算错
    phi = float(np.angle(np.exp(1j*ang).mean()) * P / (2*np.pi))
    k0 = int(np.floor((y0-phi)/P)); k1 = int(np.ceil((y1-phi)/P))
    return [(phi + k*P - P/2, phi + k*P + P/2) for k in range(k0, k1+1)]

def rows_by_pitch(bxs, box):
    ctr = [ (b[1]+b[3])/2 for b in bxs ]
    out = []
    for a,b in lattice(ctr, box[1], box[3]):
        n = sum(1 for t in ctr if a <= t < b)
        if n: out.append((int(max(a,0)), int(b), n))
    return out

def rules_cover(hys, box, need=0.70):
    """手画的横线要覆盖表格的大部分高度才能当行边界。
    只在底部聚了几条,说明那不是表格线(或者没画全),不能用。"""
    ys = [y for y in hys if box[1]-5 <= y <= box[3]+5]
    if len(ys) < 4: return False
    return (max(ys)-min(ys)) >= (box[3]-box[1])*need

def complete_rules(ys, box=None):
    """把漏检的横线补回来,并把「不在格子上」的线踢出去。

    表格的横线落在一个均匀的格子上(行距 P);**作废用的划线落在两条格线中间**。
    所以用中位间距定出 P 之后:
      * 2 倍、3 倍 P 的空档 -> 中间漏了线,补回去
      * 只检出中间一段 -> 按 P 往上下延伸到表格边
      * 离最近格线超过 0.3P 的 -> 不是表格线,是划掉的线,踢出去
    (不踢的话,一条划线就多切出一行,从那行往下全部错位。)

    ⚠️ 下面延伸到表格边时留的 `P*0.35` 富余**是必要的,别收紧**。
    看着像个漏洞:real5/2 的表顶是 79,它却造得出一条 58 的行界 ——
    一条画在表格外面的表格线。改成不许越过 y0 之后,**fam2 掉了一行**
    (9/9 -> 8/9),家人页 5/5 变 4/5。
    原因:`table_box` 的 y0 是竖线 y 跨度的**中位数**,有的线没画到顶,
    中位数就落在表格**里面**,真实的第一行被切掉。富余是在补这个。
    (和 grid.hspan 那次是同一个错:**把一个中位数当成了边框**。
     要收紧,得先让 y0 本身可信 —— 去纸上验那条边框在哪,而不是取中位数。)"""
    if len(ys) < 3: return ys, []
    ys = sorted(ys)
    P = float(np.median(np.diff(ys)))
    if P <= 2: return ys, []
    base = float(np.median([y - P*round((y-ys[0])/P) for y in ys]))   # 格子的相位
    on  = [y for y in ys if abs((y-base) - P*round((y-base)/P)) <= P*0.30]
    off = [y for y in ys if y not in on]
    if len(on) < 3: return ys, []
    out = [on[0]]
    for y in on[1:]:
        n = max(1, int(round((y - out[-1]) / P)))
        for k in range(1, n): out.append(int(round(out[-1] + P)))
        out.append(y)
    if box is not None:
        y0, y1 = box[1], box[3]
        while out[0] - P >= y0 - P*0.35:  out.insert(0, int(round(out[0] - P)))
        while out[-1] + P <= y1 + P*0.35: out.append(int(round(out[-1] + P)))
    return sorted(set(out)), off

def rows_by_rules(hys, bxs, box):
    """画了横线的页:横线本身就是行边界,这是最可靠的信号。
    (之前说「横线不用画」是我想简单了 —— 画了的页行距规整,
     没画的页家人徒手写,行距会飘,拟合反而不稳。)"""
    ys, struck = complete_rules([y for y in hys if box[1]-5 <= y <= box[3]+5], box)
    if len(ys) < 3: return None, []
    ctr = [(b[1]+b[3])/2 for b in bxs]
    out = []
    for a,b in zip(ys[:-1], ys[1:]):
        n = sum(1 for t in ctr if a < t < b)
        if n: out.append((int(a), int(b), n))
    return (out, struck) if len(out) >= 3 else (None, [])

def struck_rows(bw, rows, x0, x1, K=8, need=0.60, margin=10):
    """哪几行被划掉了。返回行号的集合。

    原来是靠 complete_rules:凡是「不落在行距格子上」的横线就当划线。
    那条规则要求划线**先被 hrules 当成一条线检出来**,而实测它检不出来 ——
    第一张英文页上那道划线,横向覆盖只有 50%(真格线是 84~100%),
    而且在 28px 的高度上来回飘,比格线更淡更弯,正好卡在 hrules 的门槛外面。
    于是那一行被当成有效行。**作废的行当成有效的,钱就发出去了。**
    (那条规则还把表格最下面的边框误判成了划线 —— 手画的行高不匀,
     最后一格比中位行距高三成,相位对不上。)

    所以不再问「这儿有没有一条横线」,改问本来就该问的那句:
    **这一行的字当中,有没有一道横贯的墨。**

    按宽度分 K 段,每段取墨最多的那一行像素;够多段的覆盖率够高、
    而且这些高点的 y 彼此挨得近(是一道线,不是各自的笔画),就算划掉。
    分段同样是为了容忍手画的弯 —— 和竖线、横线那两处是同一个道理。

    实测第一张英文页:划掉那行 0.88,其余十行全是 0.00。
    """
    out = set()
    if x1 - x0 < 40: return out
    for i, r in enumerate(rows):
        ra, rb = r[0], r[1]
        a, b = ra + margin, rb - margin
        if b - a < 8: continue
        ys, cov = [], []
        for k in range(K):
            ca = x0 + (x1 - x0) * k // K
            cb = x0 + (x1 - x0) * (k + 1) // K
            if cb - ca < 4: continue
            prof = (bw[a:b, ca:cb] > 0).mean(1)
            if prof.size == 0: continue
            ys.append(a + int(np.argmax(prof))); cov.append(float(prof.max()))
        if not cov: continue
        # **笔直而且满格的,是表格线,不是划线。**
        # 划线是手画的:歪、浓淡不匀,而且可能只划半行(账上见过从 SIZE
        # 那一列才开始划的)。表格线是尺子比着的,八段都接近满覆盖、
        # 高点几乎在同一排像素上。实测误判的那一行:覆盖 1.00、散布 5px;
        # 真划线:覆盖 0.43~0.95、散布 18~27px。
        spread = max(ys) - min(ys)
        if spread <= 8 and min(cov) >= 0.80: continue
        # 高点要大致挨在一起 —— 是一道线,不是各写各的字。
        # 门槛按行高放宽到 0.6:密页子行矮(44~56px),手画的划线在
        # 这么矮的行里也能飘二十多像素,0.45 把真划线挡在外面了。
        if spread > (rb - ra) * 0.6: continue
        if sum(1 for c in cov if c >= 0.5) / len(cov) >= need:
            out.add(i)
    return out


def rows_of_page(hys, bxs, box):
    """返回 (行, 划掉的横线 y)。

    教训 12:「覆盖够不够」必须在**补全之后**判断。
    补全的全部意义就是把漏检的线填上、并按同一行距延伸到表格边;
    在补全**之前**就用覆盖率否掉它,等于永远用不上补全 ——
    家人那 5 页横线只检出 3~7 条(应有 10~14),全被这一关挡掉退回了拟合法,
    而补全之后其实只差一个表头行。"""
    if len([y for y in hys if box[1]-5 <= y <= box[3]+5]) >= 3:
        r, struck = rows_by_rules(hys, bxs, box)
        # 补全后的格子要覆盖表格大部分高度,行距也要合理,才认
        if r and len(r) >= 3:
            span = r[-1][1] - r[0][0]
            pitch = np.median(np.diff([a for a,_,_ in r])) if len(r) > 2 else 0
            if span >= (box[3]-box[1])*0.70 and pitch > 12:
                return r, struck
    return rows_by_pitch(bxs, box), []

def columns_by_gaps(bxs, box, ncol):
    """线找不到时,从文字的「最空的地方」找列边界。

    表格的列之间天然有竖直的空白带 —— 铅笔线淡到检不出来的时候,
    文字自己的排布仍然把列分得很清楚。知道有几列(表头说的),
    就在占用剖面上取 ncol-1 个最低谷,彼此至少隔开半个列宽。
    (不能要求占用严格为零:字会压在边界上,真表格也常常没有纯空白走廊。)"""
    if not bxs or ncol < 2: return None
    lo = min(b[0] for b in bxs) - 8
    hi = max(b[2] for b in bxs) + 8
    W = hi - lo
    occ = np.zeros(W + 1, np.float32)
    for bx0, _, bx1, _ in bxs:
        a, b = max(0, bx0-lo), min(W, bx1-lo)
        if b > a: occ[a:b] += 1
    occ = cv2.GaussianBlur(occ.reshape(-1,1), (1, 15), 0).ravel()
    sep = int(W / (ncol * 2))
    cuts, banned = [], np.zeros(W+1, bool)
    banned[:sep] = banned[-sep:] = True
    for _ in range(ncol-1):
        m = np.where(banned, np.inf, occ)
        k = int(np.argmin(m))
        if not np.isfinite(m[k]): return None
        cuts.append(k)
        banned[max(0,k-sep):k+sep] = True
    e = [lo] + sorted(lo+k for k in cuts) + [hi]
    return list(zip(e[:-1], e[1:]))


def plausible(cols, tol=0.45):
    """列宽要大体均匀 —— 不是要求严格相等,而是挡掉明显荒唐的解。
    之前只数「解出几列」就算通过,结果 [337,134,149,119,301,25] 这种也算过了:
    列数对,位置全错。数个数不等于验对错。"""
    if not cols: return False
    w = [b-a for a,b in cols]
    m = float(np.median(w))
    return m > 0 and min(w) >= m*tol and max(w) <= m/tol

def pick_columns(xs, bxs, box, ncol):
    """先用线,线不合理就用空白走廊;都不合理就返回更均匀的那个。"""
    a = columns(xs, bxs, ncol=ncol) if xs else None
    if a and len(a)==ncol and plausible(a): return a, "线"
    b = columns_by_gaps(bxs, box, ncol)
    if b and len(b)==ncol and plausible(b): return b, "空白"
    for cand,tag in ((a,"线"),(b,"空白")):
        if cand and len(cand)==ncol: return cand, tag+"(勉强)"
    return None, "失败"
