# -*- coding: utf-8 -*-
"""把通路的输出翻成前端 `initialData.ts` 里那套形状。

前端的模型和后端有三处对不上,这里只能**老实翻译 + 把对不上的地方标出来**,
不能悄悄捏合 —— 工钱算错是不能用「字段映射」解释的。

对不上的地方(详见 docs/frontend-gap.md):

1. **工价的键不一样。** 前端 `RateEntry{item, unit, rate}` 假设单价 = f(品类, 单位)。
   真实情况是两本账两套键:6 列产品账 单价 = f(品类, **规格**),
   5 列颜色账 单价 = f(**单位**)。前端的 `unit` 槽位装的是「第二个计价键」,
   在产品账里那其实是规格(70×190),不是单位。
   这里按「第二计价键」填进 unit,并在 `rateKeyName` 里说明它到底是什么。
2. **日期。** 前端要一个 ISO 日期,账本上只有月和日,**没有年**。
   年份由调用方给(?year=),读不出月或日就留空并标记需复核 —— 不拿今年去猜。
3. **颜色/品类是中文。** 前端的 options 是英文。每个值同时给 `value`(原文)
   和 `display`(按 `lang` 给的显示名),字段定义里的 options 也跟着走,
   前端拿哪个显示都行。
"""
import hashlib

ITEM_EN  = {"防潮垫":"Moisture mat", "狗罩":"Dog cover", "雪挡":"Snow guard",
            "防尘罩":"Dust cover", "保温桶":"Insulated bucket",
            # 毛垫是后加的品类,当时漏了译名 —— 英文界面上只有它一个
            # 还显示中文。颜色账整本都是毛垫,所以这一条漏了格外显眼。
            "毛垫":"Car seat pad"}
# 译名**不许比原文多说一句话,也不许少说**。这一屏的用处是让读不懂
# 账本的人知道纸上写了什么,不是替他猜厂里用的到底是哪种颜色。
# 三条按这个标准改过(都跟厂里核实过):
#   蓝 → Navy 改 Blue      Navy 是藏青,一个具体色号;账上写的是泛指的蓝。
#                           和「方→sq m」同一个毛病:译名替纸做了决定。
#   米 → Natural 改 Beige  Natural 在纺织里指「未染色」,是另一回事。米色就是米色。
#   咖 → Coffee 改 Coffee brown
#                           厂里说「和咖啡差不多颜色的棕色」。「咖」本来就是
#                           「咖啡色」的简写,所以 Coffee 没说错,只是光写
#                           Coffee 在英文里当颜色不够直白 —— 补一个 brown,
#                           既保住纸上那个词的出处,又让人一眼知道是棕的。
COLOR_EN = {"黑":"Black","白":"White","灰":"Grey","红":"Red","黄":"Yellow",
            "蓝":"Blue","绿":"Green","紫":"Purple","粉":"Pink","咖":"Coffee brown",
            "米":"Beige","卡其黄":"Khaki"}
# 「方」原先译成 sq m —— 错的,而且错得危险:那是**面积**,会让人以为
# 工价按平方米算。方 = 方垫(前排主副驾各一个),条 = 长条垫(后排连着的),
# 两方加一条等于一套。三个都是「数几件」,不是量尺寸。
UNIT_EN  = {"套":"set","方":"square pad","条":"long pad","张":"sheet","个":"pc"}

def _en(v, table):
    if not v: return v
    if v in table: return table[v]
    if v.endswith("色") and v[:-1] in table: return table[v[:-1]]
    return v

def display(field, v, lang):
    if lang != "en": return v
    return {"ITEM": lambda x: _en(x, ITEM_EN),
            "COLOR": lambda x: _en(x, COLOR_EN),
            "UNIT": lambda x: _en(x, UNIT_EN)}.get(field, lambda x: x)(v)

def glossary(lang):
    """中文 → 界面显示名,**整张表发给前端**。

    为什么前端需要它:对账那一屏显示的是账上原本的中文,英文是底下那行小字。
    人改一格的时候改的是中文(他手里拿着的是中文的纸),而译名在这之前
    只活在本文件里 —— 前端拿不到,于是改完之后那行小字要么停在旧译名上,
    要么整个消失。**译文是中文的函数,不是和中文并列的另一份数据**;
    前端能算它,才谈得上「改了中文,英文跟着变」。

    键要把 `_en` 认的两种写法都列出来(「蓝」和「蓝色」),但**规则仍然
    只有 `_en` 一处** —— 这里只是把可能的输入喂给它,不重写那条去「色」的规则。
    中文界面下 `display` 原样返回,于是这张表是恒等映射,前端算出
    译文等于原文,小字那行自然不显示。
    """
    out = {}
    for key, field, tbl in (("item", "ITEM", ITEM_EN),
                            ("colour", "COLOR", COLOR_EN),
                            ("unit", "UNIT", UNIT_EN)):
        g = {}
        for zh in tbl:
            for form in (zh, zh + "色") if field == "COLOR" else (zh,):
                g[form] = display(field, form, lang)
        out[key] = g
    return out

# 转人工的原因要跟着界面语言走 —— 英文界面上弹中文提示没法看。
# 这些字符串在 payroll.py 里产生,是给人读的,不是状态码。
from payroll import MSG as _MSG          # 原文从 payroll 来,不手打
from pipeline import CONF_REVIEW         # 复核门槛只有一处来源,不在这儿另写一个

EXPLAIN_EN = {
    _MSG["no_rate"]:   "The rate card has no entry for this item and size — needs a person",
    _MSG["seen_only"]: "Seen on the ledger but not priced on the rate card — needs a person",
    _MSG["no_qty"]:    "Quantity not readable — needs a person",
    _MSG["void"]:      "Struck out on the page — not paid",
}

def explain(msg, lang):
    """原文照查;查不到就原样返回,**不要自己编一句英文**。
    对不上说明 payroll 那边新加了一种情况,应该在这里补,而不是糊过去。"""
    if not msg or lang != "en": return msg
    if msg in EXPLAIN_EN: return EXPLAIN_EN[msg]
    if msg.startswith("账上写") and "表里是" in msg:
        a = msg.replace("账上写 ", "").split(",表里是 ")
        if len(a) == 2:
            return f"Page says {a[0]}, rate card says {a[1].replace(',对不上','')} — they disagree"
    return msg

# 后端列名 -> 前端 field key
KEY = {"MONTH":"date", "DAY":"date", "ITEM":"item", "SIZE":"size",
       "QTY":"qty", "UNIT":"unit", "COLOR":"colour", "PRICE":"writtenRate"}

def field_defs(schema, lang="zh"):
    """前端的 FieldDefinition[]。**由后端 schema 生成**,不在前端写死 ——
    两本账字段不同,写死就得改前端代码。"""
    from rates import ITEMS, ALL_SIZES, UNITS
    import pipeline as P
    out = [{"id":"f_date","name":"Date","key":"date","type":"date",
            "isRateKey":False,"category":"recognition","required":True,
            "helpText":"账本上的月/日(年份由系统补)"}]
    if "ITEM" in schema:
        out.append({"id":"f_item","name":"Item","key":"item","type":"select",
                    "options":[display("ITEM",i,lang) for i in ITEMS],
                    "isRateKey":True,"category":"recognition","required":True,
                    "helpText":"品类(第一计价键)"})
    if "SIZE" in schema:
        out.append({"id":"f_size","name":"Size","key":"size","type":"select",
                    "options":ALL_SIZES,"isRateKey":True,"category":"recognition",
                    "required":False,"helpText":"规格(第二计价键);雪挡这类产品本来就没有规格"})
    out.append({"id":"f_qty","name":"Qty","key":"qty","type":"number",
                "isRateKey":False,"category":"recognition","required":True,
                "helpText":"数量,可以写成 1+1+1"})
    if "UNIT" in schema:
        out.append({"id":"f_unit","name":"Unit","key":"unit","type":"select",
                    "options":[display("UNIT",u,lang) for u in UNITS],
                    "isRateKey":True,"category":"recognition","required":True,
                    "helpText":"单位(颜色账的计价键)"})
    if "COLOR" in schema:
        # 去重:词表里「卡其黄」和「卡其黄色」是两条(两种写法都要认得),
        # 但译过来都是 Khaki —— 直接列出去,下拉框里就会出现两个一模一样的
        # 选项。词表要宽,给人看的列表要干净,这是两件事。
        # dict.fromkeys 保序,别换成 set。
        out.append({"id":"f_colour","name":"Colour","key":"colour","type":"select",
                    "options":list(dict.fromkeys(
                        display("COLOR",c,lang) for c in P.COLORS if len(c)>1)),
                    "isRateKey":False,"category":"recognition","required":False})
    if "PRICE" in schema:
        out.append({"id":"f_wrate","name":"Rate on page","key":"writtenRate","type":"text",
                    "isRateKey":False,"category":"recognition","required":False,
                    "helpText":"账上写的单价。**不用来算钱**,只和工价表对账"})
    out += [{"id":"f_batch","name":"Material batch","key":"batch","type":"text",
             "isRateKey":False,"category":"note","required":False,
             "helpText":"人工填,照片上没有"},
            {"id":"f_qc","name":"QC remarks","key":"qc","type":"text",
             "isRateKey":False,"category":"note","required":False,
             "helpText":"人工填,照片上没有"}]
    return out

def rate_table(lang="zh"):
    """前端的 RateEntry[]。注意 `unit` 槽位装的是「第二计价键」,
    产品账里那是规格不是单位 —— 用 rateKeyName 说明。

    `itemRaw` / `unitRaw` 是**没译过**的键。前端查价必须拿它们对,
    不能拿译名对:译名是显示用的,人改一格的时候写进去的是账上的中文。
    拿译名当键,一改就查不到价,整行变成「没有工价」。
    """
    from rates import RATE, RATE_UNIT, STATUS
    out = []
    for (item, size), p in sorted(RATE.items()):
        out.append({"id": f"r_{hashlib.md5(f'{item}|{size}'.encode()).hexdigest()[:8]}",
                    "item": display("ITEM", item, lang), "itemRaw": item,
                    "unit": size or "—", "unitRaw": size,
                    "rateKeyName": "size",
                    "rate": p, "confirmed": STATUS.get((item,size),"guess")=="confirmed",
                    "description": f"{item} {size}".strip()})
    for (item, u), p in sorted(RATE_UNIT.items()):
        out.append({"id": f"r_{hashlib.md5(f'{item}|{u}'.encode()).hexdigest()[:8]}",
                    "item": display("ITEM", item, lang), "itemRaw": item,
                    "unit": display("UNIT", u, lang), "unitRaw": u,
                    "rateKeyName": "unit", "rate": p,
                    "confirmed": STATUS.get((item,u),"guess")=="confirmed",
                    "description": f"{item} 按单位计价:{u}"})
    return out

def _date(rec, year, period_month=None):
    """账本上只有月和日,年份从**结算周期**来,不从账本来。

    用户问要不要在账本上加一栏年份 —— 不用:
    整本每页都写同一个年份是白写的功夫,而前端本来就有 PeriodConfig.year。
    一页是归到哪个周期结算的,年份就是那个周期的年份。

    唯一要当心的是跨年:1 月结算时收到一页写着「12 月」,那是去年 12 月。
    唯一要当心的是跨年:1 月结算时收到一页写着「12 月」,那是去年 12 月。
    账不会提前记,所以账页月份**比周期月份大**就说明是去年的。
    留一个月的宽限(月底跨月结算、时区差),大 2 个月以上才退年。"""
    m, d = rec.get("MONTH",""), rec.get("DAY","")
    if not (m.isdigit() and d.isdigit()): return "", False
    mm, y = int(m), year
    if period_month and mm - period_month >= 2: y -= 1
    try:
        from datetime import date; date(y, mm, int(d))
    except ValueError:
        return "", False                      # 13 月、2 月 30 号这种,读错了,别编一个日期出来
    return f"{y:04d}-{mm:02d}-{int(d):02d}", True

def page(recs, settled, schema, cols, rows_y, img_shape, *,
         page_id, worker_id, worker_name, image_url, scanned_at,
         year, period_month=None, page_item="", lang="zh", review_below=None):
    """一页 -> 前端的 ScannedPage。"""
    # 复核门槛只有一处来源:pipeline.CONF_REVIEW。调用方想改就从那一条路改,
    # 改了之后通路记的 `_需复核`、payroll 看到的、界面标黄的,全都一起动。
    thr = CONF_REVIEW if review_below is None else review_below
    H, W = img_shape[:2]
    out_rows, flagged = [], False
    for i, (rec, s) in enumerate(zip(recs, settled["记录"])):
        conf = rec.get("_置信度", {})
        ra, rb = rec.get("_y", (0, 0))
        fields, low = {}, []
        iso, ok = _date(rec, year, period_month)
        dconf = min([conf.get(k, 0.0) for k in ("MONTH","DAY") if k in schema] or [0.0])
        fields["date"] = {"value": iso, "confidence": round(dconf, 3)}
        # 日期**也要按置信度过门槛**,和别的字段一样。
        #
        # 原来只有 `if not ok` —— 只在「拼不成一个合法日期」时才标。
        # 置信度算出来了,一次都没跟门槛比过。于是 0.478 的日期
        # 显示成一个笃定的日期,没有任何记号。
        #
        # 偏偏这一格比别的都重一层:它决定这笔活算进**哪个结算周期**。
        # 月份读错一位,跨年规则就把它推到去年 —— 这行活直接掉出本期,
        # **悄悄不发钱**,而且屏幕上看不出任何异样。
        # (实测:演示那三页里有 9 行这样的日期,一行都没标。)
        if not ok or dconf < thr: low.append("date")
        if page_item and "ITEM" not in schema:
            # 颜色账整本是同一样东西,品类写在本子上不写在行里 —— 补回每一行
            fields["item"] = {"value": display("ITEM", page_item, lang),
                              "raw": page_item, "confidence": 1.0, "source": "page"}
        for name in schema:
            if name in ("MONTH","DAY"): continue
            v = rec.get(name, ""); c = round(conf.get(name, 0.0), 3)
            fields[KEY[name]] = {"value": display(name, v, lang), "raw": v, "confidence": c}
            if v and c < thr: low.append(KEY[name])
        r = {"rowId": f"{page_id}_r{i+1}", "lineLabel": str(i+1),
             "boundingBox": {"x": round(cols[0][0]/W, 4), "y": round(ra/H, 4),
                             "w": round((cols[-1][1]-cols[0][0])/W, 4),
                             "h": round((rb-ra)/H, 4)},
             "fields": fields, "notes": {"batch": "", "qc": ""},
             "void": bool(s.get("作废")),
             # 作废的行**也要人看一眼**。
             #
             # 划线是手画的:歪、淡、有时只划半行,检测必然有错。而原来
             # 「作废」是**静默**的 —— 判成作废就不发钱,没人复核。
             # 检测误判一行,就是有人干了活、悄悄少拿一笔。
             #
             # 检测器再怎么调都有错的时候,不该让它一个人说了算。
             # 误判的代价于是从「少发一笔工钱」降成「多看一眼」。
             # (反过来漏判也一样:漏了就按有效行算钱,也要人看。)
             "needsReview": low or s.get("金额") is None or bool(s.get("作废")),
             "reviewFields": sorted(set(low)),
             "qty": s.get("数量"), "rate": s.get("单价"), "amount": s.get("金额"),
             "explain": explain(s.get("说明"), lang)}
        if "SIZE" in schema and rec.get("SIZE"): r["dimensions"] = rec["SIZE"]
        if "+" in rec.get("QTY", ""): r["qtyBreakdown"] = rec["QTY"].replace("+", " + ")
        flagged = flagged or bool(r["needsReview"])
        out_rows.append(r)
    return {"pageId": page_id, "workerId": worker_id, "workerName": worker_name,
            "notebookLabel": f"{worker_name} · {scanned_at[:10]}",
            "imageUrl": image_url,
            # 这页是哪本账(6=产品账,5=颜色账)。前端的列定义两本不一样,
            # 不告诉它用了哪本,它就只能一直按一本画 —— 产品账的页面上
            # 于是每行都挂着一个永远空着的 Colour 列。
            "schema": len(schema),
            "status": "flagged" if flagged else "approved",
            "scannedAt": scanned_at, "rows": out_rows,
            "total": settled["合计"], "autoPassed": settled["自动通过"],
            "needsReview": settled["需人工复核"],
            "unconfirmedRates": settled.get("单价待确认", []),
            "notice": settled.get("提醒")}
