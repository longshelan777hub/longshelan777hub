#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-18 收盘全A历史快照重建（新浪实时快照只给当日盘中，11-19 取数会串日）。

主源：同花顺 v6 日K（/02/ = 后复权，日均涨跌幅与真实涨跌幅等价；字段含成交量、成交额），
逐只取最近 140 日，锁定 2026-11-18 与前一行算涨跌幅。
兜底：东财 push2his kline（fqt=1），仅对同花顺失败的标补抓。

样本：11-17 的 5579 只代码全集。
输出：_cache/close_snapshot_2026-11-18.json（rows 结构与新浪快照一致）
"""

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-18"
PREV = "2026-11-17"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
D8 = DATE.replace("-", "")


def secid(c):
    return ("1." if c.startswith(("5", "6")) else "0.") + c


def to_f(x, d=None):
    try:
        if x in (None, "", "-"):
            return d
        return float(x)
    except (TypeError, ValueError):
        return d


def curl(url, referer, timeout="12"):
    p = subprocess.run(["curl", "-s", "--max-time", timeout, "-A", UA,
                        "-H", "Referer: " + referer, url], capture_output=True)
    return p.stdout or b""


def ths_kline(code):
    u = "http://d.10jqka.com.cn/v6/line/hs_%s/02/last.js" % code
    for i in range(2):
        txt = curl(u, "http://stockpage.10jqka.com.cn/").decode("utf-8", "replace")
        if "(" in txt and ")" in txt:
            try:
                data = json.loads(txt[txt.index("(") + 1:txt.rindex(")")])["data"].split(";")
            except Exception:
                data = []
            rows = [ln.split(",") for ln in data if ln.startswith("2026")]
            for j, r in enumerate(rows):
                if r[0] == D8 and j > 0:
                    close, pc = to_f(r[4]), to_f(rows[j - 1][4])
                    if close and pc:
                        return {"price": close, "pct": round((close / pc - 1) * 100, 3),
                                "vol": to_f(r[5]) or 0.0, "amt": to_f(r[6]) or 0.0, "src": "ths"}
        time.sleep(0.4 * (i + 1))
    return None


def em_kline(code):
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
         "&fields1=f1,f2&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=1"
         "&lmt=5&end=20500101" % secid(code))
    txt = curl(u, "https://quote.eastmoney.com/").decode("utf-8", "replace").strip()
    if txt.startswith("{"):
        try:
            rows = [ln.split(",") for ln in json.loads(txt)["data"]["klines"]]
        except Exception:
            rows = []
        for j, r in enumerate(rows):
            if r[0] == DATE and j > 0:
                close, pc = to_f(r[2]), to_f(rows[j - 1][2])
                if close and pc:
                    return {"price": close, "pct": round((close / pc - 1) * 100, 3),
                            "vol": to_f(r[5]) or 0.0, "amt": to_f(r[6]) or 0.0, "src": "em"}
    return None


def job(row):
    code, name = row["code"], row.get("name") or ""
    g = ths_kline(code)
    if g is None:
        g = em_kline(code)
    if g is None:
        return {"code": code, "name": name, "price": 0.0, "pct": None,
                "vol": 0.0, "amt": 0.0, "src": "miss"}
    g.update({"code": code, "name": name})
    return g


def main():
    prev = json.load(open(os.path.join(CACHE, "sina_snapshot_%s_close.json" % PREV), encoding="utf-8"))
    uni = [{"code": r["code"], "name": r["name"]} for r in prev["rows"]]
    print("样本", len(uni), flush=True)
    out, t0, done = [], time.time(), 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(job, uni):
            out.append(res)
            done += 1
            if done % 800 == 0:
                print("  进度 %d/%d  %.0fs" % (done, len(uni), time.time() - t0), flush=True)
    miss = [r for r in out if r["src"] == "miss"]
    em = [r for r in out if r["src"] == "em"]
    print("完成 %.0fs｜同花顺 %d｜东财兜底 %d｜失败 %d"
          % (time.time() - t0, len(out) - len(em) - len(miss), len(em), len(miss)), flush=True)
    if miss:
        print("  失败样本", [(r["code"], r["name"]) for r in miss][:15], flush=True)
    snap = {"date": DATE, "rows": out, "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "universe": len(uni), "fallback_em": len(em), "miss": len(miss),
            "source": "同花顺日K(/02/后复权) 逐只 / 东财 kline(fqt=1) 兜底"}
    json.dump(snap, open(os.path.join(CACHE, "close_snapshot_%s.json" % DATE), "w",
                         encoding="utf-8"), ensure_ascii=False)
    print(os.path.join(CACHE, "close_snapshot_%s.json" % DATE), flush=True)


if __name__ == "__main__":
    main()
