#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-20：在 11-18 的 A50 缓存基础上增量补当日值（东财限流，避免全历史重拉）。

- 指数：东财 100.XIN9 日线，取 11-17 之后新增的交易日（应仅 11-18）
- 成分股：50 只 fflow 只取最近 3 天（lmt=3），挑 2026-11-19 主力净额
- ETF：512550 / 512150 的资金流（lmt=3）+ f84 份额
失败股票二次慢速重试；仍失败则计入 n<50 并在输出里标记。

输出：_cache/a50_flow_2026-11-19.json
"""

import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE, PREV = "2026-11-20", "2026-11-19"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
TRACE = []


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=3, pause=1.2):
    """东财对 python urllib 的 TLS 指纹返回 502，curl 正常 → 统一走 curl。"""
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: https://quote.eastmoney.com/", url],
                           capture_output=True, text=True)
        body = (p.stdout or "").strip()
        if p.returncode == 0 and body.startswith("{"):
            return body
        last = p.returncode or body[:40]
        time.sleep(pause * (i + 1))
    print("  失败", url[:80], last, flush=True)
    return None


def flow_latest(code, n=3):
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


def index_new(last_date):
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=100.XIN9"
         "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
         "&klt=101&fqt=0&end=20500101&lmt=30")
    txt = get(u)
    if not txt:
        # push2his kline 当前不可用：用快照 f43（单位 0.01）/ f60 昨收补当日收盘
        q = get("https://push2.eastmoney.com/api/qt/stock/get?secid=100.XIN9"
                "&fields=f57,f58,f43,f60,f86")
        if not q:
            return None, []
        dq = json.loads(q)["data"]
        return dq.get("f58"), [{"date": DATE, "close": round((dq.get("f43") or 0) / 100.0, 2)}]
    d = json.loads(txt)["data"]
    rows = []
    for ln in d["klines"]:
        f = ln.split(",")
        if f[0] > last_date and f[0] >= "2024-07-01":
            rows.append({"date": f[0], "close": float(f[2])})
    return d["name"], rows


def shares(code):
    u = ("https://push2.eastmoney.com/api/qt/stock/get?secid=%s&fields=f57,f58,f84" % secid(code))
    txt = get(u)
    if not txt:
        return None
    try:
        v = (json.loads(txt)["data"].get("f84") or 0) / 1e8
    except Exception:
        return None
    return round(v, 4) if v else None


def main():
    base = json.load(open(os.path.join(CACHE, "a50_flow_%s.json" % PREV), encoding="utf-8"))
    t0 = datetime.now()

    name, new_idx = index_new(base["index"][-1]["date"])
    print("指数 %s 新增 %s" % (name or "?", new_idx), flush=True)

    todo = [(c["code"], c["name"]) for c in base["constituents"]]
    today, missing = {}, []
    for i, (code, nm) in enumerate(todo, 1):
        m = flow_latest(code)
        if DATE in m:
            today[code] = m[DATE]
        else:
            missing.append((code, nm))
        if i % 10 == 0:
            print("  进度 %d/%d 失败 %d" % (i, len(todo), len(missing)), flush=True)
        time.sleep(1.2)

    if missing:
        print("  二次慢速重试 %d 只" % len(missing), flush=True)
        time.sleep(8)
        still = []
        for code, nm in missing:
            m = flow_latest(code, n=5)
            if DATE in m:
                today[code] = m[DATE]
            else:
                still.append((code, nm))
            time.sleep(2.5)
        missing = still
    print("  当日有效成分股 %d/50，仍缺 %d" % (len(today), len(missing)), flush=True)

    sum_yi = round(sum(today.values()) / 1e8, 2)
    rows = base["flow"] + [{"date": DATE, "sum_yi": sum_yi, "n": len(today)}]

    detail = []
    for c in base["constituents"]:
        v = today.get(c["code"])
        detail.append({"code": c["code"], "name": c["name"], "days": c.get("days"),
                       "today_yi": round(v / 1e8, 2) if v is not None else None})

    etf = {}
    for code, nm in (("512550", "富时A50ETF嘉实"), ("512150", "富时A50ETF汇安")):
        m = flow_latest(code, n=5)
        etf[code] = {"name": nm,
                     "today_yi": round(m.get(DATE, 0.0) / 1e8, 4) if m else None,
                     "today_wan": round(m.get(DATE, 0.0) / 1e4, 2) if m else None,
                     "days": len(m), "shares": shares(code)}
        time.sleep(1.5)

    out = {"snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "index_name": name or base["index_name"],
           "index": base["index"] + new_idx,
           "flow": rows,
           "flow_source": base["flow_source"],
           "constituents": detail,
           "etf_flow": etf,
           "missing": [{"code": c, "name": n} for c, n in missing],
           "elapsed_s": round((datetime.now() - t0).total_seconds(), 1)}
    p = os.path.join(CACHE, "a50_flow_%s.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p, flush=True)
    print("今日主力合计 %+.2f 亿（n=%d）｜ 指数 %+.2f%%" % (
        sum_yi, len(today),
        (new_idx[-1]["close"] / base["index"][-1]["close"] - 1) * 100 if new_idx else 0), flush=True)
    print("etf", etf, flush=True)
    top = sorted([d for d in detail if d["today_yi"] is not None], key=lambda x: -x["today_yi"])
    print("流入前5", [(d["name"], d["today_yi"]) for d in top[:5]], flush=True)
    print("流出前5", [(d["name"], d["today_yi"]) for d in top[-5:]], flush=True)


if __name__ == "__main__":
    main()
