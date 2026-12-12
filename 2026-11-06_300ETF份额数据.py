#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 沪深300ETF 合计份额（日频代理）与上证/沪深300 日线。

口径（重要）：
  证金/汇金无公开日频持仓。本脚本用「跟踪沪深300 的全部 ETF 当日合计份额（亿份）」作为
  国家队申赎的代理指标；份额本身不含持有人身份，不能确认是汇金。
  日频份额不直接披露，由东财 ETF 日线「成交量(手) ÷ 换手率」反推：
      份额(份) = 成交量(手) × 100 ÷ (换手率% / 100)
  换手率保留 2 位小数，低换手日误差被放大（误差≈0.005/换手率），已在报告中标注。
  最新份额可用东财 f84 快照交叉校验。

数据源：东方财富 push2 clist（ETF 清单）、push2his kline（ETF 与指数日线）
输出：_cache/etf300_share.json
"""

import json
import os
import time
import urllib.request
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-06"
BEG, END = "20240620", "20261106"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

CLIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn={pn}&pz=100&po=1&np=1&fltt=2"
         "&invt=2&fid=f3&fs=b:MK0021&fields=f12,f14,f2,f3,f21")
KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&klt=101&fqt=1"
         "&beg={beg}&end={end}&fields1=f1,f2,f3,f4,f5,f6"
         "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61")
QUOTE = ("https://push2.eastmoney.com/api/qt/stock/get?secid={secid}"
         "&fields=f57,f58,f84,f116")

EXCLUDE = ("红利", "低波", "价值", "成长", "现金流", "质量", "等权", "ESG", "增强",
           "A500", "A50", "非银", "医药", "消费", "科技", "中证")


def http_get(url, referer="https://quote.eastmoney.com/", tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": referer, "Accept": "*/*",
                "Accept-Encoding": "identity"})
            return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(0.4 * (i + 1))
    print("  失败 %s | %s" % (url[:70], last))
    return None


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def fetch_list():
    out, pn = [], 1
    while pn <= 20:
        txt = http_get(CLIST.format(pn=pn))
        if not txt:
            break
        try:
            d = json.loads(txt)["data"]["diff"]
        except Exception:
            break
        if not d:
            break
        for x in d:
            out.append({"code": str(x.get("f12")), "name": x.get("f14") or "",
                        "size_yi": (x.get("f21") or 0) / 1e8})
        pn += 1
        time.sleep(0.1)
    return out


def is_hs300(name):
    if "沪深300" not in name and not name.startswith("300ETF"):
        return False
    return not any(k in name for k in EXCLUDE)


def parse_kline(txt):
    try:
        ks = json.loads(txt)["data"]["klines"]
    except Exception:
        return []
    rows = []
    for ln in ks:
        f = ln.split(",")
        if len(f) < 11:
            continue
        d, close, vol, to = f[0], f[2], f[5], f[10]
        try:
            close = float(close)
            vol = float(vol)
            to = float(to)
        except Exception:
            continue
        if d < "2024-07-01" or d > DATE:
            continue
        rows.append({"date": d, "close": close, "vol": vol, "turnover": to})
    return rows


def fetch_etf_history(code):
    txt = http_get(KLINE.format(secid=secid(code), beg=BEG, end=END))
    rows = parse_kline(txt or "")
    shares = []
    for r in rows:
        if r["turnover"] <= 0.005:
            continue
        s = r["vol"] * 100 / (r["turnover"] / 100.0) / 1e8   # 亿份
        shares.append({"date": r["date"], "share": round(s, 4),
                       "turnover": r["turnover"], "close": r["close"]})
    return shares


def fetch_index(secid_):
    txt = http_get(KLINE.format(secid=secid_, beg=BEG, end=END))
    rows = parse_kline(txt or "")
    return [{"date": r["date"], "close": r["close"]} for r in rows]


def main():
    os.makedirs(CACHE, exist_ok=True)
    t0 = datetime.now()
    lst = fetch_list()
    cands = [x for x in lst if is_hs300(x["name"])]
    cands.sort(key=lambda x: -x["size_yi"])
    print("ETF 总数 %d，沪深300 候选 %d 只" % (len(lst), len(cands)))

    hist, used = {}, []
    for x in cands:
        rows = fetch_etf_history(x["code"])
        if len(rows) < 30:
            continue
        hist[x["code"]] = rows
        used.append({"code": x["code"], "name": x["name"], "size_yi": round(x["size_yi"], 1),
                     "n": len(rows), "first": rows[0]["date"], "last": rows[-1]["date"],
                     "latest_share": rows[-1]["share"]})
        print("  %s %-16s %4d 日 %s~%s 最新 %.2f 亿份" % (
            x["code"], x["name"], len(rows), rows[0]["date"], rows[-1]["date"], rows[-1]["share"]))
        time.sleep(0.12)

    # 恒定成分（2024-07-01 与最新日均有的产品）为主口径；全量（含新发）作副口径
    core = [e["code"] for e in used if e["first"] <= "2024-07-03" and e["last"] >= "2026-11-05"]
    allc = [e["code"] for e in used]

    by_date_core, by_date_all = {}, {}
    for code in allc:
        for r in hist[code]:
            by_date_all.setdefault(r["date"], {})[code] = r["share"]
            if code in core:
                by_date_core.setdefault(r["date"], {})[code] = r["share"]

    series = []
    for d in sorted(by_date_all):
        c, a = by_date_core.get(d, {}), by_date_all[d]
        if len(c) >= max(2, int(len(core) * 0.8)):
            series.append({"date": d, "share": round(sum(c.values()), 2), "n": len(c),
                           "share_all": round(sum(a.values()), 2), "n_all": len(a)})

    sh = fetch_index("1.000001")
    hs = fetch_index("1.000300")
    hs_map = {r["date"]: r["close"] for r in hs}
    index = [{"date": r["date"], "sh": r["close"], "hs300": hs_map.get(r["date"])} for r in sh]

    # 校验：最新推份额 vs 东财 f84 快照
    vali = []
    for e in used[:6]:
        q = http_get(QUOTE.format(secid=secid(e["code"])))
        try:
            f84 = (json.loads(q)["data"]["f84"] or 0) / 1e8
        except Exception:
            continue
        vali.append({"code": e["code"], "name": e["name"],
                     "implied": round(e["latest_share"], 2), "f84": round(f84, 2),
                     "diff_pct": round((e["latest_share"] / f84 - 1) * 100, 2) if f84 else None})

    vals = [r["share"] for r in series]
    peak_i = max(range(len(series)), key=lambda i: vals[i])
    low_i = min(range(len(series)), key=lambda i: vals[i])

    # 疑似增持段识别：单日增幅 ≥1.0%，或连续 3 日累计 ≥2.0%，且段内净增 ≥10 亿份
    segs = []
    i = 1
    while i < len(series):
        r1 = series[i]["share"] / series[i - 1]["share"] - 1
        r3 = (series[i]["share"] / series[max(0, i - 3)]["share"] - 1) if i >= 3 else 0
        if r1 >= 0.01 or r3 >= 0.02:
            j = i
            # 向后延伸：后续仍在上行且未出现 3 日累计回落
            while j + 1 < len(series):
                nxt = series[j + 1]["share"] / series[j]["share"] - 1
                if nxt >= 0.002:
                    j += 1
                else:
                    break
            delta = series[j]["share"] - series[i - 1]["share"]
            if delta >= 10:
                segs.append({"start": series[i - 1]["date"], "end": series[j]["date"],
                             "days": j - i + 1, "delta": round(delta, 1),
                             "delta_pct": round((series[j]["share"] / series[i - 1]["share"] - 1) * 100, 2),
                             "idx_start": next((x["sh"] for x in index if x["date"] == series[i - 1]["date"]), None),
                             "idx_end": next((x["sh"] for x in index if x["date"] == series[j]["date"]), None)})
                i = j + 1
                continue
        i += 1

    out = {
        "meta": {"date": DATE, "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "elapsed_s": round((datetime.now() - t0).total_seconds(), 1),
                 "source": "东方财富 push2his（ETF/指数日线）+ push2 clist（清单）",
                 "method": "份额=成交量(手)×100÷换手率；逐日反推，非交易所直接披露",
                 "universe": "跟踪沪深300 的 ETF（名称含『沪深300』，剔除红利/低波/价值/成长/现金流/质量/等权/ESG/增强/A500 等）",
                 "n_core": len(core), "n_all": len(allc),
                 "rule": "单日份额增幅≥1.0%，或连续3日累计≥2.0%，且段内净增≥10亿份；相邻日合并"},
        "series": series, "index": index, "etfs": used, "validate": vali,
        "peak": {"date": series[peak_i]["date"], "val": series[peak_i]["share"]},
        "low": {"date": series[low_i]["date"], "val": series[low_i]["share"]},
        "latest": {"date": series[-1]["date"], "val": series[-1]["share"]},
        "segments": segs,
    }
    p = os.path.join(CACHE, "etf300_share.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(json.dumps({"status": "OK", "file": p, "n_core": len(core), "n_all": len(allc),
                      "series": len(series), "peak": out["peak"], "low": out["low"],
                      "latest": out["latest"], "segments": len(segs),
                      "validate": vali}, ensure_ascii=False))


if __name__ == "__main__":
    main()
