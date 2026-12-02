# -*- coding: utf-8 -*-
"""从真实页上切出带标签的字块。

标签来源:用户手打的标准答案 + 程序算出的格子位置。
格子里检测到 N 个字块、答案里有 N 个字 -> 从左到右一一对应。
**数量对不上就整格跳过** —— 宁可少拿,不能贴错。贴错标签比没数据糟得多
(这个项目已经吃过一次静默标签错位的亏)。
"""
import sys, cv2, numpy as np
from pathlib import Path
sys.path.insert(0,'/home/claude/truth'); sys.path.insert(0,'/home/claude/e2e')
sys.path.insert(0,'/home/claude/seg2')
from pages import pages
from pipeline import parse_page, framed, degrid, char_height, force_split
from recognise import prep
from grid import load, binar, skew, rot, vlines, table_box, strip_lines, solid_v
from cells import boxes as glyph_boxes, rows_of_page, chars_in, chars_from, pick_columns

OUT = Path("/home/claude/realcrops/data"); OUT.mkdir(exist_ok=True)

def geometry(path, schema):
    img = load(path); img = rot(img, skew(binar(img)))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bw = binar(img); H,W = bw.shape
    gray = degrid(gray, bw)
    xs0 = vlines(bw); b0 = table_box(bw, xs0); xs = solid_v(bw, xs0, b0[1], b0[3])
    box = table_box(bw, xs or xs0); wide = (0,box[1],W,box[3])
    clean, hys = strip_lines(bw, wide)
    bxs = glyph_boxes(clean, wide)
    rows,_ = rows_of_page(hys, bxs, wide)
    minh = char_height(bxs)*0.45
    cols,_ = pick_columns(xs, bxs, wide, len(schema))
    # 和 parse_page 一样:先滤掉只占一列的带子(脏点、线头),再去表头行
    if cols:
        rows = [r for r in rows
                if sum(1 for ca,cb in cols if chars_from(bxs,(ca,r[0],cb,r[1]),minh=minh)) >= 2] or rows
    if cols and len(rows) >= 4:
        cnt = [sum(len(chars_from(bxs,(ca,a,cb,b),minh=minh)) for ca,cb in cols)
               for a,b,_ in rows]
        med = float(np.median(cnt[1:]))
        if med > 0 and cnt[0] >= med*1.6: rows = rows[1:]
    return gray, clean, rows, cols, minh

def run():
    kept = skipped = 0
    by_char = {}
    for path, schema, truth in pages():
        tag = path.split('/')[-2] + "_" + path.split('/')[-1].split('.')[0]
        gray, clean, rows, cols, minh = geometry(path, schema)
        if not cols or len(rows) != len(truth):
            print(f"  跳过整页 {tag}: 行 {len(rows)}/{len(truth)}"); continue
        for k,(ra,rb,_) in enumerate(rows):
            for name,(ca,cb) in zip(schema, cols):
                if name in truth[k]["_跳过"]: continue
                exp = truth[k][name]
                if not exp: continue
                chs = force_split(clean, (ca,ra,cb,rb), len(exp), minh)
                if len(chs) != len(exp): skipped += 1; continue
                for ch, lab in zip(chs, exp):
                    x = prep(framed(gray, ch, mask=clean))
                    d = OUT / f"{ord(lab):05d}_{lab}"; d.mkdir(exist_ok=True)
                    cv2.imwrite(str(d / f"{tag}_r{k}_{name}_{kept}.png"),
                                (255 - x*255).astype(np.uint8))
                    by_char[lab] = by_char.get(lab,0)+1; kept += 1
    print(f"\n切出 {kept} 个带标签字块,跳过 {skipped} 个对不上的格子")
    print(f"覆盖 {len(by_char)} 类:")
    for c,n in sorted(by_char.items(), key=lambda t:-t[1]):
        print(f"   {c} {n}", end="  ")
    print()

if __name__ == "__main__": run()
