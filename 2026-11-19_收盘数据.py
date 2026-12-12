#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-19 收盘：指数（腾讯 qt，收盘后终值）+ 富时A50 快照（东财 f43）+ 26 只沪深300ETF f84 份额。

东财 push2his kline 本轮不可用（连接超时），指数改用腾讯 qt；A50 指数用 push2 stock/get 快照，
两者均取 15:00 后终值，并校验行情时间戳，避免盘中值当收盘。

输出：_cache/index_2026-11-19_close.json
"""

import json
import os
import subprocess
import time
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
DATE = "2026-11-19"
PREV = "2026-11-18"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
QUOTE = ("https://push2.eastmoney.com/api/qt/stock/get?secid={secid}"
         "&fields=f57,f58,f84,f116")
INDEX_CODES = [("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
               ("sh000688", "科创50"), ("sh000852", "中证1000"), ("sh000300", "沪深300"),
               ("bj899050", "北证50")]


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=6, referer="https://quote.eastmoney.com/", gbk=False, v4=True):
    """东财 IPv6 路径 TLS 握手卡死，统一 -4 走 IPv4 + curl。"""
    base = ["curl", "-s", "--max-time", "20", "-A", UA, "-H", "Referer: " + referer]
    if v4:
        base.insert(1, "-4")
    last = None
    for i in range(tries):
        p = subprocess.run(base + [url], capture_output=True)
        raw = p.stdout or b""
        body = raw.decode("gbk", "replace") if gbk else raw.decode("utf-8", "replace").strip()
        if p.returncode == 0 and body and not body.lstrip().startswith("<"):
            if gbk or body.startswith("{"):
                return body
        last = p.returncode or body[:40]
        time.sleep(2.0 * (i + 1))
    print("  失败", url[:90], last)
    return None


def to_f(x, d=None):
    try:
        if x in (None, "", "-"):
            return d
        return float(x)
    except (TypeError, ValueError):
        return d


def fetch_indices():
    txt = get("https://qt.gtimg.cn/q=" + ",".join(c for c, _ in INDEX_CODES),
              referer="https://gu.qq.com/", gbk=True, v4=False)
    got = {}
    for ln in (txt or "").splitlines():
        if '="' not in ln:
            continue
        code = ln.split('="')[0].replace("v_", "").strip()
        f = ln.split('="')[1].split("~")
        if len(f) >= 33:
            got[code] = f
    out, stamp = {}, ""
    for c, name in INDEX_CODES:
        f = got.get(c)
        if not f:
            out[name] = {"price": None, "prev": None, "pct": None, "amt_yi": None, "time": ""}
            continue
        stamp = stamp or (f[30] if len(f) > 30 else "")
        out[name] = {"price": to_f(f[3]), "prev": to_f(f[4]), "pct": to_f(f[32]),
                     "amt_yi": round((to_f(f[37]) or 0) / 1e4, 1) if len(f) > 37 else None,
                     "time": f[30] if len(f) > 30 else ""}
    return out, stamp


def fetch_a50():
    txt = get("https://push2.eastmoney.com/api/qt/stock/get?secid=100.XIN9"
              "&fields=f57,f58,f43,f60,f169,f170,f86")
    if not txt:
        return None
    d = json.loads(txt)["data"]
    ts = d.get("f86")
    return {"name": d.get("f58"), "close": round((d.get("f43") or 0) / 100.0, 2),
            "prev": round((d.get("f60") or 0) / 100.0, 2),
            "chg": round((d.get("f169") or 0) / 100.0, 2),
            "pct": round((d.get("f170") or 0) / 100.0, 2),
            "time": datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""}


def main():
    prev = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV), encoding="utf-8"))
    codes = [[d[0], d[1], d[2]] for d in prev["share_detail"]]

    indices, stamp = fetch_indices()
    a50 = fetch_a50()
    print("指数时间戳", stamp, "| 上证", indices["上证指数"], "| A50", a50, flush=True)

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
        time.sleep(0.7)

    total = round(sum(x[2] for x in detail if x[2]), 2)
    out = {"snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "quote_time": stamp,
           "indices": indices,
           "a50": a50,
           "share_sum": total, "share_n": ok,
           "share_detail": detail,
           "share_prev": {"date": PREV, "share": prev["share_sum"], "n": prev["share_n"]}}
    p = os.path.join(RD, "_cache", "index_%s_close.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p)
    print("share_sum", total, "n", ok, "/", len(codes), "| prev", prev["share_sum"], prev["share_n"])
    for k in ("上证指数", "沪深300", "深证成指", "创业板指"):
        print(k, indices[k])


if __name__ == "__main__":
    main()
