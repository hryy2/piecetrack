"""记录 -> 工资。

三条原则(都是前面吃过亏之后定下来的):
 1. 单价以对照表为准,账上写的价格只做校验 —— 小数点会粘在数字上,读不可靠
 2. 作废的行不算钱,但要**出现在结果里**并标明作废,不能悄悄消失(否则对不上账)
 3. 读不准的不猜 —— 标出来给人看。宁可慢,不能算错工钱
"""
import json
from collections import defaultdict

# 工价表在 rates.py —— 全系统一份。
# (原来这里还有一份,和 pipeline 里的那份已经对不上了:
#  同一个数字出现在两个地方,迟早分家。)
from rates import rate_of as _rate, unconfirmed as _unconfirmed, seen_only as _seen_only
def qty_of(text):
    """数量可以写成 1+1+1 —— 相加。读不出数字就返回 None,不猜 0。"""
    if not text: return None
    total, cur, seen = 0, "", False
    for ch in text + "+":
        if ch.isdigit(): cur += ch
        elif ch == "+":
            if cur: total += int(cur); seen = True
            cur = ""
        else: return None
    return total if seen else None

def rate_of(rec, schema):
    # 页级品类(颜色账整本是同一样东西)也算品类
    item = rec.get("ITEM", "") or rec.get("_页品类", "")
    if "SIZE" in schema: return _rate(item, size=rec.get("SIZE",""))
    return _rate(item, unit=rec.get("UNIT",""))


# 给人读的说明,定义在这一处。
# 别处(adapter 翻英文)要用就 import,不要手打 —— 手打迟早对不上,
# 而且对不上的时候不会报错,只会在界面上默默漏掉一句话。
MSG = {
    "void":      "整行划掉,作废",
    "no_qty":    "数量读不出,转人工",
    "seen_only": "工价表里有这个品类/规格,但没定价,转人工",
    "no_rate":   "单价表里没有这个品类/规格,转人工",
}
def msg_mismatch(written, rate): return f"账上写 {written},表里是 {rate},对不上"

def settle(records, schema):
    out, total, review = [], 0.0, 0
    guessed = set()        # 用到了还没经厂里确认的价 —— 要在汇总里说一声
    for r in records:
        row = {k: r[k] for k in schema}
        row["作废"] = bool(r.get("_作废"))
        row["需复核"] = list(r.get("_需复核", []))
        q = qty_of(r.get("QTY",""))
        rate = rate_of(r, schema)
        row["数量"] = q
        row["单价"] = rate
        if row["作废"]:
            row["金额"] = 0.0; row["说明"] = MSG["void"]
        elif q is None:
            row["金额"] = None; row["说明"] = MSG["no_qty"]; row["需复核"].append("QTY")
        elif rate is None:
            row["金额"] = None; row["说明"] = (MSG["seen_only"] if _seen_only(r.get("ITEM","") or r.get("_页品类",""), size=r.get("SIZE",""), unit=r.get("UNIT","")) else MSG["no_rate"])
            row["需复核"].append("ITEM" if "ITEM" in schema else "UNIT")
        else:
            row["金额"] = round(q*rate, 2); total += row["金额"]
            key = (r.get("ITEM",""), r.get("SIZE","")) if "ITEM" in schema else ("", r.get("UNIT",""))
            if _unconfirmed(key[0], size=key[1], unit=key[1]): guessed.add(key)
            # 账上写的价格当校验:对不上就拦下来
            w = r.get("PRICE","")
            if w:
                try:
                    if abs(float(w) - rate) > 1e-6:
                        row["说明"] = msg_mismatch(w, rate)
                        row["需复核"].append("PRICE")
                except ValueError: pass
        if row["需复核"] or row["金额"] is None: review += 1
        out.append(row)
    res = {"记录": out, "合计": round(total,2),
           "共": len(out), "需人工复核": review,
           "自动通过": len(out)-review}
    if guessed:
        res["单价待确认"] = sorted("/".join(x for x in k if x) for k in guessed)
        res["提醒"] = (f"这笔账用到 {len(guessed)} 个还没经厂里确认的单价,"
                       f"合计金额先别当准数 —— 改 rates.csv 的「状态」列即可")
    return res
