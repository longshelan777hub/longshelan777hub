#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-05 复盘数据汇总：复用当日已落盘的收盘快照与指标缓存，不重新取全A行情，避免口径漂移。

复用：
  _cache/sina_snapshot_2026-11-05.json（新浪全A逐股收盘快照，取数 2026-11-05 16:15:36）
  _cache/metrics_2026-11-05.json（宽度指标，生成 2026-11-05 16:55:12）
  breadth_history.json（前值 2026-11-04）

本节新取的只有以下三项，均为收盘后静态截面：
  1) 东财涨停池（含 lbc 连板数）20261105
  2) 东财炸板池 20261105
  3) 东财指数资金流（沪 1.000001 / 深 0.399001，当日主力/超大/大/中/小单）
  板块资金流接口当日返回 502，北向逐日净买入自 2024-08 起不再披露，均标「暂未确认」。

输出：_cache/review_2026-11-05.json
"""

import json
import os
import urllib.request
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
CACHE_DIR = os.path.join(REPORT_DIR, "_cache")
HIST_FILE = os.path.join(BASE_DIR, "breadth_history.json")
DATE = "2026-11-05"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"


def to_f(x, default=None):
    try:
        if x in (None, "", "-"):
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def http_get(url, referer, tries=3):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": referer, "Accept": "*/*",
                "Accept-Encoding": "identity"})
            return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        except Exception as e:
            last = e
    print("  请求失败 %s | %s" % (url[:90], last))
    return None


def fetch_pool(api):
    url = ("https://push2ex.eastmoney.com/%s?ut=7eea3edcaed734bea9cbfc24409ed989"
           "&dpt=wz.ztzt&Pageindex=0&pagesize=1000&sort=fbt%%3Aasc&date=%s" % (api, DATE.replace("-", "")))
    txt = http_get(url, "https://quote.eastmoney.com/ztb/")
    if not txt:
        return None, None
    try:
        d = json.loads(txt).get("data") or {}
    except Exception:
        return None, None
    return d, datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fetch_index_flow(secid):
    url = ("https://push2.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101"
           "&secid=%s&fields1=f1,f2,f3,f7"
           "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65" % secid)
    txt = http_get(url, "https://data.eastmoney.com/zjlx/")
    if not txt:
        return None
    try:
        kl = (json.loads(txt).get("data") or {}).get("klines") or []
    except Exception:
        return None
    if not kl:
        return None
    f = kl[-1].split(",")
    if len(f) < 11:
        return None
    return {"date": f[0], "main": to_f(f[1]) / 1e8, "small": to_f(f[2]) / 1e8,
            "mid": to_f(f[3]) / 1e8, "large": to_f(f[4]) / 1e8, "super": to_f(f[5]) / 1e8,
            "main_pct": to_f(f[6]), "idx_price": to_f(f[11]), "idx_pct": to_f(f[12])}


def main():
    with open(os.path.join(CACHE_DIR, "metrics_%s.json" % DATE), encoding="utf-8") as f:
        mc = json.load(f)
    m, prev, idxs, inds = mc["metrics"], mc["prev"], mc["indices"], mc["industry"]
    with open(os.path.join(CACHE_DIR, "sina_snapshot_%s.json" % DATE), encoding="utf-8") as f:
        snap = json.load(f)
    rows = [r for r in snap["rows"] if (r.get("amt") or 0) > 0]
    hist = json.load(open(HIST_FILE, encoding="utf-8"))

    # ---- 成交额与集中度 ----
    amt_total_yi = sum(r["amt"] for r in rows) / 1e8
    amt_updown_yi = m["up_amt_yi"] + m["dn_amt_yi"]
    top = sorted(rows, key=lambda r: -r["amt"])[:10]
    top10_amt_yi = sum(r["amt"] for r in top) / 1e8
    top10_share = top10_amt_yi / amt_updown_yi * 100
    top50 = sorted(rows, key=lambda r: -r["amt"])[:50]
    top50_share = sum(r["amt"] for r in top50) / 1e8 / amt_updown_yi * 100
    flat_amt_yi = amt_total_yi - amt_updown_yi

    # ---- 量能水平（历史库中有成交额记录的最近日若干日） ----
    amt_seq = [(d, hist[d]["amt_yi"]) for d in sorted(hist) if d < DATE and hist[d].get("amt_yi")]
    amt_seq = amt_seq[-6:]
    amt_mean = sum(v for _, v in amt_seq) / len(amt_seq)
    amt_max_prev = max(v for _, v in amt_seq)
    vol_stats = {
        "today": m["amt_all_yi"], "prev": prev["amt_yi"],
        "diff": round(m["amt_all_yi"] - prev["amt_yi"], 1),
        "pct": round((m["amt_all_yi"] / prev["amt_yi"] - 1) * 100, 2),
        "mean6": round(amt_mean, 1), "mean_pct": round((m["amt_all_yi"] / amt_mean - 1) * 100, 1),
        "max_prev": amt_max_prev, "seq": amt_seq,
    }

    # ---- 涨跌停池 / 连板 / 炸板 ----
    zt, zt_time = fetch_pool("getTopicZTPool")
    zb, zb_time = fetch_pool("getTopicZBPool")
    pool = {"zt_tc": None, "zb_tc": None, "max_lbc": None, "lianban": None, "shouban": None,
            "levels": {}, "yizi": None, "st": None, "zb_rate": None, "fetched_at": zt_time}
    if zt is not None:
        p = zt.get("pool") or []
        lb = [int(to_f(s.get("lbc")) or 1) for s in p]
        levels = {}
        for v in lb:
            levels[str(v)] = levels.get(str(v), 0) + 1
        pool.update({
            "zt_tc": zt.get("tc"), "max_lbc": max(lb) if lb else 0,
            "lianban": sum(1 for v in lb if v >= 2), "shouban": sum(1 for v in lb if v == 1),
            "levels": dict(sorted(levels.items(), key=lambda kv: int(kv[0]))),
            "yizi": sum(1 for s in p if (to_f(s.get("fbt")) or 999999) <= 93000
                        and (to_f(s.get("zbc")) or 0) == 0),
            "st": sum(1 for s in p if "ST" in (s.get("n") or "").upper()),
        })
    if zb is not None:
        pool["zb_tc"] = zb.get("tc")
        if pool["zt_tc"]:
            pool["zb_rate"] = round(pool["zb_tc"] / (pool["zt_tc"] + pool["zb_tc"]) * 100, 1)

    # ---- 资金面（沪 + 深 指数资金流） ----
    sh = fetch_index_flow("1.000001")
    sz = fetch_index_flow("0.399001")
    flow = {"available": bool(sh and sz), "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if sh and sz:
        flow.update({
            "main": round(sh["main"] + sz["main"], 2),
            "super": round(sh["super"] + sz["super"], 2),
            "large": round(sh["large"] + sz["large"], 2),
            "mid": round(sh["mid"] + sz["mid"], 2),
            "small": round(sh["small"] + sz["small"], 2),
            "sh_main": round(sh["main"], 2), "sz_main": round(sz["main"], 2),
            "sh_super": round(sh["super"], 2), "sz_super": round(sz["super"], 2),
        })
    sector_flow = {"available": False,
                   "note": "东财板块资金流接口当日返回 502，暂未确认（不估算）"}
    north = {"available": False,
             "note": "沪深港通自 2024-08 起不再逐日披露北向净买入，暂未确认"}

    # ---- 历史窗口（宽度趋势） ----
    win = []
    for d in sorted(hist):
        if d >= DATE:
            continue
        rec = hist[d]
        if rec.get("red_pct") is None:
            continue
        win.append((d, {"red_pct": rec.get("red_pct"), "trin": rec.get("trin"),
                        "up": rec.get("up"), "down": rec.get("down")}))
    win = win[-10:]

    # ---- 行业前5 / 后5 ----
    cand = [x for x in inds if x["total"] >= 5]
    cand.sort(key=lambda x: (-x["red_pct"], -x["total"]))
    top5 = cand[:5]
    bot5 = cand[-5:][::-1]

    out = {
        "date": DATE, "prev_date": prev["date"],
        "metrics": m, "prev": prev, "indices": idxs, "industry_top5": top5,
        "industry_bottom5": bot5, "industry_source": mc.get("industry_source"),
        "volume": vol_stats, "concentration": {
            "top10": [{"name": r["name"], "code": r["code"], "amt_yi": round(r["amt"] / 1e8, 1)}
                      for r in top],
            "top10_amt_yi": round(top10_amt_yi, 1), "top10_share": round(top10_share, 2),
            "top50_share": round(top50_share, 2), "amt_total_yi": round(amt_total_yi, 1),
            "flat_amt_yi": round(flat_amt_yi, 1),
        },
        "pool": pool, "flow": flow, "sector_flow": sector_flow, "north": north,
        "window": win, "trace": mc.get("trace"), "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    path = os.path.join(CACHE_DIR, "review_%s.json" % DATE)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"status": "OK", "out": path, "amt": amt_total_yi,
                      "updown": amt_updown_yi, "flat_amt": flat_amt_yi,
                      "top10_share": round(top10_share, 2), "pool": pool,
                      "flow": flow, "mean6": vol_stats["mean6"],
                      "mean_pct": vol_stats["mean_pct"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
