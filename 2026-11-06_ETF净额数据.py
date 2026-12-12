#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 ETF 资金净额与分类统计（东财 ETF 列表，主力资金口径）。

口径：
  ETF 净额 = 东财 f62「主力净流入」（超大单+大单成交方向净额，逐笔口径，元）
  —— 这是「盘中大单资金净额」，**不等于**份额申赎净额（份额变化×净值）。
  份额变化历史未取到，标「暂未确认」。
  规模 = 东财 f21（流通市值，份额×净值近似，元）。
数据：东方财富 push2 clist（b:MK0021 股票型 ETF、b:MK0023 跨境/商品等 ETF），
     取数时间见输出；货币 ETF（b:MK0022）不计入。
输出：_cache/etf_2026-11-06.json
"""

import json
import os
import time
import urllib.request
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(BASE, "reports", "_cache")
DATE = "2026-11-06"
UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}
LIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn={pn}&pz=100&po=1&np=1&fltt=2&invt=2"
        "&fid=f3&fs={fs}&fields=f12,f14,f2,f3,f5,f6,f21,f62")


def get(u):
    for _ in range(3):
        try:
            r = urllib.request.Request(u, headers=UA)
            return json.loads(urllib.request.urlopen(r, timeout=20).read().decode("utf-8", "replace"))
        except Exception:
            time.sleep(0.4)
    return {}


def fetch_all():
    rows, t0 = [], datetime.now()
    for fs in ("b:MK0021", "b:MK0023"):
        for pn in range(1, 20):
            d = get(LIST.format(pn=pn, fs=fs))
            diff = (d.get("data") or {}).get("diff") or []
            if not diff:
                break
            rows += diff
            time.sleep(0.08)
    uniq = {}
    for x in rows:
        uniq[(x.get("f12"), x.get("f14"))] = x
    rows = list(uniq.values())
    return rows, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), round((datetime.now() - t0).total_seconds(), 1)


def group_of(name, code):
    n = name
    if any(k in n for k in ("恒生", "港股", "纳指", "纳斯达克", "标普", "中概", "日经", "德国",
                            "法国", "美国", "亚太", "东南亚", "越南", "沙特", "印度", "海外",
                            "全球", "黄金", "原油", "商品", "道琼斯")):
        return "跨境/商品"
    if "A500" in n and not any(k in n for k in ("红利", "低波", "现金流", "价值", "成长")):
        return "中证A500"
    if "沪深300" in n or n.startswith("300ETF"):
        return "沪深300"
    if "上证50" in n:
        return "上证50"
    if "科创50" in n:
        return "科创50"
    if "创业板" in n:
        return "创业板指"
    if "中证500" in n and not any(k in n for k in ("价值", "成长", "低波", "现金流", "等权", "质量")):
        return "中证500"
    if "中证1000" in n or n.startswith("1000"):
        return "中证1000"
    if any(k in n for k in ("中证2000", "国证2000", "中证800", "中证100", "上证180", "深证100",
                            "深证50", "深300", "深证主板50", "双创", "科创创业", "创50", "北证50",
                            "A50", "A100", "中证全指", "中证A股", "沪港深", "央视50", "漂亮50",
                            "基本面50", "500等权", "民企300", "ESG300", "MSCI", "1000增强")):
        return "其他宽基"
    return "行业/主题"


def main():
    rows, at, el = fetch_all()
    prods = []
    for x in rows:
        net = x.get("f62")
        if net is None:
            continue
        prods.append({"code": x.get("f12"), "name": x.get("f14"), "pct": x.get("f3"),
                      "amt": (x.get("f6") or 0), "size": (x.get("f21") or 0),
                      "net": net, "group": group_of(x.get("f14") or "", x.get("f12") or "")})
    groups = {}
    for p in prods:
        g = groups.setdefault(p["group"], {"net": 0.0, "amt": 0.0, "size": 0.0, "n": 0,
                                           "up": 0, "down": 0})
        g["net"] += p["net"]
        g["amt"] += p["amt"]
        g["size"] += p["size"]
        g["n"] += 1
        if (p["pct"] or 0) > 0:
            g["up"] += 1
        elif (p["pct"] or 0) < 0:
            g["down"] += 1
    out_g = [{"name": k, "net_yi": round(v["net"] / 1e8, 2), "amt_yi": round(v["amt"] / 1e8, 1),
              "size_yi": round(v["size"] / 1e8, 1), "n": v["n"], "up": v["up"], "down": v["down"],
              "red_pct": round(v["up"] / max(v["up"] + v["down"], 1) * 100, 2)}
             for k, v in groups.items()]
    out_g.sort(key=lambda x: -x["net_yi"])
    total = {"net_yi": round(sum(p["net"] for p in prods) / 1e8, 2),
             "amt_yi": round(sum(p["amt"] for p in prods) / 1e8, 1),
             "size_yi": round(sum(p["size"] for p in prods) / 1e8, 1),
             "n": len(prods)}
    big = [p for p in prods if p["size"] >= 5e9]
    detail = []
    for p in big:
        detail.append({"code": p["code"], "name": p["name"], "group": p["group"],
                       "net_yi": round(p["net"] / 1e8, 2), "size_yi": round(p["size"] / 1e8, 1),
                       "pct": p["pct"], "amt_yi": round(p["amt"] / 1e8, 1)})
    detail.sort(key=lambda x: -x["net_yi"])
    meta = {"date": DATE, "fetched_at": at, "elapsed_s": el,
            "source": "东方财富 push2 clist（b:MK0021 / b:MK0023）",
            "field": "f62 主力净流入（元）、f21 流通市值、f3 涨跌幅、f6 成交额",
            "universe": "股票型+跨境/商品 ETF，剔除货币 ETF", "n": len(prods)}
    with open(os.path.join(CACHE, "etf_%s.json" % DATE), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "total": total, "groups": out_g,
                   "top_in": detail[:10], "top_out": detail[-10:][::-1],
                   "detail": detail}, f, ensure_ascii=False)
    print(json.dumps({"meta": meta, "total": total,
                      "groups": [{k: g[k] for k in ("name", "net_yi", "n", "red_pct")} for g in out_g],
                      "top_in": [(x["name"], x["net_yi"], x["size_yi"]) for x in detail[:6]],
                      "top_out": [(x["name"], x["net_yi"], x["size_yi"]) for x in detail[-6:][::-1]]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
