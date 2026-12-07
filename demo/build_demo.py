# -*- coding: utf-8 -*-
"""生成演示站的数据 —— **用真流水线跑,不手写**。

演示站是静态的:没有后端,也就没有冷启动和崩在面试中途的风险。
但页面上的每一个字、每一个标记、每一笔钱,都是 `pipeline.parse_page`
真跑出来的,只是提前跑好存成了文件。**没有一处是编的。**

两条硬规矩:

1. **强制用示例工价表。** 屏幕上的金额因此是示例金额。
   不这么做的话,演示站等于把厂里的工价表公开了。
2. **只放没有单价列的页。** 产品账(6 列)那本,纸上第六列写的就是真单价 ——
   **把那种照片贴到公网,等于把工价表发出去**,和第 1 条是同一件事,
   而且光靠换工价表挡不住,因为泄露在照片本身。
   颜色账(5 列:月 日 数量 单位 颜色)整本不写价,所以可以放。

选页也有讲究:两张「没标记的格子全对」的,外加**一张漏了错的**。
第三张不是凑数:它那 15 个过了门槛的格子里错了 4 个,**而且拍照质量
门槛也没拦住它**(清晰度正常,只是字难认)。演示里把它摆出来,讲的是
**这里没有零错误的门槛,所以最后仍然要人签字**。这比三张漂亮结果有用。

(插一句来历:第一版以为这页被质量门槛拦下了 —— 那是**尺度造成的假象**。
 `quality.check` 当时量的是上传的原图,而门槛是在缩放后的图上标的,
 同一张纸差 5 倍。修在 e2e/quality.py。)

用法:
    python demo/build_demo.py /path/to/photos
输出:
    web/public/demo/*.jpg        缩过的页面照片
    web/src/mock/demoPages.ts    识别结果,前端直接 import
"""
import sys, os, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
os.environ.setdefault("RATES_CSV", str(ROOT / "e2e" / "rates.example.csv"))
sys.path[:0] = [str(ROOT / "e2e"), str(ROOT / "seg2"), str(ROOT)]

import cv2                                   # noqa: E402
import pipeline as P, payroll, adapter, quality   # noqa: E402
from grid import load as _load                    # noqa: E402
from rates import IS_EXAMPLE, unit_priced_items   # noqa: E402

# (源文件, 演示上的名字, 工人 id, 工人名, 拍摄时间, 这一页想说明什么)
# 三页纸上写的都是 3 月 —— 周期要对上,否则跨年规则会把月份推到去年。
PERIOD_YEAR, PERIOD_MONTH = 2026, 3
PAGES = [
    ("real2/4.jpg", "page1.jpg", "w_a", "Worker A", "2026-03-31 09:14",
     "A colour ledger read end to end. 15 fields cleared the review bar and all "
     "15 are correct; 20 are flagged for a second look."),
    ("real3/1.jpg", "page2.jpg", "w_b", "Worker B", "2026-03-31 09:21",
     "Same again on another hand: 17 fields cleared, all 17 correct."),
    ("real2/2.jpg", "page3.jpg", "w_c", "Worker C", "2026-03-31 09:33",
     "The honest one: this is the page where wrong readings get past the confidence "
     "bar. 4 of the 15 fields that cleared it are wrong, and the photo-quality check "
     "does not catch it either — it is sharp enough, just hard. No threshold here is "
     "error-free, which is why a person still signs the page off."),
]
LONG_SIDE = 1400          # 演示图缩到这个长边,够看清字又不至于几 MB


def build(src_dir: pathlib.Path) -> None:
    if not IS_EXAMPLE:
        sys.exit("拒绝:没有走示例工价表。演示站的金额必须是示例金额。\n"
                 "把 RATES_CSV 指到 e2e/rates.example.csv 再跑。")
    out_img = ROOT / "web" / "public" / "demo"
    out_img.mkdir(parents=True, exist_ok=True)
    pages, schemas, item = [], [], unit_priced_items()[0]

    for i, (rel, name, wid, worker, when, blurb) in enumerate(PAGES, 1):
        f = src_dir / rel
        if not f.exists():
            sys.exit(f"找不到 {f}")
        # **必须用 grid.load**,不能用 cv2.imread:load 会把长边缩到 1600,
        # 而行列坐标是在缩完之后的图上算的。拿原图尺寸去归一化,
        # 画出来的框会全挤在左上角 —— 第一版就是这么错的。
        img = _load(str(f))
        ok, q = quality.check(img)

        sc, key, _cells = P.read_header(str(f), img=img)
        if not key:
            sys.exit(f"{rel}: 认不出版式")
        schema = P.LAYOUTS[key]["cols"]
        schemas.append(schema)
        if "PRICE" in schema:
            # 见文件开头第 2 条。这一条不是建议,是闸门。
            sys.exit(f"拒绝 {rel}:这是有单价列的产品账,照片本身就带着真工价。")

        recs, err = P.parse_page(str(f), schema, img=img)
        if err:
            sys.exit(f"{rel}: {err}")
        recs = P.fill_down(recs, [k for k in ("MONTH", "DAY", "ITEM") if k in schema])
        for r in recs:
            r["_页品类"] = item
        settled = payroll.settle(recs, schema)

        h, w = img.shape[:2]
        s = LONG_SIDE / max(h, w)
        if s < 1:
            img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out_img / name), img, [cv2.IMWRITE_JPEG_QUALITY, 82])

        page = adapter.page(
            recs, settled, schema, recs[0]["_cols"], None, (h, w, 3),
            page_id=f"p_demo{i}", worker_id=wid, worker_name=worker,
            image_url=f"/demo/{name}", scanned_at=when,
            year=PERIOD_YEAR, period_month=PERIOD_MONTH, page_item=item, lang="en")
        page["demoBlurb"] = blurb
        page["demoQuality"] = {"passed": bool(ok), **{k: v for k, v in q.items()}}
        page["demoLayout"] = {"key": key, "headerScore": round(sc, 3)}
        pages.append(page)
        flagged = sum(len(r.get("reviewFields") or []) for r in page["rows"])
        print(f"  {name}  {key}  {len(page['rows'])} 行, 标记 {flagged} 格, "
              f"质量门槛 {'通过' if ok else '拦下'}")

    # 工价表和词汇表也一起写出去。
    #
    # 演示站是静态的,没有后端可问,所以这两样平常由 `/api/config` 发的东西
    # 在那儿是空的。空着会出事:页面数据里的键是**中文**(账上原本写的),
    # 而界面自带的示例工价表只有英文名 —— 人在演示站上改一格,立刻变成
    # 「查不到工价」。词汇表空着,底下那行英文小字也会消失。
    # 这里写出去的是**示例**工价表(上面的闸门已经确认过),不是厂里的真价。
    rate_table = adapter.rate_table("en")
    glossary = adapter.glossary("en")
    # 字段定义也一起写出去。前端原来自带一份**手打的**颜色下拉表,
    # 平常被服务端这份覆盖掉,所以两边不一致看不出来 —— 改「蓝」的译名时
    # 差点漏掉它,改「米」「咖」时又得再同步一次。同一份事实两个出处,
    # 正是教训六。演示站带上真的这份之后,前端那张手打表就删了。
    if len({tuple(s) for s in schemas}) != 1:
        # 三页版式不同就只能按页发字段定义,现在的前端是全局一份。
        sys.exit("演示页版式不一致,字段定义不能只发一份")
    field_defs = adapter.field_defs(schemas[0], "en")

    ts = ROOT / "web" / "src" / "mock" / "demoPages.ts"
    ts.write_text(
        "// 自动生成,不要手改 —— 改了就不再是流水线真跑出来的结果。\n"
        "//   python demo/build_demo.py <照片目录>\n"
        "// 金额按示例工价表(e2e/rates.example.csv)算,不是厂里的真价。\n"
        "import { FieldDefinition, Glossary, RateEntry, ScannedPage } from '../types';\n\n"
        "export const demoScannedPages: ScannedPage[] =\n"
        + json.dumps(pages, ensure_ascii=False, indent=2) + " as unknown as ScannedPage[];\n\n"
        "/** 演示站没有后端,这两样平常由 /api/config 发来。 */\n"
        "export const demoRateTable: RateEntry[] =\n"
        + json.dumps(rate_table, ensure_ascii=False, indent=2) + " as unknown as RateEntry[];\n\n"
        "export const demoGlossary: Glossary =\n"
        + json.dumps(glossary, ensure_ascii=False, indent=2) + ";\n\n"
        "export const demoFieldDefs: FieldDefinition[] =\n"
        + json.dumps(field_defs, ensure_ascii=False, indent=2) + " as unknown as FieldDefinition[];\n",
        encoding="utf-8")
    print(f"\n写出 {ts.relative_to(ROOT)} 和 {len(PAGES)} 张图到 web/public/demo/")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(pathlib.Path(sys.argv[1]))
