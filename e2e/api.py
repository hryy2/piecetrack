# -*- coding: utf-8 -*-
"""PieceTrack HTTP 服务。

设计上只有一条主张:**这个服务不假装自己什么都读得出来。**
一张照片进来,四种结局,前端要分别对待:

  retake      照片不够清楚 -> 让人重拍。在识别**之前**就判了(quality.py)
  ask_schema  哪本账拿不准 -> 问人,不猜
  failed      版式认得出但切不成表 -> 转人工
  ok          读出来了,**每一格都带置信度**,低的要人看过再放行

工钱永远按工价表(rates.csv)算,账上写的单价只拿来对账。
"""
import io, sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from paths import on_path; on_path()

import numpy as np, cv2
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import quality, pipeline as P, payroll, adapter
from rates import RATE, RATE_UNIT, STATUS, ITEMS, SIZE_OF, UNIT_OF, PRICES, load as reload_rates, unit_priced_items
from datetime import datetime
import uuid, pathlib, tempfile

STORE = pathlib.Path(tempfile.gettempdir()) / "piecetrack"; STORE.mkdir(parents=True, exist_ok=True)
from rates import PATH as PATH_NAME, IS_EXAMPLE

app = FastAPI(title="PieceTrack API", version="0.1")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])

MAX_BYTES = 20 * 1024 * 1024

def _decode(raw: bytes):
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "图片太大(上限 20MB)")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise HTTPException(400, "这不是一张能解码的图片")
    s = 1600 / max(im.shape[:2])          # 和通路同一个工作分辨率
    if s < 1: im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return im

@app.get("/health")
def health():
    # backend 要报出来:服务可以跑 onnxruntime(67MB)也可以回到 torch(1170MB),
    # 两条路的结果是逐格比对过的(pt/bin/verify_onnx.py),但**跑的是哪条不能靠猜** ——
    # 悄悄回到 torch 的机器会在小内存上被杀掉,而日志里什么都看不出来。
    return {"ok": True, "model": P.model_name("zh"),
            "backend": P.model("zh").backend,
            "rates": os.path.basename(PATH_NAME), "ratesAreExample": IS_EXAMPLE}

@app.get("/api/rates")
def get_rates():
    """工价表。前端可以显示「这几条还没经厂里确认」。"""
    rows = [{"品类": i, "键": "规格", "规格或单位": s, "单价": p,
             "已确认": STATUS.get((i, s), "guess") == "confirmed"}
            for (i, s), p in sorted(RATE.items())]
    rows += [{"品类": i, "键": "单位", "规格或单位": u, "单价": p,
              "已确认": STATUS.get((i, u), "guess") == "confirmed"}
             for (i, u), p in sorted(RATE_UNIT.items())]
    return {"工价表": rows,
            "未确认条数": sum(1 for r in rows if not r["已确认"]),
            "品类": ITEMS, "规格": SIZE_OF, "单位": UNIT_OF, "单价词表": PRICES}

@app.post("/api/rates/reload")
def rates_reload():
    """改完 rates.csv 不用重启服务。"""
    reload_rates()
    return get_rates()

@app.post("/api/read")
async def read(file: UploadFile = File(...), schema: str | None = None):
    t0 = time.time()
    img = _decode(await file.read())

    ok, q = quality.check(img)
    if not ok:
        return {"状态": "retake", "照片": q,
                "说明": "照片不够清楚,换一张。" + ";".join(q["建议"])}

    if schema:
        cols = [c.strip().upper() for c in schema.split(",")]
        sch, how = (cols, "调用方指定") if P.layout_name(cols) else (None, "指定的列名不认识")
    else:
        sch, how, hsc = P.detect_schema(None, img=img)
    if sch is None:
        return {"状态": "ask_schema", "照片": q, "说明": how,
                "可选": {k: v["cols"] for k, v in P.LAYOUTS.items()}}

    recs, err = P.parse_page(None, sch, img=img)
    if err:
        return {"状态": "failed", "照片": q, "版式": how, "说明": err}

    carry = [c for c in ("MONTH", "DAY", "ITEM") if c in sch]
    recs = P.fill_down(recs, carry)
    res = payroll.settle(recs, sch)

    out = []
    for r, rec in zip(res["记录"], recs):
        r = dict(r)
        r["置信度"] = {k: round(v, 3) for k, v in rec.get("_置信度", {}).items()}
        out.append(r)
    return {"状态": "ok", "照片": q, "版式": how, "列": sch,
            "记录": out,
            "合计": res["合计"], "共": res["共"],
            "需人工复核": res["需人工复核"], "自动通过": res["自动通过"],
            "单价待确认": res.get("单价待确认", []),
            "提醒": res.get("提醒"),
            "耗时秒": round(time.time() - t0, 2)}


# ---------- 前端 initialData.ts 那套形状 ----------

@app.get("/api/config")
def config(schema: str = "product", lang: str = "zh"):
    """前端启动时拿这个:字段定义 + 工价表 + 币种。
    **字段定义由后端生成**,两本账字段不同,写死在前端就得改代码。"""
    # 按**版式名**取,不按列数 —— 两本五列的账(颜色账、不写单价的产品账)
    # 列数相同,列数当键就分不开了。
    key = schema if schema in P.LAYOUTS else "product"
    return {"currency": {"code": "CNY", "symbol": "¥", "decimals": 2},
            "dateFormat": "DD/MM",
            "fieldDefinitions": adapter.field_defs(P.LAYOUTS[key]["cols"], lang),
            "layout": {"key": key, "label": P.layout_label(key, lang)},
            "rateTable": adapter.rate_table(lang),
            # 中文 → 显示名。前端改完一格要自己算出底下那行译文,
            # 否则「改了中文,英文不跟着变」(见 adapter.glossary)。
            "glossary": adapter.glossary(lang),
            "rateKeyNote": ("工价的键两本账不一样:产品账 = 品类 × 规格,"
                            "颜色账 = 单位。RateEntry.unit 槽位装的是"
                            "「第二计价键」,看 rateKeyName 字段"),
            "unconfirmedRates": sum(1 for r in adapter.rate_table() if not r["confirmed"])}

@app.get("/api/image/{img_id}")
def image(img_id: str):
    from fastapi.responses import FileResponse
    p = STORE / f"{img_id}.jpg"
    if not p.exists(): raise HTTPException(404, "图片不在了(服务重启会清空)")
    return FileResponse(p, media_type="image/jpeg")

@app.post("/api/scan")
async def scan(file: UploadFile = File(...), workerId: str = "w_unknown",
               workerName: str = "Worker ?", year: int = 0, periodMonth: int = 0,
               item: str = "", lang: str = "zh", schema: str | None = None):
    """上传一页 -> 前端的 ScannedPage。

    五种结局前端要分开处理,状态在顶层 `status`:
      retake / not_a_sheet / ask_schema / failed / ok
    其中四种是**拒绝给出数字**,不是出错 —— 读不准就不报数。
    `ok` 的时候 `page` 才有值。"""
    t0 = time.time()
    raw = await file.read()
    img = _decode(raw)
    year = year or datetime.now().year

    ok, q = quality.check(img)
    if not ok:
        return {"status": "retake", "photo": q,
                "message": "照片不够清楚,换一张。" + ";".join(q["建议"])}

    if schema:
        if schema not in P.LAYOUTS:
            return {"status": "failed", "photo": q,
                    "message": f"不认识的版式 {schema!r}"}
        sch, how = P.LAYOUTS[schema]["cols"], "调用方指定"
    else:
        sch, how, hsc = P.detect_schema(None, img=img)
    if sch is None:
        # 两种拒法,给的话不一样。
        # 「这不是模板纸」-> 别让人选版式:他拿着的是旧账本,选哪个都读不出来,
        # 该做的是先抄到模板纸上。「拿不准是哪本」-> 这个他答得上来。
        if hsc < P.HEADER_SHEET:
            return {"status": "not_a_sheet", "photo": q, "message": how}
        return {"status": "ask_schema", "photo": q, "message": how,
                # 给人看的是**账本的名字**,不是列数。拿着本子的人脑子里是
                # 「记颜色那本」「记防潮垫那本」,不是「五列还是六列」 ——
                # 让他数格子,是在让他替机器干活。
                "options": [{"key": k,
                             "label": P.layout_label(k, lang),
                             "note": v.get(f"{lang}_note", v.get("zh_note", "")),
                             "columns": v["cols"]}
                            for k, v in P.LAYOUTS.items()]}

    recs, err = P.parse_page(None, sch, img=img)
    if err:
        return {"status": "failed", "photo": q, "layout": how, "message": err}

    img_id = uuid.uuid4().hex[:12]
    cv2.imwrite(str(STORE / f"{img_id}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])

    carry = [c for c in ("MONTH", "DAY", "ITEM") if c in sch]
    recs = P.fill_down(recs, carry)
    # 颜色账的品类写在本子上、不在行里。只有一个品类按单位计价时,
    # 整本就是它,不用调用方填 —— 多于一个才需要问。
    if not item and "ITEM" not in sch:
        cand = unit_priced_items()
        if len(cand) == 1: item = cand[0]
    for r in recs: r["_页品类"] = item
    settled = payroll.settle(recs, sch)
    cols = recs[0]["_cols"] if recs else [(0,0)]
    shape = img.shape
    page_obj = adapter.page(
        recs, settled, sch, cols, None, shape,
        page_id="p_" + img_id[:6], worker_id=workerId, worker_name=workerName,
        image_url=f"/api/image/{img_id}",
        scanned_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        year=year, period_month=periodMonth or None, page_item=item, lang=lang)
    # ⚠️ 这里原来有**两个** "layout" 键,后一个把前一个静默覆盖了。
    # 丢掉的是 `how` —— 版式是怎么判出来的(表头读成了什么、吻合度多少)。
    # 算了一路,从来没到过调用方。Python 不会为重复的键出声,pyflakes 会。
    #
    # `columnsFrom` 是另一件事,也是 README 里说「退路触发时必须看得见」的
    # 那个信号本身:这一页的列是按**线**切的,还是竖线没找着、退回按**空白**切的。
    # 后者正是让三个毛病藏了几个月的那条退路。它一直算得出来,从来没报出去过。
    return {"status": "ok", "photo": q,
            "fieldDefinitions": adapter.field_defs(sch, lang),
            "layout": {"key": P.layout_name(sch),
                       "label": P.layout_label(P.layout_name(sch), lang),
                       "why": how,
                       "columnsFrom": (recs[0].get("_列来源") if recs else None)},
            "page": page_obj, "elapsedSec": round(time.time() - t0, 2)}
