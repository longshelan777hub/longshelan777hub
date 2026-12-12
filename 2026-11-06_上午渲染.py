#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 上午复盘渲染：读取 _cache/morning_2026-11-06.json，生成
  reports/2026-11-06_上午复盘图.png
  reports/2026-11-06_上午复盘.html（自包含，内嵌 SVG）
半日截面（11:30），盘中数值会随收盘变化；半日与昨日全天不可直接比较。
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

W, H = 1440, 1240


def lab_pct(v):
    return "%.2f%%" % v


def draw(cv, r):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    funds = r["funds"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]

    # 标题
    cv.text(44, 16, "2026-11-06 A股上午复盘", 25, INK_H, bold=True)
    cv.rect(360, 18, 292, 24, fill=(253, 240, 224), r=6)
    cv.text(372, 20, "半日截面 · 盘中，数值会随收盘变化", 10.5, (166, 92, 12), bold=True)
    cv.text(44, 50, "截至 11:30 上午收盘 ｜ 快照 %s ｜ 有效样本 %d 只（沪深 %d + 北交所 %d，停牌/无成交 %d 只剔除）"
            % (r["snapshot_at"][11:], m["total"], m["hs"], m["bj"], m["suspended"]), 10.5, MUTED)
    cv.text(44, 72, "由昨日普涨转为普跌　红盘率 %.2f%%　TRIN(额) %.3f　涨停 %d / 跌停 %d　半日成交 %.1f 亿"
            % (m["red_pct"], m["trin_amt"], m["zt_tc"], m["dt_tc"], m["amt_all_yi"]), 11, INK_H)

    # KPI
    cards = [
        ("红盘率（半日）", "%.2f%%" % m["red_pct"], "昨全天 %.2f%%（不可比）" % p["red_pct"], NEU_AMBER),
        ("TRIN（成交额口径·半日）", "%.3f" % m["trin_amt"], "昨全天 %.3f（不可比）" % p["trin_amt"], NEU_BLUE),
        ("上涨 / 下跌（家）", "%d / %d" % (m["up"], m["down"]), "平盘 %d｜家数比 %.2f" % (m["flat"], m["ratio"]), INK_H),
        ("涨停 / 跌停（家）", "%d / %d" % (m["zt_tc"], m["dt_tc"]),
         "连板 %s｜最高 %s 板｜炸板率 %.1f%%" % (m["lianban"], m["max_lbc"], m["zb_rate"]), INK_H),
        ("半日成交额（亿元）", "%.1f" % m["amt_all_yi"], "昨全天 %.1f（半日/全天不可比）" % p["amt_all_yi"], INK_H),
    ]
    cw, gap, cy, ch = 262, 10, 88, 96
    for i, (label, val, sub, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=9)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 14, cy + 12, label, 9.8, MUTED)
        cv.text(x + 14, cy + 34, val, 23, col, bold=True)
        cv.text(x + 14, cy + 72, sub, 8.8, (90, 90, 90))

    # 指数
    px, py, pw, ph = 44, 200, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "指数：创业板指 -3.50% 领跌，上证 -1.14% 相对抗跌", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨 绿=下跌 ｜ 成交额为半日指数口径（腾讯）", 9.5, MUTED)
    x0, y0, bar_w = px + 120, py + 66, 300
    lo, hi = -4.0, 0.5

    def xi(v):
        return x0 + (v - lo) / (hi - lo) * bar_w

    for g in (0, -1, -2, -3, -4):
        cv.line(xi(g), y0 - 4, xi(g), y0 + 7 * 34 - 6, GRID, 1)
        cv.text(xi(g), y0 - 8, "%d%%" % g, 8.5, MUTED, ha="middle", va="bottom")
    cv.text(px + 16, y0 - 10, "指数", 8.5, MUTED)
    cv.text(px + pw - 16, y0 - 10, "成交额（亿）", 8.5, MUTED, ha="right")
    order = sorted(idx, key=lambda x: -(x["pct"] or -99))
    for i, it in enumerate(order):
        y = y0 + i * 34
        v = it["pct"] or 0
        col = UP_RED if v >= 0 else DOWN_GREEN
        cv.line(xi(0), y, xi(0), y + 21, (205, 205, 205), 1)
        if v <= 0:
            cv.rect(xi(v), y, xi(0) - xi(v), 21, fill=col, r=2)
        else:
            cv.rect(xi(0), y, xi(v) - xi(0), 21, fill=col, r=2)
        cv.text(px + 16, y + 3, it["name"], 10.3, INK_H)
        cv.text(xi(v) + (-6 if v <= 0 else 6), y + 3, "%+.2f%%" % v, 10.3, col,
                ha="right" if v <= 0 else "left", bold=True)
        cv.text(px + pw - 16, y + 3, "%.0f" % (it["amount_yi"] or 0), 10, MUTED, ha="right")

    # 分布
    px, py, pw, ph = 712, 200, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "涨跌幅分布：-3~0% 占 65.7%，左尾明显加重", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨区间 绿=下跌区间 灰=平盘 ｜ 有效样本 %d 只" % m["total"], 9.5, MUTED)
    hist = m["hist"]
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
        h = v / ymax * plot_h
        cv.rect(cx - bw_w / 2, y0 + plot_h - h, bw_w, max(h, 1), fill=colors[i], r=2)
        if v >= 300:
            cv.text(cx, y0 + plot_h - h + 4, "%d" % v, 10, (255, 255, 255), ha="middle", bold=True)
        elif v >= 60:
            cv.text(cx, y0 + plot_h - h - 4, "%d" % v, 8, colors[i], ha="middle", va="bottom")
        cv.text(cx, y0 + plot_h + 8, labels[i], 8.5, INK_H, ha="middle")
        cv.text(cx, y0 + plot_h + 21, "%.1f%%" % (v / sum(hist) * 100), 7.8, MUTED, ha="middle")

    # 行业
    px, py, pw, ph = 44, 548, 656, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "行业宽度：防御/低位占优，成长制造补跌", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "东财二级行业 红盘率（%） 括号为家数 ｜ 仅列 ≥5 只行业", 9.5, MUTED)
    rows = top5 + bot5
    y0, bar_x, bar_w = py + 62, px + 112, 360
    rh = (ph - 74) / 10
    for i, it in enumerate(rows):
        y = y0 + i * rh
        col = NEU_AMBER if i < 5 else SLATE
        if i == 5:
            cv.line(px + 16, y - 3, px + pw - 16, y - 3, (228, 228, 228), 1)
            cv.text(px + 16, y + 1, "后5弱", 9, SLATE)
        cv.text(bar_x - 8, y + 5, it["name"][:7], 9.4, INK_H, ha="right", va="middle")
        cv.rect(bar_x, y, bar_w * it["red_pct"] / 100.0, rh - 6, fill=col, r=2)
        cv.text(bar_x + bar_w * it["red_pct"] / 100.0 + 6, y + 4,
                "%.1f%%（%d）" % (it["red_pct"], it["total"]), 8.8, col, va="middle")

    # 宽度与 TRIN 仪表
    px, py, pw, ph = 712, 548, 684, 330
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "市场宽度与 TRIN（半日）", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "灰色刻度为昨日全天参考；半日与全天不可直接比较", 9.5, MUTED)
    bx, by, bwid, bh = px + 24, py + 62, pw - 48, 30
    seg = [(m["up"], UP_RED, "上涨"), (m["flat"], FLAT_GRAY, "平盘"), (m["down"], DOWN_GREEN, "下跌")]
    xx = bx
    for val, col, name in seg:
        w = bwid * val / m["total"]
        cv.rect(xx, by, w, bh, fill=col, r=2)
        if w > 56:
            cv.text(xx + w / 2, by + 8, "%s %d" % (name, val), 9, (255, 255, 255), ha="middle", bold=True)
        xx += w
    cv.text(bx, by + 40, "上涨 %d ｜ 平盘 %d ｜ 下跌 %d（共 %d 只）" % (m["up"], m["flat"], m["down"], m["total"]),
            9.5, INK_H)

    def meter(ty, label, val, vmax, unit, col, ref, ref_txt, fmtv):
        cv.text(bx, ty, label, 11, col, bold=True)
        cv.rect(bx, ty + 24, bwid, 12, fill=(238, 238, 238), r=6)
        cv.rect(bx, ty + 24, max(bwid * val / vmax, 2), 12, fill=col, r=6)
        cv.text(bx + bwid, ty, fmtv(val), 11, col, ha="right", bold=True)
        if ref is not None:
            rx = bx + bwid * ref / vmax
            cv.line(rx, ty + 20, rx, ty + 40, (120, 120, 120), 1.5)
            cv.text(rx, ty + 46, ref_txt, 8.2, (120, 120, 120), ha="middle" if ref < vmax * 0.9 else "right")

    meter(py + 120, "红盘率", m["red_pct"], 100, "%", NEU_AMBER, p["red_pct"],
          "昨全天 %.2f%%" % p["red_pct"], lambda v: "%.2f%%" % v)
    meter(py + 196, "TRIN（成交额口径）", m["trin_amt"], 3.0, "", NEU_BLUE, p["trin_amt"],
          "昨全天 %.3f" % p["trin_amt"], lambda v: "%.3f" % v)
    cv.text(px + 24, py + 272, "TRIN<1：上涨股成交额占比（%.1f%%）高于家数占比（%.1f%%），"
            "资金向少数上涨股集中" % (m["up_amt_yi"] / m["amt_all_yi"] * 100, m["up"] / m["total"] * 100),
            8.8, MUTED)

    # 资金 / 情绪
    px, py, pw, ph = 44, 894, 656, 230
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "资金面（半日，东财分时资金流 11:30 累计）", 13.5, INK_H, bold=True)
    lines = []
    if funds.get("all"):
        a = funds["all"]
        lines = [
            ("两市主力净流出  %.2f 亿" % a["main"], DOWN_GREEN, True),
            ("沪 %.2f 亿 ｜ 深 %.2f 亿" % (funds["sh"]["main"], funds["sz"]["main"]), MUTED, False),
            ("超大单 %.2f 亿 ｜ 大单 %.2f 亿" % (a["super"], a["large"]), INK_H, False),
            ("中单 %+.2f 亿 ｜ 小单 %+.2f 亿" % (a["mid"], a["small"]), INK_H, False),
            ("结构：超大单/大单流出，小单净流入 → 机构卖、散户接", (120, 60, 40), False),
            ("板块资金：暂未确认（接口 502）｜ 北向：暂未确认", MUTED, False),
        ]
    else:
        lines = [("主力资金：暂未确认", MUTED, True)]
    yy = py + 42
    for txt, col, bold in lines:
        cv.text(px + 16, yy, txt, 9.4, col, bold=bold)
        yy += 29

    px, py, pw, ph = 712, 894, 684, 230
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "情绪与结构（半日）", 13.5, INK_H, bold=True)
    lines = [
        ("涨停 %d / 跌停 %d ｜ 炸板 %d，炸板率 %.1f%%" % (m["zt_tc"], m["dt_tc"], m["zb_tc"], m["zb_rate"]), INK_H, True),
        ("连板 %d 家（≥2 板），最高 %d 板；首板 %d；一字板 %d" % (m["lianban"], m["max_lbc"], m["shouban"], m["yizi"]), INK_H, False),
        ("昨日强势今日补跌：光伏 100→26.9%、包装 100→19.1%", (120, 60, 40), False),
        ("专业服务 100→18.2%、风电 100→38.7%、橡胶 100→8.7%", (120, 60, 40), False),
        ("防御承接：银行 21.4→78.6%、铁路公路 33.3→69.7%", (18, 110, 88), False),
        ("种植业 85.7% 连续居前；电力 77.1→51.4%", (18, 110, 88), False),
        ("定性：高位成长补跌、低位防御承接的一日再平衡", INK_H, True),
    ]
    yy = py + 42
    for txt, col, bold in lines:
        cv.text(px + 16, yy, txt, 9.3, col, bold=bold)
        yy += 27

    # 脚注
    note = [
        "口径：红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母；"
        "分布为半开区间。",
        "截面：11:30 上午收盘，快照 %s；盘中/半日数值会随收盘变化，不代表全天。"
        % r["snapshot_at"][11:],
        "不可比：半日与昨日全天（家数、红盘率、TRIN、成交额、涨停）口径不同，文中仅列参考，不作增减判断。",
        "数据：新浪全A快照｜东财涨停/跌停/炸板池（date=20261106）｜东财 f100 行业映射（沿用 11-05 缓存）｜"
        "腾讯指数｜东财分时资金流（11:30）。板块资金 502、北向停止逐日披露，均标暂未确认。",
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(note):
        cv.text(44, 1154 + i * 16, s, 8.8, (128, 128, 128))


def table(head, rows):
    return ("<table><thead><tr>" + "".join("<th>%s</th>" % h for h in head) +
            "</tr></thead><tbody>" +
            "".join("<tr>" + "".join("<td>%s</td>" % c for c in row) + "</tr>" for row in rows) +
            "</tbody></table>")


def build(r, svg):
    m, p, idx = r["metrics"], r["prev"], r["indices"]
    funds = r["funds"]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]
    idx_rows = [[x["name"], "%.2f" % (x["price"] or 0),
                 "<span class='%s'>%+.2f%%</span>" % ("up" if (x["pct"] or 0) >= 0 else "down", x["pct"] or 0),
                 "%.1f" % (x["amount_yi"] or 0)] for x in sorted(idx, key=lambda z: -(z["pct"] or -99))]
    prev_idx = {x["name"]: x for x in r["prev_indices"]}
    idx_pct = ["%+.2f%% <span class='muted'>（昨全天 %+.2f%%，不可比）</span>"
               % (x["pct"] or 0, prev_idx.get(x["name"], {}).get("pct") or 0) for x in idx]
    idx_amt = ["%.1f <span class='muted'>（昨全天 %.1f，不可比）</span>" % (x["amount_yi"] or 0, prev_idx.get(x["name"], {}).get("amount_yi") or 0) for x in idx]
    idx_rows2 = [[idx[i]["name"], idx_pct[i], idx_amt[i]]
                 for i in sorted(range(len(idx)), key=lambda i: -(idx[i]["pct"] or -99))]

    hist_rows = [[lab, "%d" % v, "%.1f%%" % (v / sum(m["hist"]) * 100)] for lab, v in
                 zip(["≤-7%", "(-7,-5]", "(-5,-3]", "(-3,0)", "0（平盘）", "(0,3]", "(3,5]", "(5,7]", "≥7%"], m["hist"])]
    ind_rows = [[x["name"], "%d 只" % x["total"], "%.2f%%" % x["red_pct"]] for x in top5 + bot5]
    fund_rows = [
        ["两市主力净流入", "<span class='down'>%+.2f 亿</span>" % funds["all"]["main"], "东财分时资金流（沪+深，11:30 累计）"],
        ["沪 / 深 主力", "%+.2f 亿 / %+.2f 亿" % (funds["sh"]["main"], funds["sz"]["main"]), "覆盖各自市场全部股票"],
        ["超大单 / 大单", "%+.2f 亿 / %+.2f 亿" % (funds["all"]["super"], funds["all"]["large"]), "主力=超大单+大单"],
        ["中单 / 小单", "%+.2f 亿 / %+.2f 亿" % (funds["all"]["mid"], funds["all"]["small"]), "小单净流入，散户承接特征"],
        ["板块资金", "暂未确认", "东财板块资金流接口 502，不估算"],
        ["北向资金", "暂未确认", "沪深港通自 2024-08 起不再逐日披露净买入"],
    ]
    note = ("<div class='warn'>半日截面 · 盘中（11:30），快照 %s；数值会随收盘变化。"
            "所有“昨日”列均为 2026-11-05 <b>全天</b>口径，与今日半日<b>不可直接比较</b>。</div>"
            % r["snapshot_at"][11:])
    concl = ("上午盘面由昨日的普涨转为<b>普跌</b>：上证 -1.14%、深成指 -2.22%、创业板指 -3.50%，"
             "上涨 911 家、下跌 4548 家，红盘率 <b style='color:#d98a24'>16.34%</b>，TRIN 成交额口径 "
             "<b style='color:#2b6cb0'>0.739</b>，半日成交 11204.4 亿。结构上出现<b>一日风格再平衡</b>："
             "昨日 100% 红盘的光伏设备降至 26.9%、包装印刷 19.1%、专业服务 18.2%、橡胶 8.7%，"
             "而昨日弱势的银行升至 78.6%、铁路公路 69.7%，种植业维持 85.7%。"
             "资金面两市主力净流出 <b>431.19 亿</b>、小单净流入 401.35 亿，呈“机构卖、散户接”；"
             "TRIN 0.739&lt;1 说明上涨股成交额占比（21.3%）高于家数占比（16.3%），资金向少数防御性上涨股集中。"
             "涨停 26 家、跌停 1 家、最高 5 板、炸板率 29.7%，情绪快速降温但未见跌停潮。")
    reason = ("<p>昨日强势的成长制造链条今天集体补跌，是宽度骤降的主因：光伏设备从 100% 红盘降至 26.9%，"
              "包装印刷 19.1%，专业服务 18.2%，半导体仅 9.0%。指数上创业板指 -3.50% 明显弱于上证 -1.14%，"
              "说明杀跌集中在高弹性成长而非全市场系统性抛售。与此同时，资金并未离场而是转向低位防御："
              "银行 78.6%、铁路公路 69.7%、种植业 85.7%、电力 51.4%，呈典型“高切低”。"
              "从资金结构看，主力净流出 431.19 亿而小单净流入 401.35 亿，说明大单在兑现、散户在承接；"
              "但 TRIN 0.739 表明上涨方向仍获得高于其家数占比的成交额，防御性上涨有真实资金支撑，"
              "并非单纯情绪脉冲。</p>")

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-06 A股上午复盘</title>
<style>
:root{{--red:#d0342c;--green:#1ba784;--amber:#d98a24;--blue:#2b6cb0;--ink:#222;--muted:#6b7280}}
body{{margin:0;background:#f4f2ee;color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.75}}
.wrap{{max-width:1120px;margin:0 auto;padding:26px 20px 56px}}
.card{{background:#fff;border-radius:14px;padding:20px 24px;margin:15px 0;box-shadow:0 2px 10px rgba(0,0,0,.05)}}
h1{{font-size:25px;margin:4px 0}}
h1 .tag{{font-size:11px;background:#fdf0e0;color:#a65c0c;padding:2px 9px;border-radius:99px;vertical-align:middle;margin-left:8px}}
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
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:21px}}}}
</style></head><body><div class="wrap">
<h1>2026-11-06 A股上午复盘<span class="tag">半日截面 · 盘中</span></h1>
<p class="sub">截至 11:30 上午收盘 · 快照 {r['snapshot_at']} · 有效样本 {m['total']} 只（沪深 {m['hs']} + 北交所 {m['bj']}，停牌/无成交 {m['suspended']} 只剔除）</p>
{note}
<div class="card"><h2>一、结论</h2><div class="concl">{concl}</div>{reason}</div>
<div class="kpis">
<div class="k a"><div class="lb">红盘率（半日）</div><div class="vl" style="color:#d98a24">{m['red_pct']:.2f}%</div><div class="sb">昨全天 {p['red_pct']:.2f}%（不可比）</div></div>
<div class="k b"><div class="lb">TRIN 成交额口径</div><div class="vl" style="color:#2b6cb0">{m['trin_amt']:.3f}</div><div class="sb">昨全天 {p['trin_amt']:.3f}（不可比）</div></div>
<div class="k"><div class="lb">上涨 / 下跌</div><div class="vl">{m['up']} / {m['down']}</div><div class="sb">平盘 {m['flat']}｜家数比 {m['ratio']:.2f}</div></div>
<div class="k r"><div class="lb">涨停 / 跌停</div><div class="vl">{m['zt_tc']} / {m['dt_tc']}</div><div class="sb">连板 {m['lianban']}｜最高 {m['max_lbc']} 板｜炸板率 {m['zb_rate']:.1f}%</div></div>
<div class="k"><div class="lb">半日成交额</div><div class="vl">{m['amt_all_yi']:.1f}</div><div class="sb">亿元｜昨全天 {p['amt_all_yi']:.1f}（不可比）</div></div>
</div>
<div class="card"><h2>二、指数（半日）</h2>
{table(["指数", "半日涨跌幅", "半日成交额（亿）"], idx_rows2)}
<div class="note">涨跌幅为 11:30 半日截面；成交额为腾讯指数口径（盘中累计）。昨日全天涨跌幅仅作参考，半日与全天不可比。</div></div>
<div class="card"><h2>三、市场宽度</h2>
{table(["指标", "2026-11-06 半日", "2026-11-05 全天（不可比）", "说明"], [
    ["上涨 / 下跌 / 平盘", f"{m['up']} / {m['down']} / {m['flat']}", f"{p['up']} / {p['down']} / {p['flat']}", "口径不同，不作增减判断"],
    ["红盘率", f"<span class='amber'>{m['red_pct']:.2f}%</span>", f"{p['red_pct']:.2f}%", "上涨÷(上涨+下跌+平盘)"],
    ["TRIN（成交额·主）", f"<span class='blue'>{m['trin_amt']:.3f}</span>", f"{p['trin_amt']:.3f}", "半日 vs 全天不可比"],
    ["涨跌家数比", f"{m['ratio']:.2f}", f"{p['ratio']:.2f}", "上涨家数÷下跌家数"],
    ["涨停 / 跌停", f"{m['zt_tc']} / {m['dt_tc']}", f"{p['zt_tc']} / {p['dt_tc']}", "半日累计 vs 全天"],
    ["半日成交额", f"{m['amt_all_yi']:.1f} 亿", f"{p['amt_all_yi']:.1f} 亿", "半日/全天口径不同"],
])}
<p style="font-size:13px;color:#555">分布严重左偏：-3~0% 区间 3662 家（65.7%），-5~-3% 653 家，≤-7% 63 家；上涨区间仅 911 家。</p>
{table(["区间", "家数", "占比"], hist_rows)}
</div>
<div class="card"><h2>四、量能</h2><p style="font-size:13.5px">全A半日成交额 <b>{m['amt_all_yi']:.1f} 亿</b>，相当于昨日全天 {p['amt_all_yi']:.1f} 亿的 <b>{m['amt_all_yi']/p['amt_all_yi']*100:.1f}%</b>。但这是<b>半日 vs 全天</b>口径，<b>不可直接比较</b>，不能据此判断放量或缩量；昨日同期半日成交额未取到，标「暂未确认」。绝对水平看，半日已过万亿，交投仍属活跃。</p></div>
<div class="card"><h2>五、涨停 / 情绪</h2>
{table(["项目", "半日", "昨日全天（不可比）", "口径"], [
    ["涨停", f"{m['zt_tc']} 家", f"{p['zt_tc']} 家", "东财涨停池（含 ST，ST 涨停 %d 只）" % m['st']],
    ["跌停", f"{m['dt_tc']} 家", f"{p['dt_tc']} 家", "东财跌停池"],
    ["炸板 / 炸板率", f"{m['zb_tc']} 家 / {m['zb_rate']:.1f}%", "48 家 / 36.4%", "炸板÷(封住+炸板)"],
    ["连板（≥2 板）", f"{m['lianban']} 家，最高 {m['max_lbc']} 板", "21 家，最高 4 板", "首板 %d 家；一字板 %d 只" % (m['shouban'], m['yizi'])],
])}
<div class="note">半日涨停家数与昨日全天不可比；情绪温度更多看炸板率、连板高度与跌停数量，今日跌停仅 1 家，未见跌停潮。</div></div>
<div class="card"><h2>六、板块结构</h2>
{table(["行业", "家数", "红盘率"], ind_rows)}
<p style="font-size:13.5px"><b>强：</b>种植业 85.7%、银行 78.6%、铁路公路 69.7%、饲料 52.9%、电力 51.4%，均为低位/防御/红利方向。
<b>弱：</b>保险、焦炭、乘用车、酒店餐饮、房地产服务均 0% 红盘；昨日领涨的光伏设备 26.9%、包装印刷 19.1%、专业服务 18.2%、橡胶 8.7% 集体补跌。
主线是<b>高切低</b>：资金从高弹性成长撤出，转向低位防御，未见全面避险。</p>
<div class="note">行业为东财 f100 二级行业（映射沿用 2026-11-05 16:19 缓存，5577 只、覆盖 100%）；仅列成分股 ≥5 只的行业参与排名。</div></div>
<div class="card"><h2>七、资金面（半日）</h2>
{table(["项目", "数值", "来源 / 备注"], fund_rows)}
<div class="note">主力=超大单+大单；分时资金流为 11:30 累计值。日频资金流接口盘中返回空值，故未使用；板块级资金未取到，不做推断。</div></div>
<div class="card"><h2>八、图表</h2><p class="note">下图与 PNG 同源（内嵌 SVG，离线可开）。红=涨、绿=跌；红盘率用琥珀色、TRIN 用蓝色。</p><div class="chart">{svg}</div></div>
<div class="card"><h2>九、午后与收盘需盯的变量（不构成买卖建议）</h2><ul>
<li>宽度能否止跌：上涨家数 911、红盘率 16.34%，观察午后是否回到 30% 以上，或继续向 10% 收敛。</li>
<li>创业板指 -3.50% 的补跌是否扩散到权重：上证 3648 一线与沪深300 的相對强弱是关键。</li>
<li>主力净流出 431.19 亿是否收窄、小单净流入能否延续，判断是“机构兑现”还是“趋势转向”。</li>
<li>昨日强势方向（光伏、包装印刷、专业服务）能否止跌，决定这是一日再平衡还是风格切换。</li>
<li>涨停 26 家、炸板率 29.7%、最高 5 板：观察午后炸板与跌停是否扩散。</li>
<li>半日成交 11204.4 亿，全天量能需等收盘确认；半日与全天不可比，不做外推。</li>
</ul></div>
<div class="card"><h2>十、口径与数据来源</h2>
{table(["指标", "接口", "取数时间", "说明"], [[t["指标"], t["接口"], t.get("取数时间") or "—", (t.get("参数") or "") + ("｜" + str(t.get("样本")) if t.get("样本") else "")] for t in r["trace"]] + [["分时资金流", "东财 fflow/kline(klt=1)", funds.get("time") or "—", "沪/深 11:30 累计"]])}
<div class="note">红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(上涨家数÷下跌家数)÷(上涨股成交额÷下跌股成交额)，平盘不计入分母。全部指标脚本实算，缺失项标「暂未确认」，未插值、未估算。</div>
<p style="font-size:12px;color:#999;margin-top:10px">本报告仅用于市场观察与信息整理，不构成投资建议。</p></div>
</div></body></html>"""


def main():
    with open(os.path.join(REPORT_DIR, "_cache", "morning_%s.json" % DATE), encoding="utf-8") as f:
        r = json.load(f)
    svgcv = Cv(W, H, "svg")
    draw(svgcv, r)
    pngcv = Cv(W, H, "png")
    draw(pngcv, r)
    png = os.path.join(REPORT_DIR, "%s_上午复盘图.png" % DATE)
    html = os.path.join(REPORT_DIR, "%s_上午复盘.html" % DATE)
    pngcv.save_png(png)
    with open(html, "w", encoding="utf-8") as f:
        f.write(build(r, svgcv.svg()))
    print(json.dumps({"status": "OK", "png": png, "html": html}, ensure_ascii=False))


if __name__ == "__main__":
    main()
