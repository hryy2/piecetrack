# -*- coding: utf-8 -*-
"""工价表 —— 全系统唯一的「事实来源」。

数字本身不在代码里,在 **rates.csv**:厂里用 Excel 就能改,不用动程序。
换一家厂、加一个新产品、调一次价,都只改那个文件。

从这张表派生出去的东西:
  * 合法的品类        -> ITEM 列的词表
  * 某个品类有哪些规格 -> SIZE 列的词表(按同一行读到的 ITEM 现选)
  * 合法的单价        -> PRICE 列的词表
  * 工钱              -> 以这张表为准

为什么 SIZE 要按 ITEM 选词表:狗罩只有 S/M/L/X,防潮垫只有那几个尺寸,
雪挡只有 002/003 或者不写。原来一股脑用 ["S","M","L","X","T"] 去吸附,
「110×190」被吸成「S」—— 不是模型认不出来,是我们给了它一个不可能对的选项。
把「限制输入」用到底,这一列就从开放式变成每行只剩三五个候选。

**账上写的单价不拿来算钱**,只拿来和这张表对账:两边不一致就标出来给人看。
那正是记账时顺手写一遍单价的意义;用它覆盖表里的价,反而把校验作用抹了。
"""
import csv, os

_HERE = os.path.dirname(__file__)

def _default_path():
    """优先用真表;仓库里只有示例表,所以克隆下来也能跑。

    真工价表是厂里的经营数据,不进仓库(.gitignore 里挡掉了)。
    示例表数字是编的、结构一模一样 —— 跑得通,但金额不是真的。"""
    real = os.path.join(_HERE, "rates.csv")
    return real if os.path.exists(real) else os.path.join(_HERE, "rates.example.csv")

PATH = os.environ.get("RATES_CSV") or _default_path()
IS_EXAMPLE = PATH.endswith("rates.example.csv")

# 两种计价键,分开存,不能混:
#   RATE      (品类, 规格) -> 价   产品账(6 列)
#   RATE_UNIT (品类, 单位) -> 价   颜色账(5 列)
# 混在一起的话「套/方/条」会跑进产品账的规格词表,
# 「110×190」那种真规格反而被挤得更难吸对。
RATE, RATE_UNIT, STATUS = {}, {}, {}
SEEN_ONLY = set()      # 认得但没有工价 —— 读出来直接转人工
# 账上出现过、但**不是工价**的数字。只进 PRICE 词表(不然那些格子读不出来),
# 永远不参与算钱。
#
# ⚠️ 这个集合原来叫 HIST、标记写作 `!历史单价`,**那个名字是错的**。
# 当时以为 0.45 和 1.5 是降价之前的旧工价,所以系统标出的 21 行
# 「账上写的和工价表对不上」是一个悬而未决的生意问题。
# 2026-12-06 问清楚了:`价格.docx` 就是真的**工人**工价,那 21 行是
# 最初转录旧账本时**把给老板的价抄了上去**。不是降过价,是抄错了。
#
# 结论没变(账上的价永远不用来算钱,一律按工价表),但**名字得改对** ——
# 一个错的名字会让下一个人据此做判断。这里要的语义是
# 「这串数字在账上出现过,所以必须认得出来;它不是工价」。
PAGE_ONLY = set()
HIST      = PAGE_ONLY  # 旧名字,保留以免外部引用断掉

def load(path=PATH):
    RATE.clear(); RATE_UNIT.clear(); STATUS.clear()
    SEEN_ONLY.clear(); PAGE_ONLY.clear(); CODE_OF.clear()
    with open(path, encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or not row[0].strip() or row[0].lstrip().startswith("#"): continue
            if row[0].strip() == "品类": continue
            # `!历史单价` 是这一行的旧标记,名字错了(见 PAGE_ONLY 的注释)。
            # 两个都认,免得谁手上的 rates.csv 还是旧写法就读不进来。
            if row[0].strip() in ("!账上出现", "!历史单价"):
                PAGE_ONLY.add(_fmt(float(row[1]))); continue
            item, key = row[0].strip(), row[1].strip()
            raw = row[2].strip() if len(row) > 2 else ""
            st  = row[3].strip() if len(row) > 3 else "guess"
            kind = row[4].strip() if len(row) > 4 and row[4].strip() else "规格"
            code = row[5].strip().upper() if len(row) > 5 and row[5].strip() else ""
            if code: CODE_OF[item] = code
            STATUS[(item, key)] = st
            if raw == "":
                # 认得,但工价表里没有 -> 进词表,不进价表。
                # 这一条是整个设计的关键:**读得出来 ≠ 算得出钱**。
                # 不进词表的话,「110×190」会被吸附成「110×200」——
                # 悄悄改了规格,就是悄悄改了工钱。
                SEEN_ONLY.add((item, key, kind)); continue
            (RATE_UNIT if kind == "单位" else RATE)[(item, key)] = float(raw)
    _derive()

def _fmt(p): return f"{p:g}"

# ---------------------------------------------------------------- 英文账本的品类码
#
# 英文账上品类不写汉字,写短的大写码(MAT / SNOW / DOG)。这个对照**必须跟着
# 工价表走**,不能写死在代码里 —— 今天已经抓到三次「手工维护的词表和工价表
# 各走各的」:ITEM 的 allow 漏了「雪」「挡」、颜色下拉框里有账本上没有的颜色、
# 英文模板上印着工价表里根本没有的 COVER / CUSTOM。
#
# 所以码放在 CSV 的第 6 列(`码`)。表里写了就用表里的;没写就退到下面这份
# 兜底,好让旧的 rates.csv 不改也能跑。
_CODE_FALLBACK = {"防潮垫": "MAT", "雪挡": "SNOW", "狗罩": "DOG", "保温桶": "BUCKET"}
# 毛垫故意没有码:它只出现在颜色账里,那本账整本一个品类,品类不写在行里。

CODE_OF = {}           # 品类 -> 码(CSV 第 6 列,或兜底)
ITEM_OF_CODE = {}      # 码 -> 品类
CODES = []             # 英文账 ITEM 列的词表

ITEMS, SIZE_OF, UNIT_OF, ALL_SIZES, PRICES, PRICE_KEY, UNITS = [], {}, {}, [], [], {}, []

def codeless():
    """有工价、却没有英文码的品类 —— 英文账上写不出来,也就读不出来。

    不报错,只是说清楚:少一个码,英文账就少一个能记的品类,
    而不是把它悄悄吸附成别的品类。"""
    return [i for i in ITEMS if i not in CODE_OF and i in SIZE_OF]


def _derive():
    global ITEMS, SIZE_OF, UNIT_OF, ALL_SIZES, PRICES, PRICE_KEY, UNITS
    global ITEM_OF_CODE, CODES
    # 词表 = 有工价的 + 见过但没工价的。两者都要认得出来。
    sz = {(i, k) for i, k in RATE} | {(i, k) for i, k, d in SEEN_ONLY if d == "规格"}
    un = {(i, k) for i, k in RATE_UNIT} | {(i, k) for i, k, d in SEEN_ONLY if d == "单位"}
    ITEMS = sorted({i for i, _ in sz | un if i})
    SIZE_OF = {}
    for i, k in sz: SIZE_OF.setdefault(i, []).append(k)
    for i in SIZE_OF: SIZE_OF[i] = sorted(set(SIZE_OF[i]))
    UNIT_OF = {}
    for i, k in un: UNIT_OF.setdefault(i, []).append(k)
    for i in UNIT_OF: UNIT_OF[i] = sorted(set(UNIT_OF[i]))
    ALL_SIZES = sorted({k for _, k in sz if k})
    UNITS = sorted({k for _, k in un if k})
    # 英文账的品类词表。CSV 第 6 列没写的,退到 _CODE_FALLBACK;
    # 两边都没有的品类,英文账上就记不了(codeless() 会把它们列出来)。
    for i in ITEMS:
        if i not in CODE_OF and i in _CODE_FALLBACK:
            CODE_OF[i] = _CODE_FALLBACK[i]
    ITEM_OF_CODE = {c: i for i, c in CODE_OF.items() if i in ITEMS}
    CODES = sorted(ITEM_OF_CODE)
    # 6 列那本才写单价,所以词表只来自 RATE。
    # (把按单位计价的 1.0 / 0.8 混进来是错的:多出来的「1」是个一位数条目,
    #  什么都往它身上吸 —— 3 读成 1、2 读成 1。词表不是越全越好,是越贴越好。)
    # 账上出现过但不是工价的数字(见 PAGE_ONLY)也要收进词表,否则那些格子读不出来。
    # 它们只用来认字,算钱永远按上面的工价表。
    # 只有产品账(6 列)才写单价,所以词表只来自 RATE,不含按单位计价的那些。
    # (0.225 / 0.9 从来不会写在账上,放进词表只会多几个吸错的机会。)
    PRICES = sorted({_fmt(p) for p in RATE.values()} | PAGE_ONLY, key=lambda s: (len(s), s))
    # 小数点读不出来 —— 它只有十来个像素高,被「碎片」筛子滤掉了,
    # 而把筛子放松到能留住它,线头就全回来了。
    # 可是给定这张工价表,小数点**不携带信息**:
    #   0.4->04  0.45->045  0.5->05  1.5->15  2->2  3->3  4->4  6->6  0.8->08
    # 这些数字串两两不同。所以只认数字,读完再查回真正的单价。
    # 这就是「限制输入」:能靠表补回来的东西,不必强求认出来。
    PRICE_KEY = {}
    for p in PRICES: PRICE_KEY.setdefault(p.replace(".", ""), p)
    if len(PRICE_KEY) != len(PRICES):
        raise ValueError("工价表里有两个单价的数字串一样(比如 0.4 和 4),"
                         "小数点就不能省了 —— 改 rates.csv 或改 PRICE 的读法")

def rate_of(item, size=None, unit=None):
    """查工价。查不到返回 None —— 不猜。

    用户 2026-12-02 指出的一件事,改了这里的模型:
    **每样东西都有品类,都有名字。** 颜色账上不写品类,不是因为没有,
    是因为整本都是同一样东西,所以省略了 —— 就跟「同上」一个道理,
    只不过省略的层级是「整本」而不是「上一行」。

    所以工价的键始终是 (品类, 第二个键),第二个键按产品而定:
    产品账是规格,颜色账是单位。颜色账的品类从**页级**来
    (调用方给,或者以后从本子封面读),不是「没有品类」。
    查不到 (品类,单位) 再退回只按单位 —— 兼容还没填页级品类的旧调用。"""
    if not item: return None
    if (item, size or "") in RATE: return RATE[(item, size or "")]
    if unit: return RATE_UNIT.get((item, unit))
    return None

def seen_only(item, size=None, unit=None):
    """认得,但工价表里没有这一条 —— 要转人工,不是算不出来的 bug。"""
    return ((item, size or "", "规格") in SEEN_ONLY or
            (item, unit or "", "单位") in SEEN_ONLY)

def unit_priced_items():
    """哪些品类是按单位计价的(颜色账那本)。
    只有一个的话,5 列账的页级品类就不用人填了 —— 整本就是它。"""
    return sorted({i for i, _ in RATE_UNIT})

def unconfirmed(item, size=None, unit=None):
    """这一条价钱厂里确认过没有。没确认的照常算,但要在结果里提醒。"""
    key = (item, size or "") if item else ("*", unit or "")
    return STATUS.get(key, "guess") != "confirmed"

load()

if __name__ == "__main__":
    print(f"读自 {PATH}")
    print("品类:", ITEMS)
    for i in ITEMS:
        print(f"  {i}: 规格 {SIZE_OF.get(i, [])}  单位 {UNIT_OF.get(i, [])}")
    print("按单位计价:", {k: v for k, v in RATE_UNIT.items()})
    print("按单位计价的品类:", unit_priced_items())
    print("单价词表:", PRICES, "->", PRICE_KEY)
    n = sum(1 for v in STATUS.values() if v != "confirmed")
    print(f"⚠ {n}/{len(STATUS)} 条单价还没经厂里确认")
    if IS_EXAMPLE: print("⚠ 用的是**示例**工价表,算出来的金额不是真的")
