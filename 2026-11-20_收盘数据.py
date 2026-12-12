#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-20 收盘：指数（东财日K，锁定 11-20 那一行）+ 富时A50（100.XIN9 日K）+ 26 只沪深300ETF f84 份额。

- 指数一律取 kline 中 date == DATE 的行，避免把 11-21（周六休市，但接口可能带其他日期）或盘中值混入
- 份额 f84 与上一快照逐只比对，全等则判定「未更新」，不当作 11-20 值
输出：_cache/index_2026-11-20_close.json
"""

import json
import os
import subprocess
import time
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
DATE = "2026-11-20"
PREV = "2026-11-19"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0&lmt={lmt}&end=20500101")
QUOTE = "https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f57,f58,f84,f86"
IDX = [("1.000001", "上证指数"), ("0.399001", "深证成指"), ("0.399006", "创业板指"),
       ("1.000688", "科创50"), ("1.000852", "中证1000"), ("1.000300", "沪深300"),
       ("0.899050", "北证50")]


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=5, referer="https://quote.eastmoney.com/"):
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: " + referer, url], capture_output=True)
        body = (p.stdout or b"").decode("utf-8", "replace").strip()
        if p.returncode == 0 and body.startswith("{"):
            return body
        last = p.returncode or body[:40]
        time.sleep(2.0 * (i + 1))
    print("  失败", url[:90], last)
    return None


def kline_row(secid_, date, lmt=6):
    """返回 (date, open, close, high, low, amount_yi)；严格匹配 date。"""
    txt = get(KLINE.format(secid=secid_, lmt=lmt))
    if not txt:
        return None
    try:
        kl = json.loads(txt)["data"]["klines"]
    except Exception:
        return None
    for ln in kl:
        f = ln.split(",")
        if f[0] != date:
            continue
        amt = float(f[6]) / 1e8 if len(f) > 6 and f[6] not in ("", "-") else None
        return {"date": f[0], "open": float(f[1]), "close": float(f[2]),
                "high": float(f[3]), "low": float(f[4]), "amt_yi": round(amt, 1) if amt else None}
    return None


def indices():
    rows, out = [], {}
    for sec, name in IDX:
        r = kline_row(sec, DATE)
        prev = None
        if r:
            p = kline_row(sec, None) if False else None
        rows.append((sec, name, r))
        time.sleep(0.5)
    # 前收：各指数在 DATE 前一行的收盘，直接从同批 klines 里取
    for sec, name, r in rows:
        info = {"price": None, "prev": None, "pct": None, "amt_yi": None, "time": DATE}
        if r:
            txt = get(KLINE.format(secid=sec, lmt=8))
            try:
                kl = [x.split(",") for x in json.loads(txt)["data"]["klines"]]
                dates = [x[0] for x in kl]
                i = dates.index(r["date"])
                if i > 0:
                    info["prev"] = float(kl[i - 1][2])
            except Exception:
                pass
            info["price"] = r["close"]
            info["amt_yi"] = r["amt_yi"]
            if info["prev"]:
                info["pct"] = round((r["close"] / info["prev"] - 1) * 100, 2)
        out[name] = info
    return out


def a50():
    r = kline_row("100.XIN9", DATE)
    if not r:
        return None
    txt = get(KLINE.format(secid="100.XIN9", lmt=8))
    prev = None
    try:
        kl = [x.split(",") for x in json.loads(txt)["data"]["klines"]]
        dates = [x[0] for x in kl]
        i = dates.index(r["date"])
        prev = float(kl[i - 1][2]) if i > 0 else None
    except Exception:
        pass
    return {"name": "富时中国A50", "close": r["close"], "prev": prev,
            "chg": round(r["close"] - prev, 2) if prev else None,
            "pct": round((r["close"] / prev - 1) * 100, 2) if prev else None,
            "time": r["date"]}


def main():
    prev = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV), encoding="utf-8"))
    codes = [[d[0], d[1], d[2]] for d in prev["share_detail"]]

    idx = indices()
    a = a50()
    print("指数日期锁定 %s | 上证 %s | A50 %s" % (DATE, idx["上证指数"], a), flush=True)

    detail, ok = [], 0
    for code, name, old in codes:
        txt = get(QUOTE.format(secid=secid(code)))
        val = None
        if txt:
            try:
                val = (json.loads(txt)["data"].get("f84") or 0) / 1e8
            except Exception:
                val = None
        if val:
            ok += 1
            detail.append([code, name, round(val, 2)])
        else:
            detail.append([code, name, None])
        time.sleep(0.6)

    total = round(sum(x[2] for x in detail if x[2]), 2)
    same = ok == prev["share_n"] and all(
        abs((x[2] or 0) - (y[2] or 0)) < 0.005 for x, y in zip(detail, prev["share_detail"]))
    out = {"snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "quote_time": DATE,
           "indices": idx, "a50": a,
           "share_sum": total, "share_n": ok, "share_unchanged": same,
           "share_detail": detail,
           "share_prev": {"date": (prev.get("share_prev") or {}).get("date") or PREV,
                          "share": prev["share_sum"], "n": prev["share_n"]}}
    p = os.path.join(RD, "_cache", "index_%s_close.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p)
    print("share_sum", total, "n", ok, "/", len(codes), "| 未更新" if same else "| 已更新",
          "| prev", out["share_prev"])
    for k in ("上证指数", "沪深300", "深证成指", "创业板指", "北证50"):
        print(k, idx[k])


if __name__ == "__main__":
    main()
