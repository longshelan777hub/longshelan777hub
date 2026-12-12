#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 沪深300ETF 合计份额（季度披露口径 + 最新快照）与上证/沪深300 日线。

为什么不是日频份额：
  东财 kline 的「换手率」字段用「最新流通份额」作分母，反推出来的份额恒等于当前份额
  （已实测：510300 在 2024-06~2026-11 各季末反推值恒为 464~466 亿份，与季报 969→893→241
   的实际变化完全不符），因此不能用于日频份额。
  交易所/东财均无公开日频份额历史接口（已试 datacenter 报表、天天基金 gmbd、集思录）。
  → 主口径改用「基金季报期末总份额」（真实披露，9 个季末点）+「2026-11-06 f84 快照合计」
    作为末端点；季度之间不插值，图上以阶梯线表示，并明确标注「日频份额暂未确认」。

数据源：天天基金 fundf10 gmbd（季报份额）、东财 push2 stock/get（f84 份额快照，2026-11-06）、
        东财 push2his kline（上证/沪深300 日线）。
输出：_cache/etf300_share_q.json
"""

import json
import os
import re
import urllib.request
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-06"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

GMBD = ("https://fundf10.eastmoney.com/FundArchivesDatas.aspx?type=gmbd&code={code}&rt=0.1")
QUOTE = ("https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f57,f58,f84,f116")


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
        return None
    return None


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def fetch_gmbd(code):
    txt = http_get(GMBD.format(code=code),
                   referer="https://fundf10.eastmoney.com/gmbd_%s.html" % code)
    if not txt:
        return []
    rows = re.findall(
        r"<td>(\d{4}-\d{2}-\d{2})</td><td class='tor'>([^<]*)</td><td class='tor'>([^<]*)</td>"
        r"<td class='tor'>([^<]*)</td>", txt)
    out = []
    for d, sub, red, share in rows:
        if d < "2024-06-30" or d > "2026-09-30":
            continue
        try:
            out.append({"date": d, "sub": float(sub.replace(",", "")),
                        "red": float(red.replace(",", "")),
                        "share": float(share.replace(",", ""))})
        except Exception:
            continue
    return sorted(out, key=lambda x: x["date"])


def fetch_f84(code):
    txt = http_get(QUOTE.format(secid=secid(code)))
    try:
        return round((json.loads(txt)["data"]["f84"] or 0) / 1e8, 2)
    except Exception:
        return None


def main():
    base = json.load(open(os.path.join(CACHE, "etf300_share.json"), encoding="utf-8"))
    etfs = base["etfs"]
    index = base["index"]

    out_etfs = []
    qsum, qn = {}, {}
    snap_sum = 0.0
    for e in etfs:
        q = fetch_gmbd(e["code"])
        s = fetch_f84(e["code"])
        e2 = dict(e)
        e2["q"] = q
        e2["f84"] = s
        out_etfs.append(e2)
        if s:
            snap_sum += s
        for r in q:
            qsum[r["date"]] = qsum.get(r["date"], 0.0) + r["share"]
            qn[r["date"]] = qn.get(r["date"], 0) + 1
        print("  %s %-18s 季报 %d 期 %s 快照 %.2f" % (
            e["code"], e["name"], len(q), (q[-1]["date"] if q else "-"), s or 0))

    qdates = sorted(qsum.keys())
    rows = [{"date": d, "share": round(qsum[d], 2), "n": qn[d]} for d in qdates]
    rows.append({"date": DATE, "share": round(snap_sum, 2), "n": len([x for x in out_etfs if x["f84"]])})

    # 指标
    qrows = rows[:-1]
    peak = max(qrows, key=lambda r: r["share"])
    low = min(qrows, key=lambda r: r["share"])
    latest = rows[-1]

    # 季度环比变化（增持段）
    segs = []
    for i in range(1, len(rows)):
        prev, cur = rows[i - 1], rows[i]
        delta = cur["share"] - prev["share"]
        pct = delta / prev["share"] * 100
        segs.append({"start": prev["date"], "end": cur["date"], "delta": round(delta, 1),
                     "pct": round(pct, 2), "kind": "q" if i < len(rows) - 1 else "snap",
                     "share_start": prev["share"], "share_end": cur["share"]})

    idx_map = {r["date"]: r["sh"] for r in index}
    for g in segs:
        g["idx_start"] = idx_map.get(g["start"])
        g["idx_end"] = idx_map.get(g["end"])

    out = {"meta": {"date": DATE,
                    "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "source": "天天基金 fundf10 gmbd（季报期末总份额）+ 东财 f84（2026-11-06 快照）+ 东财 kline（指数日线）",
                    "method": "季度披露值直接引用，不插值；末端点为 2026-11-06 f84 快照合计",
                    "universe": "跟踪沪深300 的 ETF（名称含『沪深300』，剔除红利/低波/价值/成长/现金流/质量/等权/ESG/增强 等），共 %d 只" % len(out_etfs),
                    "caveat": "日频份额无公开接口（换手率反推法实测失效），季度之间不插值；季报日期点与快照点口径不同，差异需谨慎解读"},
           "quarterly": rows[:-1], "snapshot": rows[-1], "segments": segs,
           "peak": peak, "low": low, "latest": latest,
           "index": index, "etfs": out_etfs}
    p = os.path.join(CACHE, "etf300_share_q.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(json.dumps({"status": "OK", "file": p, "quarterly": rows[:-1],
                      "snapshot": rows[-1], "peak": peak, "low": low}, ensure_ascii=False))


if __name__ == "__main__":
    main()
