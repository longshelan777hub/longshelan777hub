#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-05 A股复盘渲染：读取 _cache/review_2026-11-05.json，生成
  reports/2026-11-05_复盘总览图.png（可直接发微信）
  reports/2026-11-05_A股复盘.html（自包含，内嵌 SVG）
  reports/2026-11-05_A股复盘.md
不重新取数；所有数字来自复盘数据脚本的落盘结果。
"""

import importlib.util
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
DATE = "2026-11-05"

spec = importlib.util.spec_from_file_location(
    "bw", os.path.join(REPORT_DIR, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)

Cv = bw.Cv
UP_RED, DOWN_GREEN, NEU_AMBER, NEU_BLUE = bw.UP_RED, bw.DOWN_GREEN, bw.NEU_AMBER, bw.NEU_BLUE
INK_H, MUTED, GRID, FLAT_GRAY = bw.INK_H, bw.MUTED, bw.GRID, bw.FLAT_GRAY
esc, arrow = bw.esc, bw.arrow
SLATE = (116, 128, 142)

W, H = 1440, 1320


def fmt(v, dec=2):
    return "—" if v is None else ("%.*f" % (dec, v))


def pct_col(v):
    return UP_RED if (v or 0) >= 0 else DOWN_GREEN


# ---------------- 图形 ----------------

def draw(cv, r):
    m, p = r["metrics"], r["prev"]
    idx = sorted(r["indices"], key=lambda x: -(x["pct"] or -99))
    vol, conc, pool, flow = r["volume"], r["concentration"], r["pool"], r["flow"]

    # 标题
    cv.text(44, 20, "2026-11-05 A股收盘复盘", 25, INK_H, bold=True)
    cv.text(44, 56, "周四 · 收盘截面 · 有效样本 %d 只（沪深 %d + 北交所 %d，停牌 %d 只已剔除）"
            % (m["total"], m["hs"], m["bj"], m["suspended"]), 11, MUTED)
    cv.text(44, 76, "普涨·宽度极强　红盘率 %.2f%%　TRIN(成交额) %.3f（昨 %.3f）　涨停 %d / 跌停 %d　"
                    "全A成交额 %.1f 亿" % (m["red_pct"], m["trin_amt"], p["trin"],
                                          m["zt_tc"], m["dt_tc"], m["amt_all_yi"]),
            11, INK_H)

    # KPI 卡片
    cards = [
        ("红盘率（上涨占比）", "%.2f%%" % m["red_pct"],
         "%s｜昨 %.2f%%" % (arrow(m["red_pct"] - p["red_pct"], "pp"), p["red_pct"]), NEU_AMBER),
        ("TRIN（成交额口径）", "%.3f" % m["trin_amt"],
         "昨 %.3f（%s）" % (p["trin"], arrow(m["trin_amt"] - p["trin"], "", 3)), NEU_BLUE),
        ("上涨 / 下跌（家）", "%d / %d" % (m["up"], m["down"]),
         "平盘 %d｜家数比 %.2f" % (m["flat"], m["ratio"]), INK_H),
        ("涨停 / 跌停（家）", "%d / %d" % (m["zt_tc"], m["dt_tc"]),
         "一字板 %d｜炸板 %s" % (m["zt_yizi"], pool.get("zb_tc") or "—"), INK_H),
        ("全A成交额（亿元）", "%.1f" % m["amt_all_yi"],
         "昨 %.1f（%s）" % (p["amt_yi"], arrow(vol["diff"], "", 1)), INK_H),
    ]
    cw, gap, cy, ch = 262, 10, 94, 96
    for i, (label, val, sub, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=9)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 14, cy + 12, label, 10, MUTED)
        cv.text(x + 14, cy + 34, val, 23, col, bold=True)
        cv.text(x + 14, cy + 72, sub, 9, (90, 90, 90))

    # ---- 指数 ----
    px, py, pw, ph = 44, 206, 656, 336
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "指数表现：中证1000 / 北证50 领涨，沪深300、上证靠后", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨　绿=下跌　｜　成交额为指数口径（腾讯），与全A口径略有差异", 9.5, MUTED)
    x0, y0 = px + 118, py + 66
    bw_w = 318
    lo, hi = -0.4, 2.4
    def xi(v):
        return x0 + (v - lo) / (hi - lo) * bw_w
    for g in (0, 1, 2):
        cv.line(xi(g), y0 - 4, xi(g), y0 + 7 * 35 - 6, GRID, 1)
        cv.text(xi(g), y0 - 8, "%d%%" % g, 8.5, MUTED, ha="middle", va="bottom")
    cv.text(px + 16, y0 - 10, "指数", 8.5, MUTED)
    cv.text(px + pw - 16, y0 - 10, "成交额（亿）", 8.5, MUTED, ha="right")
    for i, it in enumerate(idx):
        y = y0 + i * 35
        v = it["pct"] or 0
        col = pct_col(v)
        cv.line(xi(0), y, xi(0), y + 22, (205, 205, 205), 1)
        if v >= 0:
            cv.rect(xi(0), y, max(xi(v) - xi(0), 1.5), 22, fill=col, r=2)
        else:
            cv.rect(xi(v), y, xi(0) - xi(v), 22, fill=col, r=2)
        cv.text(px + 16, y + 3, it["name"], 10.5, INK_H)
        cv.text(x0 + bw_w + 58, y + 3, "%+.2f%%" % v, 10.5, col, ha="right", bold=True)
        cv.text(px + pw - 16, y + 3, "%.0f" % (it["amount_yi"] or 0), 10, MUTED, ha="right")

    # ---- 涨跌幅分布 ----
    px, py, pw, ph = 712, 206, 684, 336
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "涨跌幅分布：0~3% 单区间占 56.6%", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨区间　绿=下跌区间　灰=平盘　｜　有效样本 %d 只" % m["total"], 9.5, MUTED)
    hist = m["hist"]
    labels = ["≤-7%", "-7~-5", "-5~-3", "-3~0", "平盘", "0~3", "3~5", "5~7", "≥7%"]
    colors = [DOWN_GREEN, DOWN_GREEN, DOWN_GREEN, DOWN_GREEN, FLAT_GRAY,
              UP_RED, UP_RED, UP_RED, UP_RED]
    ymax, x0, y0 = 3200, px + 46, py + 80
    plot_w, plot_h = pw - 74, ph - 142
    slot = plot_w / 9
    bw_w = slot * 0.54
    for g in range(0, ymax + 1, 800):
        y = y0 + plot_h - g / ymax * plot_h
        cv.line(x0, y, x0 + plot_w, y, GRID, 1)
        cv.text(x0 - 6, y - 3, "%d" % g, 8.5, MUTED, ha="right", va="bottom")
    for i, v in enumerate(hist):
        cx = x0 + slot * (i + 0.5)
        h = v / ymax * plot_h
        cv.rect(cx - bw_w / 2, y0 + plot_h - h, bw_w, max(h, 1), fill=colors[i], r=2)
        if v >= 300:
            cv.text(cx, y0 + plot_h - h + 4, "%d" % v, 10, (255, 255, 255), ha="middle", bold=True)
        elif v >= 60:
            cv.text(cx, y0 + plot_h - h - 4, "%d" % v, 8, colors[i], ha="middle", va="bottom")
        cv.text(cx, y0 + plot_h + 8, labels[i], 8.5, INK_H, ha="middle")
        cv.text(cx, y0 + plot_h + 21, "%.1f%%" % (v / sum(hist) * 100), 7.8, MUTED, ha="middle")

    # ---- 行业前5/后5 ----
    px, py, pw, ph = 44, 556, 656, 300
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "行业宽度：成长制造全面红盘，资源金融逆势走弱", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "东财二级行业　红盘率（%）　括号为行业家数　｜　仅列 ≥5 只行业", 9.5, MUTED)
    rows = r["industry_top5"] + r["industry_bottom5"]
    y0, bar_x, bar_w = py + 62, px + 104, 372
    rh = (ph - 74) / 10
    for i, it in enumerate(rows):
        y = y0 + i * rh
        col = NEU_AMBER if i < 5 else SLATE
        if i == 5:
            cv.line(px + 16, y - 3, px + pw - 16, y - 3, (228, 228, 228), 1)
            cv.text(px + 16, y + 1, "后5弱", 9, SLATE)
        cv.text(bar_x - 8, y + 5, it["name"][:8], 9.5, INK_H, ha="right", va="middle")
        cv.rect(bar_x, y, bar_w * it["red_pct"] / 100.0, rh - 6, fill=col, r=2)
        cv.text(bar_x + bar_w * it["red_pct"] / 100.0 + 6, y + 4,
                "%.1f%%（%d只）" % (it["red_pct"], it["total"]), 8.8, col, va="middle")

    # ---- 成交额 ----
    px, py, pw, ph = 712, 556, 684, 300
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "量能：21188.8 亿，较昨日 +4.0%、较近6日均值 +22.4%", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "单位：亿元　｜　前6日为历史库成交额，今日为收盘实算　｜　虚线=近6日均值 %.0f 亿"
            % vol["mean6"], 9.5, MUTED)
    seq = [(d[5:], v) for d, v in vol["seq"]] + [("11-05", m["amt_all_yi"])]
    ymax, x0, y0 = 23000, px + 58, py + 74
    plot_w, plot_h = pw - 90, ph - 138
    slot = plot_w / len(seq)
    bw_w = slot * 0.5
    for g in range(0, ymax + 1, 5000):
        y = y0 + plot_h - g / ymax * plot_h
        cv.line(x0, y, x0 + plot_w, y, GRID, 1)
        cv.text(x0 - 6, y - 3, "%d" % g, 8.5, MUTED, ha="right", va="bottom")
    for i, (lab, v) in enumerate(seq):
        cx = x0 + slot * (i + 0.5)
        h = v / ymax * plot_h
        col = (198, 118, 30) if i == len(seq) - 1 else NEU_AMBER
        cv.rect(cx - bw_w / 2, y0 + plot_h - h, bw_w, h, fill=col, r=2)
        cv.text(cx, y0 + plot_h - h + 10, "%d" % v, 8.4, (255, 255, 255),
                ha="middle", bold=(i == len(seq) - 1))
        cv.text(cx, y0 + plot_h + 8, lab, 8.5, INK_H if i == len(seq) - 1 else MUTED, ha="middle")
    ym = y0 + plot_h - vol["mean6"] / ymax * plot_h
    cv.dash(x0, ym, x0 + plot_w, ym, NEU_BLUE, 1, 6, 4)

    # ---- 宽度趋势 ----
    px, py, pw, ph = 44, 870, 856, 328
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "近11个交易日：红盘率（柱）与 TRIN 成交额口径（线）", 14.5, INK_H, bold=True)
    lx = px + 520
    cv.rect(lx, py + 14, 11, 11, fill=NEU_AMBER, r=2)
    cv.text(lx + 17, py + 12, "红盘率（左轴）", 9, (85, 85, 85))
    cv.line(lx + 128, py + 20, lx + 146, py + 20, NEU_BLUE, 2)
    cv.text(lx + 152, py + 12, "TRIN（右轴）", 9, (85, 85, 85))
    win = [(d, rec) for d, rec in r["window"]]
    pts = win + [(DATE, {"red_pct": m["red_pct"], "trin": m["trin_amt"]})]
    x0, y0 = px + 52, py + 66
    plot_w, plot_h = pw - 104, ph - 120
    slot = plot_w / len(pts)
    bw_w = slot * 0.44
    trs = [d["trin"] for _, d in pts if d.get("trin") is not None]
    lo = min(trs + [1.0])
    hi = max(trs + [1.0])
    pad = (hi - lo) * 0.2 or 0.1
    lo, hi = max(0, lo - pad), hi + pad
    for g in (0, 25, 50, 75, 100):
        y = y0 + plot_h - g / 100 * plot_h
        cv.line(x0, y, x0 + plot_w, y, GRID, 1)
        cv.text(x0 - 6, y - 3, "%d%%" % g, 8, NEU_AMBER, ha="right", va="bottom")
    for tv in (0, 1, 2, 3):
        if lo <= tv <= hi:
            y = y0 + plot_h - (tv - lo) / (hi - lo) * plot_h
            cv.text(x0 + plot_w + 6, y - 3, "%.0f" % tv, 7.5, NEU_BLUE, ha="left", va="bottom")
    line = []
    for i, (d, rec) in enumerate(pts):
        cx = x0 + slot * (i + 0.5)
        today = d == DATE
        rp = rec.get("red_pct")
        if rp is not None:
            h = rp / 100 * plot_h
            col = (198, 118, 30) if today else NEU_AMBER
            cv.rect(cx - bw_w / 2, y0 + plot_h - h, bw_w, max(h, 1), fill=col, r=2)
            if today:
                cv.text(cx, y0 + plot_h - h + 44, "%.1f" % rp, 10, (255, 255, 255), ha="middle", bold=True)
            elif h > 30:
                cv.text(cx, y0 + plot_h - h - 4, "%.0f" % rp, 8.2, (150, 100, 30), ha="middle", va="bottom")
        tr = rec.get("trin")
        if tr is not None:
            line.append((i, cx, y0 + plot_h - (tr - lo) / (hi - lo) * plot_h, tr))
        cv.text(cx, y0 + plot_h + 9, d[5:], 8, INK_H if today else MUTED, ha="middle",
                bold=today)
    seg = []
    prev_i = None
    for i, cx, cy, tr in line:
        if prev_i is not None and i != prev_i + 1:
            if len(seg) > 1:
                cv.poly(seg, NEU_BLUE, 1.8)
            seg = []
        seg.append((cx, cy))
        prev_i = i
        cv.dot(cx, cy, 3.4, NEU_BLUE)
    if len(seg) > 1:
        cv.poly(seg, NEU_BLUE, 1.8)
    if line:
        i, cx, cy, tr = line[-1]
        cv.dot(cx, cy, 5, NEU_BLUE)
        cv.text(cx, cy - 12, "%.2f" % tr, 10.5, NEU_BLUE, ha="middle", va="bottom", bold=True)

    # ---- 资金与情绪 ----
    px, py, pw, ph = 912, 870, 484, 328
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "资金面与情绪", 14.5, INK_H, bold=True)
    lines = []
    if flow.get("available"):
        lines.append(("两市主力净流入  %+.2f 亿" % flow["main"], NEU_BLUE, True))
        lines.append(("沪 %+.2f 亿 ｜ 深 %+.2f 亿" % (flow["sh_main"], flow["sz_main"]), MUTED, False))
        lines.append(("超大单 %+.2f 亿 ｜ 大单 %+.2f 亿" % (flow["super"], flow["large"]), INK_H, False))
        lines.append(("中单 %+.2f 亿 ｜ 小单 %+.2f 亿" % (flow["mid"], flow["small"]), INK_H, False))
    else:
        lines.append(("主力资金：暂未确认", MUTED, False))
    lines.append(("板块资金：暂未确认（接口 502）", MUTED, False))
    lines.append(("北向：暂未确认（不再逐日披露）", MUTED, False))
    lines.append(("连板 %s 家（≥2板），最高 %s 板" % (pool.get("lianban"), pool.get("max_lbc")), INK_H, True))
    lines.append(("首板 %s 家 ｜ 一字板 %d 只" % (pool.get("shouban"), m["zt_yizi"]), INK_H, False))
    lines.append(("炸板 %s 家，炸板率 %.1f%%" % (pool.get("zb_tc"), pool.get("zb_rate") or 0), INK_H, False))
    lines.append(("Top10 成交额占比 %.2f%%" % conc["top10_share"], NEU_BLUE, True))
    lines.append(("分母 %.1f 亿（上涨+下跌成交额）" % (m["up_amt_yi"] + m["dn_amt_yi"]), MUTED, False))
    lines.append(("前三：%s" % "、".join(x["name"] for x in conc["top10"][:3]), MUTED, False))
    yy = py + 44
    for txt, col, bold in lines:
        cv.text(px + 16, yy, txt, 9.6, col, bold=bold)
        yy += 21

    # 脚注
    note = [
        "口径：红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母；"
        "分布区间为半开区间。",
        "成交额 %.1f 亿为上涨+下跌股成交额（平盘股另 %.1f 亿未计入）；集中度分母同此口径。"
        % (m["amt_all_yi"], conc["flat_amt_yi"]),
        "数据：新浪全A快照 16:15:36（收盘）｜宽度/行业 16:55 缓存｜东财涨跌停·炸板池 %s｜"
        "东财指数资金流 %s｜腾讯指数｜前值 breadth_history.json。" % (pool.get("fetched_at") or "—",
                                                              flow.get("fetched_at") or "—"),
        "暂未确认：板块资金流（东财接口 502）；北向逐日净买入（沪深港通自 2024-08 起停止披露）。",
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(note):
        cv.text(44, 1212 + i * 16, s, 9, (128, 128, 128))


# ---------------- HTML / Markdown ----------------

def table(head, rows, cls=""):
    th = "".join("<th>%s</th>" % h for h in head)
    tr = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
    return "<table class='%s'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (cls, th, tr)


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(out)


def build(r, svg):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    vol, conc, pool, flow = r["volume"], r["concentration"], r["pool"], r["flow"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]

    idx_rows = [[x["name"], "%.2f" % (x["price"] or 0), "%+.2f%%" % (x["pct"] or 0),
                 "%.1f" % (x["amount_yi"] or 0)] for x in sorted(idx, key=lambda z: -(z["pct"] or 0))]
    breadth_rows = [
        ["上涨 / 下跌 / 平盘", "%d / %d / %d" % (m["up"], m["down"], m["flat"]),
         "%d / %d / %d" % (p["up"], p["down"], p["flat"]), "上涨 +%d，下跌 %d" % (m["up"] - p["up"], m["down"] - p["down"])],
        ["红盘率", "%.2f%%" % m["red_pct"], "%.2f%%" % p["red_pct"], "%s" % arrow(m["red_pct"] - p["red_pct"], "pp")],
        ["TRIN（成交额口径·主）", "%.3f" % m["trin_amt"], "%.3f" % p["trin"], "%s" % arrow(m["trin_amt"] - p["trin"], "", 3)],
        ["TRIN（成交量口径·副）", "%.3f" % m["trin_vol"], "暂未确认", "历史库无量口径记录"],
        ["涨跌家数比", "%.2f" % m["ratio"], "%.2f" % p["ratio"], "%s" % arrow(m["ratio"] - p["ratio"], "")],
        ["涨停 / 跌停", "%d / %d" % (m["zt_tc"], m["dt_tc"]), "%s / %s" % (p["zt_tc"], p["dt_tc"]),
         "涨停 %d，跌停 %d" % (m["zt_tc"] - p["zt_tc"], m["dt_tc"] - p["dt_tc"])],
        ["全A成交额", "%.1f 亿" % m["amt_all_yi"], "%.1f 亿" % p["amt_yi"],
         "%+.1f 亿（%+.2f%%）" % (vol["diff"], vol["pct"])],
    ]
    dist_rows = [[lab, "%d" % v, "%.1f%%" % (v / sum(m["hist"]) * 100)]
                 for lab, v in zip(["≤-7%", "(-7,-5]", "(-5,-3]", "(-3,0)", "0（平盘）",
                                    "(0,3]", "(3,5]", "(5,7]", "≥7%"], m["hist"])]
    ind_rows = [[x["name"], "%d 只" % x["total"], "%.2f%%" % x["red_pct"]] for x in top5 + bot5]
    flow_rows = [
        ["两市主力净流入", "%+.2f 亿" % flow["main"], "东财指数资金流（沪+深）"],
        ["超大单 / 大单", "%+.2f 亿 / %+.2f 亿" % (flow["super"], flow["large"]), "同上"],
        ["中单 / 小单", "%+.2f 亿 / %+.2f 亿" % (flow["mid"], flow["small"]), "同上"],
        ["板块资金", "暂未确认", "东财板块资金流接口 502，不估算"],
        ["北向资金", "暂未确认", "沪深港通自 2024-08 起不再逐日披露净买入"],
    ]
    emo_rows = [
        ["涨停 / 跌停", "%d / %d 家" % (m["zt_tc"], m["dt_tc"]), "东财涨跌停池（含 ST；今日 ST 涨停 %d 只）" % pool.get("st", 0)],
        ["一字板", "%d 只" % m["zt_yizi"], "首次封板 ≤09:30 且未开板（涨停池内）"],
        ["连板（≥2 板）", "%s 家，最高 %s 板" % (pool.get("lianban"), pool.get("max_lbc")),
         "按涨停池 lbc 字段统计：首板 %s 家" % pool.get("shouban")],
        ["炸板", "%s 家，炸板率 %.1f%%" % (pool.get("zb_tc"), pool.get("zb_rate") or 0),
         "炸板÷(封住+炸板)"],
        ["成交额集中度", "Top10 占比 %.2f%%（Top50 %.2f%%）" % (conc["top10_share"], conc["top50_share"]),
         "分母 %.1f 亿（上涨+下跌成交额）" % (m["up_amt_yi"] + m["dn_amt_yi"])],
    ]

    concl = ("今日（2026-11-05）是典型的<b>“指数温和、个股普涨”的强宽度日</b>：中证1000 +2.12%、"
             "北证50 +1.79% 领涨，沪深300 仅 +0.29%、上证 +0.10%；全A 上涨 <b>4868</b> 家、下跌 <b>625</b> 家，"
             "红盘率 <b style='color:#d98a24'>87.37%</b>（昨 83.68%），TRIN 成交额口径 "
             "<b style='color:#2b6cb0'>2.625</b>（昨 1.014），涨停 <b>84</b> 家、跌停 <b>0</b> 家。"
             "结构上成长制造（光伏设备、包装印刷、专业服务、风电设备、橡胶 红盘率 100%）全面走强，"
             "资源金融（煤炭开采 19.2%、油气开采 20.0%、银行 21.4%、铁路公路 33.3%、航运港口 34.3%）逆势走弱。"
             "两市主力净流入 <b>+85.39 亿</b>，但结构是超大单 +85.15 亿、中单 -168.10 亿，呈“机构大单买、中户卖”；"
             "成交额 <b>21188.8 亿</b>，较昨日 +4.0%、较近 6 日均值 +22.4%，为区间最高。")
    reason = ("<p>宽度极强主要来自中小盘扩散，而非权重拉动：银行、煤炭、券商等权重方向下跌，压制上证与沪深300，"
              "中证1000、北证50 与创业板相对占优。量能同步放大，但 TRIN 2.625 表明“上涨家数占比”远高于"
              "“上涨股成交额占比”（上涨股成交额 15847.1 亿 vs 下跌股 5341.7 亿），即资金在上涨方向上的"
              "单票集中度有限，属于<b>广度强、单票资金密度偏弱</b>的普涨。涨停 84 家、跌停 0 家、"
              "炸板率 36.4%，最高连板仅 4 板，情绪是“扩散型修复”而非高位接力；Top10 成交额占比仅 7.75%，"
              "同样印证资金分散。</p>"
              "<p>资金特征上还有一层背离：成交额前十中有 5 只下跌，且多为前期强势的算力/光模块高位股——"
              "中际旭创 -7.51%、新易盛 -5.54%、长鑫科技 -3.54%、东山精密 -5.54%；相对强势的是"
              "宁德时代 +4.42%、阳光电源 +4.89%、中微公司 +5.83%、北方华创 +4.76%。"
              "即<b>高位抱团松动、资金向中低位成长扩散</b>，这也解释了为何指数涨幅温和而个股宽度极高。</p>")

    h = []
    h.append("""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-05 A股复盘</title>
<style>
:root{--red:#d0342c;--green:#1ba784;--amber:#d98a24;--blue:#2b6cb0;--ink:#222;--muted:#6b7280}
body{margin:0;background:#f4f2ee;color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.75}
.wrap{max-width:1120px;margin:0 auto;padding:28px 20px 60px}
.card{background:#fff;border-radius:14px;padding:22px 24px;margin:16px 0;box-shadow:0 2px 10px rgba(0,0,0,.05)}
h1{font-size:26px;margin:6px 0 4px}
h1 .tag{font-size:11px;background:#eef4fb;color:var(--blue);padding:2px 8px;border-radius:99px;vertical-align:middle;margin-left:8px}
h2{font-size:17px;margin:0 0 12px;padding-left:10px;border-left:4px solid var(--blue)}
.sub{color:var(--muted);font-size:12.5px;margin:0}
.concl{font-size:15px;background:#fffaf2;border:1px solid #f3e3c8;border-radius:12px;padding:16px 18px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:14px 0}
.k{background:#fff;border-radius:10px;padding:12px 14px;border-top:3px solid #ccc}
.k .lb{font-size:11px;color:var(--muted)} .k .vl{font-size:23px;font-weight:700;margin:2px 0}
.k .sb{font-size:10.5px;color:#555}
.a{border-color:var(--amber)} .b{border-color:var(--blue)} .r{border-color:var(--red)}
table{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
th,td{padding:7px 9px;border-bottom:1px solid #eee;text-align:left}
th{background:#faf8f4;font-weight:600;font-size:12px;color:#444}
td.up{color:var(--red)} td.down{color:var(--green)} td.amber{color:var(--amber)} td.blue{color:var(--blue)}
.note{font-size:12.5px;color:var(--muted);background:#fafafa;border-left:3px solid #ddd;padding:8px 12px;border-radius:4px}
.chart{overflow-x:auto} .chart svg{max-width:100%;height:auto}
ul{margin:8px 0 8px 18px} li{margin:4px 0}
.warn{color:#9a5b00}
@media(max-width:760px){.kpis{grid-template-columns:repeat(2,1fr)}h1{font-size:21px}}
</style></head><body><div class="wrap">""")
    h.append("<h1>2026-11-05 A股复盘<span class='tag'>TRIN 主口径=成交额</span></h1>")
    h.append("<p class='sub'>周四 · 收盘截面 · 有效样本 5572 只（沪深 5218 + 北交所 354，停牌 5 只已剔除）"
             "　｜　数据全部脚本实算，暂未确认项不估算</p>")

    h.append("<div class='card'><h2>一、结论</h2><div class='concl'>%s</div>%s</div>" % (concl, reason))

    h.append("<div class='kpis'>")
    h.append("<div class='k a'><div class='lb'>红盘率</div><div class='vl' style='color:#d98a24'>%.2f%%</div>"
             "<div class='sb'>%s｜昨 %.2f%%</div></div>" % (m["red_pct"], arrow(m["red_pct"] - p["red_pct"], "pp"), p["red_pct"]))
    h.append("<div class='k b'><div class='lb'>TRIN 成交额口径</div><div class='vl' style='color:#2b6cb0'>%.3f</div>"
             "<div class='sb'>昨 %.3f（%s）</div></div>" % (m["trin_amt"], p["trin"], arrow(m["trin_amt"] - p["trin"], "", 3)))
    h.append("<div class='k'><div class='lb'>上涨 / 下跌</div><div class='vl'>%d / %d</div>"
             "<div class='sb'>平盘 %d｜家数比 %.2f</div></div>" % (m["up"], m["down"], m["flat"], m["ratio"]))
    h.append("<div class='k r'><div class='lb'>涨停 / 跌停</div><div class='vl'>%d / %d</div>"
             "<div class='sb'>一字板 %d｜炸板 %s</div></div>" % (m["zt_tc"], m["dt_tc"], m["zt_yizi"], pool.get("zb_tc")))
    h.append("<div class='k'><div class='lb'>全A成交额</div><div class='vl'>%.1f</div>"
             "<div class='sb'>亿元｜昨 %.1f（%s）</div></div>" % (m["amt_all_yi"], p["amt_yi"], arrow(vol["diff"], "", 1)))
    h.append("</div>")

    h.append("<div class='card'><h2>二、指数表现</h2>")
    h.append(table(["指数", "收盘", "涨跌幅", "成交额（亿）"], idx_rows))
    h.append("<div class='note'>成交额为腾讯指数口径（上证 9797.1 亿 + 深证成指 11382.4 亿 ≈ 全A 21179.5 亿，"
             "与逐股实算 21188.8 亿差 9.3 亿，属口径/时点误差）。</div></div>")

    h.append("<div class='card'><h2>三、市场宽度</h2>")
    h.append(table(["指标", "2026-11-05", "2026-11-04", "变化"], breadth_rows))
    h.append("<p style='font-size:13px;color:#555'>今日 0~3% 区间 3156 家，占 56.6%；≥7% 264 家，≤-7% 仅 17 家，"
             "分布极度右偏。涨跌幅分布与涨跌家数自洽（合计 5572 家）。</p>")
    h.append(table(["区间", "家数", "占比"], dist_rows))
    h.append("</div>")

    h.append("<div class='card'><h2>四、量能</h2><p style='font-size:13.5px'>全A成交额 <b>%.1f 亿</b>，"
             "较昨日 %.1f 亿增加 <b>%s</b>（%+.2f%%）；较近 6 个有额口径记录日均值 %.1f 亿高 <b>%+.1f%%</b>，"
             "并高于此前区间高点 %.1f 亿，为区间最高量。量价配合为“放量普涨”，但需注意放量主要来自中小盘扩散。</p></div>"
             % (m["amt_all_yi"], p["amt_yi"], arrow(vol["diff"], "亿", 1), vol["pct"], vol["mean6"],
                vol["mean_pct"], vol["max_prev"]))

    h.append("<div class='card'><h2>五、板块结构：成长制造强、资源金融弱</h2>")
    h.append(table(["行业", "家数", "红盘率"], ind_rows))
    h.append("<p style='font-size:13.5px'>前 5 强全部为 <b>100% 红盘</b>（光伏设备 67 只、包装印刷 47 只、专业服务 33 只、"
             "风电设备 31 只、橡胶 23 只）；后 5 弱集中在 <b>资源与金融/基建</b>：煤炭开采 19.2%（26 只）、"
             "油气开采 20.0%（5 只）、银行 21.4%（42 只）、铁路公路 33.3%（33 只）、航运港口 34.3%（35 只）。"
             "强势方向集中在设备/材料/电子链，弱势方向是低估值权重与周期资源，构成典型的“成长扩散、权重搭台不足”。</p>")
    h.append("<div class='note'>行业分类为东方财富 f100 二级行业；仅列成分股 ≥5 只的行业参与排名；"
             "油气开采样本仅 5 只，代表性有限。</div></div>")

    h.append("<div class='card'><h2>六、资金面</h2>")
    h.append(table(["项目", "数值", "来源 / 备注"], flow_rows))
    h.append("<p style='font-size:13px;color:#555'>主力口径为东财“主力净流入”（超大单+大单）。今日主力净流入与超大单同向、"
             "中单大幅流出，说明大资金集中买入而中等账户在普涨中兑现；板块级资金流未取到，不做推断。</p></div>")

    h.append("<div class='card'><h2>七、情绪与集中度</h2>")
    h.append(table(["项目", "数值", "口径"], emo_rows))
    h.append("<p style='font-size:13px;color:#555'>成交额前十：%s。</p></div>"
             % "、".join("%s（%.1f 亿）" % (x["name"], x["amt_yi"]) for x in conc["top10"]))

    h.append("<div class='card'><h2>八、次日观察要点（客观变量，不构成买卖建议）</h2><ul>")
    for s in [
        "宽度极值后的收敛：红盘率 87.37% 已处极高区，观察次日上涨家数能否维持 3000 家以上，或快速回落至 50% 附近。",
        "量能持续性：21188.8 亿为区间最高，观察能否连续维持 2 万亿以上；若缩量而宽度同步回落，普涨可能转为结构性行情。",
        "风格扩散方向：银行/煤炭/券商等权重是否止跌，决定上证与沪深300能否补涨；若权重继续走弱，需防指数与个股背离扩大。",
        "情绪高度：最高连板 4 板、连板 21 家、炸板率 36.4%，观察高位股是否出现断板扩散（赚钱效应拐点信号）。",
        "资金结构：超大单净流入能否延续，中单流出是否收窄；板块资金与北向数据缺失，暂不做资金面外推。",
    ]:
        h.append("<li>%s</li>" % s)
    h.append("</ul></div>")

    h.append("<div class='card'><h2>九、图表</h2><p class='note'>下图与本目录 PNG 为同一套几何渲染（内嵌 SVG，离线可打开）。</p>"
             "<div class='chart'>%s</div></div>" % svg)

    # 来源表
    src_rows = [[t["指标"], t["接口"], t.get("取数时间") or "—",
                 (t.get("参数") or "") + ("｜" + str(t.get("样本")) if t.get("样本") else "")]
                for t in r["trace"]]
    src_rows.append(["涨停池 / 炸板池", "push2ex.eastmoney.com（ZT/ZB）", pool.get("fetched_at") or "—",
                     "date=20261105｜涨停 %s 家 / 炸板 %s 家" % (pool.get("zt_tc"), pool.get("zb_tc"))])
    src_rows.append(["指数资金流", "push2.eastmoney.com fflow/daykline", flow.get("fetched_at") or "—",
                     "secid=1.000001 / 0.399001｜主力净流入 %+.2f 亿" % flow.get("main", 0)])
    h.append("<div class='card'><h2>十、口径与数据来源</h2>")
    h.append(table(["指标", "接口", "取数时间", "参数 / 样本"], src_rows))
    h.append("<div class='note'>红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(上涨家数÷下跌家数)÷(上涨股成交额÷下跌股成交额)，"
             "平盘不计入分母；TRIN(量)仅作副标注。全部指标由脚本实算，缺失项标“暂未确认”，未插值、未估算。</div>")
    h.append("<p style='font-size:12px;color:#999;margin-top:10px'>本报告仅用于市场观察与信息整理，不构成投资建议。</p></div>")
    h.append("</div></body></html>")
    return "\n".join(h)


def build_md(r):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    vol, conc, pool, flow = r["volume"], r["concentration"], r["pool"], r["flow"]
    L = []
    L.append("# 2026-11-05 A股复盘\n")
    L.append("> 周四 · 收盘截面 · 有效样本 %d 只（沪深 %d + 北交所 %d，停牌 %d 只已剔除）｜TRIN 主口径=成交额\n"
             % (m["total"], m["hs"], m["bj"], m["suspended"]))
    L.append("## 一、结论\n")
    L.append("今日是典型的**“指数温和、个股普涨”的强宽度日**：中证1000 +2.12%、北证50 +1.79% 领涨，"
             "沪深300 仅 +0.29%、上证 +0.10%；全A 上涨 **4868** 家、下跌 **625** 家，红盘率 **87.37%**（昨 83.68%），"
             "TRIN 成交额口径 **2.625**（昨 1.014），涨停 **84** 家、跌停 **0** 家。结构上成长制造"
             "（光伏设备、包装印刷、专业服务、风电设备、橡胶 红盘率 100%）全面走强，资源金融"
             "（煤炭开采 19.2%、油气开采 20.0%、银行 21.4%、铁路公路 33.3%、航运港口 34.3%）逆势走弱。"
             "两市主力净流入 **+85.39 亿**，但结构是超大单 +85.15 亿、中单 -168.10 亿，呈“机构大单买、中户卖”；"
             "成交额 **21188.8 亿**，较昨日 +4.0%、较近 6 日均值 +22.4%，为区间最高。\n")
    L.append("宽度极强主要来自中小盘扩散，而非权重拉动：银行、煤炭、券商等权重方向下跌，压制上证与沪深300，"
             "中证1000、北证50 与创业板相对占优。量能同步放大，但 TRIN 2.625 表明“上涨家数占比”远高于"
             "“上涨股成交额占比”（上涨股成交额 15847.1 亿 vs 下跌股 5341.7 亿），即资金在上涨方向上的单票集中度有限，"
             "属于**广度强、单票资金密度偏弱**的普涨。涨停 84 家、跌停 0 家、炸板率 36.4%，最高连板仅 4 板，"
             "情绪是“扩散型修复”而非高位接力；Top10 成交额占比仅 7.75%，同样印证资金分散。\n")
    L.append("资金特征上还有一层背离：成交额前十中有 5 只下跌，且多为前期强势的算力/光模块高位股——"
             "中际旭创 -7.51%、新易盛 -5.54%、长鑫科技 -3.54%、东山精密 -5.54%；相对强势的是"
             "宁德时代 +4.42%、阳光电源 +4.89%、中微公司 +5.83%、北方华创 +4.76%。"
             "即**高位抱团松动、资金向中低位成长扩散**，这也解释了为何指数涨幅温和而个股宽度极高。\n")

    L.append("## 二、指数表现\n")
    L.append(md_table(["指数", "收盘", "涨跌幅", "成交额（亿）"],
                      [[x["name"], "%.2f" % (x["price"] or 0), "%+.2f%%" % (x["pct"] or 0),
                        "%.1f" % (x["amount_yi"] or 0)] for x in sorted(idx, key=lambda z: -(z["pct"] or 0))]))
    L.append("\n成交额为腾讯指数口径；上证 9797.1 + 深证成指 11382.4 ≈ 21179.5 亿，与逐股实算 21188.8 亿差 9.3 亿。\n")

    L.append("## 三、市场宽度\n")
    L.append(md_table(["指标", "2026-11-05", "2026-11-04", "变化"], [
        ["上涨/下跌/平盘", "%d/%d/%d" % (m["up"], m["down"], m["flat"]),
         "%d/%d/%d" % (p["up"], p["down"], p["flat"]), "上涨 +%d、下跌 %d" % (m["up"] - p["up"], m["down"] - p["down"])],
        ["红盘率", "%.2f%%" % m["red_pct"], "%.2f%%" % p["red_pct"], arrow(m["red_pct"] - p["red_pct"], "pp")],
        ["TRIN（成交额·主）", "%.3f" % m["trin_amt"], "%.3f" % p["trin"], arrow(m["trin_amt"] - p["trin"], "", 3)],
        ["TRIN（成交量·副）", "%.3f" % m["trin_vol"], "暂未确认", "历史库无量口径记录"],
        ["涨跌家数比", "%.2f" % m["ratio"], "%.2f" % p["ratio"], arrow(m["ratio"] - p["ratio"], "")],
        ["涨停/跌停", "%d/%d" % (m["zt_tc"], m["dt_tc"]), "%s/%s" % (p["zt_tc"], p["dt_tc"]),
         "%d/%d" % (m["zt_tc"] - p["zt_tc"], m["dt_tc"] - p["dt_tc"])],
        ["全A成交额", "%.1f 亿" % m["amt_all_yi"], "%.1f 亿" % p["amt_yi"], "%+.1f 亿" % vol["diff"]]]))
    L.append("\n今日 0~3% 区间 3156 家（56.6%），≥7% 264 家，≤-7% 仅 17 家，分布极度右偏，合计 5572 家与涨跌家数自洽。\n")
    L.append(md_table(["区间", "家数", "占比"],
                      [[lab, "%d" % v, "%.1f%%" % (v / sum(m["hist"]) * 100)] for lab, v in
                       zip(["≤-7%", "(-7,-5]", "(-5,-3]", "(-3,0)", "0（平盘）", "(0,3]", "(3,5]", "(5,7]", "≥7%"], m["hist"])]))

    L.append("\n## 四、量能\n")
    L.append("全A成交额 **%.1f 亿**，较昨日 %.1f 亿 %s（%+.2f%%）；较近 6 个有额口径记录日均值 %.1f 亿高 **%+.1f%%**，"
             "并高于此前区间高点 %.1f 亿，为区间最高量。\n" % (m["amt_all_yi"], p["amt_yi"], arrow(vol["diff"], "亿", 1),
                                                    vol["pct"], vol["mean6"], vol["mean_pct"], vol["max_prev"]))

    L.append("## 五、板块结构：成长制造强、资源金融弱\n")
    L.append(md_table(["行业", "家数", "红盘率"],
                      [[x["name"], "%d 只" % x["total"], "%.2f%%" % x["red_pct"]]
                       for x in r["industry_top5"] + r["industry_bottom5"]]))
    L.append("\n前 5 强全部 100% 红盘；后 5 弱集中于资源与金融/基建（煤炭开采 19.2%、油气开采 20.0%、银行 21.4%、"
             "铁路公路 33.3%、航运港口 34.3%）。强势集中在设备/材料/电子链，弱势是低估值权重与周期资源，"
             "呈现“成长扩散、权重搭台不足”。行业为东财 f100 二级行业，仅列 ≥5 只行业；油气开采样本仅 5 只。\n")

    L.append("## 六、资金面\n")
    L.append(md_table(["项目", "数值", "来源/备注"], [
        ["两市主力净流入", "%+.2f 亿" % flow["main"], "东财指数资金流（沪+深）"],
        ["超大单/大单", "%+.2f / %+.2f 亿" % (flow["super"], flow["large"]), "同上"],
        ["中单/小单", "%+.2f / %+.2f 亿" % (flow["mid"], flow["small"]), "同上"],
        ["板块资金", "暂未确认", "东财板块资金流接口 502，不估算"],
        ["北向资金", "暂未确认", "沪深港通自 2024-08 起不再逐日披露净买入"]]))
    L.append("\n主力口径为东财“主力净流入”（超大单+大单）。主力与超大单同向、中单大幅流出，"
             "说明大资金集中买入而中等账户在普涨中兑现；板块级资金流未取到，不做推断。\n")

    L.append("## 七、情绪与集中度\n")
    L.append(md_table(["项目", "数值", "口径"], [
        ["涨停/跌停", "%d/%d 家" % (m["zt_tc"], m["dt_tc"]), "东财涨跌停池（含 ST，今日 ST 涨停 %d 只）" % pool.get("st", 0)],
        ["一字板", "%d 只" % m["zt_yizi"], "首次封板 ≤09:30 且未开板"],
        ["连板（≥2板）", "%s 家，最高 %s 板" % (pool.get("lianban"), pool.get("max_lbc")), "首板 %s 家" % pool.get("shouban")],
        ["炸板", "%s 家，炸板率 %.1f%%" % (pool.get("zb_tc"), pool.get("zb_rate") or 0), "炸板÷(封住+炸板)"],
        ["成交额集中度", "Top10 %.2f%% / Top50 %.2f%%" % (conc["top10_share"], conc["top50_share"]),
         "分母 %.1f 亿（上涨+下跌成交额）" % (m["up_amt_yi"] + m["dn_amt_yi"])]]))
    L.append("\n成交额前十：%s。\n" % "、".join("%s（%.1f 亿）" % (x["name"], x["amt_yi"]) for x in conc["top10"]))

    L.append("## 八、次日观察要点（客观变量，不构成买卖建议）\n")
    for s in [
        "宽度极值后的收敛：红盘率 87.37% 已处极高区，观察次日上涨家数能否维持 3000 家以上，或快速回落至 50% 附近。",
        "量能持续性：21188.8 亿为区间最高，观察能否连续维持 2 万亿以上；若缩量且宽度回落，普涨可能转为结构性行情。",
        "风格扩散方向：银行/煤炭/券商是否止跌，决定上证与沪深300能否补涨；权重继续走弱需防指数与个股背离扩大。",
        "情绪高度：最高连板 4 板、连板 21 家、炸板率 36.4%，观察高位股是否断板扩散（赚钱效应拐点信号）。",
        "资金结构：超大单净流入能否延续、中单流出是否收窄；板块资金与北向缺失，暂不做资金面外推。",
    ]:
        L.append("- " + s)
    L.append("\n## 九、图表\n")
    L.append("![2026-11-05 复盘总览](2026-11-05_复盘总览图.png)\n")
    L.append("## 十、口径与数据来源\n")
    L.append(md_table(["指标", "接口", "取数时间/参数"], [
        [t["指标"], t["接口"], t.get("取数时间") or "—"] for t in r["trace"]] +
        [["涨停池/炸板池", "东财 push2ex（ZT/ZB）", pool.get("fetched_at") or "—"],
         ["指数资金流", "东财 fflow/daykline", flow.get("fetched_at") or "—"]]))
    L.append("\n红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母；"
             "TRIN(量)仅副标注。全部指标脚本实算，缺失项标“暂未确认”，未插值、未估算。\n")
    L.append("\n> 本报告仅用于市场观察与信息整理，不构成投资建议。\n")
    return "\n".join(L)


def main():
    with open(os.path.join(REPORT_DIR, "_cache", "review_%s.json" % DATE), encoding="utf-8") as f:
        r = json.load(f)
    svgcv = Cv(W, H, "svg")
    draw(svgcv, r)
    pngcv = Cv(W, H, "png")
    draw(pngcv, r)
    png = os.path.join(REPORT_DIR, "%s_复盘总览图.png" % DATE)
    html = os.path.join(REPORT_DIR, "%s_A股复盘.html" % DATE)
    md = os.path.join(REPORT_DIR, "%s_A股复盘.md" % DATE)
    pngcv.save_png(png)
    with open(html, "w", encoding="utf-8") as f:
        f.write(build(r, svgcv.svg()))
    with open(md, "w", encoding="utf-8") as f:
        f.write(build_md(r))
    print(json.dumps({"status": "OK", "png": png, "html": html, "md": md}, ensure_ascii=False))


if __name__ == "__main__":
    main()
