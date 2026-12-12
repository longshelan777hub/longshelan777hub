#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-18 收盘：指数点位（腾讯 qt.gtimg.cn）+ 26 只沪深300ETF 的 f84 份额快照。

当日无宽度缓存（close_2026-11-18.json），指数改由腾讯直接取，字段口径与宽度脚本一致：
  f3 现价、f4 昨收、f32 涨跌幅(%)、f37 成交额(万元)÷1e4=亿元

输出：_cache/index_2026-11-18_close.json
"""

import json
import os
import subprocess
import time
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
DATE = "2026-11-18"
PREV = "2026-11-17"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
QUOTE = ("https://push2.eastmoney.com/api/qt/stock/get?secid={secid}"
         "&fields=f57,f58,f84,f116")
INDEX_CODES = [("1.000001", "上证指数"), ("0.399001", "深证成指"), ("0.399006", "创业板指"),
               ("1.000688", "科创50"), ("1.000852", "中证1000"), ("1.000300", "沪深300"),
               ("0.899050", "北证50")]


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=6, referer="https://quote.eastmoney.com/", gbk=False):
    """东财对 python urllib 的 TLS 指纹返回 502，统一走 curl。"""
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: " + referer, url],
                           capture_output=True)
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
    """腾讯 qt 是实时快照（11-19 盘中），改取东财日K，锁定 DATE 当日收盘与成交额。"""
    out = {}
    for sec, name in INDEX_CODES:
        u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
             "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0"
             "&end=20500101&lmt=8" % sec)
        txt = get(u)
        rows = []
        if txt:
            try:
                rows = [ln.split(",") for ln in (json.loads(txt)["data"].get("klines") or [])]
            except Exception:
                rows = []
        hit = next((i for i, r in enumerate(rows) if r[0] == DATE), None)
        if hit is None:
            out[name] = {"price": None, "prev": None, "pct": None, "amt_yi": None, "time": ""}
        else:
            r = rows[hit]
            price = to_f(r[2])
            prev = to_f(rows[hit - 1][2]) if hit else None
            out[name] = {"price": price, "prev": prev,
                         "pct": round((price / prev - 1) * 100, 2) if price and prev else None,
                         "amt_yi": round((to_f(r[6]) or 0) / 1e8, 1),
                         "time": DATE}
        time.sleep(0.5)
    return out


def main():
    prev = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV), encoding="utf-8"))
    codes = [[d[0], d[1], d[2]] for d in prev["share_detail"]]
    indices = fetch_indices()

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
           "indices": indices, "share_sum": total, "share_n": ok,
           "share_detail": detail,
           "share_prev": {"date": prev.get("snapshot_at", "")[:10] or PREV,
                          "share": prev["share_sum"], "n": prev["share_n"]}}
    p = os.path.join(RD, "_cache", "index_%s_close.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p)
    print("share_sum", total, "n", ok, "/", len(codes))
    print("prev", out["share_prev"])
    for k in ("上证指数", "沪深300", "深证成指", "创业板指"):
        print(k, indices[k])


if __name__ == "__main__":
    main()
