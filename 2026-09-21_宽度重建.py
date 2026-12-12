#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-09-21 收盘 全A宽度重建（当日无新浪收盘快照缓存）。

做法与 2026-11-18_历史快照.py 一致：
  主源：同花顺 v6 日K（/02/ 后复权，涨跌幅与真实等价，含成交量、成交额），逐只锁定 2026-09-21 与前一行
  兜底：东财 push2his kline（fqt=1）
  代码全集：ths_hist_2026-11-19.json 的 5578 只（与近期各日同一全集）
口径：全 A 含北交所；停牌/未上市不计入有效样本（price=0 或 pct 为空）；
     未上市与停牌分别统计，便于解释样本数差异。不插值、不估算。

输出：_cache/close_2026-09-21.json（metrics 字段与 close_YYYY-MM-DD.json 一致；indices 留给模板走日K补取）
"""

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-09-21"
D8 = DATE.replace("-", "")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"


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
    for i in range(3):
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
        time.sleep(0.8 * (i + 1))
    return None


def em_kline(code):
    sec = ("1." if code.startswith(("5", "6")) else "0.") + code
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
         "&fields1=f1,f2&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=1"
         "&lmt=120&end=20260930" % sec)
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


def job(item):
    code, name = item
    g = ths_kline(code)
    if g is None:
        g = em_kline(code)
    if g is None:
        return {"code": code, "name": name, "price": 0.0, "pct": None,
                "vol": 0.0, "amt": 0.0, "src": "miss"}
    g.update({"code": code, "name": name})
    return g


def compute(rows):
    valid = [r for r in rows if r["price"] and r["price"] > 0 and r["pct"] is not None]
    up = sum(1 for r in valid if r["pct"] > 0)
    dn = sum(1 for r in valid if r["pct"] < 0)
    fl = sum(1 for r in valid if r["pct"] == 0)
    up_amt = sum(r["amt"] for r in valid if r["pct"] > 0) / 1e8
    dn_amt = sum(r["amt"] for r in valid if r["pct"] < 0) / 1e8
    uvol = sum(r["vol"] for r in valid if r["pct"] > 0)
    dvol = sum(r["vol"] for r in valid if r["pct"] < 0)
    total = up + dn + fl
    trin_amt = (up / dn) / (up_amt / dn_amt) if dn and dn_amt else None
    trin_vol = (up / dn) / (uvol / dvol) if dn and dvol else None
    hist = [0] * 9
    for r in valid:
        p = r["pct"]
        for i, lo in enumerate((-7, -5, -3, 0, 0, 3, 5, 7)):
            pass
        if p <= -7:
            hist[0] += 1
        elif p <= -5:
            hist[1] += 1
        elif p <= -3:
            hist[2] += 1
        elif p < 0:
            hist[3] += 1
        elif p == 0:
            hist[4] += 1
        elif p <= 3:
            hist[5] += 1
        elif p <= 5:
            hist[6] += 1
        elif p <= 7:
            hist[7] += 1
        else:
            hist[8] += 1
    hs = sum(1 for r in valid if not r["code"].startswith(("92", "43", "83", "87", "88")))
    return {"up": up, "down": dn, "flat": fl, "total": total,
            "red_pct": round(up / total * 100, 2),
            "ratio": round(up / dn, 2) if dn else None,
            "trin_amt": round(trin_amt, 3) if trin_amt else None,
            "trin_vol": round(trin_vol, 3) if trin_vol else None,
            "up_amt_yi": round(up_amt, 1), "dn_amt_yi": round(dn_amt, 1),
            "amt_all_yi": round(up_amt + dn_amt, 1), "hist": hist,
            "suspended": len(rows) - len(valid), "hs": hs, "bj": len(rows) - hs}


def main():
    hist = json.load(open(os.path.join(CACHE, "ths_hist_2026-11-19.json"), encoding="utf-8"))
    names = {}
    try:
        s = json.load(open(os.path.join(CACHE, "sina_snapshot_2026-11-20_close.json"), encoding="utf-8"))
        names = {r["code"]: r.get("name") or "" for r in s["rows"]}
    except Exception:
        pass
    uni = [(c, names.get(c, "")) for c in sorted(hist)]
    print("代码全集 %d" % len(uni), flush=True)

    out, t0, done = [], time.time(), 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(job, uni):
            out.append(res)
            done += 1
            if done % 800 == 0:
                print("  进度 %d/%d  %.0fs" % (done, len(uni), time.time() - t0), flush=True)

    # 二次补漏：首轮 miss 逐只慢速重取（东财优先，再试同花顺），避免把限流误判成停牌
    first_miss = [r["code"] for r in out if r["src"] == "miss"]
    if first_miss:
        print("  补漏 %d 只…" % len(first_miss), flush=True)
        fix = {}
        for j, code in enumerate(first_miss):
            g = em_kline(code) or ths_kline(code)
            if g:
                g.update({"code": code, "name": dict(uni).get(code, "")})
                fix[code] = g
            if (j + 1) % 150 == 0:
                print("    补漏 %d/%d" % (j + 1, len(first_miss)), flush=True)
            time.sleep(0.25)
        out = [fix.get(r["code"], r) for r in out]

    miss = [r for r in out if r["src"] == "miss"]
    em = [r for r in out if r["src"] == "em"]
    unlisted, halted, nodata = [], [], []
    for r in miss:
        ds = [x[0] for x in hist.get(r["code"], [])]
        if not ds:
            nodata.append(r)
        elif min(ds) > D8:
            unlisted.append(r)
        elif max(ds) < D8:
            nodata.append(r)
        else:
            halted.append(r)
    print("完成 %.0fs｜同花顺 %d｜东财兜底 %d｜失败 %d（未上市 %d / 停牌 %d / 无数据 %d）"
          % (time.time() - t0, len(out) - len(em) - len(miss), len(em), len(miss),
             len(unlisted), len(halted), len(nodata)), flush=True)
    if halted:
        print("  停牌样本", [(r["code"], r["name"]) for r in halted][:10], flush=True)
    if nodata:
        print("  无数据样本", [(r["code"], r["name"]) for r in nodata][:10], flush=True)

    m = compute(out)
    print("metrics", {k: m[k] for k in ("up", "down", "flat", "total", "red_pct",
                                        "trin_amt", "trin_vol", "up_amt_yi", "dn_amt_yi", "amt_all_yi")}, flush=True)
    json.dump({"date": DATE, "rows": out}, open(os.path.join(CACHE, "close_snapshot_%s.json" % DATE), "w",
                                                encoding="utf-8"), ensure_ascii=False)
    doc = {"date": DATE, "metrics": m, "indices": [],
           "snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "rebuilt": True, "source": "同花顺日K(/02/) 逐只 + 东财 kline(fqt=1) 兜底",
           "universe": len(uni), "fallback_em": len(em),
           "miss": {"total": len(miss), "unlisted": len(unlisted),
                    "halted": len(halted), "nodata": len(nodata)},
           "halted_codes": [[r["code"], r["name"]] for r in halted]}
    p = os.path.join(CACHE, "close_%s.json" % DATE)
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p, flush=True)


if __name__ == "__main__":
    main()
