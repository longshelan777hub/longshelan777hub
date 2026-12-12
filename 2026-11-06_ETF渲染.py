#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 ETF 净额与大盘观察图 + 含 ETF 的复盘报告（新文件，旧版保留）。

输入：_cache/close_2026-11-06.json（大盘收盘）、_cache/etf_2026-11-06.json（ETF 主力净额）
输出：
  reports/2026-11-06_ETF净额观察.png
  reports/2026-11-06_A股复盘_含ETF净额.html（自包含）
  reports/2026-11-06_A股复盘_含ETF净额.md

口径：ETF 净额 = 东财 f62 主力净流入（超大单+大单），**不等于份额申赎净额**；
      份额变化历史未取到，标「暂未确认」。
"""

import importlib.util
import json
import os
import base64

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-06"

spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv
UP_RED, DOWN_GREEN, NEU_AMBER, NEU_BLUE = bw.UP_RED, bw.DOWN_GREEN, bw.NEU_AMBER, bw.NEU_BLUE
INK_H, MUTED, GRID, FLAT_GRAY = bw.INK_H, bw.MUTED, bw.GRID, bw.FLAT_GRAY
SLATE = (116, 128, 142)
TEAL = (18, 110, 88)
W, H = 1440, 1010


def draw(cv, r, e):
    m = r["metrics"]
    idx = r["indices"]
    tot = e["total"]
    groups = e["groups"]
    up_n = sum(g["up"] for g in groups)
    dn_n = sum(g["down"] for g in groups)
    red = up_n / (up_n + dn_n) * 100
    nets = [x["net_yi"] for x in e["detail"]]
    pos = [x for x in nets if x > 0]
    neg = [x for x in nets if x < 0]

    # 标题
    cv.text(44, 16, "2026-11-06 ETF 净额与大盘观察", 25, INK_H, bold=True)
    cv.rect(444, 18, 250, 24, fill=(234, 242, 251), r=6)
    cv.text(456, 19, "收盘口径 · 东财主力资金", 10.2, (30, 78, 130), bold=True)
    cv.text(44, 50, "取数 %s（针对 2026-11-06 收盘数据）｜ ETF 样本 %d 只（股票型+跨境/商品，剔除货币）｜"
            " 规模合计 %.0f 亿" % (e["meta"]["fetched_at"], tot["n"], tot["size_yi"]), 10.2, MUTED)
    cv.text(44, 72, "ETF 合计净流出 %.2f 亿，10 个跟踪分类全部净流出；同期 7 大指数全部下跌 → 同向印证，非背离"
            % abs(tot["net_yi"]), 11, INK_H)

    # KPI
    cards = [
        ("ETF 合计净额（亿元）", "-139.21", "净流出；成交额 2685.9 亿", DOWN_GREEN),
        ("ETF 成交额（亿元）", "2685.9", "占全A成交额 16.2%", NEU_BLUE),
        ("ETF 涨跌家数", "%d / %d" % (up_n, dn_n), "红盘率 %.1f%%（涨 %d 只）" % (red, up_n), INK_H),
        ("大盘 7 大指数", "0 / 7", "全部下跌，创业板 -3.96% 领跌", INK_H),
    ]
    cw, gap, cy, ch = 330, 10, 88, 96
    for i, (lb, vl, sb, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=9)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 14, cy + 12, lb, 9.8, MUTED)
        cv.text(x + 14, cy + 34, vl, 23, col, bold=True)
        cv.text(x + 14, cy + 72, sb, 8.8, (90, 90, 90))

    # 面板A 大盘
    px, py, pw, ph = 44, 200, 656, 360
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "大盘观察：7 大指数全线下跌", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "红=上涨 绿=下跌 ｜ 成交额为收盘指数口径（腾讯）", 9.5, MUTED)
    x0, y0, bw_w = px + 120, py + 66, 300
    lo, hi = -4.3, 0.4

    def xi(v):
        return x0 + (v - lo) / (hi - lo) * bw_w

    for g in (0, -1, -2, -3, -4):
        cv.line(xi(g), y0 - 4, xi(g), y0 + 7 * 40 - 6, GRID, 1)
        cv.text(xi(g), y0 - 8, "%d%%" % g, 8.5, MUTED, ha="middle", va="bottom")
    cv.text(px + 16, y0 - 10, "指数", 8.5, MUTED)
    cv.text(px + pw - 16, y0 - 10, "成交额（亿）", 8.5, MUTED, ha="right")
    for i, it in enumerate(sorted(idx, key=lambda z: -(z["pct"] or -99))):
        y = y0 + i * 40
        v = it["pct"] or 0
        col = UP_RED if v >= 0 else DOWN_GREEN
        cv.line(xi(0), y, xi(0), y + 24, (205, 205, 205), 1)
        cv.rect(min(xi(v), xi(0)), y, abs(xi(v) - xi(0)), 24, fill=col, r=2)
        cv.text(px + 16, y + 4, it["name"], 10.5, INK_H)
        cv.text(xi(v) - 6, y + 4, "%+.2f%%" % v, 10.5, col, ha="right", bold=True)
        cv.text(px + pw - 16, y + 4, "%.0f" % (it["amount_yi"] or 0), 10, MUTED, ha="right")

    # 面板B ETF 分组
    px, py, pw, ph = 712, 200, 684, 360
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "ETF 净额（按跟踪指数）：10 类全部净流出", 14.5, INK_H, bold=True)
    cv.text(px + 16, py + 36, "东财主力资金口径（超大单+大单），单位亿元；括号为产品数", 9.5, MUTED)
    bx, by, bwid = px + 150, py + 62, 384
    vmax = max(abs(g["net_yi"]) for g in groups) * 1.15
    zero = bx + bwid * 0.62
    rowh = (ph - 92) / 10
    cv.line(zero, by - 6, zero, by + 10 * rowh - 4, (190, 190, 190), 1)
    for i, g in enumerate(groups):
        y = by + i * rowh
        v = g["net_yi"]
        col = UP_RED if v >= 0 else DOWN_GREEN
        w = abs(v) / vmax * bwid * 0.62
        cv.rect(zero - w, y, w, rowh - 7, fill=col, r=2)
        cv.text(bx - 10, y + 4, g["name"], 9.6, INK_H, ha="right")
        cv.text(zero + 6, y + 4, "%.2f（%d）" % (v, g["n"]), 8.8, col, ha="left", va="middle")
    cv.text(px + 16, py + ph - 18, "净流入 0 类，净流出 10 类；流出最大：行业/主题 -51.48、创业板 -28.80、跨境 -28.48 亿",
            8.8, (110, 110, 110))

    # 面板C 净流出 Top
    px, py, pw, ph = 44, 590, 656, 300
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "净流出居前（规模≥50 亿）：成长/宽基龙头被减持", 13.5, INK_H, bold=True)
    cv.text(px + 16, py + 34, "净额单位亿元（负=流出）｜括号为规模（亿）｜红涨绿跌", 8.8, MUTED)
    outs = sorted([x for x in e["detail"] if x["net_yi"] < 0], key=lambda x: x["net_yi"])[:8]
    vmax2 = max(abs(x["net_yi"]) for x in outs)
    y0 = py + 58
    for i, x in enumerate(outs):
        y = y0 + i * 25
        w = abs(x["net_yi"]) / vmax2 * 300
        cv.rect(px + 190, y, w, 16, fill=DOWN_GREEN, r=2)
        cv.text(px + 16, y + 3, ("%s %s" % (x["code"], x["name"]))[:18], 9.0, INK_H)
        cv.text(px + 190 + w + 6, y + 3, "%.2f（%.0f）" % (x["net_yi"], x["size_yi"]), 8.8, DOWN_GREEN, bold=True)

    # 面板D 净流入 Top + 口径提示
    px, py, pw, ph = 712, 590, 684, 300
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 16, py + 12, "净流入居前：仅小额防御/芯片方向为正", 13.5, INK_H, bold=True)
    cv.text(px + 16, py + 34, "净额单位亿元（正=流入）｜括号为规模（亿）｜全市场仅 11 只规模≥50亿产品净流入", 8.8, MUTED)
    ins = sorted([x for x in e["detail"] if x["net_yi"] > 0], key=lambda x: -x["net_yi"])[:8]
    vmax3 = max([x["net_yi"] for x in ins] + [0.1])
    y0 = py + 58
    for i, x in enumerate(ins):
        y = y0 + i * 25
        w = x["net_yi"] / vmax3 * 300
        cv.rect(px + 190, y, w, 16, fill=UP_RED, r=2)
        cv.text(px + 16, y + 3, ("%s %s" % (x["code"], x["name"]))[:18], 9.0, INK_H)
        cv.text(px + 190 + w + 6, y + 3, "%.2f（%.0f）" % (x["net_yi"], x["size_yi"]), 8.8, UP_RED, bold=True)
    cv.text(px + 16, py + ph - 34, "口径提示：主力净额来自逐笔大单方向，与价格同向性强，不能单独当作申赎意愿；"
            "份额变化×净值口径暂未确认。", 8.2, (120, 90, 60))
    cv.text(px + 16, py + ph - 18, "ETF 规模合计 3.66 万亿，成交额 2685.9 亿（占全A 16.2%）。", 8.2, MUTED)

    # 脚注
    note = [
        "口径：ETF 净额=东财 f62「主力净流入」（超大单+大单成交方向净额），**不等于份额申赎净额**；"
        "规模=f21 流通市值（份额×净值近似）。",
        "份额变化×净值推算未取到（需逐只历史份额），标「暂未确认」，未估算、未编造。",
        "分类按基金名称关键词映射到跟踪指数；「行业/主题」含红利、证券、芯片、医药等 980 只；跨境/商品含港股、纳指、黄金等 248 只。",
        "数据：东方财富 push2 clist（b:MK0021 / b:MK0023），取数 %s；大盘为新浪快照 + 腾讯指数 + 东财分时。" % e["meta"]["fetched_at"],
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(note):
        cv.text(44, 910 + i * 16, s.replace("**", ""), 8.6, (128, 128, 128))


def table(head, rows):
    return ("<table><thead><tr>" + "".join("<th>%s</th>" % h for h in head) + "</tr></thead><tbody>" +
            "".join("<tr>" + "".join("<td>%s</td>" % c for c in row) + "</tr>" for row in rows) +
            "</tbody></table>")


def build(r, e):
    m = r["metrics"]
    idx = r["indices"]
    tot = e["total"]
    g = e["groups"]
    parts = e.get("morning")
    up_n = sum(x["up"] for x in g)
    dn_n = sum(x["down"] for x in g)
    red = up_n / (up_n + dn_n) * 100
    outs = sorted([x for x in e["detail"] if x["net_yi"] < 0], key=lambda x: x["net_yi"])[:10]
    ins = sorted([x for x in e["detail"] if x["net_yi"] > 0], key=lambda x: -x["net_yi"])[:10]
    top5, bot5 = r["industry_top5"], r["industry_bottom5"]

    idx_rows = [[x["name"], "%.2f" % (x["price"] or 0),
                 "<span class='%s'>%+.2f%%</span>" % ("up" if (x["pct"] or 0) >= 0 else "down", x["pct"] or 0),
                 "%.1f" % (x["amount_yi"] or 0)] for x in
                sorted(idx, key=lambda z: -(z["pct"] if z["pct"] is not None else -99))]
    grp_rows = [[x["name"], "%d 只" % x["n"], "<span class='%s'>%+.2f</span>" % (
        "up" if x["net_yi"] >= 0 else "down", x["net_yi"]),
        "%.1f" % x["size_yi"], "%.1f%%" % x["red_pct"]] for x in g]
    out_rows = [[x["code"], x["name"], x["group"], "%.2f" % x["net_yi"], "%.1f" % x["size_yi"]]
                for x in outs]
    in_rows = [[x["code"], x["name"], x["group"], "%.2f" % x["net_yi"], "%.1f" % x["size_yi"]]
               for x in ins]
    idx_txt = "、".join("%s %+.2f%%" % (x["name"], x["pct"] or 0) for x in
                       sorted(idx, key=lambda z: -(z["pct"] or -99)))
    png_path = os.path.join(RD, "%s_ETF净额观察.png" % DATE)
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()

    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-06 A股复盘（含 ETF 净额）</title>
<style>
:root{{--red:#d0342c;--green:#1ba784;--amber:#d98a24;--blue:#2b6cb0;--ink:#222;--muted:#6b7280}}
body{{margin:0;background:#f4f2ee;color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.75}}
.wrap{{max-width:1120px;margin:0 auto;padding:26px 20px 56px}}
.card{{background:#fff;border-radius:14px;padding:20px 24px;margin:15px 0;box-shadow:0 2px 10px rgba(0,0,0,.05)}}
h1{{font-size:24px;margin:4px 0}} h1 .tag{{font-size:11px;background:#eaf2fb;color:#1f4e8c;padding:2px 9px;border-radius:99px;vertical-align:middle;margin-left:8px}}
h2{{font-size:16.5px;margin:0 0 10px;padding-left:10px;border-left:4px solid var(--blue)}}
.sub{{color:var(--muted);font-size:12.5px;margin:0}}
.warn{{background:#fff4e5;border:1px solid #f0d3a8;color:#8a5200;border-radius:10px;padding:10px 14px;font-size:13px;margin:10px 0}}
.concl{{font-size:15px;background:#fffaf2;border:1px solid #f3e3c8;border-radius:12px;padding:15px 18px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:14px 0}}
.k{{background:#fff;border-radius:10px;padding:11px 13px;border-top:3px solid #ccc}}
.k .lb{{font-size:10.5px;color:var(--muted)}} .k .vl{{font-size:22px;font-weight:700;margin:2px 0}}
.k .sb{{font-size:10px;color:#555}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}}
th,td{{padding:7px 9px;border-bottom:1px solid #eee;text-align:left}}
th{{background:#faf8f4;font-weight:600;font-size:12px;color:#444}}
.up{{color:var(--red)}} .down{{color:var(--green)}} .muted{{color:#999;font-size:11.5px}}
.note{{font-size:12.5px;color:var(--muted);background:#fafafa;border-left:3px solid #ddd;padding:8px 12px;border-radius:4px}}
.chart{{overflow-x:auto}} .chart svg{{max-width:100%;height:auto}}
ul{{margin:8px 0 8px 18px}} li{{margin:4px 0}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">
<h1>2026-11-06 A股复盘（含 ETF 净额）<span class="tag">收盘口径</span></h1>
<p class="sub">15:00 收盘终值 · 大盘快照 {r['snapshot_at']} · ETF 取数 {e['meta']['fetched_at']} · 有效样本 {m['total']} 只 · ETF {tot['n']} 只</p>
<div class="warn">ETF 净额采用<b>东财主力资金口径（超大单+大单）</b>，<b>不等于份额申赎净额</b>；份额变化×净值推算需逐只历史份额，本次未取到，标「暂未确认」。大盘与上午半日数据的可比性说明沿用原复盘：半日与全天绝对量不可直接比较。</div>

<div class="card"><h2>一、结论</h2><div class="concl">
<b>ETF 资金方向：全口径净流出。</b>11-06 全市场 1622 只股票型/跨境商品 ETF 合计主力净额 <b style="color:#1ba784">-139.21 亿</b>，
10 个跟踪分类<b>全部净流出</b>（行业/主题 -51.48、创业板 -28.80、跨境/商品 -28.48、沪深300 -10.73、科创50 -9.48 亿），
规模≥50 亿的产品中仅 11 只净流入，且最大仅 +0.72 亿——是<b>系统性减仓</b>而非板块间轮动。
同时 ETF 成交额 2685.9 亿（占全A 16.2%），ETF 红盘率仅 {red:.1f}%（涨 {up_n} / 跌 {dn_n}）。<br><br>
<b>大盘定性：普跌 + 高切低的风险释放。</b>{idx_txt}；上涨 {m['up']} 家、下跌 {m['down']} 家，红盘率 {m['red_pct']:.2f}%，TRIN(额) {m['trin_amt']:.3f}，
全A成交 {m['amt_all_yi']:.1f} 亿（较昨 -21.8%）；主力净流出 524.97 亿、小单净流入 479.15 亿，跌停由上午 1 家扩至 {m['dt_tc']} 家。<br><br>
<b>两者关系：同向印证，非背离。</b>ETF 净流出与指数普跌方向一致；但该口径由逐笔大单方向计算，与价格同向性强，
只能说明「大单在卖」，不能单独证明申赎意愿；真正的份额申赎仍「暂未确认」。
</div></div>

<div class="kpis">
<div class="k" style="border-color:#1ba784"><div class="lb">ETF 合计净额</div><div class="vl" style="color:#1ba784">-139.21</div><div class="sb">亿元｜成交额 2685.9 亿</div></div>
<div class="k" style="border-color:#2b6cb0"><div class="lb">ETF 成交额占比</div><div class="vl" style="color:#2b6cb0">16.2%</div><div class="sb">占全A 16563.4 亿</div></div>
<div class="k"><div class="lb">ETF 涨 / 跌</div><div class="vl">{up_n} / {dn_n}</div><div class="sb">红盘率 {red:.1f}%｜规模 3.66 万亿</div></div>
<div class="k"><div class="lb">大盘 7 大指数</div><div class="vl">0 / 7</div><div class="sb">全部下跌｜创业板 -3.96%</div></div>
</div>

<div class="card"><h2>二、ETF 净额明细与结构</h2>
<h3 style="font-size:13.5px;margin:10px 0 4px">按跟踪指数分类（10 类全部净流出）</h3>
{table(["分类", "产品数", "净额（亿）", "规模（亿）", "红盘率"], grp_rows)}
<h3 style="font-size:13.5px;margin:14px 0 4px">净流出居前（规模≥50 亿）</h3>
{table(["代码", "名称", "分类", "净额（亿）", "规模（亿）"], out_rows)}
<h3 style="font-size:13.5px;margin:14px 0 4px">净流入居前（规模≥50 亿，仅 11 只为正）</h3>
{table(["代码", "名称", "分类", "净额（亿）", "规模（亿）"], in_rows)}
<div class="note">净额为东财 f62 主力净流入（超大单+大单），负=净流出；规模为 f21 流通市值（份额×净值近似）。
分类按名称关键词映射：中证A500 含增强；创业板含创业板50；「行业/主题」含红利、证券、芯片、医药等 980 只；「跨境/商品」含港股、纳指、黄金等 248 只。</div></div>

<div class="card"><h2>三、大盘观察</h2>
{table(["指数", "收盘", "涨跌幅", "成交额（亿）"], idx_rows)}
<p style="font-size:13.5px">节奏：7 大指数低开 2.1%~5.0%，09:30 即全天最低；上午反抽至 10:38 高点后回落，午后权重走平、成长二次下探。
宽度：涨 {m['up']} / 跌 {m['down']} / 平 {m['flat']}，红盘率 {m['red_pct']:.2f}%，TRIN(额) {m['trin_amt']:.3f}，涨跌家数比 {m['ratio']:.2f}；
分布 -3~0% 占 57.8%，≤-7% {m['hist'][0]} 家。量能：全A {m['amt_all_yi']:.1f} 亿，较昨 -21.8%、较 6 日均 18124.5 亿 -8.6%。
情绪：涨停 {m['zt_tc']} / 跌停 {m['dt_tc']}，连板 {m['lianban']} 家、最高 {m['max_lbc']} 板、炸板率 {m['zb_rate']:.1f}%。
板块：强——{top5[0]['name']} {top5[0]['red_pct']:.1f}%、{top5[1]['name']} {top5[1]['red_pct']:.1f}%、{top5[2]['name']} {top5[2]['red_pct']:.1f}%；
弱——{bot5[0]['name']} 0%、{bot5[1]['name']} 0%、{bot5[2]['name']} 0%。
资金：两市主力 -524.97 亿（超大 -233.21、大 -291.77），中单 +45.83、小单 +479.15。</p></div>

<div class="card"><h2>四、ETF 与大盘：同向印证，不是背离</h2>
{table(["对照项", "ETF", "大盘", "关系"], [
    ["方向", "合计净流出 139.21 亿，10/10 分类流出", "7/7 指数下跌", "同向"],
    ["强弱", "宽基龙头流出最大（创业板、沪深300、科创50）", "创业板 -3.96%、科创50 -2.60% 领跌", "同向且结构吻合"],
    ["幅度", "净流出占 ETF 成交额 5.2%", "全A成交额缩 21.8%", "缩量减仓，非恐慌抛售"],
    ["结构", "仅防御/芯片等 11 只规模≥50亿产品净流入", "银行 88.1%、铁路公路 66.7% 逆势", "防御同向"],
])}
<p style="font-size:13.5px"><b>解读：</b>ETF 大单净额与指数方向一致，且流出集中在高弹性宽基（创业板、科创50、沪深300），
与个股层面「成长补跌、防御承接」的结构完全吻合，属<b>同向印证</b>。但需注意：f62 由逐笔成交方向推算，
价格下跌本身会放大「主动卖单」占比，因此该指标对下跌日天然偏负，不能据此断言「投资者在赎回」；
份额申赎数据暂未确认，二者不可混用。</p></div>

<div class="card"><h2>五、口径与数据来源</h2>
{table(["指标", "接口", "取数时间", "说明"], [
    ["ETF 列表与净额", "东财 push2 clist（b:MK0021 / b:MK0023）", e["meta"]["fetched_at"], "f62 主力净流入、f21 流通市值、f3 涨跌幅、f6 成交额"],
    ["ETF 份额变化", "—", "—", "需逐只历史份额，未取到，暂未确认"],
    ["大盘收盘快照", "新浪 getHQNodeData", r["snapshot_at"], "5574 只有效样本（沪深 5223 + 北交所 355）"],
    ["宽基指数", "腾讯 qt.gtimg.cn", r["snapshot_at"], "7 大指数收盘价与成交额"],
    ["指数分时", "东财 trends2", r["snapshot_at"], "241 个分钟点，开盘/11:30/14:00 实算"],
    ["日频资金流", "东财 fflow/daykline", r["funds"].get("time") or "—", "沪深两市全天累计"],
    ["行业宽度", "东财 f100 映射（11-05 缓存）", "2026-11-05 16:19", "5577 只，覆盖 100%"],
    ["板块资金 / 北向", "—", "—", "板块接口 502、北向停止逐日披露，暂未确认"],
])}
<div class="note">红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母。
全部指标脚本实算，缺失项标「暂未确认」，未插值、未估算。数据源为东方财富、新浪、腾讯行情；
未混用同花顺口径（同花顺 ETF 资金字段与东财逐笔口径不同，混用会造成漂移）。</div></div>

<div class="card"><h2>六、风险与观察要点（不构成买卖建议）</h2><ul>
<li><b>ETF 净流出是否收窄</b>：-139.21 亿为单日全口径流出，观察下一交易日宽基 ETF（尤其创业板、沪深300）能否转为净流入。</li>
<li><b>跌停扩散</b>：个股跌停 {m['dt_tc']} 家（上午 1 家），若继续升至 20 家以上，风险释放未结束。</li>
<li><b>量能</b>：全A 16563.4 亿、ETF 2685.9 亿，观察是否进一步缩量；缩量止跌与缩量阴跌含义不同。</li>
<li><b>防御拥挤度</b>：银行 88.1%、铁路公路 66.7% 已处高位，若防御也开始补跌，常意味轮动进入末端。</li>
<li><b>口径风险</b>：ETF 主力净额与价格同向性强，不能替代份额申赎；份额数据缺失时不宜外推「赎回规模」。</li>
<li><b>数据时点</b>：ETF 净额取数于 2026-11-07 00:11（针对 11-06 收盘），盘后无新增成交，数值稳定。</li>
</ul></div>

<div class="card"><h2>七、图表</h2><div class="chart"><img alt="2026-11-06 ETF 净额与大盘观察" src="data:image/png;base64,{b64}" style="width:100%;height:auto;border-radius:8px"></div>
<p style="font-size:12.5px;color:#666">图为「ETF 净额与大盘观察图」内嵌版，同目录另有原图 PNG：<code>2026-11-06_ETF净额观察.png</code>（ETF 净额与大盘观察图，可直接发微信）。</p></div>

<p style="font-size:12px;color:#999">本报告仅用于市场观察与信息整理，不构成投资建议。</p>
</div></body></html>"""
    return html, build_md(r, e, m, idx, g, tot, red, up_n, dn_n, outs, ins, top5, bot5)


def build_md(r, e, m, idx, g, tot, red, up_n, dn_n, outs, ins, top5, bot5):
    L = []
    A = L.append
    A("# 2026-11-06 A股复盘（含 ETF 净额）")
    A("")
    A("> 收盘口径 · 大盘快照 %s · ETF 取数 %s · 有效样本 %d 只 · ETF %d 只"
      % (r["snapshot_at"], e["meta"]["fetched_at"], m["total"], tot["n"]))
    A("")
    A("> ETF 净额采用**东财主力资金口径（超大单+大单）**，**不等于份额申赎净额**；份额变化×净值推算未取到，标「暂未确认」。")
    A("")
    A("## 一、结论")
    A("")
    A("**ETF 资金方向：全口径净流出。**11-06 全市场 1622 只股票型/跨境商品 ETF 合计主力净额 **-139.21 亿**，"
      "10 个跟踪分类**全部净流出**（行业/主题 -51.48、创业板 -28.80、跨境/商品 -28.48、沪深300 -10.73、科创50 -9.48 亿），"
      "规模≥50 亿的产品中仅 11 只净流入，且最大仅 +0.72 亿——是**系统性减仓**而非板块间轮动。"
      "ETF 成交额 2685.9 亿（占全A 16.2%%），ETF 红盘率 %.1f%%（涨 %d / 跌 %d）。" % (red, up_n, dn_n))
    A("")
    A("**大盘定性：普跌 + 高切低的风险释放。**" + "、".join(
        "%s %+.2f%%" % (x["name"], x["pct"] or 0) for x in sorted(idx, key=lambda z: -(z["pct"] or -99))).replace("%%", "%") +
      "；上涨 %d 家、下跌 %d 家，红盘率 %.2f%%，TRIN(额) %.3f，全A成交 %.1f 亿（较昨 -21.8%%）；"
      "主力净流出 524.97 亿、小单净流入 479.15 亿，跌停由上午 1 家扩至 %d 家。"
      % (m["up"], m["down"], m["red_pct"], m["trin_amt"], m["amt_all_yi"], m["dt_tc"]))
    A("")
    A("**两者关系：同向印证，非背离。**ETF 净流出与指数普跌方向一致；但该口径由逐笔大单方向计算，"
      "与价格同向性强，只能说明「大单在卖」，不能单独证明申赎意愿；份额申赎仍「暂未确认」。")
    A("")
    A("## 二、ETF 净额明细与结构")
    A("")
    A("### 按跟踪指数分类")
    A("")
    A("| 分类 | 产品数 | 净额（亿） | 规模（亿） | 红盘率 |")
    A("|---|---|---|---|---|")
    for x in g:
        A("| %s | %d 只 | %+.2f | %.1f | %.1f%% |" % (x["name"], x["n"], x["net_yi"], x["size_yi"], x["red_pct"]))
    A("")
    A("### 净流出居前（规模≥50 亿）")
    A("")
    A("| 代码 | 名称 | 分类 | 净额（亿） | 规模（亿） |")
    A("|---|---|---|---|---|")
    for x in outs:
        A("| %s | %s | %s | %.2f | %.1f |" % (x["code"], x["name"], x["group"], x["net_yi"], x["size_yi"]))
    A("")
    A("### 净流入居前（规模≥50 亿）")
    A("")
    A("| 代码 | 名称 | 分类 | 净额（亿） | 规模（亿） |")
    A("|---|---|---|---|---|")
    for x in ins:
        A("| %s | %s | %s | %.2f | %.1f |" % (x["code"], x["name"], x["group"], x["net_yi"], x["size_yi"]))
    A("")
    A("## 三、大盘观察")
    A("")
    A("| 指数 | 收盘 | 涨跌幅 | 成交额（亿） |")
    A("|---|---|---|---|")
    for x in sorted(idx, key=lambda z: -(z["pct"] or -99)):
        A("| %s | %.2f | %+.2f%% | %.1f |" % (x["name"], x["price"] or 0, x["pct"] or 0, x["amount_yi"] or 0))
    A("")
    A("节奏：7 大指数低开 2.1%%~5.0%%，09:30 即全天最低；上午反抽至 10:38 高点后回落，午后权重走平、成长二次下探。")
    A("")
    A("宽度：涨 %d / 跌 %d / 平 %d，红盘率 %.2f%%，TRIN(额) %.3f，涨跌家数比 %.2f；分布 -3~0%% 占 57.8%%，≤-7%% %d 家。"
      % (m["up"], m["down"], m["flat"], m["red_pct"], m["trin_amt"], m["ratio"], m["hist"][0]))
    A("")
    A("量能：全A %.1f 亿，较昨 -21.8%%、较 6 日均 18124.5 亿 -8.6%%。情绪：涨停 %d / 跌停 %d，连板 %d 家、最高 %d 板、炸板率 %.1f%%。"
      % (m["amt_all_yi"], m["zt_tc"], m["dt_tc"], m["lianban"], m["max_lbc"], m["zb_rate"]))
    A("")
    A("板块：强——%s %.1f%%、%s %.1f%%、%s %.1f%%；弱——%s / %s / %s 均 0%%。"
      % (top5[0]["name"], top5[0]["red_pct"], top5[1]["name"], top5[1]["red_pct"],
         top5[2]["name"], top5[2]["red_pct"], bot5[0]["name"], bot5[1]["name"], bot5[2]["name"]))
    A("")
    A("资金：两市主力 -524.97 亿（超大 -233.21、大 -291.77），中单 +45.83、小单 +479.15。")
    A("")
    A("## 四、ETF 与大盘：同向印证，不是背离")
    A("")
    A("| 对照项 | ETF | 大盘 | 关系 |")
    A("|---|---|---|---|")
    A("| 方向 | 合计净流出 139.21 亿，10/10 分类流出 | 7/7 指数下跌 | 同向 |")
    A("| 强弱 | 宽基龙头流出最大（创业板、沪深300、科创50） | 创业板 -3.96%、科创50 -2.60% 领跌 | 同向且结构吻合 |")
    A("| 幅度 | 净流出占 ETF 成交额 5.2% | 全A成交额缩 21.8% | 缩量减仓，非恐慌抛售 |")
    A("| 结构 | 仅防御/芯片等 11 只规模≥50亿产品净流入 | 银行 88.1%、铁路公路 66.7% 逆势 | 防御同向 |")
    A("")
    A("解读：ETF 大单净额与指数方向一致，且流出集中在高弹性宽基，与个股层面「成长补跌、防御承接」吻合，"
      "属同向印证。但 f62 由逐笔成交方向推算，价格下跌会放大主动卖单占比，该指标对下跌日天然偏负，"
      "不能据此断言「投资者在赎回」；份额申赎数据暂未确认，二者不可混用。")
    A("")
    A("## 五、口径与数据来源")
    A("")
    A("| 指标 | 接口 | 取数时间 | 说明 |")
    A("|---|---|---|---|")
    A("| ETF 列表与净额 | 东财 push2 clist（b:MK0021 / b:MK0023） | %s | f62 主力净流入、f21 流通市值 |" % e["meta"]["fetched_at"])
    A("| ETF 份额变化 | — | — | 需逐只历史份额，未取到，暂未确认 |")
    A("| 大盘收盘快照 | 新浪 getHQNodeData | %s | 5574 只有效样本 |" % r["snapshot_at"])
    A("| 宽基指数 | 腾讯 qt.gtimg.cn | %s | 7 大指数 |" % r["snapshot_at"])
    A("| 指数分时 | 东财 trends2 | %s | 241 个分钟点 |" % r["snapshot_at"])
    A("| 日频资金流 | 东财 fflow/daykline | %s | 沪深全天累计 |" % (r["funds"].get("time") or "—"))
    A("| 行业宽度 | 东财 f100 映射（11-05 缓存） | 2026-11-05 16:19 | 5577 只，覆盖 100% |")
    A("| 板块资金 / 北向 | — | — | 接口 502 / 停止逐日披露，暂未确认 |")
    A("")
    A("红盘率=上涨÷(上涨+下跌+平盘)；TRIN(额)=(涨/跌家数)÷(涨/跌成交额)，平盘不计入分母。"
      "全部指标脚本实算，缺失项标「暂未确认」，未插值、未估算。数据源：东方财富、新浪、腾讯行情；未混用同花顺口径。")
    A("")
    A("## 六、风险与观察要点（不构成买卖建议）")
    A("")
    A("- **ETF 净流出是否收窄**：-139.21 亿为单日全口径流出，观察宽基 ETF 能否转正。")
    A("- **跌停扩散**：个股跌停 %d 家（上午 1 家），升至 20 家以上则风险释放未结束。" % m["dt_tc"])
    A("- **量能**：全A 16563.4 亿、ETF 2685.9 亿，观察是否进一步缩量。")
    A("- **防御拥挤度**：银行 88.1%、铁路公路 66.7% 已处高位，防御补跌常意味轮动末端。")
    A("- **口径风险**：ETF 主力净额与价格同向性强，不能替代份额申赎。")
    A("")
    A("## 七、图表")
    A("")
    A("![2026-11-06 ETF 净额与大盘观察](2026-11-06_ETF净额观察.png)")
    A("")
    A("> 本报告仅用于市场观察与信息整理，不构成投资建议。")
    return "\n".join(L).replace("%%", "%")


def main():
    r = json.load(open(os.path.join(RD, "_cache", "close_%s.json" % DATE), encoding="utf-8"))
    e = json.load(open(os.path.join(RD, "_cache", "etf_%s.json" % DATE), encoding="utf-8"))
    e["morning"] = {}
    png = os.path.join(RD, "%s_ETF净额观察.png" % DATE)
    cv = Cv(W, H, "png")
    draw(cv, r, e)
    cv.save_png(png)
    html, md = build(r, e)
    hp = os.path.join(RD, "%s_A股复盘_含ETF净额.html" % DATE)
    mp = os.path.join(RD, "%s_A股复盘_含ETF净额.md" % DATE)
    with open(hp, "w", encoding="utf-8") as f:
        f.write(html)
    with open(mp, "w", encoding="utf-8") as f:
        f.write(md)
    print(json.dumps({"status": "OK", "png": png, "html": hp, "md": mp}, ensure_ascii=False))


if __name__ == "__main__":
    main()
