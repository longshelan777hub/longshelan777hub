#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-18 二次补漏：只重试 3 只成分股 + 512150 资金流（东财空响应 52）。"""
import importlib.util
import json
import os
import time

RD = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("patch", os.path.join(RD, "2026-11-18_补漏.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
DATE = m.DATE
p = os.path.join(RD, "_cache", "a50_flow_%s.json" % DATE)
a = json.load(open(p, encoding="utf-8"))

for code in ["601658", "000651", "688235"]:
    det = next(x for x in a["constituents"] if x["code"] == code)
    for attempt in range(3):
        v = m.get("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=8&klt=101"
                  "&secid=%s&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56" % m.secid(code),
                  tries=3, pause=4.0)
        if v:
            try:
                kl = json.loads(v)["data"].get("klines") or []
                hit = [ln for ln in kl if ln.startswith(DATE)]
                if hit:
                    det["today_yi"] = round(float(hit[0].split(",")[1]) / 1e8, 2)
                    break
            except Exception:
                pass
        time.sleep(9)
    print(code, det["name"], det["today_yi"], flush=True)

cur = a["etf_flow"].get("512150") or {}
for attempt in range(3):
    v = m.flow_latest("512150", n=8)
    if DATE in v:
        cur.update({"name": "富时A50ETF汇安", "today_yi": round(v[DATE] / 1e8, 4),
                    "today_wan": round(v[DATE] / 1e4, 2), "days": len(v)})
        cur.setdefault("shares", 0.2107)
        break
    time.sleep(9)
a["etf_flow"]["512150"] = cur
print("512150", cur, flush=True)

a["missing"] = [x for x in a["missing"]
                if next(y for y in a["constituents"] if y["code"] == x["code"])["today_yi"] is None]
valid = [x for x in a["constituents"] if x["today_yi"] is not None]
sum_yi = round(sum(x["today_yi"] for x in valid), 2)
a["flow"] = [r for r in a["flow"] if r["date"] != DATE] + [
    {"date": DATE, "sum_yi": sum_yi, "n": len(valid)}]
a["flow"].sort(key=lambda r: r["date"])
json.dump(a, open(p, "w", encoding="utf-8"), ensure_ascii=False)
print("合计 %+.2f 亿 n=%d 缺 %d" % (sum_yi, len(valid), len(a["missing"])), flush=True)
