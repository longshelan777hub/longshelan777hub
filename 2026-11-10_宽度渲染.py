#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-10 收盘 市场宽度图 + 自包含 HTML（读 _cache/close_2026-11-10.json，不重复取数）。

输出：reports/2026-11-10_市场宽度图.png / .html
"""

import base64
import importlib.util
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-10"

spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv
UP_RED, DOWN_GREEN = bw.UP_RED, bw.DOWN_GREEN
NEU_AMBER, NEU_BLUE = bw.NEU_AMBER, bw.NEU_BLUE
INK_H, MUTED, GRID, FLAT_GRAY = bw.INK_H, bw.MUTED, bw.GRID, bw.FLAT_GRAY
SC = (116, 128, 142)

W, H = 1440, 1240


def market_split():
    """按代码前缀拆分沪深北成交额（逐股合计，含全部有效样本）。"""
    raw = json.load(open(os.path.join(RD, "_cache", "sina_snapshot_%s_close.json" % DATE), encoding="utf-8"))
    rows = [x for x in raw["rows"] if x["price"] and x["price"] > 0 and x["pct"] is not None]
    sh = sum(x["amt"] for x in rows if x["code"].startswith("6"))
    sz = sum(x["amt"] for x in rows if x["code"].startswith(("0", "3")))
    bj = sum(x["amt"] for x in rows if x["code"].startswith(("4", "8", "9")))
    return {"sh": round(sh / 1e8, 1), "sz": round(sz / 1e8, 1), "bj": round(bj / 1e8, 1),
            "all": round((sh + sz + bj) / 1e8, 1),
            "sh_n": len([x for x in rows if x["code"].startswith("6")]),
            "sz_n": len([x for x in rows if x["code"].startswith(("0", "3"))]),
            "bj_n": len([x for x in rows if x["code"].startswith(("4", "8", "9"))])}


def draw(cv, r):
    m, p = r["metrics"], r["prev"]
    idx = r["indices"]
    funds = r["funds"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]
    sp = market_split()

    cv.text(44, 16, "2026-11-10 A股收盘复盘：市场宽度", 25, INK_H, bold=True)
    cv.rect(560, 18, 210, 24, fill=(236, 244, 240), r=6)
    cv.text(572, 20, "收盘口径 · 15:00 终值", 10.5, (26, 110, 82), bold=True)
    cv.text(44, 50, "快照 %s ｜ 有效样本 %d 只（沪 %d + 深 %d + 北交所 %d，停牌/无成交 %d 只剔除）｜ TRIN 主口径=成交额"
            % (r["snapshot_at"][11:], m["total"], sp["sh_n"], sp["sz_n"], sp["bj_n"], m["suspended"]), 10.5, MUTED)
    cv.text(44, 72, "红盘率升至 %.2f%%（昨 %.2f%%）、TRIN(额) %.3f 逼近 1、涨停 %d 家而跌停 %d 家：普涨扩散、成长领涨"
            % (m["red_pct"], p["red_pct"], m["trin_amt"], m["zt_tc"], m["dt_tc"]), 11, INK_H)

    cards = [
        ("红盘率", "%.2f%%" % m["red_pct"], "昨 %.2f%% ｜ %+.2fpp" % (p["red_pct"], m["red_pct"] - p["red_pct"]), NEU_AMBER),
        ("TRIN（成交额·主）", "%.3f" % m["trin_amt"], "昨 %.3f ｜ 量口径 %.3f" % (p["trin_amt"], m["trin_vol"]), NEU_BLUE),
        ("上涨 / 下跌（家）", "%d / %d" % (m["up"], m["down"]), "平盘 %d ｜ 家数比 %.2f" % (m["flat"], m["ratio"]), INK_H),
        ("涨停 / 跌停（家）", "%d / %d" % (m["zt_tc"], m["dt_tc"]),
         "连板 %d ｜ 最高 %s 板 ｜ 炸板率 %.1f%%" % (m["lianban"], m["max_lbc"], m["zb_rate"]), INK_H),
        ("两市成交额（亿元）", "%.0f" % m["amt_all_yi"], "昨 %.0f ｜ %+.1f%%" % (p["amt_all_yi"],
                                                                        (m["amt_all_yi"] / p["amt_all_yi"] - 1) * 100), INK_H),
    ]
    cw, gap, cy, ch = 262, 10, 88, 96
    for i, (label, val, sub, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=9)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 14, cy + 12, label, 9.8, MUTED)
        cv.text(x + 14, cy + 34, val, 23, col, bold=True)
        cv.text(x + 14, cy + 72, sub, 8.8, (90, 90, 90))

    # A 指数
    px, py, pw, ph = 44, 200, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "指数：创业板 +1.46% 领涨、中证1000 +1.22%，权重仅微涨", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨 绿=下跌 ｜ 成交额为指数口径（腾讯）", 9.5, MUTED)
    x0, y0, bar_w = px + 120, py + 66, 300
    lo, hi = -0.5, 1.6

    def xi(v):
        return x0 + (v - lo) / (hi - lo) * bar_w

    for g in (-0.5, 0, 0.5, 1.0, 1.5):
        cv.line(xi(g), y0 - 4, xi(g), y0 + 7 * 34 - 6, GRID, 1)
        cv.text(xi(g), y0 - 8, "%+.1f%%" % g, 8.5, MUTED, ha="middle", va="bottom")
    cv.text(px + 16, y0 - 10, "指数", 8.5, MUTED)
    cv.text(px + pw - 16, y0 - 10, "成交额（亿）", 8.5, MUTED, ha="right")
    for i, it in enumerate(sorted(idx, key=lambda x: -(x["pct"] or -99))):
        y = y0 + i * 34
        v = it["pct"] or 0
        col = UP_RED if v >= 0 else DOWN_GREEN
        cv.line(xi(0), y, xi(0), y + 21, (205, 205, 205), 1)
        a, b = (xi(0), xi(v)) if v >= 0 else (xi(v), xi(0))
        cv.rect(a, y, max(b - a, 1.2), 21, fill=col, r=2)
        cv.text(px + 16, y + 3, it["name"], 10.3, INK_H)
        cv.text(xi(v) + (7 if v >= 0 else -7), y + 3, "%+.2f%%" % v, 10.3, col,
                ha="left" if v >= 0 else "right", bold=True)
        cv.text(px + pw - 16, y + 3, "%.0f" % (it["amount_yi"] or 0), 10, MUTED, ha="right")

    # B 分布
    px, py, pw, ph = 712, 200, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    hist = m["hist"]
    up3 = sum(hist[6:])
    cv.text(px + 16, py + 12, "涨跌幅分布：0~3%% 占 %.1f%%，涨幅超 3%% 的家数升至 %.1f%%"
            % (hist[5] / m["total"] * 100, up3 / m["total"] * 100), 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨区间 绿=下跌区间 灰=平盘 ｜ 有效样本 %d 只" % m["total"], 9.5, MUTED)
    labels = ["≤-7%", "-7~-5", "-5~-3", "-3~0", "平盘", "0~3", "3~5", "5~7", "≥7%"]
    colors = [DOWN_GREEN] * 4 + [FLAT_GRAY] + [UP_RED] * 4
    ymax, x0, y0 = 4000, px + 46, py + 76
    plot_w, plot_h = pw - 74, ph - 138
    slot = plot_w / 9
    bw_w = slot * 0.54
    for g in range(0, ymax + 1, 1000):
        y = y0 + plot_h - g / ymax * plot_h
        cv.line(x0, y, x0 + plot_w, y, GRID, 1)
        cv.text(x0 - 6, y - 3, "%d" % g, 8.5, MUTED, ha="right", va="bottom")
    for i, v in enumerate(hist):
        cx = x0 + slot * (i + 0.5)
        hh = v / ymax * plot_h
        cv.rect(cx - bw_w / 2, y0 + plot_h - hh, bw_w, max(hh, 1), fill=colors[i], r=2)
        if v >= 300:
            cv.text(cx, y0 + plot_h - hh + 4, "%d" % v, 10, (255, 255, 255), ha="middle", bold=True)
        elif v >= 60:
            cv.text(cx, y0 + plot_h - hh - 4, "%d" % v, 8, colors[i], ha="middle", va="bottom")
        cv.text(cx, y0 + plot_h + 8, labels[i], 8.5, INK_H, ha="middle")
        cv.text(cx, y0 + plot_h + 21, "%.1f%%" % (v / sum(hist) * 100), 7.8, MUTED, ha="middle")

    # C 行业
    px, py, pw, ph = 44, 548, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "行业宽度：电子/广告/游戏/照明/航天装备 100% 红盘", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "东财二级行业 红盘率（%） 括号为家数 ｜ 仅列 ≥5 只行业 ｜ 后5弱：煤炭/航运/油服", 9.5, MUTED)
    rows = top5 + bot5
    y0, bar_x, bar_w = py + 62, px + 112, 360
    rh = (ph - 74) / 10
    for i, it in enumerate(rows):
        y = y0 + i * rh
        col = NEU_AMBER if i < 5 else SC
        if i == 5:
            cv.line(px + 16, y - 3, px + pw - 16, y - 3, (228, 228, 228), 1)
            cv.text(px + 16, y + 1, "后5弱", 9, SC)
        cv.text(bar_x - 8, y + 5, it["name"][:7], 9.4, INK_H, ha="right", va="middle")
        cv.rect(bar_x, y, bar_w, rh - 6, fill=(243, 243, 243), r=2)
        cv.rect(bar_x, y, max(bar_w * it["red_pct"] / 100.0, 2), rh - 6, fill=col, r=2)
        cv.text(bar_x + bar_w * it["red_pct"] / 100.0 + 6, y + 4,
                "%.1f%%（%d）" % (it["red_pct"], it["total"]), 8.8, col, va="middle")

    # D 宽度与 TRIN
    px, py, pw, ph = 712, 548, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "市场宽度与 TRIN", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "深色为今日，灰色竖线为昨日参考值", 9.5, MUTED)
    bx, by, bwid, bh = px + 24, py + 62, pw - 48, 30
    xx = bx
    for val, col, name in ((m["up"], UP_RED, "上涨"), (m["flat"], FLAT_GRAY, "平盘"), (m["down"], DOWN_GREEN, "下跌")):
        w = bwid * val / m["total"]
        cv.rect(xx, by, w, bh, fill=col, r=2)
        if w > 56:
            cv.text(xx + w / 2, by + 8, "%s %d" % (name, val), 9, (255, 255, 255), ha="middle", bold=True)
        xx += w
    cv.text(bx, by + 40, "上涨 %d ｜ 平盘 %d ｜ 下跌 %d（共 %d 只）" % (m["up"], m["flat"], m["down"], m["total"]),
            9.5, INK_H)

    def meter(ty, label, val, vmax, col, ref, ref_txt, fmtv):
        cv.text(bx, ty, label, 11, col, bold=True)
        cv.rect(bx, ty + 24, bwid, 12, fill=(238, 238, 238), r=6)
        cv.rect(bx, ty + 24, max(bwid * val / vmax, 2), 12, fill=col, r=6)
        cv.text(bx + bwid, ty, fmtv(val), 11, col, ha="right", bold=True)
        rx = bx + bwid * ref / vmax
        cv.line(rx, ty + 20, rx, ty + 40, (120, 120, 120), 1.5)
        cv.text(rx, ty + 46, ref_txt, 8.2, (120, 120, 120), ha="middle" if ref < vmax * 0.9 else "right")

    meter(py + 120, "红盘率", m["red_pct"], 100, NEU_AMBER, p["red_pct"],
          "昨 %.2f%%" % p["red_pct"], lambda v: "%.2f%%" % v)
    meter(py + 196, "TRIN（成交额口径）", m["trin_amt"], 3.0, NEU_BLUE, p["trin_amt"],
          "昨 %.3f" % p["trin_amt"], lambda v: "%.3f" % v)
    cv.text(bx, py + 268, "原式：TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）", 9.2, INK_H)
    cv.text(bx, py + 284, "输入 U %d ｜ D %d ｜ UA %.1f 亿 ｜ DA %.1f 亿 → (U×DA)÷(D×UA)=%.3f"
            % (m["up"], m["down"], m["up_amt_yi"], m["dn_amt_yi"],
               (m["up"] * m["dn_amt_yi"]) / (m["down"] * m["up_amt_yi"])), 9.2, NEU_BLUE)

    # E 资金
    px, py, pw, ph = 44, 894, 656, 230
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "资金面（收盘，东财日频资金流 %s）" % (funds.get("time") or "暂未确认"), 13.5, INK_H, bold=True)
    a = funds.get("all")
    if a:
        cv.text(px + 16, py + 38, "两市主力净流入 %+.2f 亿（昨 +128.56 亿，连续第二日净流入且扩大）" % a["main"],
                11.5, UP_RED if a["main"] >= 0 else DOWN_GREEN, bold=True)
        cv.text(px + 16, py + 62, "沪 %+.2f 亿 ｜ 深 %+.2f 亿" % (funds["sh"]["main"], funds["sz"]["main"]), 10, MUTED)
        items = [("超大单", a["super"]), ("大单", a["large"]), ("中单", a["mid"]), ("小单", a["small"])]
        bx, by, bw2, gap2 = px + 20, py + 92, 140, 14
        mx = max(abs(v) for _, v in items) or 1
        for i, (nm, v) in enumerate(items):
            x = bx + i * (bw2 + gap2)
            col = UP_RED if v >= 0 else DOWN_GREEN
            cv.text(x, by, nm, 9.6, MUTED)
            cv.rect(x, by + 18, bw2, 14, fill=(240, 240, 240), r=3)
            w = bw2 * abs(v) / mx
            cv.rect(x, by + 18, max(w, 2), 14, fill=col, r=3)
            cv.text(x, by + 38, "%+.2f 亿" % v, 10, col, bold=True)
        cv.text(px + 16, py + 176, "结构：超大单 +%.0f 亿、大单 +%.0f 亿净流入，中单 %.0f 亿、小单 %.0f 亿净流出，"
                "呈「机构承接、散户兑现」；板块资金接口 502，暂未确认" % (a["super"], a["large"], a["mid"], a["small"]),
                8.8, MUTED)
    else:
        cv.text(px + 16, py + 44, "资金流接口未返回，暂未确认", 11, MUTED)

    # F 昨日对比
    px, py, pw, ph = 712, 894, 684, 230
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "与上一交易日（11-09）同口径对比", 13.5, INK_H, bold=True)
    cv.text(px + 16, py + 34, "口径一致：均为新浪全A收盘快照、同公式；仅时点不同", 9.2, MUTED)
    rows2 = [("指标", "11-10", "11-09", "变化"),
             ("红盘率", "%.2f%%" % m["red_pct"], "%.2f%%" % p["red_pct"], "%+.2fpp" % (m["red_pct"] - p["red_pct"])),
             ("TRIN（额）", "%.3f" % m["trin_amt"], "%.3f" % p["trin_amt"], "%+.3f" % (m["trin_amt"] - p["trin_amt"])),
             ("涨跌家数比", "%.2f" % m["ratio"], "%.2f" % p["ratio"], "%+.2f" % (m["ratio"] - p["ratio"])),
             ("成交额（亿）", "%.0f" % m["amt_all_yi"], "%.0f" % p["amt_all_yi"],
              "%+.1f%%" % ((m["amt_all_yi"] / p["amt_all_yi"] - 1) * 100)),
             ("涨停 / 跌停", "%d / %d" % (m["zt_tc"], m["dt_tc"]), "%d / %d" % (p["zt_tc"], p["dt_tc"]),
              "%+d / %+d" % (m["zt_tc"] - p["zt_tc"], m["dt_tc"] - p["dt_tc"]))]
    ty, rh2 = py + 54, 29
    for i, row in enumerate(rows2):
        y = ty + i * rh2
        if i == 0:
            cv.text(px + 20, y, row[0], 9, MUTED)
            cv.text(px + 300, y, row[1], 9, MUTED, ha="right")
            cv.text(px + 460, y, row[2], 9, MUTED, ha="right")
            cv.text(px + 660, y, row[3], 9, MUTED, ha="right")
            cv.line(px + 16, y + 13, px + pw - 16, y + 13, (230, 230, 230), 1)
            continue
        cv.text(px + 20, y, row[0], 9.8, INK_H)
        cv.text(px + 300, y, row[1], 9.8, INK_H, ha="right", bold=True)
        cv.text(px + 460, y, row[2], 9.8, MUTED, ha="right")
        cv.text(px + 660, y, row[3], 9.8, (90, 90, 90), ha="right")

    cv.text(44, 1138, "口径：红盘率=上涨÷(上涨+下跌+平盘)；TRIN=(上涨股数×下跌股成交额)÷(下跌股数×上涨股成交额)，平盘不计入；"
                      "炸板率=炸板÷(封住+炸板)；连板=涨停池中≥2板家数。", 9, MUTED)
    cv.text(44, 1154, "TRIN 四输入（今日）：U=%d 只 ｜ D=%d 只 ｜ UA=%.1f 亿元 ｜ DA=%.1f 亿元 → (%d×%.1f)÷(%d×%.1f)=%.3f"
            % (m["up"], m["down"], m["up_amt_yi"], m["dn_amt_yi"], m["up"], m["dn_amt_yi"],
               m["down"], m["up_amt_yi"], (m["up"] * m["dn_amt_yi"]) / (m["down"] * m["up_amt_yi"])), 9, INK_H)
    cv.text(44, 1170, "成交额：沪 %.1f + 深 %.1f + 北 %.1f = %.1f 亿（含平盘，逐股合计）；涨跌股口径 %.1f 亿。"
            % (sp["sh"], sp["sz"], sp["bj"], sp["all"], m["amt_all_yi"]), 9, MUTED)
    cv.text(44, 1186, "来源：新浪 getHQNodeData（全A含北交所）、东财 push2ex（涨跌停/炸板池）、腾讯 qt.gtimg.cn（指数）、"
                      "东财 fflow/daykline（资金）、东财 f100（行业映射）。取数 %s，脚本实算，未插值。" % r["snapshot_at"], 9, MUTED)
    cv.text(44, 1208, "本图仅用于市场观察与信息整理，不构成投资建议。", 9, (150, 150, 150))


def build_html(r, png):
    b64 = base64.b64encode(open(png, "rb").read()).decode()
    m, p = r["metrics"], r["prev"]
    idx = r["indices"]
    funds = r["funds"]
    a = funds.get("all") or {}
    sp = market_split()
    trin_num = m["up"] * m["dn_amt_yi"]
    trin_den = m["down"] * m["up_amt_yi"]
    trin_x = trin_num / trin_den

    def delta_row(name, cur, prev, fmt="%.2f", suf="", pp=False):
        d = cur - prev
        col = "#d0342c" if d > 0 else ("#1ba784" if d < 0 else "#888")
        ds = ("%+.2f" % d) + ("pp" if pp else "") + suf
        return ("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%s</td>"
                "<td class='num' style='color:%s'>%s</td></tr>" % (name, fmt % cur, fmt % prev, col, ds))

    cmp_rows = (delta_row("红盘率", m["red_pct"], p["red_pct"], pp=True)
                + delta_row("TRIN（成交额）", m["trin_amt"], p["trin_amt"], "%.3f")
                + delta_row("TRIN（成交量·副）", m["trin_vol"], p["trin_vol"], "%.3f")
                + delta_row("涨跌家数比", m["ratio"], p["ratio"])
                + delta_row("成交额（亿）", m["amt_all_yi"], p["amt_all_yi"], "%.0f")
                + delta_row("涨停家数", m["zt_tc"], p["zt_tc"], "%.0f")
                + delta_row("跌停家数", m["dt_tc"], p["dt_tc"], "%.0f")
                + delta_row("炸板率", m["zb_rate"], p["zb_rate"], "%.1f", "%", True)
                + delta_row("连板家数", m["lianban"], p["lianban"], "%.0f"))

    ind_rows = ""
    for it in r["industry_top5"]:
        ind_rows += "<tr><td>%s</td><td class='num'>%d</td><td class='num' style='color:#d0342c'>%.2f%%</td></tr>" % (
            it["name"], it["total"], it["red_pct"])
    for it in r["industry_bottom5"]:
        ind_rows += "<tr><td>%s</td><td class='num'>%d</td><td class='num' style='color:#1ba784'>%.2f%%</td></tr>" % (
            it["name"], it["total"], it["red_pct"])

    idx_rows = ""
    for it in sorted(idx, key=lambda x: -(x["pct"] or 0)):
        col = "#d0342c" if (it["pct"] or 0) >= 0 else "#1ba784"
        idx_rows += "<tr><td>%s</td><td class='num'>%.2f</td><td class='num' style='color:%s'>%+.2f%%</td><td class='num'>%.0f</td></tr>" % (
            it["name"], it["price"], col, it["pct"], it["amount_yi"])

    hist_rows = ""
    labels = ["≤-7%", "-7~-5%", "-5~-3%", "-3~0%", "平盘", "0~3%", "3~5%", "5~7%", "≥7%"]
    for i, v in enumerate(m["hist"]):
        col = "#1ba784" if i < 4 else ("#9aa0a6" if i == 4 else "#d0342c")
        hist_rows += "<tr><td>%s</td><td class='num' style='color:%s'>%d</td><td class='num'>%.1f%%</td></tr>" % (
            labels[i], col, v, v / m["total"] * 100)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-10 收盘 市场宽度</title>
<style>
body{{margin:0;background:#f3f2ef;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#222}}
.wrap{{max-width:1120px;margin:0 auto;padding:24px 20px 46px}}
h1{{font-size:24px;margin:0 0 6px}}
.sub{{color:#777;font-size:12.5px;line-height:1.7;margin-bottom:16px}}
.card{{background:#fff;border-radius:12px;padding:16px 20px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
h2{{font-size:16px;margin:0 0 10px;padding-left:9px;border-left:3px solid #d0342c}}
p,li{{font-size:13.4px;line-height:1.85}}
.formula{{background:#faf7f2;border-radius:9px;padding:12px 14px;font-size:15px;font-weight:700;margin:8px 0 12px}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap}}
.k{{flex:1 1 170px;background:#faf8f5;border-radius:9px;padding:11px 13px}}
.k .t{{font-size:11.5px;color:#888}} .k .v{{font-size:20px;font-weight:700;margin-top:3px}} .k .s{{font-size:11px;color:#888;margin-top:3px}}
table{{border-collapse:collapse;width:100%;font-size:12.6px}}
th,td{{border-bottom:1px solid #eee;padding:6px 8px;text-align:left}}
th{{background:#faf8f5;color:#555}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.two{{display:flex;gap:16px;flex-wrap:wrap}} .two>div{{flex:1 1 300px}}
.foot{{color:#888;font-size:12px;line-height:1.8}}
</style></head><body><div class="wrap">
<h1>2026-11-10 A股收盘：市场宽度</h1>
<div class="sub">收盘口径（15:00 终值）｜快照 {r['snapshot_at']}｜有效样本 {m['total']} 只（沪 {sp['sh_n']} + 深 {sp['sz_n']} + 北交所 {sp['bj_n']}，停牌/无成交 {m['suspended']} 只剔除）</div>

<div class="card"><h2>一、结论</h2>
<p>今日是<b>「普涨扩散、成长领涨」</b>格局：上涨 <b>{m['up']}</b> 家、下跌 <b>{m['down']}</b> 家、平盘 {m['flat']} 家，
红盘率 <b>{m['red_pct']}%</b>（昨 {p['red_pct']}%，<b>+{m['red_pct'] - p['red_pct']:.2f}pp</b>），涨跌家数比 <b>{m['ratio']}</b>（昨 {p['ratio']}），
宽度由昨日「修复」转为<b>全面扩散</b>，且上涨家数是下跌的 3.7 倍。</p>
<p>指数上创业板指 +1.46%、中证1000 +1.22%、深成指 +0.86% 明显强于上证 +0.08%、沪深300 +0.07%，
<b>小盘成长强于权重蓝筹</b>；北证50 +0.75%。</p>
<p>TRIN 成交额口径 <b>{m['trin_amt']}</b>（昨 {p['trin_amt']}），已逼近 1：上涨股成交额占全部涨跌股成交额的
{m['up_amt_yi'] / m['amt_all_yi'] * 100:.1f}%，与其家数占比 {m['up'] / (m['up'] + m['down']) * 100:.1f}% 基本匹配，
<b>资金分布从"集中在少数上涨股"回到相对均衡</b>；量口径 {m['trin_vol']} 已略高于 1。</p>
<p>情绪显著回暖：涨停 <b>{m['zt_tc']}</b> 家（昨 {p['zt_tc']}）、跌停 <b>{m['dt_tc']}</b> 家（昨 {p['dt_tc']}），
最高 {m['max_lbc']} 板、连板 {m['lianban']} 家、一字板 {m['yizi']} 只，炸板率降至 <b>{m['zb_rate']}%</b>（昨 {p['zb_rate']}%），
封板质量是本轮最直接的改善。</p>
<p>量能 <b>{m['amt_all_yi']:.0f} 亿</b>（昨 {p['amt_all_yi']:.0f} 亿，{(m['amt_all_yi'] / p['amt_all_yi'] - 1) * 100:+.1f}%），
属温和放量而非天量；主力 <b>{a.get('main', 0):+.2f} 亿</b>连续第二日净流入且规模扩大（昨 +128.56 亿），
超大单 {a.get('super', 0):+.2f} 亿、大单 {a.get('large', 0):+.2f} 亿净流入，中单 {a.get('mid', 0):+.2f} 亿、小单 {a.get('small', 0):+.2f} 亿净流出。</p>
</div>

<div class="card"><h2>二、TRIN：按原式重算与四个原始输入</h2>
<div class="formula">TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）</div>
<table><thead><tr><th>原始输入</th><th class="num">数值</th></tr></thead><tbody>
<tr><td>U 上涨股数</td><td class="num">{m['up']} 只</td></tr>
<tr><td>D 下跌股数</td><td class="num">{m['down']} 只</td></tr>
<tr><td>UA 上涨股成交额</td><td class="num">{m['up_amt_yi']:.1f} 亿元</td></tr>
<tr><td>DA 下跌股成交额</td><td class="num">{m['dn_amt_yi']:.1f} 亿元</td></tr>
</tbody></table>
<p>代入：<b>（{m['up']} × {m['dn_amt_yi']:.1f}）÷（{m['down']} × {m['up_amt_yi']:.1f}） = {trin_num:,.1f} ÷ {trin_den:,.1f} = {trin_x:.9f}</b>，
四舍五入 <b>{m['trin_amt']:.3f}</b>（量口径 {m['trin_vol']:.3f}）。</p>
<p class="foot">与 <code>(上涨家数÷下跌家数)÷(上涨额÷下跌额)</code> 数学等价：(U/D)÷(UA/DA)=(U×DA)/(D×UA)，两式恒等，非近似。</p></div>

<div class="card"><h2>三、与上一交易日（2026-11-09）同口径对比</h2>
<table><thead><tr><th>指标</th><th class="num">2026-11-10</th><th class="num">2026-11-09</th><th class="num">变化</th></tr></thead>
<tbody>{cmp_rows}</tbody></table>
<p class="foot">口径一致：同一接口（新浪全A收盘快照，含北交所）、同一公式、同一剔除规则（停牌/无成交），仅时点不同，可直接比较。</p></div>

<div class="card"><h2>四、指数与量能</h2>
<table><thead><tr><th>指数</th><th class="num">收盘</th><th class="num">涨跌幅</th><th class="num">成交额（亿）</th></tr></thead>
<tbody>{idx_rows}</tbody></table>
<p class="foot">两市成交额（逐股合计，含平盘）：沪 <b>{sp['sh']:.1f}</b> 亿、深 <b>{sp['sz']:.1f}</b> 亿、北交所 {sp['bj']:.1f} 亿，
合计 {sp['all']:.1f} 亿；涨跌股口径 {m['amt_all_yi']:.1f} 亿（不含平盘股成交额 {sp['all'] - m['amt_all_yi']:.1f} 亿）。</p></div>

<div class="card"><h2>五、市场宽度</h2>
<div class="kpi">
<div class="k"><div class="t">上涨 / 下跌 / 平盘</div><div class="v">{m['up']} / {m['down']} / {m['flat']}</div><div class="s">共 {m['total']} 只</div></div>
<div class="k"><div class="t">红盘率</div><div class="v" style="color:#d98a24">{m['red_pct']}%</div><div class="s">昨 {p['red_pct']}%</div></div>
<div class="k"><div class="t">TRIN（成交额·主）</div><div class="v" style="color:#2b6cb0">{m['trin_amt']}</div><div class="s">昨 {p['trin_amt']}</div></div>
<div class="k"><div class="t">TRIN（成交量·副）</div><div class="v" style="color:#2b6cb0">{m['trin_vol']}</div><div class="s">昨 {p['trin_vol']}</div></div>
<div class="k"><div class="t">涨跌家数比</div><div class="v">{m['ratio']}</div><div class="s">昨 {p['ratio']}</div></div>
</div>
<table style="margin-top:12px"><thead><tr><th>涨跌幅区间</th><th class="num">家数</th><th class="num">占比</th></tr></thead><tbody>{hist_rows}</tbody></table>
<p class="foot">上涨股成交额 {m['up_amt_yi']:.1f} 亿 vs 下跌股 {m['dn_amt_yi']:.1f} 亿；前 10 只个股成交额占全市场 {m['top10_pct']}%。</p></div>

<div class="card"><h2>六、情绪与行业</h2>
<div class="two"><div>
<table><thead><tr><th>情绪</th><th class="num">11-10</th><th class="num">11-09</th></tr></thead><tbody>
<tr><td>涨停 / 跌停</td><td class="num">{m['zt_tc']} / {m['dt_tc']}</td><td class="num">{p['zt_tc']} / {p['dt_tc']}</td></tr>
<tr><td>炸板 / 炸板率</td><td class="num">{m['zb_tc']} / {m['zb_rate']}%</td><td class="num">{p['zb_tc']} / {p['zb_rate']}%</td></tr>
<tr><td>连板（≥2）</td><td class="num">{m['lianban']}</td><td class="num">{p['lianban']}</td></tr>
<tr><td>最高连板</td><td class="num">{m['max_lbc']} 板</td><td class="num">{p['max_lbc']} 板</td></tr>
<tr><td>首板 / 一字板</td><td class="num">{m['shouban']} / {m['yizi']}</td><td class="num">{p['shouban']} / {p['yizi']}</td></tr>
</tbody></table></div>
<div><table><thead><tr><th>行业（前5强 / 后5弱）</th><th class="num">成分股</th><th class="num">红盘率</th></tr></thead>
<tbody>{ind_rows}</tbody></table></div></div></div>

<div class="card"><h2>七、资金面（主力分档）</h2>
<table><thead><tr><th>项目</th><th class="num">2026-11-10</th><th class="num">2026-11-09</th></tr></thead><tbody>
<tr><td>两市主力净流入</td><td class="num" style="color:#d0342c">{a.get('main', 0):+.2f} 亿</td><td class="num" style="color:#d0342c">+128.56 亿</td></tr>
<tr><td>超大单</td><td class="num" style="color:#d0342c">{a.get('super', 0):+.2f} 亿</td><td class="num">+130.78 亿</td></tr>
<tr><td>大单</td><td class="num">{a.get('large', 0):+.2f} 亿</td><td class="num">-2.21 亿</td></tr>
<tr><td>中单</td><td class="num" style="color:#1ba784">{a.get('mid', 0):+.2f} 亿</td><td class="num">-70.87 亿</td></tr>
<tr><td>小单</td><td class="num" style="color:#1ba784">{a.get('small', 0):+.2f} 亿</td><td class="num">-57.70 亿</td></tr>
<tr><td>沪 / 深 主力</td><td class="num">{funds['sh']['main']:+.2f} / {funds['sz']['main']:+.2f} 亿</td><td class="num">+98.91 / +29.65 亿</td></tr>
<tr><td>板块资金</td><td class="num">暂未确认</td><td class="num">暂未确认</td></tr>
<tr><td>北向资金</td><td class="num">暂未确认</td><td class="num">暂未确认</td></tr>
</tbody></table>
<p class="foot">资金分档为东财日频口径（klt=101），深市主力 {funds['sz']['main']:+.2f} 亿明显强于沪市 {funds['sh']['main']:+.2f} 亿，与创业板/中证1000 领涨一致。</p></div>

<div class="card"><h2>八、图</h2><div class="chart"><img alt="2026-11-10 市场宽度" src="data:image/png;base64,{b64}"></div>
<p class="foot">PNG：<code>2026-11-10_市场宽度图.png</code></p></div>

<div class="card"><h2>九、下一交易日观察要点（客观变量，不构成买卖建议）</h2>
<ul>
<li><b>红盘率能否守住 70%</b>：{m['red_pct']}% 是近期高位，次日若回落至 60% 下方，说明只是一日扩散。</li>
<li><b>TRIN 能否升破 1</b>：{m['trin_amt']} 已贴近 1，升破代表上涨家数与资金占比同步占优。</li>
<li><b>涨停 {m['zt_tc']} 家的延续性</b>：跌停 0 家、炸板率仅 {m['zb_rate']}%，观察次日涨停家数是否维持 70 家上方。</li>
<li><b>连板高度</b>：最高 {m['max_lbc']} 板、连板 {m['lianban']} 家，高度能否维持是情绪温度计。</li>
<li><b>量能</b>：{m['amt_all_yi']:.0f} 亿，观察能否站上 1.55 万亿并配合红盘率不降。</li>
<li><b>行业分化</b>：电子/广告/游戏/照明/航天装备 100% 红盘，煤炭开采仅 3.85%、航运港口 14.29%，观察资源与红利方向是否止跌。</li>
</ul></div>

<div class="card"><h2>十、口径与数据来源</h2>
<table><thead><tr><th>指标</th><th>接口</th><th>取数时间</th><th>说明</th></tr></thead><tbody>
<tr><td>全A收盘快照</td><td>新浪 getHQNodeData</td><td>{r['snapshot_at']}</td><td>node=hs_a，含北交所，逐股自算涨跌幅</td></tr>
<tr><td>涨停/跌停/炸板池</td><td>东财 push2ex</td><td>{r['snapshot_at']}</td><td>date=20261110，全天终值</td></tr>
<tr><td>指数收盘</td><td>腾讯 qt.gtimg.cn</td><td>{r['snapshot_at']}</td><td>7 个宽基指数</td></tr>
<tr><td>资金流</td><td>东财 fflow/daykline</td><td>{funds.get('time') or '暂未确认'}</td><td>klt=101，沪/深合计</td></tr>
<tr><td>行业宽度</td><td>东财 f100 映射</td><td>2026-11-05 16:19</td><td>映射 5577 只，成分日内不变</td></tr>
<tr><td>板块资金 / 北向</td><td>—</td><td>—</td><td>接口 502 / 已停止逐日披露，暂未确认</td></tr>
</tbody></table>
<p class="foot">红盘率=上涨÷(上涨+下跌+平盘)；TRIN=(上涨股数×下跌股成交额)÷(下跌股数×上涨股成交额)，平盘不计入分母；
炸板率=炸板÷(封住+炸板)。全部指标脚本实算，未插值、未估算。</p></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本报告仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""
    return html.replace("%%", "%")


def main():
    r = json.load(open(os.path.join(RD, "_cache", "close_%s.json" % DATE), encoding="utf-8"))
    cv = Cv(W, H, mode="png")
    draw(cv, r)
    png = os.path.join(RD, "%s_市场宽度图.png" % DATE)
    cv.save_png(png)
    print("PNG:", png, os.path.getsize(png))
    html = build_html(r, png)
    hp = os.path.join(RD, "%s_市场宽度.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))


if __name__ == "__main__":
    main()
