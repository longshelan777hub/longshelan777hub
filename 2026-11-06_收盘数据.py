#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 全天收盘口径 A股复盘取数与计算（重新取收盘数据，不用上午半日快照）。

数据源：
  1) 全A收盘快照：新浪 Market_Center.getHQNodeData（node=hs_a，含北交所），逐股 trade/settlement 自算涨跌幅
  2) 涨停/跌停/炸板池：东财 push2ex（date=20261106，收盘后为全天终值）
  3) 指数收盘：腾讯 qt.gtimg.cn（f3 价、f32 涨跌幅、f37 成交额万元）
  4) 全天分时：东财 trends2（secid，ndays=1，241 个分钟点），用于刻画上午杀跌/午后修复
  5) 行业：东财 f100 行业映射（沿用 2026-11-05 16:19 缓存，成分日内不变）
  6) 资金：东财 fflow/daykline（klt=101，沪深两市，收盘后日频可用）；板块资金接口 502 → 暂未确认

输出：_cache/close_2026-11-06.json
"""

import json
import os
import time
import urllib.request
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
CACHE_DIR = os.path.join(REPORT_DIR, "_cache")
DATE = "2026-11-06"
PREV = "2026-11-05"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

SINA_PAGE = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
             "Market_Center.getHQNodeData?page={pn}&num=100&sort=symbol&asc=1"
             "&node=hs_a&symbol=&_s_r_a=init")
POOL_URL = ("https://push2ex.eastmoney.com/{api}?ut=7eea3edcaed734bea9cbfc24409ed989"
            "&dpt=wz.ztzt&Pageindex=0&pagesize=1000&sort=fbt%3Aasc&date={date}")
FFLOW_DAY = ("https://push2.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101&secid={sec}"
             "&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63")
TRENDS = ("https://push2his.eastmoney.com/api/qt/stock/trends2/get?secid={sec}"
          "&fields1=f1,f2,f3,f4,f5,f6,f7,f8&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
          "&iscr=0&ndays=1")
INDEX_CODES = [("sh000001", "上证指数", "1.000001"), ("sz399001", "深证成指", "0.399001"),
               ("sz399006", "创业板指", "0.399006"), ("sh000688", "科创50", "1.000688"),
               ("sh000852", "中证1000", "1.000852"), ("sh000300", "沪深300", "1.000300"),
               ("bj899050", "北证50", "0.899050")]
TRACE = []


def to_f(x, d=None):
    try:
        if x in (None, "", "-"):
            return d
        return float(x)
    except (TypeError, ValueError):
        return d


def get(url, referer, gbk=False, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": referer, "Accept": "*/*",
                "Accept-Encoding": "identity"})
            raw = urllib.request.urlopen(req, timeout=20).read()
            return raw.decode("gbk", "replace") if gbk else raw.decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(0.4 * (i + 1))
    print("  请求失败 %s | %s" % (url[:80], last))
    return None


def fetch_snapshot():
    rows, pn, t0 = [], 1, datetime.now()
    while pn <= 80:
        txt = get(SINA_PAGE.format(pn=pn), "https://finance.sina.com.cn")
        if not txt:
            pn += 1
            continue
        try:
            arr = json.loads(txt)
        except Exception:
            pn += 1
            continue
        if not arr:
            break
        for s in arr:
            trade, prev = to_f(s.get("trade")), to_f(s.get("settlement"))
            pct = round((trade / prev - 1) * 100, 3) if (trade and prev and trade > 0 and prev > 0) \
                else to_f(s.get("changepercent"))
            rows.append({"code": s.get("code"), "name": s.get("name"),
                         "price": trade, "pct": pct,
                         "vol": to_f(s.get("volume")) or 0.0,
                         "amt": to_f(s.get("amount")) or 0.0})
        if len(arr) < 100:
            break
        pn += 1
        time.sleep(0.12)
    uniq = {r["code"]: r for r in rows}
    rows = list(uniq.values())
    cache = {"date": DATE, "rows": rows, "pages": pn,
             "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "elapsed_s": round((datetime.now() - t0).total_seconds(), 1)}
    with open(os.path.join(CACHE_DIR, "sina_snapshot_%s_close.json" % DATE), "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    TRACE.append({"指标": "全A收盘快照", "接口": "新浪 getHQNodeData", "取数时间": cache["fetched_at"],
                  "参数": "node=hs_a, num=100, page=1..%d" % pn,
                  "样本": "原始 %d 只（含北交所）" % len(rows)})
    return cache


def fetch_pool(api):
    txt = get(POOL_URL.format(api=api, date=DATE.replace("-", "")),
              "https://quote.eastmoney.com/ztb/")
    if not txt:
        return None
    try:
        return json.loads(txt).get("data") or {}
    except Exception:
        return None


def compute(snap):
    rows = snap["rows"]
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
    hs = sum(1 for r in rows if not r["code"].startswith(("92", "43", "83", "87", "88")))
    top10 = sum(sorted((r["amt"] for r in valid), reverse=True)[:10]) / 1e8
    top50 = sum(sorted((r["amt"] for r in valid), reverse=True)[:50]) / 1e8
    amt_all = up_amt + dn_amt
    return {"up": up, "down": dn, "flat": fl, "total": total,
            "red_pct": round(up / total * 100, 2),
            "ratio": round(up / dn, 2) if dn else None,
            "trin_amt": round(trin_amt, 3) if trin_amt else None,
            "trin_vol": round(trin_vol, 3) if trin_vol else None,
            "up_amt_yi": round(up_amt, 1), "dn_amt_yi": round(dn_amt, 1),
            "amt_all_yi": round(amt_all, 1), "hist": hist,
            "suspended": len(rows) - len(valid), "hs": hs, "bj": len(rows) - hs,
            "top10_pct": round(top10 / amt_all * 100, 2) if amt_all else None,
            "top50_pct": round(top50 / amt_all * 100, 2) if amt_all else None}


def fetch_indices():
    txt = get("https://qt.gtimg.cn/q=" + ",".join(c for c, _, _ in INDEX_CODES),
              "https://gu.qq.com/", gbk=True)
    got = {}
    for ln in (txt or "").splitlines():
        if '="' not in ln:
            continue
        code = ln.split('="')[0].replace("v_", "").strip()
        f = ln.split('="')[1].split("~")
        if len(f) >= 33:
            got[code] = f
    out = []
    for c, name, _ in INDEX_CODES:
        f = got.get(c)
        out.append({"name": name, "price": to_f(f[3]) if f else None,
                    "pct": to_f(f[32]) if f else None,
                    "open": to_f(f[5]) if f else None,
                    "prev_close": to_f(f[4]) if f else None,
                    "amount_yi": round((to_f(f[37]) or 0) / 1e4, 1) if f and len(f) > 37 else None})
    TRACE.append({"指标": "宽基指数（收盘）", "接口": "腾讯 qt.gtimg.cn",
                  "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  "参数": ",".join(c for c, _, _ in INDEX_CODES)})
    return out


def fetch_trends():
    """分钟收盘价 + 昨收 → 各时点相对昨收的涨跌幅；含当日最高/最低时刻。"""
    out = {}
    for c, name, sec in INDEX_CODES:
        txt = get(TRENDS.format(sec=sec), "https://quote.eastmoney.com/")
        pts = []
        try:
            tr = (json.loads(txt).get("data") or {}).get("trends") or []
        except Exception:
            tr = []
        for line in tr:
            f = line.split(",")
            if len(f) < 3:
                continue
            pts.append([f[0][-5:], to_f(f[2])])   # HH:MM, 分钟收盘价
        out[c] = {"name": name, "points": [[t, v] for t, v in pts if v]}
    TRACE.append({"指标": "指数分时（全天）", "接口": "东财 trends2",
                  "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  "参数": "secid=1.000001 等 7 个，ndays=1，241 点"})
    return out


def rhythm(trends_map, idxs):
    """按昨收计算开盘/11:30/14:00/收盘及各指数最低点，判断午后是否修复。"""
    prev = {x["name"]: x["prev_close"] for x in idxs}
    out = []
    for c, name, _ in INDEX_CODES:
        pts = trends_map.get(c, {}).get("points") or []
        pclose = prev.get(name)
        if not pts or not pclose:
            continue
        series = [{"t": t, "pct": round((v / pclose - 1) * 100, 2)} for t, v in pts]
        pick = {x["t"]: x["pct"] for x in series}
        low = min(series, key=lambda x: x["pct"])
        high = max(series, key=lambda x: x["pct"])
        open_pct = series[0]["pct"]
        am_pct = pick.get("11:30")
        close_pct = series[-1]["pct"]
        pm_pct = pick.get("14:00")
        out.append({"name": name, "open": open_pct, "am": am_pct, "pm14": pm_pct,
                    "close": close_pct, "low": low, "high": high,
                    "recover_pts": round(close_pct - am_pct, 2) if am_pct is not None else None,
                    "series": series})
    return out


def fetch_funds():
    out = {}
    for sec, key in (("1.000001", "sh"), ("0.399001", "sz")):
        txt = get(FFLOW_DAY.format(sec=sec), "https://data.eastmoney.com/zjlx/")
        kl = []
        try:
            kl = (json.loads(txt).get("data") or {}).get("klines") or []
        except Exception:
            kl = []
        if not kl:
            out[key] = None
            continue
        f = kl[-1].split(",")
        out[key] = {"date": f[0], "main": round(float(f[1]) / 1e8, 2),
                    "small": round(float(f[2]) / 1e8, 2), "mid": round(float(f[3]) / 1e8, 2),
                    "large": round(float(f[4]) / 1e8, 2), "super": round(float(f[5]) / 1e8, 2)}
    if out.get("sh") and out.get("sz"):
        out["all"] = {k: round(out["sh"][k] + out["sz"][k], 2)
                      for k in ("main", "small", "mid", "large", "super")}
        out["time"] = out["sh"]["date"]
    TRACE.append({"指标": "指数日频资金流", "接口": "东财 fflow/daykline(klt=101)",
                  "取数时间": out.get("time") or "—", "参数": "secid=1.000001,0.399001",
                  "截面": "全天收盘"})
    return out


def main():
    pmc = json.load(open(os.path.join(CACHE_DIR, "metrics_%s.json" % PREV), encoding="utf-8"))
    am = json.load(open(os.path.join(CACHE_DIR, "morning_%s.json" % DATE), encoding="utf-8"))
    snap = fetch_snapshot()
    m = compute(snap)
    pool = fetch_pool("getTopicZTPool") or {}
    dtp = fetch_pool("getTopicDTPool") or {}
    zb = fetch_pool("getTopicZBPool") or {}
    p = pool.get("pool") or []
    lb = [int(to_f(s.get("lbc")) or 1) for s in p]
    levels = {}
    for v in lb:
        levels[str(v)] = levels.get(str(v), 0) + 1
    m.update({
        "zt_tc": pool.get("tc") or 0, "dt_tc": dtp.get("tc") or 0, "zb_tc": zb.get("tc") or 0,
        "yizi": sum(1 for s in p if (to_f(s.get("fbt")) or 999999) <= 93000
                    and (to_f(s.get("zbc")) or 0) == 0),
        "st": sum(1 for s in p if "ST" in (s.get("n") or "").upper()),
        "max_lbc": max(lb) if lb else None, "lianban": sum(1 for v in lb if v >= 2),
        "shouban": sum(1 for v in lb if v == 1), "levels": levels,
        "zb_rate": round((zb.get("tc") or 0) / ((pool.get("tc") or 0) + (zb.get("tc") or 0)) * 100, 1)
        if (pool.get("tc") or zb.get("tc")) else None,
        "zt_names": [(s.get("c"), s.get("n"), int(to_f(s.get("lbc")) or 1), to_f(s.get("zbc")) or 0)
                     for s in p][:30],
    })

    idxs = fetch_indices()
    trends_map = fetch_trends()
    rh = rhythm(trends_map, idxs)

    mp = json.load(open(os.path.join(CACHE_DIR, "em_industry_%s.json" % PREV), encoding="utf-8"))
    imap = mp["map"]
    agg = {}
    for r in snap["rows"]:
        ind = imap.get(r["code"])
        if not ind or r["pct"] is None or r["price"] <= 0:
            continue
        a = agg.setdefault(ind, {"up": 0, "down": 0, "flat": 0})
        a["up" if r["pct"] > 0 else "down" if r["pct"] < 0 else "flat"] += 1
    inds = []
    for name, a in agg.items():
        n = a["up"] + a["down"] + a["flat"]
        if n < 3:
            continue
        inds.append({"name": name, "up": a["up"], "down": a["down"], "flat": a["flat"],
                     "total": n, "red_pct": round(a["up"] / n * 100, 2)})
    cand = [x for x in inds if x["total"] >= 5]
    cand.sort(key=lambda x: (-x["red_pct"], -x["total"]))
    top5, bot5 = cand[:5], cand[-5:][::-1]
    TRACE.append({"指标": "行业宽度（收盘）", "接口": "东财 f100（缓存映射）",
                  "取数时间": mp.get("fetched_at"), "参数": "em_industry_%s.json" % PREV,
                  "样本": "映射 %d 只，覆盖 %.1f%%" % (mp["mapped"], mp["coverage"] * 100)})

    funds = fetch_funds()

    hist = json.load(open(os.path.join(BASE_DIR, "breadth_history.json"), encoding="utf-8"))
    dates = sorted([d for d in hist if hist[d].get("amt_yi")])[-5:]   # 近 5 日 + 昨日 = 近 6 日
    amts = [hist[d]["amt_yi"] for d in dates] + [pmc["metrics"]["amt_all_yi"]]
    avg6 = round(sum(amts) / len(amts), 1)

    out = {"date": DATE, "prev_date": PREV,
           "snapshot_at": snap["fetched_at"],
           "metrics": m, "prev": pmc["metrics"],
           "prev_indices": pmc["indices"], "prev_industry": pmc["industry"],
           "indices": idxs, "rhythm": rh,
           "industry_top5": top5, "industry_bottom5": bot5,
           "industry_all": sorted(inds, key=lambda x: -x["total"])[:40],
           "funds": funds, "morning": am,
           "avg6": {"value": avg6, "days": dates + [PREV]},
           "trace": TRACE, "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(CACHE_DIR, "close_%s.json" % DATE), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(json.dumps({
        "status": "OK", "snapshot_at": snap["fetched_at"],
        "metrics": {k: m[k] for k in ("up", "down", "flat", "total", "red_pct", "trin_amt",
                                     "ratio", "amt_all_yi", "zt_tc", "dt_tc", "zb_tc", "zb_rate",
                                     "max_lbc", "lianban", "shouban", "yizi", "hist",
                                     "top10_pct")},
        "indices": [{"name": x["name"], "price": x["price"], "pct": x["pct"],
                     "amt": x["amount_yi"]} for x in idxs],
        "rhythm": [{k: r[k] for k in ("name", "open", "am", "pm14", "close", "low", "high",
                                      "recover_pts")} for r in rh],
        "top5": top5, "bot5": bot5,
        "funds_all": funds.get("all"), "avg6": out["avg6"],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
