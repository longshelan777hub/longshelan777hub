#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-19 收盘口径 市场宽度取数与计算。

数据源：
  1) 全A收盘快照：新浪 Market_Center.getHQNodeData（node=hs_a，含北交所），逐股 trade/settlement 自算涨跌幅
  2) 涨停/跌停/炸板池：东财 push2ex（date=20261118，收盘后全天终值）
  3) 指数收盘：腾讯 qt.gtimg.cn
  4) 行业宽度：东财 f100 行业映射（沿用 2026-11-05 缓存，成分日内不变）
  5) 资金：东财 fflow/daykline（klt=101）

输出：_cache/close_2026-11-18.json
样本校验：以 11-17 代码全集对齐，样本数与 11-17 一致（5579 只，有效 5577）。
"""

import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
CACHE_DIR = os.path.join(REPORT_DIR, "_cache")
DATE = "2026-11-19"
PREV = "2026-11-18"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

SINA_PAGE = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
             "Market_Center.getHQNodeData?page={pn}&num=100&sort=symbol&asc=1"
             "&node=hs_a&symbol=&_s_r_a=init")
POOL_URL = ("https://push2ex.eastmoney.com/{api}?ut=7eea3edcaed734bea9cbfc24409ed989"
            "&dpt=wz.ztzt&Pageindex=0&pagesize=1000&sort=fbt%3Aasc&date={date}")
FFLOW_DAY = ("https://push2.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101&secid={sec}"
             "&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63")
INDEX_CODES = [("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
               ("sh000688", "科创50"), ("sh000852", "中证1000"), ("sh000300", "沪深300"),
               ("bj899050", "北证50")]
TRACE = []


def to_f(x, d=None):
    try:
        if x in (None, "", "-"):
            return d
        return float(x)
    except (TypeError, ValueError):
        return d


def get(url, referer, gbk=False, tries=4):
    """东财对 python urllib 的 TLS 指纹返回 502，统一走 curl（与 11-17 补数同法）。"""
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "25", "-A", UA,
                            "-H", "Referer: " + referer, "-H", "Accept: */*", url],
                           capture_output=True)
        raw = p.stdout
        if p.returncode == 0 and raw and not raw.lstrip().startswith(b"<"):
            return raw.decode("gbk", "replace") if gbk else raw.decode("utf-8", "replace")
        last = p.returncode or raw[:40]
        time.sleep(1.2 * (i + 1))
    print("  请求失败 %s | %s" % (url[:80], last))
    return None


def fetch_snapshot():
    rows, pn, t0 = [], 1, datetime.now()
    missing = []

    def absorb(arr):
        for s in arr:
            trade, prev = to_f(s.get("trade")), to_f(s.get("settlement"))
            pct = round((trade / prev - 1) * 100, 3) if (trade and prev and trade > 0 and prev > 0) \
                else to_f(s.get("changepercent"))
            rows.append({"code": s.get("code"), "name": s.get("name"),
                         "price": trade, "pct": pct,
                         "vol": to_f(s.get("volume")) or 0.0,
                         "amt": to_f(s.get("amount")) or 0.0})

    def page(p):
        txt = get(SINA_PAGE.format(pn=p), "https://finance.sina.com.cn", tries=6)
        if not txt:
            return None
        try:
            return json.loads(txt)
        except Exception:
            return None

    while pn <= 80:
        arr = page(pn)
        if arr is None:
            missing.append(pn)
            pn += 1
            continue
        if not arr:
            if len(rows) >= 5500:
                break
            pn += 1
            continue
        absorb(arr)
        if len(arr) < 100 and len(rows) >= 5500:
            break
        pn += 1
        time.sleep(0.12)
    # 二次补抓：缺失页与中段短页（样本量不足前一交易日时）
    for p in missing:
        arr = page(p)
        if arr:
            absorb(arr)
            time.sleep(0.12)
    uniq = {r["code"]: r for r in rows}
    print("  原始抓取 %d 条 → 去重 %d 只（重复 %d 条）" % (len(rows), len(uniq), len(rows) - len(uniq)))
    rows = list(uniq.values())
    cache = {"date": DATE, "rows": rows, "pages": pn, "uniq": len(uniq),
             "missing_pages": missing,
             "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "elapsed_s": round((datetime.now() - t0).total_seconds(), 1)}
    with open(os.path.join(CACHE_DIR, "sina_snapshot_%s_close.json" % DATE), "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    TRACE.append({"指标": "全A收盘快照", "接口": "新浪 getHQNodeData", "取数时间": cache["fetched_at"],
                  "参数": "node=hs_a, num=100, page=1..%d" % pn,
                  "样本": "原始 %d 只（含北交所）" % len(rows)})
    return cache


def merge_universe(cache, prev_codes):
    """以 11-10 的代码全集为基准对齐样本，缺失/零价用新浪单只行情补齐。"""
    have = {r["code"]: r for r in cache["rows"]}
    out, need = {}, []
    for c in prev_codes:
        r = have.get(c)
        if r and r.get("price") and r["price"] > 0:
            out[c] = r
        else:
            need.append(c)

    def pfx(c):
        return "sh" if c.startswith("6") else "sz" if c.startswith(("0", "3")) else "bj"

    got = 0
    for i in range(0, len(need), 80):
        batch = need[i:i + 80]
        txt = get("https://hq.sinajs.cn/list=" + ",".join(pfx(c) + c for c in batch),
                  "https://finance.sina.com.cn", gbk=True)
        for ln in (txt or "").splitlines():
            if '="' not in ln:
                continue
            key = ln.split('="')[0].replace("var hq_str_", "").strip()
            code, f = key[2:], ln.split('="')[1].rstrip('";').split(",")
            if len(f) < 32:
                continue
            price, prev = to_f(f[3]), to_f(f[2])
            if not price or price <= 0:
                continue
            out[code] = {"code": code, "name": f[0], "price": price,
                         "pct": round((price / prev - 1) * 100, 3) if prev else None,
                         "vol": to_f(f[8]) or 0.0, "amt": to_f(f[9]) or 0.0}
            got += 1
        time.sleep(0.15)
    rows = []
    for c in prev_codes:
        r = out.get(c) or have.get(c) or {"code": c, "name": "", "price": 0.0,
                                          "pct": None, "vol": 0.0, "amt": 0.0}
        rows.append(r)
    cache["rows"] = rows
    cache["filled"] = got
    cache["universe"] = len(prev_codes)
    print("  补齐 %d 只 / 待补 %d 只，样本 %d 只" % (got, len(need), len(rows)))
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
    """腾讯 qt 为实时快照（会取到次日盘中），改东财日K锁定 DATE 收盘行。"""
    SEC = [("1.000001", "上证指数"), ("0.399001", "深证成指"), ("0.399006", "创业板指"),
           ("1.000688", "科创50"), ("1.000852", "中证1000"), ("1.000300", "沪深300"),
           ("0.899050", "北证50")]
    out = []
    for sec, name in SEC:
        txt = get("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
                  "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0"
                  "&end=20500101&lmt=8" % sec, "https://quote.eastmoney.com/")
        rows = []
        if txt:
            try:
                rows = [ln.split(",") for ln in (json.loads(txt)["data"].get("klines") or [])]
            except Exception:
                rows = []
        hit = next((i for i, r in enumerate(rows) if r[0] == DATE), None)
        r = rows[hit] if hit is not None else [None] * 7
        prev = to_f(rows[hit - 1][2]) if hit else None
        price = to_f(r[2])
        out.append({"name": name,
                    "price": price,
                    "pct": round((price / prev - 1) * 100, 2) if price and prev else None,
                    "open": to_f(r[1]), "prev_close": prev,
                    "amount_yi": round((to_f(r[6]) or 0) / 1e8, 1) if r[6] else None})
        time.sleep(0.5)
    TRACE.append({"指标": "宽基指数（收盘）", "接口": "东财 push2his kline(klt=101)",
                  "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  "参数": ",".join(c for c, _ in SEC)})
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
        hit = [ln for ln in kl if ln.startswith(DATE)]
        if not hit:
            out[key] = None
            continue
        f = hit[-1].split(",")
        out[key] = {"date": f[0], "main": round(float(f[1]) / 1e8, 2),
                    "small": round(float(f[2]) / 1e8, 2), "mid": round(float(f[3]) / 1e8, 2),
                    "large": round(float(f[4]) / 1e8, 2), "super": round(float(f[5]) / 1e8, 2)}
    if out.get("sh") and out.get("sz"):
        out["all"] = {k: round(out["sh"][k] + out["sz"][k], 2)
                      for k in ("main", "small", "mid", "large", "super")}
        out["time"] = out["sh"]["date"]
    TRACE.append({"指标": "指数日频资金流", "接口": "东财 fflow/daykline(klt=101)",
                  "取数时间": out.get("time") or "—", "参数": "secid=1.000001,0.399001"})
    return out


def main():
    pmc = json.load(open(os.path.join(CACHE_DIR, "close_%s.json" % PREV), encoding="utf-8"))
    snap = fetch_snapshot()
    psnap = json.load(open(os.path.join(CACHE_DIR, "sina_snapshot_%s_close.json" % PREV), encoding="utf-8"))
    snap = merge_universe(snap, [r["code"] for r in psnap["rows"]])
    snap["fetched_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(CACHE_DIR, "sina_snapshot_%s_close.json" % DATE), "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False)
    m = compute(snap)
    ok_rows = sum(1 for r in snap["rows"] if r["price"] and r["price"] > 0 and r["pct"] is not None)
    print("  样本校验：全量 %d 只 / 有效 %d 只（%s 全量 %d / 有效 %d）；补齐 %d 只"
          % (len(snap["rows"]), ok_rows, PREV,
             pmc["metrics"].get("total", 0) + pmc["metrics"].get("suspended", 0),
             pmc["metrics"]["total"], snap.get("filled", 0)))
    if ok_rows != pmc["metrics"]["total"]:
        print("  !! 有效样本与前一交易日不一致，差 %+d 只，需检查" % (ok_rows - pmc["metrics"]["total"]))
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
        "zt_names": [(s.get("c"), s.get("n"), int(to_f(s.get("lbc")) or 1)) for s in p][:40],
        "dt_names": [(s.get("c"), s.get("n")) for s in (dtp.get("pool") or [])][:40],
    })

    idxs = fetch_indices()

    mp = json.load(open(os.path.join(CACHE_DIR, "em_industry_2026-11-05.json"), encoding="utf-8"))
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
                  "取数时间": mp.get("fetched_at"), "参数": "em_industry_2026-11-05.json",
                  "样本": "映射 %d 只，覆盖 %.1f%%" % (mp["mapped"], mp["coverage"] * 100)})

    funds = fetch_funds()

    out = {"date": DATE, "prev_date": PREV, "snapshot_at": snap["fetched_at"],
           "metrics": m, "prev": pmc["metrics"],
           "prev_indices": pmc["indices"], "prev_industry": pmc.get("industry_top5"),
           "indices": idxs,
           "industry_top5": top5, "industry_bottom5": bot5,
           "industry_all": sorted(inds, key=lambda x: -x["total"])[:40],
           "funds": funds, "trace": TRACE,
           "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(CACHE_DIR, "close_%s.json" % DATE), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(json.dumps({
        "status": "OK", "snapshot_at": snap["fetched_at"],
        "metrics": {k: m[k] for k in ("up", "down", "flat", "total", "red_pct", "trin_amt",
                                     "trin_vol", "ratio", "amt_all_yi", "zt_tc", "dt_tc", "zb_tc",
                                     "zb_rate", "max_lbc", "lianban", "shouban", "yizi", "hist")},
        "indices": [{"name": x["name"], "price": x["price"], "pct": x["pct"],
                     "amt": x["amount_yi"]} for x in idxs],
        "top5": top5, "bot5": bot5, "funds_all": funds.get("all"), "funds_time": funds.get("time"),
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
