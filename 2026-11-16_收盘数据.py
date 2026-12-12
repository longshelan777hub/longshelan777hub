#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-16 收盘：指数点位（取自当日宽度缓存）+ 26 只沪深300ETF 的 f84 份额快照。

输出：_cache/index_2026-11-16_close.json
"""

import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
DATE = "2026-11-16"
PREV = "2026-11-13"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
QUOTE = ("https://push2.eastmoney.com/api/qt/stock/get?secid={secid}"
         "&fields=f57,f58,f84,f116")


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=6):
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: https://quote.eastmoney.com/", url],
                           capture_output=True, text=True)
        body = (p.stdout or "").strip()
        if p.returncode == 0 and body.startswith("{"):
            return body
        last = p.returncode or body[:40]
        time.sleep(2.0 * (i + 1))
    print("  失败", url[:90], last)
    return None


def main():
    prev = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV), encoding="utf-8"))
    codes = [[d[0], d[1], d[2]] for d in prev["share_detail"]]
    width = json.load(open(os.path.join(RD, "_cache", "close_%s.json" % DATE), encoding="utf-8"))
    indices = {x["name"]: {"price": x["price"], "prev": x.get("prev_close"), "pct": x["pct"],
                           "amt_yi": x["amount_yi"], "time": ""} for x in width["indices"]}
    for nm, it in indices.items():
        if not it["prev"] and it["price"] and it["pct"] is not None:
            it["prev"] = round(it["price"] / (1 + it["pct"] / 100), 2)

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
