#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用重建的 11-18 收盘快照覆盖 close_2026-11-18.json 的 metrics/行业/资金流（原文件误含 11-19 盘中）。"""

import importlib.util
import json
import os

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-18"
PREV = "2026-11-17"

spec = importlib.util.spec_from_file_location("w", os.path.join(RD, "2026-11-18_宽度数据.py"))
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

snap = json.load(open(os.path.join(CACHE, "close_snapshot_%s.json" % DATE), encoding="utf-8"))
pmc = json.load(open(os.path.join(CACHE, "close_%s.json" % PREV), encoding="utf-8"))
m = W.compute(snap)

pool = W.fetch_pool("getTopicZTPool") or {}
dtp = W.fetch_pool("getTopicDTPool") or {}
zb = W.fetch_pool("getTopicZBPool") or {}
p = pool.get("pool") or []
lb = [int(W.to_f(s.get("lbc")) or 1) for s in p]
levels = {}
for v in lb:
    levels[str(v)] = levels.get(str(v), 0) + 1
m.update({
    "zt_tc": pool.get("tc") or 0, "dt_tc": dtp.get("tc") or 0, "zb_tc": zb.get("tc") or 0,
    "yizi": sum(1 for s in p if (W.to_f(s.get("fbt")) or 999999) <= 93000
                and (W.to_f(s.get("zbc")) or 0) == 0),
    "st": sum(1 for s in p if "ST" in (s.get("n") or "").upper()),
    "max_lbc": max(lb) if lb else None, "lianban": sum(1 for v in lb if v >= 2),
    "shouban": sum(1 for v in lb if v == 1), "levels": levels,
    "zb_rate": round((zb.get("tc") or 0) / ((pool.get("tc") or 0) + (zb.get("tc") or 0)) * 100, 1)
    if (pool.get("tc") or zb.get("tc")) else None,
    "zt_names": [(s.get("c"), s.get("n"), int(W.to_f(s.get("lbc")) or 1)) for s in p][:40],
    "dt_names": [(s.get("c"), s.get("n")) for s in (dtp.get("pool") or [])][:40],
})

mp = json.load(open(os.path.join(CACHE, "em_industry_2026-11-05.json"), encoding="utf-8"))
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
    if n >= 3:
        inds.append({"name": name, "up": a["up"], "down": a["down"], "flat": a["flat"],
                     "total": n, "red_pct": round(a["up"] / n * 100, 2)})
cand = sorted([x for x in inds if x["total"] >= 5], key=lambda x: (-x["red_pct"], -x["total"]))
top5, bot5 = cand[:5], cand[-5:][::-1]

funds = W.fetch_funds()

pth = os.path.join(CACHE, "close_%s.json" % DATE)
d = json.load(open(pth, encoding="utf-8"))
d["metrics"] = m
d["prev"] = pmc["metrics"]
d["prev_indices"] = pmc["indices"]
d["prev_industry"] = pmc.get("industry_top5")
d["industry_top5"], d["industry_bottom5"] = top5, bot5
d["industry_all"] = sorted(inds, key=lambda x: -x["total"])[:40]
d["funds"] = funds
d["snapshot_at"] = snap["fetched_at"]
d["snapshot_source"] = "东财日K(fqt=1)逐只重建 11-18 收盘（新浪实时快照为 11-19 盘中，已弃用）"
d["trace"] = [t for t in d.get("trace") or [] if t.get("指标") != "全A收盘快照"] + [
    {"指标": "全A收盘快照", "接口": "同花顺日K(/02/后复权) 逐只 + 东财 kline(fqt=1) 兜底",
     "取数时间": snap["fetched_at"], "参数": "样本=11-17 代码全集 %d 只" % snap["universe"],
     "样本": "同花顺 %d｜东财兜底 %d｜失败 %d"
               % (snap["universe"] - snap["fallback_em"] - snap["miss"], snap["fallback_em"], snap["miss"])}]
d["generated_at"] = snap["fetched_at"]
json.dump(d, open(pth, "w", encoding="utf-8"), ensure_ascii=False)

print("样本 全量 %d / 有效 %d（11-17 有效 %d）" % (len(snap["rows"]), m["total"], pmc["metrics"]["total"]))
print("红盘率 %.2f%%（前值 %.2f）" % (m["red_pct"], pmc["metrics"]["red_pct"]))
print("U/D/F %d/%d/%d  UA/DA %.1f/%.1f 亿  成交额 %.1f 亿"
      % (m["up"], m["down"], m["flat"], m["up_amt_yi"], m["dn_amt_yi"], m["amt_all_yi"]))
print("TRIN 额 %.3f（前 %.3f）｜量 %.3f（前 %.3f）"
      % (m["trin_amt"], pmc["metrics"]["trin_amt"], m["trin_vol"], pmc["metrics"]["trin_vol"]))
print("涨停/跌停/炸板 %s/%s/%s 资金 %s" % (m["zt_tc"], m["dt_tc"], m["zb_tc"], funds.get("all")))
print("兜底 %d｜失败 %d" % (snap["fallback_em"], snap["miss"]))
