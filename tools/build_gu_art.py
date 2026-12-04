#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把「立绘」资源文件夹里的蛊虫 PNG 规范化成 APK 可直接加载的 WebP + 索引。

用法：
    python3 tools/build_gu_art.py <立绘源目录> [输出art目录]

默认输出到 app/src/main/assets/art/。
只选取「第NN组/NNN_*.png」这类正式蛊虫图（一转 48 + 二转 104），
总览图、对照表、归档 zip、py 脚本一律不进 APK。
文件名改成纯 ASCII（gu_y1_001.webp / gu_y2_001.webp），避免中文路径在
WebView file:// 下出现编码差异；中文名与流派统一放进 gu_index.js。

该脚本是开发期工具，不在 APK 内，也不含任何网络访问。
"""
import csv
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("立绘")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("app/src/main/assets/art")
SIZE = int(os.environ.get("GU_ART_SIZE", "360"))
QUALITY = int(os.environ.get("GU_ART_QUALITY", "82"))

OUT.mkdir(parents=True, exist_ok=True)

# ---------- 1. 读二转 CSV（权威：序号 / 蛊名 / 流派 / 形态类别） ----------
meta2 = {}
for p in SRC.rglob("*.csv"):
    with p.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            num = (row.get("序号") or "").strip()
            if not num.isdigit():
                continue
            meta2[int(num)] = {
                "name": (row.get("蛊名") or "").strip(),
                "dao": (row.get("流派") or "").strip(),
                "shape": (row.get("形态类别") or "").strip(),
                "tpl": (row.get("模板") or "").strip(),
            }

# ---------- 2. 收集正式蛊虫 PNG ----------
pat = re.compile(r"^(\d{3})_(.+)\.png$", re.I)
found = []
for p in SRC.rglob("*.png"):
    m = pat.match(p.name)
    if not m:
        continue                              # 00_ 总览图 / 对照图一律跳过
    if not re.search(r"第\d+组", str(p.parent)):
        continue
    num = int(m.group(1))
    if num < 1 or num > 104:
        continue
    s = str(p)
    rank = 1 if "一转" in s else (2 if "二转" in s else 0)
    if rank == 0:
        continue
    stem = m.group(2)
    parts = stem.split("_")
    if len(parts) >= 2:
        dao, name = parts[0], "_".join(parts[1:])
    else:
        dao, name = "", parts[0]
    shape = ""
    if rank == 2 and num in meta2:
        name = meta2[num]["name"] or name
        dao = meta2[num]["dao"] or dao
        shape = meta2[num]["shape"]
    found.append({"num": num, "rank": rank, "name": name, "dao": dao,
                  "shape": shape, "src": p})

found.sort(key=lambda x: (x["rank"], x["num"]))
print("收集到正式蛊虫立绘：", len(found), "张（一转",
      sum(1 for x in found if x["rank"] == 1), "/ 二转",
      sum(1 for x in found if x["rank"] == 2), "）")

# ---------- 3. 转 WebP ----------
total = 0
items = []
for x in found:
    fid = "gu_y%d_%03d" % (x["rank"], x["num"])
    fn = fid + ".webp"
    dst = OUT / fn
    with Image.open(x["src"]) as im:
        im = im.convert("RGB")
        im.thumbnail((SIZE, SIZE), Image.LANCZOS)
        canvas = Image.new("RGB", (SIZE, SIZE), (16, 22, 26))
        canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
        canvas.save(dst, "WEBP", quality=QUALITY, method=6)
    sz = dst.stat().st_size
    total += sz
    items.append({
        "id": fid, "n": x["name"], "r": x["rank"],
        "dao": x["dao"], "shape": x["shape"], "f": fn,
    })
print("WebP 输出：%d 个，合计 %.2f MB，单张 %d×%d q=%d" %
      (len(items), total / 1024 / 1024, SIZE, SIZE, QUALITY))

# ---------- 4. 写索引 JS（不用 fetch/XHR，直接 <script> 引入） ----------
by_name = {}
for it in items:
    by_name.setdefault(it["n"], it)

index = {
    "version": "gu-art-1.0",
    "source": "lindebumianye/shiny-garbanzo · 立绘/",
    "size": SIZE,
    "format": "webp",
    "count": len(items),
    "items": items,
}
js = (
    "/* gu_index.js —— 蛊虫立绘索引（由 tools/build_gu_art.py 生成，勿手改）\n"
    "   纯数据模块：不含网络请求，路径全部为相对 art/，可整体回流到正式工程。 */\n"
    "(function(){\n"
    "  'use strict';\n"
    "  var IDX = " + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n"
    "  var MAP = {};\n"
    "  for (var i=0;i<IDX.items.length;i++){\n"
    "    var it=IDX.items[i]; if(!MAP[it.n]) MAP[it.n]=it;\n"
    "  }\n"
    "  window.GU_ART_INDEX = IDX;\n"
    "  window.GU_ART_LIST = function(){ return IDX.items.slice(); };\n"
    "  /* 按蛊名取立绘；找不到返回 null，调用方自行回退到占位块 */\n"
    "  window.GU_ART_LOOKUP = function(name){\n"
    "    if(!name) return null;\n"
    "    var it = MAP[String(name).trim()];\n"
    "    if(!it) return null;\n"
    "    return { id:it.id, name:it.n, rank:it.r, dao:it.dao, shape:it.shape,\n"
    "             file:it.f, url:(window.QM_ART?window.QM_ART.url(it.f):('art/'+it.f)) };\n"
    "  };\n"
    "})();\n"
)
(OUT / "gu_index.js").write_text(js, encoding="utf-8")
print("索引已写入：", OUT / "gu_index.js",
      "（%.1f KB，中文名 %d 个）" % (len(js.encode("utf-8")) / 1024, len(by_name)))

# ---------- 5. 自检：文件齐全且能被解码 ----------
bad = []
for it in items:
    p = OUT / it["f"]
    try:
        with Image.open(p) as im:
            assert im.format == "WEBP", im.format
            assert im.size == (SIZE, SIZE), im.size
    except Exception as e:
        bad.append((it["f"], str(e)))
print("解码自检：", "全部通过" if not bad else bad[:5])
if bad:
    sys.exit(1)
