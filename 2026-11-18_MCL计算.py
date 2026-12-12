#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""麦克连指标 MCL：按截图参数（N1=19, N2=39, DIF=ADVANCE-DECLINE）重算 2026-11-18。

历史回补：同花顺 v6 日K（/02/ 后复权，日收益与真实涨跌幅等价）逐只取最近 140 个交易日，
用同一批数据逐日统计「上涨家数 / 下跌家数」，一次覆盖 EMA39 收敛所需长度，并补齐 11-05 等缺口。

EMA 采用通达信口径：EMA_t = (2*X_t + (N-1)*EMA_{t-1}) / (N+1)，首值 = 序列首日 DIF。
样本口径（图中未规定，单独标注）：
  沪市A股 = 6 开头（含 688/605 等）
  全A     = 沪 + 深 + 京

输出：_cache/mcl_series_2026-11-18.json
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
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"


def curl(url, referer, timeout="12"):
    p = subprocess.run(["curl", "-s", "--max-time", timeout, "-A", UA,
                        "-H", "Referer: " + referer, url], capture_output=True)
    return p.stdout or b""


def hist(code):
    u = "http://d.10jqka.com.cn/v6/line/hs_%s/02/last.js" % code
    for i in range(2):
        txt = curl(u, "http://stockpage.10jqka.com.cn/").decode("utf-8", "replace")
        if "(" in txt and ")" in txt:
            try:
                data = json.loads(txt[txt.index("(") + 1:txt.rindex(")")])["data"].split(";")
            except Exception:
                data = []
            rows = []
            for ln in data:
                f = ln.split(",")
                if len(f) >= 5 and f[0].isdigit() and len(f[0]) == 8:
                    try:
                        c = float(f[4])
                    except ValueError:
                        continue
                    if c > 0:
                        rows.append((f[0], c))
            return rows
        time.sleep(0.4 * (i + 1))
    return []


def job(code):
    return code, hist(code)


def main():
    prev = json.load(open(os.path.join(CACHE, "sina_snapshot_2026-11-17_close.json"), encoding="utf-8"))
    codes = [r["code"] for r in prev["rows"]]
    sh = [c for c in codes if c.startswith("6")]
    print("样本池 %d 只（沪市 %d）" % (len(codes), len(sh)), flush=True)

    raw_p = os.path.join(CACHE, "ths_hist_2026-11-19.json")
    series = {}
    if os.path.exists(raw_p):
        series = {k: [tuple(x) for x in v]
                  for k, v in json.load(open(raw_p, encoding="utf-8")).items()}
        print("复用历史缓存 %d 只" % len(series), flush=True)
    t0, done = time.time(), 0
    todo = [c for c in codes if not series.get(c)]
    with ThreadPoolExecutor(max_workers=8) as ex:
        for code, rows in ex.map(job, todo):
            done += 1
            if rows:
                series[code] = rows
            if done % 800 == 0:
                print("  进度 %d/%d %.0fs" % (done, len(todo), time.time() - t0), flush=True)
    print("首轮取到 %d 只，耗时 %.0fs" % (len(series), time.time() - t0), flush=True)
    # 补漏：慢速重试
    for rnd in range(3):
        miss = [c for c in codes if not series.get(c)]
        if not miss:
            break
        print("  第 %d 轮补漏 %d 只" % (rnd + 1, len(miss)), flush=True)
        with ThreadPoolExecutor(max_workers=4) as ex:
            for code, rows in ex.map(job, miss):
                if rows:
                    series[code] = rows
        time.sleep(2)
    json.dump({k: [list(x) for x in v] for k, v in series.items()},
              open(raw_p, "w", encoding="utf-8"), ensure_ascii=False)
    print("最终取到 %d 只 / 待取 %d" % (len(series), len(codes)), flush=True)

    # 逐日统计：按各股自身相邻两日收盘比较（当日无数据的股票自然不计入）
    def build(cs):
        by_date = {}
        for c in cs:
            rows = series.get(c) or []
            for i in range(1, len(rows)):
                d, pct = rows[i][0], rows[i][1] / rows[i - 1][1] - 1
                if d > DATE.replace("-", ""):
                    continue
                a = by_date.setdefault(d, [0, 0, 0])
                a[0 if pct > 1e-9 else 1 if pct < -1e-9 else 2] += 1
        return {d: {"up": v[0], "down": v[1], "flat": v[2], "dif": v[0] - v[1]}
                for d, v in sorted(by_date.items())}

    allser = build([c for c in series])
    shser = build([c for c in series if c.startswith("6")])

    def ema(difs, n):
        a = 2.0 / (n + 1)
        e = difs[0]
        out = [e]
        for x in difs[1:]:
            e = a * x + (1 - a) * e
            out.append(e)
        return out

    res = {}
    for name, s in (("沪市A股", shser), ("全A", allser)):
        ds = sorted(s)
        difs = [s[d]["dif"] for d in ds]
        e1, e2 = ema(difs, 19), ema(difs, 39)
        res[name] = {"dates": ds, "series": s,
                     "ema19": e1, "ema39": e2,
                     "mcl": [a - b for a, b in zip(e1, e2)],
                     "today": DATE if DATE in s else ds[-1],
                     "rows": len(ds)}
        i = ds.index(res[name]["today"])
        print("\n[%s] 序列 %d 个交易日：%s → %s" % (name, len(ds), ds[0], ds[-1]))
        print("  当日 上涨 %d 下跌 %d 平盘 %d  DIF %d"
              % (s[ds[i]]["up"], s[ds[i]]["down"], s[ds[i]]["flat"], difs[i]))
        print("  EMA19 %.6f  EMA39 %.6f  MCL %.6f"
              % (e1[i], e2[i], e1[i] - e2[i]))
        print("  前一日 MCL %.6f" % (e1[i - 1] - e2[i - 1]))
        print("  种子影响：EMA39 首值权重 %.2e" % ((1 - 2 / 40) ** (i)))

    res["meta"] = {"fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                   "source": "同花顺 v6 日K /02/（后复权）逐只 140 日",
                   "params": {"N1": 19, "N2": 39, "ema": "TDX: (2X+(N-1)E)/(N+1), 首值=首日DIF"},
                   "stocks": len(series)}
    json.dump(res, open(os.path.join(CACHE, "mcl_series_%s.json" % DATE), "w",
                        encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
