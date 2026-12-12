#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-18 补漏：修正指数收盘口径 + 补齐 A50 缺失成分股与 512550 资金流/份额。

1) index_2026-11-18_close.json：腾讯实时快照误取 11-19 盘中，改东财日K锁定 11-18 收盘与成交额；
   份额沿用 26/26 成功那次的 f84 结果，不重拉。
2) a50_flow_2026-11-18.json：剔除误写入的 11-19 盘中行；重试 9 只缺失成分股与 512550，
   重算当日合计与 n。
"""

import json
import os
import subprocess
import time
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-18"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
INDEX_CODES = [("1.000001", "上证指数"), ("0.399001", "深证成指"), ("0.399006", "创业板指"),
               ("1.000688", "科创50"), ("1.000852", "中证1000"), ("1.000300", "沪深300"),
               ("0.899050", "北证50")]


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def to_f(x, d=None):
    try:
        if x in (None, "", "-"):
            return d
        return float(x)
    except (TypeError, ValueError):
        return d


def get(url, tries=5, pause=3.0):
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: https://quote.eastmoney.com/", url],
                           capture_output=True, text=True)
        body = (p.stdout or "").strip()
        if p.returncode == 0 and body.startswith("{"):
            return body
        last = p.returncode or body[:40]
        time.sleep(pause * (i + 1))
    print("  失败", url[:80], last, flush=True)
    return None


def fix_indices():
    p = os.path.join(CACHE, "index_%s_close.json" % DATE)
    d = json.load(open(p, encoding="utf-8"))
    for sec, name in INDEX_CODES:
        txt = get("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
                  "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0"
                  "&end=20500101&lmt=8" % sec)
        rows = []
        if txt:
            try:
                rows = [ln.split(",") for ln in (json.loads(txt)["data"].get("klines") or [])]
            except Exception:
                pass
        hit = next((i for i, r in enumerate(rows) if r[0] == DATE), None)
        if hit is None:
            print("  指数缺失", name, flush=True)
            continue
        price = to_f(rows[hit][2])
        prev = to_f(rows[hit - 1][2]) if hit else None
        d["indices"][name] = {"price": price, "prev": prev,
                              "pct": round((price / prev - 1) * 100, 2) if price and prev else None,
                              "amt_yi": round((to_f(rows[hit][6]) or 0) / 1e8, 1), "time": DATE}
        time.sleep(0.6)
    d["index_source"] = "东财日K（push2his kline，11-18 收盘行）"
    d["index_fetched_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print("指数", {k: (v["price"], v["pct"]) for k, v in d["indices"].items()}, flush=True)


def flow_latest(code, n=6):
    u = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=%d&klt=101"
         "&secid=%s&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56" % (n, secid(code)))
    txt = get(u)
    if not txt:
        return {}
    try:
        dd = json.loads(txt).get("data") or {}
    except Exception:
        return {}
    return {f[0]: float(f[1]) for f in (ln.split(",") for ln in (dd.get("klines") or []))}


def fix_a50():
    p = os.path.join(CACHE, "a50_flow_%s.json" % DATE)
    a = json.load(open(p, encoding="utf-8"))
    base = json.load(open(os.path.join(CACHE, "a50_flow_2026-11-17.json"), encoding="utf-8"))

    # 1) 指数：只保留 <= DATE 的行（原脚本把 11-19 盘中行也写进来了）
    a["index"] = base["index"] + [r for r in a["index"] if base["index"][-1]["date"] < r["date"] <= DATE]

    # 2) 成分股补漏
    miss = a["missing"]
    got = 0
    for i, m in enumerate(miss, 1):
        det = next(x for x in a["constituents"] if x["code"] == m["code"])
        v = flow_latest(m["code"])
        if DATE in v:
            det["today_yi"] = round(v[DATE] / 1e8, 2)
            got += 1
        else:
            print("  仍缺 %s %s" % (m["code"], m["name"]), flush=True)
        if i % 3 == 0:
            print("  补漏 %d/%d" % (i, len(miss)), flush=True)
        time.sleep(3.0)
    a["missing"] = [m for m in miss
                    if next(x for x in a["constituents"] if x["code"] == m["code"])["today_yi"] is None]
    valid = [x for x in a["constituents"] if x["today_yi"] is not None]
    sum_yi = round(sum(x["today_yi"] for x in valid), 2)
    a["flow"] = [r for r in a["flow"] if r["date"] != DATE] + [
        {"date": DATE, "sum_yi": sum_yi, "n": len(valid)}]
    a["flow"].sort(key=lambda r: r["date"])

    # 3) 512550 资金流与份额
    for code, nm in (("512550", "富时A50ETF嘉实"), ("512150", "富时A50ETF汇安")):
        cur = a["etf_flow"].get(code) or {}
        if cur.get("today_yi") is None:
            v = flow_latest(code, n=6)
            cur.update({"name": nm,
                        "today_yi": round(v[DATE] / 1e8, 4) if DATE in v else None,
                        "today_wan": round(v[DATE] / 1e4, 2) if DATE in v else None,
                        "days": len(v)})
        if not cur.get("shares"):
            t = get("https://push2.eastmoney.com/api/qt/stock/get?secid=%s&fields=f57,f58,f84" % secid(code))
            if t:
                try:
                    cur["shares"] = round((json.loads(t)["data"].get("f84") or 0) / 1e8, 4) or None
                except Exception:
                    pass
        a["etf_flow"][code] = cur
        time.sleep(1.5)

    a["patched_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    a["elapsed_note"] = "首轮 41/50（东财空响应），本轮补齐 %d 只" % got
    json.dump(a, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print("A50 指数", a["index"][-1], flush=True)
    print("主力合计 %+.2f 亿（n=%d）｜仍缺 %d" % (sum_yi, len(valid), len(a["missing"])), flush=True)
    print("etf", a["etf_flow"], flush=True)


if __name__ == "__main__":
    fix_indices()
    time.sleep(3)
    fix_a50()
