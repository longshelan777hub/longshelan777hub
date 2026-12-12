#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 全天收盘复盘渲染：读取 _cache/close_2026-11-06.json，生成
  reports/2026-11-06_A股复盘.html（自包含，内嵌 SVG）
  reports/2026-11-06_A股复盘.md（同内容 Markdown）
  reports/2026-11-06_复盘总览图.png（可直接发微信）
全部为 15:00 收盘终值；文中「上午」为 11:30 半日截面，时点不同不可直接比较。
"""

import importlib.util
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
DATE = "2026-11-06"

spec = importlib.util.spec_from_file_location(
    "bw", os.path.join(REPORT_DIR, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv
UP_RED, DOWN_GREEN, NEU_AMBER, NEU_BLUE = bw.UP_RED, bw.DOWN_GREEN, bw.NEU_AMBER, bw.NEU_BLUE
INK_H, MUTED, GRID, FLAT_GRAY = bw.INK_H, bw.MUTED, bw.GRID, bw.FLAT_GRAY
SLATE = (116, 128, 142)
BROWN = (120, 60, 40)
TEAL = (18, 110, 88)

W, H = 1440, 1520


def p1(v):
    return f"{v:,.1f}"


def sgn(v, dec=2, unit="%"):
    return f"{v:+.{dec}f}{unit}"


def draw(cv, r):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    funds, am = r["funds"], r["morning"]
    amm = am["metrics"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]
    rh = {x["name"]: x for x in r["rhythm"]}

    # ---- 标题
    cv.text(44, 16, "2026-11-06 A股收盘复盘", 25, INK_H, bold=True)
    cv.rect(380, 18, 236, 24, fill=(234, 242, 251), r=6)
    cv.text(392, 19, "全天收盘口径 · 收盘后重新取数", 10.2, (30, 78, 130), bold=True)
    cv.text(44, 50, "收盘截面 ｜ 快照 %s（收盘后重取）｜ 有效样本 %d 只（沪深 %d + 北交所 %d，停牌/无成交 %d 只剔除）"
            % (r["snapshot_at"], m["total"], m["hs"], m["bj"], m["suspended"]), 10.2, MUTED)
    cv.text(44, 72, "普跌 + 高切低　红盘率 %.2f%%　TRIN(额) %.3f　涨停 %d / 跌停 %d　"
            "全天成交 %.1f 亿（较昨 -21.8%%）"
            % (m["red_pct"], m["trin_amt"], m["zt_tc"], m["dt_tc"], m["amt_all_yi"]), 11, INK_H)

    # ---- KPI
    cards = [
        ("红盘率（全天）", "%.2f%%" % m["red_pct"], "上午 16.34%（时点不同，仅参考）", NEU_AMBER),
        ("TRIN（成交额口径）", "%.3f" % m["trin_amt"], "上午 0.739｜昨全天 2.625", NEU_BLUE),
        ("上涨 / 下跌（家）", "%d / %d" % (m["up"], m["down"]),
         "平盘 %d｜家数比 %.2f" % (m["flat"], m["ratio"]), INK_H),
        ("涨停 / 跌停（家）", "%d / %d" % (m["zt_tc"], m["dt_tc"]),
         "连板 %d｜最高 %d 板｜炸板率 %.1f%%" % (m["lianban"], m["max_lbc"], m["zb_rate"]), INK_H),
        ("全天成交额（亿元）", "%.1f" % m["amt_all_yi"],
         "较昨 -21.8%｜较 6 日均 -8.6%", INK_H),
    ]
    cw, gap, cy, ch = 262, 10, 88, 96
    for i, (label, val, sub, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=9)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 14, cy + 12, label, 9.8, MUTED)
        cv.text(x + 14, cy + 34, val, 23, col, bold=True)
        cv.text(x + 14, cy + 72, sub, 8.8, (90, 90, 90))

    # ---- 全天分时节奏
    px, py, pw, ph = 44, 200, 1352, 246
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "全天分时：大幅低开后反抽至 10:38 高点，午后二次走弱、尾盘成长再探底",
            14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "指数相对昨收的分钟涨跌幅（%）｜灰底为午后时段｜虚线=11:30 上午收盘；"
            "三条线为上证 / 创业板 / 中证1000", 9.5, MUTED)
    x0, y0, plw, plh = px + 96, py + 74, pw - 132, ph - 122
    lo, hi = -5.3, 0.4
    names = [("上证指数", NEU_BLUE), ("创业板指", NEU_AMBER), ("中证1000", SLATE)]
    # 午后底色
    base = None
    for n, _ in names:
        s = rh[n]["series"]
        base = s
        break
    i1130 = next(i for i, pt in enumerate(base) if pt["t"] == "11:30")
    xt = x0 + plw * i1130 / (len(base) - 1)
    cv.rect(xt, y0, x0 + plw - xt, plh, fill=(247, 247, 247))
    cv.rect(x0, y0, plw, plh, fill=None, stroke=(240, 240, 240), sw=1)
    for g in (0, -1, -2, -3, -4, -5):
        yy = y0 + plh - (g - lo) / (hi - lo) * plh
        if g == 0:
            cv.dash(x0, yy, x0 + plw, yy, (150, 150, 150), 1.0)
        else:
            cv.line(x0, yy, x0 + plw, yy, GRID, 1)
        cv.text(x0 - 8, yy - 3, "%d%%" % g, 8.5, MUTED, ha="right")
    for t in ("10:30", "11:30", "13:30", "14:30"):
        i = next((k for k, pt in enumerate(base) if pt["t"] == t), None)
        if i is None:
            continue
        xx = x0 + plw * i / (len(base) - 1)
        cv.dash(xx, y0, xx, y0 + plh, (215, 215, 215), 1.0)
        cv.text(xx, y0 + plh + 6, t, 8.4, MUTED, ha="middle")
    cv.text(x0 + plw, y0 + plh + 6, "15:00", 8.4, MUTED, ha="right")
    cv.text(x0, y0 + plh + 6, "09:30", 8.4, MUTED)
    cv.line(xt, y0, xt, y0 + plh, (170, 170, 170), 1.2)
    for n, col in names:
        s = rh[n]["series"]
        pts = [(x0 + plw * i / (len(s) - 1), y0 + plh - (pt["pct"] - lo) / (hi - lo) * plh)
               for i, pt in enumerate(s)]
        cv.poly(pts, col, 2.0)
    # 高点标注（上证）
    s0 = rh["上证指数"]["series"]
    ih = max(range(len(s0)), key=lambda i: s0[i]["pct"])
    hx_ = x0 + plw * ih / (len(s0) - 1)
    hy_ = y0 + plh - (s0[ih]["pct"] - lo) / (hi - lo) * plh
    cv.dot(hx_, hy_, 3, NEU_BLUE)
    cv.text(hx_ + 6, hy_ - 2, "10:38 高点 -0.82%", 8.4, NEU_BLUE, va="bottom")
    # 图例
    lgx = px + 330
    for n, col in names:
        cv.dot(lgx, py + 66, 4, col)
        cv.text(lgx + 9, py + 62, n, 9.2, INK_H)
        lgx += 92
    cv.text(px + pw - 16, py + 62, "收盘：上证 -1.10%｜创业板 -3.96%｜中证1000 -2.18%",
            9.2, INK_H, ha="right")

    # ---- 指数
    px, py, pw, ph = 44, 464, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "指数：创业板指 -3.96% 领跌，上证 -1.10% 相对抗跌", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨 绿=下跌 ｜ 成交额为收盘指数口径（腾讯）", 9.5, MUTED)
    x0, y0, bar_w = px + 120, py + 66, 300
    lo_b, hi_b = -4.3, 0.4

    def xi(v):
        return x0 + (v - lo_b) / (hi_b - lo_b) * bar_w

    for g in (0, -1, -2, -3, -4):
        cv.line(xi(g), y0 - 4, xi(g), y0 + 7 * 34 - 6, GRID, 1)
        cv.text(xi(g), y0 - 8, "%d%%" % g, 8.5, MUTED, ha="middle", va="bottom")
    cv.text(px + 16, y0 - 10, "指数", 8.5, MUTED)
    cv.text(px + pw - 16, y0 - 10, "成交额（亿）", 8.5, MUTED, ha="right")
    order = sorted(idx, key=lambda x: -(x["pct"] if x["pct"] is not None else -99))
    for i, it in enumerate(order):
        y = y0 + i * 34
        v = it["pct"] or 0
        col = UP_RED if v >= 0 else DOWN_GREEN
        cv.line(xi(0), y, xi(0), y + 21, (205, 205, 205), 1)
        cv.rect(min(xi(v), xi(0)), y, abs(xi(v) - xi(0)), 21, fill=col, r=2)
        cv.text(px + 16, y + 3, it["name"], 10.3, INK_H)
        cv.text(xi(v) + (-6 if v <= 0 else 6), y + 3, "%+.2f%%" % v, 10.3, col,
                ha="right" if v <= 0 else "left", bold=True)
        cv.text(px + pw - 16, y + 3, "%.0f" % (it["amount_yi"] or 0), 10, MUTED, ha="right")

    # ---- 分布
    px, py, pw, ph = 712, 464, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    hist = m["hist"]
    cv.text(px + 16, py + 12, "涨跌幅分布：-3~0%% 占 57.8%%，≤-7%% 增至 %d 家" % hist[0], 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨区间 绿=下跌区间 灰=平盘 ｜ 有效样本 %d 只" % m["total"], 9.5, MUTED)
    labels = ["≤-7%", "-7~-5", "-5~-3", "-3~0", "平盘", "0~3", "3~5", "5~7", "≥7%"]
    colors = [DOWN_GREEN] * 4 + [FLAT_GRAY] + [UP_RED] * 4
    ymax, x0, y0 = 3500, px + 46, py + 76
    plot_w, plot_h = pw - 74, ph - 138
    slot = plot_w / 9
    bw_w = slot * 0.54
    for g in range(0, 3001, 1000):
        y = y0 + plot_h - g / ymax * plot_h
        cv.line(x0, y, x0 + plot_w, y, GRID, 1)
        cv.text(x0 - 6, y - 3, "%d" % g, 8.5, MUTED, ha="right", va="bottom")
    for i, v in enumerate(hist):
        cx = x0 + slot * (i + 0.5)
        h = v / ymax * plot_h
        cv.rect(cx - bw_w / 2, y0 + plot_h - h, bw_w, max(h, 1), fill=colors[i], r=2)
        if v >= 400:
            cv.text(cx, y0 + plot_h - h + 4, "%d" % v, 10, (255, 255, 255), ha="middle", bold=True)
        elif v >= 60:
            cv.text(cx, y0 + plot_h - h - 4, "%d" % v, 8, colors[i], ha="middle", va="bottom")
        cv.text(cx, y0 + plot_h + 8, labels[i], 8.5, INK_H, ha="middle")
        cv.text(cx, y0 + plot_h + 21, "%.1f%%" % (v / sum(hist) * 100), 7.8, MUTED, ha="middle")

    # ---- 行业
    px, py, pw, ph = 44, 812, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "行业宽度：银行一枝独秀，成长制造全线补跌", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "东财二级行业 红盘率（%） 括号为家数 ｜ 仅列 ≥5 只行业", 9.5, MUTED)
    rows = top5 + bot5
    y0, bar_x, bar_w = py + 62, px + 112, 360
    rh_row = (ph - 74) / 10
    for i, it in enumerate(rows):
        y = y0 + i * rh_row
        col = NEU_AMBER if i < 5 else SLATE
        if i == 5:
            cv.line(px + 16, y - 3, px + pw - 16, y - 3, (228, 228, 228), 1)
            cv.text(px + 16, y + 1, "后5弱", 9, SLATE)
        cv.text(bar_x - 8, y + 5, it["name"][:7], 9.4, INK_H, ha="right", va="middle")
        cv.rect(bar_x, y, bar_w * it["red_pct"] / 100.0, rh_row - 6, fill=col, r=2)
        cv.text(bar_x + bar_w * it["red_pct"] / 100.0 + 6, y + 4,
                "%.1f%%（%d）" % (it["red_pct"], it["total"]), 8.8, col, va="middle")

    # ---- 宽度与 TRIN 仪表
    px, py, pw, ph = 712, 812, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "市场宽度与 TRIN（全天）", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "填充=今日收盘；刻度为上午 11:30 与昨日全天参考", 9.5, MUTED)
    bx, by, bwid, bh = px + 24, py + 62, pw - 48, 30
    seg = [(m["up"], UP_RED, "上涨"), (m["flat"], FLAT_GRAY, "平盘"), (m["down"], DOWN_GREEN, "下跌")]
    xx = bx
    for val, col, nm in seg:
        w = bwid * val / m["total"]
        cv.rect(xx, by, w, bh, fill=col, r=2)
        if w > 56:
            cv.text(xx + w / 2, by + 8, "%s %d" % (nm, val), 9, (255, 255, 255), ha="middle", bold=True)
        xx += w
    cv.text(bx, by + 40, "上涨 %d ｜ 平盘 %d ｜ 下跌 %d（共 %d 只）" % (m["up"], m["flat"], m["down"], m["total"]),
            9.5, INK_H)

    def meter(ty, label, val, vmax, col, fmtv, refs):
        cv.text(bx, ty, label, 11, col, bold=True)
        cv.rect(bx, ty + 24, bwid, 12, fill=(238, 238, 238), r=6)
        cv.rect(bx, ty + 24, max(bwid * val / vmax, 2), 12, fill=col, r=6)
        cv.text(bx + bwid, ty, fmtv(val), 11, col, ha="right", bold=True)
        for k, (rv, txt, dark) in enumerate(refs):
            rx = bx + bwid * rv / vmax
            cv.line(rx, ty + 19, rx, ty + 41, (110, 110, 110) if dark else (150, 150, 150),
                    1.6 if dark else 1.2)
            cv.text(rx, ty + 45 + k * 13, txt, 8.2, (100, 100, 100) if dark else (138, 138, 138),
                    ha="middle" if rx < bx + bwid * 0.86 else "right")

    meter(py + 122, "红盘率", m["red_pct"], 100, NEU_AMBER, lambda v: "%.2f%%" % v,
          [(amm["red_pct"], "上午 16.34%（半日，仅参考）", False), (p["red_pct"], "昨全天 87.37%", True)])
    meter(py + 200, "TRIN（成交额口径）", m["trin_amt"], 3.0, NEU_BLUE, lambda v: "%.3f" % v,
          [(amm["trin_amt"], "上午 0.739（半日）", False), (p["trin_amt"], "昨全天 2.625", True)])
    cv.text(px + 24, py + 280, "TRIN<1：上涨股成交额占比（%.1f%%）高于家数占比（%.1f%%），资金向少数上涨股集中"
            % (m["up_amt_yi"] / m["amt_all_yi"] * 100, m["up"] / m["total"] * 100), 8.8, MUTED)

    # ---- 资金
    px, py, pw, ph = 44, 1160, 656, 240
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "资金面：主力净流出扩大至 524.97 亿，午后继续流出 93.78 亿",
            13.5, INK_H, bold=True)
    cv.text(px + 16, py + 34, "红=净流入 绿=净流出 ｜ 浅色=上午 11:30 累计，实色=全天收盘 ｜ 单位：亿元",
            8.8, MUTED)
    cats = [("超大单", am["funds"]["all"]["super"], funds["all"]["super"]),
            ("大单", am["funds"]["all"]["large"], funds["all"]["large"]),
            ("中单", am["funds"]["all"]["mid"], funds["all"]["mid"]),
            ("小单", am["funds"]["all"]["small"], funds["all"]["small"])]
    cx0, cy0, cw_, chh = px + 66, py + 86, pw - 92, 92
    vmax, vmin = 540, -420

    def fy(v):
        return cy0 + chh - (v - vmin) / (vmax - vmin) * chh

    cv.dash(cx0, fy(0), cx0 + cw_, fy(0), (160, 160, 160), 1.0)
    cv.text(cx0 - 6, fy(0) - 3, "0", 8, MUTED, ha="right")
    slot = cw_ / 4
    for i, (nm, v0, v1) in enumerate(cats):
        gx = cx0 + slot * i
        bxw = slot * 0.30
        x_close = gx + slot * 0.18 + bxw + 4
        for j, v in enumerate((v0, v1)):
            col = UP_RED if v >= 0 else DOWN_GREEN
            x = gx + slot * 0.18 + j * (bxw + 4)
            yv, y0v = fy(v), fy(0)
            cv.rect(x, min(yv, y0v), bxw, max(abs(yv - y0v), 1.5),
                    fill=tuple(int(c + (255 - c) * 0.55) for c in col) if j == 0 else col, r=2)
        cv.text(gx + slot / 2, cy0 + chh + 6, nm, 9, INK_H, ha="middle")
        if v1 >= 0:
            cv.text(x_close + bxw / 2, fy(v1) - 5, "%+.0f" % v1, 8.6, UP_RED,
                    ha="middle", va="bottom", bold=True)
        else:
            cv.text(x_close + bxw / 2, (fy(0) + fy(v1)) / 2 - 4, "%+.0f" % v1, 8.6,
                    (255, 255, 255), ha="middle", bold=True)
    cv.text(px + 16, py + 204, "结构：超大单 -233.21、大单 -291.77；中单 +45.83、小单 +479.15 → "
            "机构卖、散户接，午后净流出再扩 93.78 亿", 8.8, BROWN)
    cv.text(px + 16, py + 220, "沪 -202.34 亿｜深 -322.63 亿　板块资金：暂未确认（接口 502）｜北向：暂未确认", 8.6, MUTED)

    # ---- 情绪
    px, py, pw, ph = 712, 1160, 684, 240
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "情绪与结构（全天）", 13.5, INK_H, bold=True)
    lines = [
        ("涨停 %d / 跌停 %d ｜ 炸板 %d，炸板率 %.1f%%" % (m["zt_tc"], m["dt_tc"], m["zb_tc"], m["zb_rate"]), INK_H, True),
        ("连板 %d 家（≥2 板），最高 %d 板；首板 %d；一字板 %d" % (m["lianban"], m["max_lbc"], m["shouban"], m["yizi"]), INK_H, False),
        ("较上午：涨停 26→%d、跌停 1→%d、炸板率 29.7%%→%.1f%%" % (m["zt_tc"], m["dt_tc"], m["zb_rate"]), BROWN, False),
        ("昨日强势今日补跌：软件 91.7→0.8%、电池 96.3→2.8%、包装 100→8.5%", BROWN, False),
        ("半导体 87.2→10.1%、光伏 100→26.9%、橡胶 100→13.0%、风电 100→19.4%", BROWN, False),
        ("防御承接：银行 21.4→88.1%、铁路公路 33.3→66.7%、种植业 85.7→76.2%", TEAL, False),
        ("定性：成长补跌 + 防御承接，跌停扩散但未成潮", INK_H, True),
    ]
    yy = py + 38
    for txt, col, bold in lines:
        cv.text(px + 16, yy, txt, 9.0, col, bold=bold)
        yy += 26

    # ---- 脚注
    note = [
        "口径：红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母；分布为半开区间；"
        "炸板率=炸板÷(封住+炸板)。",
        "截面：2026-11-06 15:00 收盘终值，快照 %s（收盘后重新取数，未使用上午半日快照）。" % r["snapshot_at"],
        "可比性：今日全天与昨日全天同口径可直接比较；今日「上午 11:30」为半日截面，"
        "与全天在成交额、涨停家数等绝对量上不可直接比较。",
        "数据：新浪全A快照｜东财涨停/跌停/炸板池（date=20261106）｜东财 f100 行业映射（11-05 缓存）｜"
        "腾讯指数｜东财 trends2 分时｜东财 fflow/daykline 日频资金。",
        "未取到：板块资金（接口 502）、北向资金（自 2024-08 停止逐日披露），均标暂未确认，未估算；"
        "本报告未混用同花顺口径。",
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(note):
        cv.text(44, 1424 + i * 16, s, 8.6, (128, 128, 128))


def table(head, rows):
    return ("<table><thead><tr>" + "".join("<th>%s</th>" % h for h in head) +
            "</tr></thead><tbody>" +
            "".join("<tr>" + "".join("<td>%s</td>" % c for c in row) + "</tr>" for row in rows) +
            "</tbody></table>")


def build(r, svg):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    funds, am = r["funds"], r["morning"]
    amm = am["metrics"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]
    rh = {x["name"]: x for x in r["rhythm"]}
    prev_idx = {x["name"]: x for x in r["prev_indices"]}
    am_idx = {x["name"]: x for x in am["indices"]}

    idx_rows = []
    for x in sorted(idx, key=lambda z: -(z["pct"] if z["pct"] is not None else -99)):
        rr = rh.get(x["name"])
        idx_rows.append([
            x["name"], "%.2f" % (x["price"] or 0),
            "<span class='%s'>%+.2f%%</span>" % ("up" if (x["pct"] or 0) >= 0 else "down", x["pct"] or 0),
            "%.1f" % (x["amount_yi"] or 0),
            "%+.2f%%" % rr["open"] if rr else "-",
            "%+.2f%%" % rr["am"] if rr else "-",
            "%+.2f%%" % rr["pm14"] if rr else "-",
            "<span class='muted'>昨 %+.2f%% / %.1f</span>" % (
                (prev_idx.get(x["name"], {}).get("pct") or 0),
                (prev_idx.get(x["name"], {}).get("amount_yi") or 0)),
        ])

    hist_lab = ["≤-7%", "(-7,-5]", "(-5,-3]", "(-3,0)", "0（平盘）", "(0,3]", "(3,5]", "(5,7]", "≥7%"]
    hist_rows = [[lab, "%d" % v, "%.1f%%" % (v / sum(m["hist"]) * 100)]
                 for lab, v in zip(hist_lab, m["hist"])]

    cur_ind = {x["name"]: x for x in r["industry_all"]}
    am_ind = {x["name"]: x for x in r["morning_industry"]}
    pv_ind = {x["name"]: x for x in r["prev_industry"]}
    key_names = ["银行Ⅱ", "铁路公路", "种植业", "电力", "饲料", "保险Ⅱ", "房地产服务",
                 "光伏设备", "包装印刷", "专业服务", "风电设备", "橡胶", "半导体", "电池", "软件开发"]
    rev_rows = []
    for n in key_names:
        if n not in cur_ind:
            continue
        rev_rows.append([n, "%d 只" % cur_ind[n]["total"],
                         "%.1f%%" % pv_ind.get(n, {}).get("red_pct", 0),
                         "%.1f%%" % am_ind.get(n, {}).get("red_pct", 0),
                         "<span class='%s'>%.1f%%</span>" % (
                             "amber" if cur_ind[n]["red_pct"] >= 50 else "green", cur_ind[n]["red_pct"])])

    ind_rows = [[x["name"], "%d 只" % x["total"], "%.2f%%" % x["red_pct"]] for x in top5 + bot5]

    fund_rows = [
        ["两市主力净流入", "<span class='down'>%+.2f 亿</span>" % funds["all"]["main"],
         "%+.2f 亿" % am["funds"]["all"]["main"], "%+.2f 亿" % (funds["all"]["main"] - am["funds"]["all"]["main"])],
        ["超大单", "%+.2f 亿" % funds["all"]["super"], "%+.2f 亿" % am["funds"]["all"]["super"],
         "%+.2f 亿" % (funds["all"]["super"] - am["funds"]["all"]["super"])],
        ["大单", "%+.2f 亿" % funds["all"]["large"], "%+.2f 亿" % am["funds"]["all"]["large"],
         "%+.2f 亿" % (funds["all"]["large"] - am["funds"]["all"]["large"])],
        ["中单", "%+.2f 亿" % funds["all"]["mid"], "%+.2f 亿" % am["funds"]["all"]["mid"],
         "%+.2f 亿" % (funds["all"]["mid"] - am["funds"]["all"]["mid"])],
        ["小单", "%+.2f 亿" % funds["all"]["small"], "%+.2f 亿" % am["funds"]["all"]["small"],
         "%+.2f 亿" % (funds["all"]["small"] - am["funds"]["all"]["small"])],
        ["沪 / 深 主力", "%+.2f / %+.2f 亿" % (funds["sh"]["main"], funds["sz"]["main"]),
         "%+.2f / %+.2f 亿" % (am["funds"]["sh"]["main"], am["funds"]["sz"]["main"]), "—"],
        ["板块资金", "暂未确认", "暂未确认", "东财板块资金接口 502，不估算"],
        ["北向资金", "暂未确认", "暂未确认", "自 2024-08 起不再逐日披露净买入"],
    ]

    emo_rows = [
        ["涨停 / 跌停", "%d / %d 家" % (m["zt_tc"], m["dt_tc"]),
         "%d / %d 家" % (amm["zt_tc"], amm["dt_tc"]), "%d / %d 家" % (p["zt_tc"], p["dt_tc"])],
        ["炸板 / 炸板率", "%d 家 / %.1f%%" % (m["zb_tc"], m["zb_rate"]),
         "%d 家 / %.1f%%" % (amm["zb_tc"], amm["zb_rate"]), "48 家 / 36.4%"],
        ["连板（≥2 板）", "%d 家，最高 %d 板" % (m["lianban"], m["max_lbc"]),
         "%d 家，最高 %d 板" % (amm["lianban"], amm["max_lbc"]), "21 家，最高 4 板"],
        ["首板 / 一字板", "%d / %d 只" % (m["shouban"], m["yizi"]),
         "%d / %d 只" % (amm["shouban"], amm["yizi"]), "63 / 7 只"],
    ]

    diff_rows = [
        ["红盘率", "16.34%（半日）", "13.60%（全天）", "同一计算口径、不同时点，仅作日内节奏参考"],
        ["TRIN（成交额）", "0.739（半日）", "0.657（全天）", "同上，午后上涨方向成交额占比进一步下降"],
        ["全A成交额", "11204.4 亿（半日）", "16563.4 亿（全天）",
         "半日/全天不可比；全天-半日=5359.0 亿，即午后成交占全天 32.4%"],
        ["涨停 / 跌停", "26 / 1 家", "32 / 15 家", "绝对家数为同时段累计，午后跌停增加 14 家"],
        ["炸板率", "29.7%", "30.4%", "基本持平，尾盘封板质量未见改善"],
        ["两市主力净流入", "-431.19 亿（11:30 累计）", "-524.97 亿（全天日频）",
         "同单位可加总：午后净流出 93.78 亿，未反转"],
        ["小单净流入", "+401.35 亿", "+479.15 亿", "午后 +77.80 亿，散户承接延续"],
    ]

    note = ("<div class='warn'>全天收盘口径 · 快照 %s（收盘后重新取数，未使用上午半日快照）。"
            "本报告正文全部为 15:00 收盘终值；涉及「上午」处为 11:30 半日截面，"
            "两者时点不同，成交额、涨停家数等绝对量<b>不可直接比较</b>，仅同口径占比类指标可作节奏参考。</div>"
            % r["snapshot_at"])

    concl = (
        "今日是一次<b>普跌 + 高切低</b>的风险释放：上证 -1.10%、深成指 -2.57%、创业板指 -3.96%，"
        "上涨 758 家、下跌 4740 家，红盘率 <b style='color:#d98a24'>13.60%</b>，TRIN 成交额口径 "
        "<b style='color:#2b6cb0'>0.657</b>，全A成交 <b>16563.4 亿</b>（较昨日 -21.8%）。"
        "节奏上并非「午后修复」：全线大幅低开（上证 -2.11%、创业板 -4.99%），09:30 即全天最低，"
        "上午反抽至 10:38 高点后回落，午后二次走弱、尾盘成长再探底，权重（上证、沪深300）午后基本走平。"
        "结构上是昨日强势成长链的集中补跌（软件开发 91.7%→0.8%、电池 96.3%→2.8%、包装印刷 100%→8.5%），"
        "资金转向银行（21.4%→88.1%）、铁路公路（33.3%→66.7%）等防御方向。"
        "资金面主力净流出 <b>524.97 亿</b>、小单净流入 479.15 亿，呈「机构卖、散户接」；"
        "跌停由上午 1 家扩至 15 家，情绪明显转冷，但尚未出现跌停潮。")

    reason = (
        "<p>宽度崩塌的主因是<b>风格</b>而非系统性风险：跌幅集中在高弹性成长与中小盘（创业板 -3.96%、"
        "科创50 -2.60%、中证1000 -2.18%），而上证 -1.10%、沪深300 -1.44% 相对抗跌，说明权重蓝筹承接了"
        "部分抛压。行业层面呈现清晰的「昨日强→今日弱」反转：昨日 100% 红盘的光伏设备、包装印刷、"
        "专业服务、风电设备、橡胶，今日分别降至 26.9%、8.5%、9.1%、19.4%、13.0%；昨日弱势的银行从 21.4% "
        "升至 88.1%，铁路公路从 33.3% 升至 66.7%。这与 11-05 的「广度极强、单票资金密度偏弱」的普涨形成"
        "对称的反向修正。</p>"
        "<p>资金结构同样印证：主力净流出 524.97 亿（超大单 -233.21、大单 -291.77），小单净流入 479.15 亿，"
        "午后主力再流出 93.78 亿，是机构兑现、散户承接的典型格局。量能萎缩 21.8% 至 16563.4 亿，"
        "说明这是<b>存量调仓 + 风险释放</b>，而非放量出逃；TRIN 0.657&lt;1 表明上涨股成交额占比（19.6%）"
        "仍高于其家数占比（13.6%），防御方向的上涨有真实资金支撑，不是单纯情绪脉冲。</p>")

    md = build_md(r, m, p, amm, idx, rh, prev_idx, cur_ind, am_ind, pv_ind, key_names)

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-06 A股收盘复盘</title>
<style>
:root{{--red:#d0342c;--green:#1ba784;--amber:#d98a24;--blue:#2b6cb0;--ink:#222;--muted:#6b7280}}
body{{margin:0;background:#f4f2ee;color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.75}}
.wrap{{max-width:1120px;margin:0 auto;padding:26px 20px 56px}}
.card{{background:#fff;border-radius:14px;padding:20px 24px;margin:15px 0;box-shadow:0 2px 10px rgba(0,0,0,.05)}}
h1{{font-size:25px;margin:4px 0}}
h1 .tag{{font-size:11px;background:#eaf2fb;color:#1f4e8c;padding:2px 9px;border-radius:99px;vertical-align:middle;margin-left:8px}}
h2{{font-size:16.5px;margin:0 0 10px;padding-left:10px;border-left:4px solid var(--blue)}}
.sub{{color:var(--muted);font-size:12.5px;margin:0}}
.warn{{background:#fff4e5;border:1px solid #f0d3a8;color:#8a5200;border-radius:10px;padding:10px 14px;font-size:13px;margin:10px 0}}
.concl{{font-size:15px;background:#fffaf2;border:1px solid #f3e3c8;border-radius:12px;padding:15px 18px}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:14px 0}}
.k{{background:#fff;border-radius:10px;padding:11px 13px;border-top:3px solid #ccc}}
.k .lb{{font-size:10.5px;color:var(--muted)}} .k .vl{{font-size:22px;font-weight:700;margin:2px 0}}
.k .sb{{font-size:10px;color:#555}}
.a{{border-color:var(--amber)}} .b{{border-color:var(--blue)}} .r{{border-color:var(--red)}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}}
th,td{{padding:7px 9px;border-bottom:1px solid #eee;text-align:left}}
th{{background:#faf8f4;font-weight:600;font-size:12px;color:#444}}
.up{{color:var(--red)}} .down{{color:var(--green)}} .amber{{color:var(--amber)}} .blue{{color:var(--blue)}} .muted{{color:#999;font-size:11.5px}}
.note{{font-size:12.5px;color:var(--muted);background:#fafafa;border-left:3px solid #ddd;padding:8px 12px;border-radius:4px}}
.chart{{overflow-x:auto}} .chart svg{{max-width:100%;height:auto}}
ul{{margin:8px 0 8px 18px}} li{{margin:4px 0}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:21px}}table{{font-size:12px}}}}
</style></head><body><div class="wrap">
<h1>2026-11-06 A股收盘复盘<span class="tag">全天收盘口径</span></h1>
<p class="sub">15:00 收盘终值 · 快照 {r['snapshot_at']}（收盘后重新取数）· 有效样本 {m['total']} 只（沪深 {m['hs']} + 北交所 {m['bj']}，停牌/无成交 {m['suspended']} 只剔除）</p>
{note}
<div class="card"><h2>一、结论</h2><div class="concl">{concl}</div>{reason}</div>
<div class="kpis">
<div class="k a"><div class="lb">红盘率（全天）</div><div class="vl" style="color:#d98a24">{m['red_pct']:.2f}%</div><div class="sb">昨全天 {p['red_pct']:.2f}%｜上午 16.34%</div></div>
<div class="k b"><div class="lb">TRIN 成交额口径</div><div class="vl" style="color:#2b6cb0">{m['trin_amt']:.3f}</div><div class="sb">昨全天 {p['trin_amt']:.3f}｜上午 0.739</div></div>
<div class="k"><div class="lb">上涨 / 下跌</div><div class="vl">{m['up']} / {m['down']}</div><div class="sb">平盘 {m['flat']}｜家数比 {m['ratio']:.2f}</div></div>
<div class="k r"><div class="lb">涨停 / 跌停</div><div class="vl">{m['zt_tc']} / {m['dt_tc']}</div><div class="sb">连板 {m['lianban']}｜最高 {m['max_lbc']} 板｜炸板率 {m['zb_rate']:.1f}%</div></div>
<div class="k"><div class="lb">全天成交额</div><div class="vl">{m['amt_all_yi']:.1f}</div><div class="sb">亿元｜较昨 -21.8%｜较 6 日均 -8.6%</div></div>
</div>
<div class="card"><h2>二、指数与全天分时节奏</h2>
{table(["指数", "收盘", "涨跌幅", "成交额（亿）", "开盘", "11:30", "14:00", "昨日（涨跌幅 / 成交额）"], idx_rows)}
<p style="font-size:13.5px">全天是「低开 → 上午反抽 → 午后二次走弱」：7 大指数<b>全部低开 2.1%~5.0%</b>，09:30 即为全天最低点；随后单边修复至 10:38-10:39 高点（科创50 一度仅 -0.13%、上证 -0.82%），11:30 回落；午后权重基本走平（上证、沪深300 较 11:30 仅 +0.04pp），而深成指、创业板、科创50、中证1000、北证50 较早盘再下探 0.35~0.56pp，尾盘成长二次探底。</p>
<div class="note">开盘/11:30/14:00 均为相对昨收的涨跌幅（东财 trends2 分钟收盘价实算）；成交额为腾讯指数收盘口径。上证 7726.3 + 深成 8851.6 = 16577.9 亿，与逐股实算 16563.4 亿差 14.5 亿（0.09%）。</div></div>
<div class="card"><h2>三、市场宽度</h2>
{table(["指标", "2026-11-06 全天", "2026-11-05 全天", "变化"], [
    ["上涨 / 下跌 / 平盘", f"{m['up']} / {m['down']} / {m['flat']}", f"{p['up']} / {p['down']} / {p['flat']}", "上涨 -4110、下跌 +4115"],
    ["红盘率", f"<span class='amber'>{m['red_pct']:.2f}%</span>", f"{p['red_pct']:.2f}%", "-73.77pp"],
    ["TRIN（成交额·主）", f"<span class='blue'>{m['trin_amt']:.3f}</span>", f"{p['trin_amt']:.3f}", "-1.968"],
    ["涨跌家数比", f"{m['ratio']:.2f}", f"{p['ratio']:.2f}", "-7.63"],
    ["全A成交额", f"{m['amt_all_yi']:.1f} 亿", f"{p['amt_all_yi']:.1f} 亿", "缩 4625.4 亿"],
])}
<p style="font-size:13px;color:#555">分布左偏加重：-3~0% 区间 3223 家（57.8%），-5~-3% 1122 家（20.1%），≤-7% 118 家（2.1%，昨 17 家）；上涨区间合计 758 家。</p>
{table(["区间", "家数", "占比"], hist_rows)}
<div class="note">红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母；上涨股成交额 3242.8 亿 vs 下跌股 13320.5 亿。</div></div>
<div class="card"><h2>四、量能</h2>
{table(["口径", "数值", "说明"], [
    ["全A全天成交额", f"{m['amt_all_yi']:.1f} 亿", "逐股逐笔成交额加总（新浪快照）"],
    ["昨日全天（11-05）", f"{p['amt_all_yi']:.1f} 亿", "同口径，可直接比较"],
    ["较昨日", "-21.8%（-4625.4 亿）", "缩量下跌，非放量出逃"],
    ["近 6 日均值", f"{r['avg6']['value']:.1f} 亿", "10-29 ～ 11-05 六个交易日"],
    ["较 6 日均值", "-8.6%", "仍高于区间常态，但已回到 11-04 水平以下"],
    ["上午 11:30 半日", f"{amm['amt_all_yi']:.1f} 亿", f"占全天 {amm['amt_all_yi']/m['amt_all_yi']*100:.1f}%（半日/全天不可比，仅描述分布）"],
    ["午后增量（全天-半日）", f"{m['amt_all_yi']-amm['amt_all_yi']:.1f} 亿", f"占全天 {(m['amt_all_yi']-amm['amt_all_yi'])/m['amt_all_yi']*100:.1f}%，午后明显缩量"],
])}
<div class="note">昨日同期半日成交额未取到，标「暂未确认」；今日上用同日同股票池，上午与午后增量可直接相减（16563.4 - 11204.4 = 5359.0 亿）。</div></div>
<div class="card"><h2>五、板块结构：高切低，防御一枝独秀</h2>
{table(["行业（前5强）", "家数", "红盘率"], ind_rows[:5])}
{table(["行业（后5弱）", "家数", "红盘率"], ind_rows[5:])}
<p style="font-size:13.5px"><b>主线：</b>银行 88.1%（37/42 上涨）、铁路公路 66.7%、种植业 76.2%、电力 54.1% 是仅有的红盘率过半方向，均为低估值/红利/防御；后 5 弱全部 0% 红盘（专业连锁、焦炭、乘用车、汽车服务、酒店餐饮）。<b>相对上午的变化：</b>银行由 78.6% 升至 88.1%（午后仍在走强），种植业由 85.7% 回落至 76.2%、饲料由 52.9% 回落至 41.2%，电力小幅回升（51.4%→54.1%）；后 5 弱中保险由 0% 修复至 20.0%、房地产服务由 0% 修复至 13.3%，但均仍在低位。</p>
{table(["行业", "家数", "昨全天", "上午 11:30", "今日收盘"], rev_rows)}
<div class="note">行业为东财 f100 二级行业（映射沿用 2026-11-05 缓存，5577 只、覆盖 100%）；仅列成分股 ≥5 只的行业参与排名。上午列为 11:30 半日截面实算，与收盘同为「截面红盘率」，可比。</div></div>
<div class="card"><h2>六、资金面</h2>
{table(["项目", "全天收盘", "上午 11:30", "午后变化"], fund_rows)}
<p style="font-size:13.5px">主力（超大单+大单）全天净流出 <b>524.97 亿</b>，较早盘 431.19 亿再扩大 93.78 亿，<b>午后未反转</b>；超大单 -233.21 亿、大单 -291.77 亿同步走弱，中单 +45.83 亿、小单 +479.15 亿承接。沪 -202.34 亿、深 -322.63 亿，深市流出更深，与其 -2.57% 的跌幅一致。</p>
<div class="note">日频 fflow/daykline（klt=101）为全天累计；上午列为同日 fflow/kline(klt=1) 11:30 累计，同单位可直接相减。板块级资金接口 502、北向停止逐日披露，均标暂未确认，不估算。</div></div>
<div class="card"><h2>七、情绪：跌停扩散，但未成潮</h2>
{table(["项目", "今日全天", "上午 11:30", "昨日全天"], emo_rows)}
<p style="font-size:13.5px">涨停 32 家（首板 21、连板 11、最高 5 板：闽发铝业、浙文影业），一字板仅 2 只；跌停由上午 1 家扩至 <b>15 家</b>，炸板 14 家、炸板率 30.4%，封板质量偏弱。跌停增加主要出现在午后，是今日情绪转冷最直接的证据，但 15 家仍低于「跌停潮」阈值。</p>
<div class="note">涨停/跌停/炸板来自东财 push2ex 池（date=20261106，收盘后为全天终值）；炸板率=炸板÷(封住+炸板)。</div></div>
<div class="card"><h2>八、与上午半日快照的关键差异（口径说明）</h2>
{table(["指标", "上午 11:30（半日）", "全天收盘", "口径与说明"], diff_rows)}
<div class="note">半日与全天在成交额、涨停家数、主力净流入等<b>绝对量</b>上不可直接比较；红盘率、TRIN 为「截面占比」，口径相同但时点不同，只能描述日内节奏（宽度与资金集中度均进一步走弱）。</div></div>
<div class="card"><h2>九、图表</h2><p class="note">下图与 PNG 同源（内嵌 SVG，离线可开）。红=涨、绿=跌；红盘率用琥珀色、TRIN 用蓝色；资金面板浅色为上午、实色为收盘。</p><div class="chart">{svg}</div></div>
<div class="card"><h2>十、下一交易日观察要点（客观变量，不构成买卖建议）</h2><ul>
<li><b>跌停是否继续扩散</b>：15 家为今日最弱环节，观察下一交易日是否升至 20 家以上，或快速回落至个位数。</li>
<li><b>量能</b>：16563.4 亿较昨缩 21.8%，观察是否进一步缩至 1.5 万亿以下；缩量止跌与缩量阴跌含义不同。</li>
<li><b>防御方向能否续强</b>：银行 88.1%、铁路公路 66.7% 是仅存强势；若防御也开始补跌，通常意味着轮动进入末端。</li>
<li><b>成长止跌位置</b>：创业板 2465.23、科创50 1253.20 能否在缺口附近止跌；上证 3649.18 与沪深300 4054.28 的相对强弱决定指数是否再下一台阶。</li>
<li><b>资金结构</b>：主力净流出 524.97 亿、超大单 -233.21 亿，观察是否收窄或转正；小单承接（+479.15 亿）若转为流出，需警惕承接盘松动。</li>
<li><b>连板高度</b>：最高 5 板、连板 11 家、炸板率 30.4%，观察高标是否断板，以及一字板（仅 2 只）能否恢复。</li>
</ul></div>
<div class="card"><h2>十一、口径与数据来源</h2>
{table(["指标", "接口", "取数时间", "说明"], [[t["指标"], t["接口"], t.get("取数时间") or "—",
    (t.get("参数") or "") + ("｜" + str(t.get("样本")) if t.get("样本") else "")] for t in r["trace"]] + [
    ["日频资金流", "东财 fflow/daykline(klt=101)", funds.get("time") or "—", "沪 1.000001 / 深 0.399001，全天累计"],
    ["板块资金", "东财板块资金流", "—", "接口返回 502，暂未确认"],
    ["北向资金", "沪深港通", "—", "自 2024-08 起不再逐日披露净买入，暂未确认"],
])}
<div class="note">红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(上涨家数÷下跌家数)÷(上涨股成交额÷下跌股成交额)，平盘不计入分母；炸板率=炸板÷(封住+炸板)。全部指标脚本实算，缺失项标「暂未确认」，未插值、未估算。本报告以新浪、东方财富、腾讯行情为源，未混用同花顺口径。</div>
<p style="font-size:12px;color:#999;margin-top:10px">本报告仅用于市场观察与信息整理，不构成投资建议。</p></div>
</div></body></html>""", md


def build_md(r, m, p, amm, idx, rh, prev_idx, cur_ind, am_ind, pv_ind, key_names):
    L = []
    A = L.append
    A("# 2026-11-06 A股收盘复盘")
    A("")
    A("> 周五 · 全天收盘（15:00 终值）· 快照 %s（收盘后重新取数）｜ 有效样本 %d 只"
      "（沪深 %d + 北交所 %d，停牌/无成交 %d 只剔除）｜ TRIN 主口径=成交额"
      % (r["snapshot_at"], m["total"], m["hs"], m["bj"], m["suspended"]))
    A("")
    A("## 一、结论")
    A("")
    A("今日是一次**普跌 + 高切低**的风险释放：上证 -1.10%、深成指 -2.57%、创业板指 -3.96%，上涨 **758** 家、"
      "下跌 **4740** 家，红盘率 **13.60%%**（昨 87.37%%），TRIN 成交额口径 **0.657**（昨 2.625），"
      "全A成交 **16563.4 亿**（较昨 -21.8%%）。")
    A("")
    A("节奏上并非「午后修复」：7 大指数全线大幅低开（上证 -2.11%%、创业板 -4.99%%、科创50 -5.05%%），"
      "09:30 即全天最低，上午单边反抽至 10:38-10:39 高点后回落，午后二次走弱、尾盘成长再探底；"
      "上证、沪深300 午后基本走平，深成指、创业板、科创50、中证1000、北证50 较早盘再下探 0.35~0.56pp。")
    A("")
    A("结构上是昨日强势成长链的集中补跌（软件开发 91.7%%→0.8%%、电池 96.3%%→2.8%%、包装印刷 100%%→8.5%%、"
      "专业服务 100%%→9.1%%），资金转向银行（21.4%%→88.1%%）、铁路公路（33.3%%→66.7%%）等防御方向。"
      "资金面主力净流出 **524.97 亿**（午后再流出 93.78 亿）、小单净流入 479.15 亿，呈「机构卖、散户接」；"
      "跌停由上午 1 家扩至 **15 家**，情绪明显转冷但尚未成潮。")
    A("")
    A("## 二、指数与全天分时节奏")
    A("")
    A("| 指数 | 收盘 | 涨跌幅 | 成交额（亿） | 开盘 | 11:30 | 14:00 | 昨日（涨跌幅 / 成交额） |")
    A("|---|---|---|---|---|---|---|---|")
    for x in sorted(idx, key=lambda z: -(z["pct"] if z["pct"] is not None else -99)):
        rr = rh.get(x["name"], {})
        pv = prev_idx.get(x["name"], {})
        A("| %s | %.2f | %+.2f%% | %.1f | %+.2f%% | %+.2f%% | %+.2f%% | %+.2f%% / %.1f |"
          % (x["name"], x["price"] or 0, x["pct"] or 0, x["amount_yi"] or 0,
             rr.get("open", 0), rr.get("am", 0), rr.get("pm14", 0),
             pv.get("pct") or 0, pv.get("amount_yi") or 0))
    A("")
    A("分时节奏：全线低开 2.1%%~5.0%%，09:30 即全天最低；10:38-10:39 反抽至全天高点"
      "（科创50 一度仅 -0.13%%、上证 -0.82%%）；11:30 回落至上证 -1.14%%；午后权重走平、成长二次下探。")
    A("")
    A("上证 7726.3 + 深成 8851.6 = 16577.9 亿，与逐股实算 16563.4 亿差 14.5 亿（0.09%%）。")
    A("")
    A("## 三、市场宽度")
    A("")
    A("| 指标 | 2026-11-06 全天 | 2026-11-05 全天 | 变化 |")
    A("|---|---|---|---|")
    A("| 上涨/下跌/平盘 | %d / %d / %d | %d / %d / %d | 上涨 -4110、下跌 +4115 |"
      % (m["up"], m["down"], m["flat"], p["up"], p["down"], p["flat"]))
    A("| 红盘率 | **%.2f%%** | %.2f%% | -73.77pp |" % (m["red_pct"], p["red_pct"]))
    A("| TRIN（成交额·主） | **%.3f** | %.3f | -1.968 |" % (m["trin_amt"], p["trin_amt"]))
    A("| 涨跌家数比 | %.2f | %.2f | -7.63 |" % (m["ratio"], p["ratio"]))
    A("| 全A成交额 | %.1f 亿 | %.1f 亿 | 缩 4625.4 亿 |" % (m["amt_all_yi"], p["amt_all_yi"]))
    A("")
    A("| 区间 | 家数 | 占比 |")
    A("|---|---|---|")
    for lab, v in zip(["≤-7%", "(-7,-5]", "(-5,-3]", "(-3,0)", "0（平盘）", "(0,3]", "(3,5]", "(5,7]", "≥7%"],
                      m["hist"]):
        A("| %s | %d | %.1f%% |" % (lab, v, v / sum(m["hist"]) * 100))
    A("")
    A("上涨股成交额 3242.8 亿 vs 下跌股 13320.5 亿；TRIN<1 说明上涨股成交额占比（19.6%%）高于家数占比（13.6%%）。")
    A("")
    A("## 四、量能")
    A("")
    A("| 口径 | 数值 | 说明 |")
    A("|---|---|---|")
    A("| 全A全天成交额 | %.1f 亿 | 逐股成交额加总 |" % m["amt_all_yi"])
    A("| 昨日全天（11-05） | %.1f 亿 | 同口径，可直接比较 |" % p["amt_all_yi"])
    A("| 较昨日 | -21.8%%（-4625.4 亿） | 缩量下跌，非放量出逃 |")
    A("| 近 6 日均值 | %.1f 亿 | 10-29～11-05 |" % r["avg6"]["value"])
    A("| 较 6 日均值 | -8.6%% | 已回到 11-04 水平以下 |")
    A("| 上午 11:30 半日 | %.1f 亿 | 占全天 %.1f%%（半日/全天不可比） |"
      % (amm["amt_all_yi"], amm["amt_all_yi"] / m["amt_all_yi"] * 100))
    A("| 午后增量（全天-半日） | %.1f 亿 | 占全天 %.1f%%，午后明显缩量 |"
      % (m["amt_all_yi"] - amm["amt_all_yi"],
         (m["amt_all_yi"] - amm["amt_all_yi"]) / m["amt_all_yi"] * 100))
    A("")
    A("## 五、板块结构：高切低，防御一枝独秀")
    A("")
    A("| 行业（前5强） | 家数 | 红盘率 |")
    A("|---|---|---|")
    for x in r["industry_top5"]:
        A("| %s | %d 只 | %.2f%% |" % (x["name"], x["total"], x["red_pct"]))
    A("")
    A("| 行业（后5弱） | 家数 | 红盘率 |")
    A("|---|---|---|")
    for x in r["industry_bottom5"]:
        A("| %s | %d 只 | %.2f%% |" % (x["name"], x["total"], x["red_pct"]))
    A("")
    A("| 行业 | 家数 | 昨全天 | 上午 11:30 | 今日收盘 |")
    A("|---|---|---|---|---|")
    for n in key_names:
        if n not in cur_ind:
            continue
        A("| %s | %d 只 | %.1f%% | %.1f%% | %.1f%% |"
          % (n, cur_ind[n]["total"], pv_ind.get(n, {}).get("red_pct", 0),
             am_ind.get(n, {}).get("red_pct", 0), cur_ind[n]["red_pct"]))
    A("")
    A("相对上午：银行 78.6%%→88.1%%（午后继续走强）；种植业 85.7%%→76.2%%、饲料 52.9%%→41.2%%回落；"
      "电力 51.4%%→54.1%%小幅回升；后 5 弱中保险 0%%→20.0%%、房地产服务 0%%→13.3%% 略有修复。")
    A("")
    A("## 六、资金面")
    A("")
    A("| 项目 | 全天收盘 | 上午 11:30 | 午后变化 |")
    A("|---|---|---|---|")
    fa, fam = r["funds"]["all"], r["morning"]["funds"]["all"]
    for lab, k in [("两市主力净流入", "main"), ("超大单", "super"), ("大单", "large"),
                   ("中单", "mid"), ("小单", "small")]:
        A("| %s | %+.2f 亿 | %+.2f 亿 | %+.2f 亿 |" % (lab, fa[k], fam[k], fa[k] - fam[k]))
    A("| 沪 / 深 主力 | %+.2f / %+.2f 亿 | %+.2f / %+.2f 亿 | — |"
      % (r["funds"]["sh"]["main"], r["funds"]["sz"]["main"],
         r["morning"]["funds"]["sh"]["main"], r["morning"]["funds"]["sz"]["main"]))
    A("| 板块资金 | 暂未确认 | 暂未确认 | 接口 502，不估算 |")
    A("| 北向资金 | 暂未确认 | 暂未确认 | 停止逐日披露 |")
    A("")
    A("## 七、情绪")
    A("")
    A("| 项目 | 今日全天 | 上午 11:30 | 昨日全天 |")
    A("|---|---|---|---|")
    A("| 涨停 / 跌停 | %d / %d 家 | %d / %d 家 | %d / %d 家 |"
      % (m["zt_tc"], m["dt_tc"], amm["zt_tc"], amm["dt_tc"], p["zt_tc"], p["dt_tc"]))
    A("| 炸板 / 炸板率 | %d 家 / %.1f%% | %d 家 / %.1f%% | 48 家 / 36.4%% |"
      % (m["zb_tc"], m["zb_rate"], amm["zb_tc"], amm["zb_rate"]))
    A("| 连板（≥2 板） | %d 家，最高 %d 板 | %d 家，最高 %d 板 | 21 家，最高 4 板 |"
      % (m["lianban"], m["max_lbc"], amm["lianban"], amm["max_lbc"]))
    A("| 首板 / 一字板 | %d / %d 只 | %d / %d 只 | 63 / 7 只 |"
      % (m["shouban"], m["yizi"], amm["shouban"], amm["yizi"]))
    A("")
    A("## 八、与上午半日快照的关键差异")
    A("")
    A("| 指标 | 上午 11:30（半日） | 全天收盘 | 口径说明 |")
    A("|---|---|---|---|")
    A("| 红盘率 | 16.34%% | 13.60%% | 同口径不同时点，仅作日内节奏参考 |")
    A("| TRIN | 0.739 | 0.657 | 午后上涨方向成交额占比进一步下降 |")
    A("| 全A成交额 | 11204.4 亿 | 16563.4 亿 | 不可比；午后增量 5359.0 亿（32.4%%） |")
    A("| 涨停 / 跌停 | 26 / 1 | 32 / 15 | 午后跌停增加 14 家 |")
    A("| 炸板率 | 29.7%% | 30.4%% | 基本持平 |")
    A("| 主力净流入 | -431.19 亿 | -524.97 亿 | 同单位可加总：午后 -93.78 亿 |")
    A("| 小单净流入 | +401.35 亿 | +479.15 亿 | 午后 +77.80 亿 |")
    A("")
    A("> 半日与全天在成交额、涨停家数、主力净流入等绝对量上不可直接比较；红盘率、TRIN 为截面占比，"
      "口径相同但时点不同，只描述日内节奏。")
    A("")
    A("## 九、图表")
    A("")
    A("![2026-11-06 复盘总览](2026-11-06_复盘总览图.png)")
    A("")
    A("## 十、下一交易日观察要点（客观变量，不构成买卖建议）")
    A("")
    A("- **跌停是否继续扩散**：15 家为今日最弱环节，观察是否升至 20 家以上，或快速回落至个位数。")
    A("- **量能**：16563.4 亿较昨缩 21.8%，观察是否进一步缩至 1.5 万亿以下；缩量止跌与缩量阴跌含义不同。")
    A("- **防御能否续强**：银行 88.1%、铁路公路 66.7% 是仅存强势；防御若开始补跌，常意味轮动进入末端。")
    A("- **成长止跌位置**：创业板 2465.23、科创50 1253.20 能否在缺口附近止跌；上证 3649.18 / 沪深300 4054.28 相对强弱。")
    A("- **资金结构**：主力 -524.97 亿、超大单 -233.21 亿是否收窄；小单 +479.15 亿若转流出，警惕承接松动。")
    A("- **连板高度**：最高 5 板、连板 11 家、炸板率 30.4%、一字板仅 2 只。")
    A("")
    A("## 十一、口径与数据来源")
    A("")
    A("| 指标 | 接口 | 取数时间 | 说明 |")
    A("|---|---|---|---|")
    for t in r["trace"]:
        A("| %s | %s | %s | %s |" % (t["指标"], t["接口"], t.get("取数时间") or "—",
                                     (t.get("参数") or "") + ("｜" + str(t.get("样本")) if t.get("样本") else "")))
    A("| 日频资金流 | 东财 fflow/daykline(klt=101) | %s | 沪/深，全天累计 |" % (r["funds"].get("time") or "—"))
    A("| 板块资金 | 东财板块资金流 | — | 接口 502，暂未确认 |")
    A("| 北向资金 | 沪深港通 | — | 自 2024-08 停止逐日披露，暂未确认 |")
    A("")
    A("红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(上涨家数÷下跌家数)÷(上涨股成交额÷下跌股成交额)，"
      "平盘不计入分母；炸板率=炸板÷(封住+炸板)。全部指标脚本实算，缺失项标「暂未确认」，未插值、未估算。"
      "本报告以新浪、东方财富、腾讯行情为源，未混用同花顺口径。")
    A("")
    A("> 本报告仅用于市场观察与信息整理，不构成投资建议。")
    return "\n".join(L)


def main():
    with open(os.path.join(REPORT_DIR, "_cache", "close_%s.json" % DATE), encoding="utf-8") as f:
        r = json.load(f)
    svgcv = Cv(W, H, "svg")
    draw(svgcv, r)
    pngcv = Cv(W, H, "png")
    draw(pngcv, r)
    png = os.path.join(REPORT_DIR, "%s_复盘总览图.png" % DATE)
    html = os.path.join(REPORT_DIR, "%s_A股复盘.html" % DATE)
    md = os.path.join(REPORT_DIR, "%s_A股复盘.md" % DATE)
    pngcv.save_png(png)
    page, mdtxt = build(r, svgcv.svg())
    with open(html, "w", encoding="utf-8") as f:
        f.write(page)
    with open(md, "w", encoding="utf-8") as f:
        f.write(mdtxt.replace("%%", "%"))
    print(json.dumps({"status": "OK", "png": png, "html": html, "md": md}, ensure_ascii=False))


if __name__ == "__main__":
    main()
