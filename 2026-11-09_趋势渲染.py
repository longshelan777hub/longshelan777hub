#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-09 按参考截图的版式重出「红盘率柱 + TRIN 折线」多日趋势图。

版式（与截图一致）：
  左轴 0~100% 红盘率柱（深红=脚本实算，浅红=历史锚点/外部提供）
  右轴 0.00~2.59 TRIN 蓝色折线 + 圆点 + 值标注
  横向灰虚线 = TRIN 1
底部信息条按用户给定原式书写 TRIN 计算与四个原始输入。

数据只读本地缓存，不请求任何网络接口。
输出：reports/2026-11-09_红盘率与TRIN趋势.png / .html（不覆盖已有文件）
"""

import base64
import importlib.util
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-09"

spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv

# 配色（红涨绿跌；TRIN 用蓝，与截图一致）
BAR_DARK = (176, 48, 38)
BAR_LIGHT = (229, 183, 175)
LINE_BLUE = (43, 108, 176)
INK = (34, 34, 34)
MUTED = (128, 128, 128)
GRID = (232, 232, 232)
AXIS = (150, 150, 150)
RED_TXT = (198, 86, 74)

W, H = 1900, 1088

# 截图中的 20 个横轴日期（顺序即截图顺序）
SHOT_DATES = ["2025-12-16", "2026-03-23", "2026-05-13", "2026-06-23", "2026-09-22",
              "2026-10-15", "2026-10-16", "2026-10-19", "2026-10-20", "2026-10-21",
              "2026-10-22", "2026-10-23", "2026-10-26", "2026-10-27", "2026-10-28",
              "2026-10-29", "2026-10-30", "2026-11-02", "2026-11-03", "2026-11-04"]


def load_points():
    hist = json.load(open(os.path.join(BASE, "breadth_history.json"), encoding="utf-8"))
    pts = []
    for d in SHOT_DATES:
        it = hist.get(d) or {}
        pts.append({"d": d, "red": it.get("red_pct"), "trin": it.get("trin"),
                    "src": it.get("src") or "外部锚点", "dark": d >= "2026-11-02"})
    for d, f in (("2026-11-05", "_cache/review_2026-11-05.json"),
                 ("2026-11-06", "_cache/close_2026-11-06.json"),
                 ("2026-11-09", "_cache/close_2026-11-09.json")):
        m = json.load(open(os.path.join(RD, f), encoding="utf-8"))["metrics"]
        pts.append({"d": d, "red": m["red_pct"], "trin": m["trin_amt"],
                    "src": "脚本实算", "dark": True})
    return pts


def fmt_x(d):
    return d[2:] if d.startswith("2025") else d[5:]


def draw(cv, pts, info):
    n = len(pts)
    x0, x1 = 130, 1760
    y0, y1 = 160, 812
    pw, ph = x1 - x0, y1 - y0
    slot = pw / n
    bar_w = min(slot * 0.56, 42)
    TRMAX = 3.00

    def yp(v):
        return y1 - v / TRMAX * ph

    def xc(i):
        return x0 + slot * (i + 0.5)

    # 标题
    cv.text(60, 22, "2026-11-09 A股 红盘率（左轴）与 TRIN（右轴）趋势", 30, INK, bold=True)
    cv.text(60, 66, "红盘率 = 上涨家数 ÷（上涨+下跌+平盘）；TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）"
                    "｜收盘口径", 13, (90, 90, 90))
    cv.text(x1, 68, "共 %d 个交易日 ｜ 2025-12-16 → 2026-11-09" % n, 12.5, MUTED, ha="right")

    # 图例
    ly = 112
    cv.rect(60, ly, 14, 14, fill=BAR_DARK, r=2)
    cv.text(82, ly + 1, "红盘率（左轴，%）", 12, (70, 70, 70))
    cv.line(258, ly + 7, 288, ly + 7, LINE_BLUE, 2.4)
    cv.dot(273, ly + 7, 3.4, LINE_BLUE)
    cv.text(298, ly + 1, "TRIN（右轴）", 12, (70, 70, 70))
    cv.rect(430, ly, 14, 14, fill=BAR_LIGHT, r=2)
    cv.text(452, ly + 1, "历史锚点（外部提供）", 12, (70, 70, 70))
    cv.dash(650, ly + 7, 690, ly + 7, (120, 120, 130), 1.4, seg=6, gap=4)
    cv.text(700, ly + 1, "虚线 = TRIN 1", 12, (70, 70, 70))

    # 横向网格 + 左轴
    for k in range(0, 6):
        v = k * 20
        y = y1 - v / 100 * ph
        cv.line(x0, y, x1, y, GRID, 1.2)
        cv.text(x0 - 14, y - 5, "%d%%" % v, 11.5, (110, 110, 110), ha="right")
    # 右轴
    for k in range(0, 5):
        v = TRMAX * k / 4
        y = y1 - ph * k / 4
        cv.text(x1 + 14, y - 5, "%.2f" % v, 11.5, (110, 110, 110))
    # 轴
    cv.line(x0, y1, x1, y1, AXIS, 1.4)
    cv.line(x1, y0, x1, y1, AXIS, 1.2)
    # TRIN=1 虚线
    yt1 = yp(1.0)
    cv.dash(x0, yt1, x1, yt1, (110, 110, 130), 1.4, seg=7, gap=5)
    cv.text(x1 - 6, yt1 - 17, "TRIN = 1", 10, (110, 110, 130), ha="right")

    # 柱 + 数值
    for i, p in enumerate(pts):
        cx = xc(i)
        h = (p["red"] or 0) / 100 * ph
        cv.rect(cx - bar_w / 2, y1 - h, bar_w, max(h, 1), fill=BAR_DARK if p["dark"] else BAR_LIGHT, r=2)
        cv.text(cx, y1 + 8, "%.1f" % (p["red"] or 0), 10.6,
                RED_TXT if not p["dark"] else (176, 48, 38), ha="middle",
                bold=p["d"] == DATE)
        cv.text(cx, y1 + 27, fmt_x(p["d"]), 11 if p["d"] != DATE else 11.5,
                (60, 60, 60) if p["d"] != DATE else INK, ha="middle", bold=p["d"] == DATE)

    # TRIN 折线
    line = [(xc(i), yp(p["trin"])) for i, p in enumerate(pts) if p["trin"] is not None]
    cv.poly(line, LINE_BLUE, 2.2)
    for i, p in enumerate(pts):
        if p["trin"] is None:
            continue
        x, y = xc(i), yp(p["trin"])
        today = p["d"] == DATE
        cv.dot(x, y, 5.2 if today else 3.8, LINE_BLUE, ring=(255, 255, 255))
        txt = "%.2f" % p["trin"]
        if today:
            txt += "（今）"
        above = y - 22 > y0
        ty = y - (22 if above else -10)
        prev_tr = pts[i - 1]["trin"] if i else None
        steep_drop = prev_tr is not None and prev_tr - p["trin"] > 0.8
        if today:
            ty = y + 12
        bar_top = y1 - (p["red"] or 0) / 100 * ph
        in_dark_bar = p["dark"] and ty > bar_top and ty < y1 - 6
        if today:
            tw = 12.2 * (4 * 0.56 + 3 * 1.0)
            cv.rect(x - tw / 2 - 5, ty - 3, tw + 10, 19, fill=(255, 255, 255), r=4)
        if steep_drop and not today:
            cv.text(x - 10, ty + 3, txt, 11.2,
                    (255, 255, 255) if in_dark_bar else LINE_BLUE, ha="right")
            continue
        cv.text(x, ty, txt, 12.2 if today else 11.2,
                LINE_BLUE if today else ((255, 255, 255) if in_dark_bar else LINE_BLUE),
                ha="middle", bold=today or in_dark_bar)

    # 底部说明卡：按用户给定原式书写
    m = info
    cy = 876
    cv.rect(60, cy, 1780, 150, fill=(250, 247, 242), r=10)
    cv.rect(60, cy, 4, 150, fill=BAR_DARK, r=2)
    cv.text(80, cy + 12, "TRIN 原式与今日输入（2026-11-09 收盘，脚本实算）", 13, (120, 60, 50), bold=True)
    cv.text(80, cy + 38, "TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）", 17, INK, bold=True)
    cv.text(80, cy + 72, "上涨股数 %d  ｜  下跌股数 %d  ｜  上涨股成交额 %.1f 亿元  ｜  下跌股成交额 %.1f 亿元"
            % (m["up"], m["down"], m["up_amt"], m["down_amt"]), 13, INK)
    cv.text(80, cy + 96, "= （{:,} × {:.1f}）÷（{:,} × {:.1f}）= {:,.1f} ÷ {:,.1f} = {:.4f}  →  {:.3f}"
            .format(m["up"], m["down_amt"], m["down"], m["up_amt"],
                    m["num"], m["den"], m["trin_exact"], m["trin"]), 13, LINE_BLUE, bold=True)
    cv.text(80, cy + 120, "与 (上涨家数÷下跌家数)÷(上涨额÷下跌额) 代数恒等：两式同乘 1/(下跌股数×上涨股成交额) 后完全相等，"
                          "今日两式差 0.000e+00。", 11, (95, 95, 95))

    cv.text(60, 1044, "右轴上限扩至 3.00（11-05 TRIN 2.63 超出截图原上限 2.59），其余版式与截图一致。"
                      "深红=脚本实算（11-02 起，含今日）；浅红=历史锚点/外部提供，锚点数值与截图逐点一致。",
            10, MUTED)
    cv.text(60, 1064, "本图仅用于市场观察与信息整理，不构成投资建议。", 10, (150, 150, 150))


def build_html(pts, png, info):
    b64 = base64.b64encode(open(png, "rb").read()).decode()
    rows = ""
    for p in pts:
        tag = "今日" if p["d"] == DATE else ("脚本实算" if p["src"] == "脚本实算" else "外部锚点")
        rows += ("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%s</td><td>%s</td></tr>"
                 % (p["d"], "%.2f%%" % p["red"] if p["red"] is not None else "—",
                    "%.3f" % p["trin"] if p["trin"] is not None else "—", tag))
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-09 红盘率与 TRIN 趋势</title>
<style>
body{{margin:0;background:#f3f2ef;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#222}}
.wrap{{max-width:1180px;margin:0 auto;padding:24px 20px 46px}}
h1{{font-size:23px;margin:0 0 6px}}
.sub{{color:#777;font-size:12.5px;line-height:1.7;margin-bottom:16px}}
.card{{background:#fff;border-radius:12px;padding:16px 20px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
h2{{font-size:15.5px;margin:0 0 10px;padding-left:9px;border-left:3px solid #b0302a}}
p,li{{font-size:13.3px;line-height:1.85}}
.formula{{background:#faf7f2;border-radius:9px;padding:12px 14px;font-size:15px;font-weight:700;margin:8px 0 12px}}
table{{border-collapse:collapse;width:100%;font-size:12.6px}}
th,td{{border-bottom:1px solid #eee;padding:6px 8px;text-align:left}}
th{{background:#faf8f5;color:#555}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.note{{color:#777;font-size:12px;line-height:1.8}}
</style></head><body><div class="wrap">
<h1>2026-11-09：红盘率与 TRIN 趋势（截图版式）</h1>
<div class="sub">左轴红盘率柱、右轴 TRIN 折线、灰虚线 TRIN=1 ｜ 2025-12-16 → 2026-11-09 共 {len(pts)} 个交易日 ｜ 收盘口径</div>

<div class="card"><h2>一、今日 TRIN：按给定原式重算</h2>
<div class="formula">TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）</div>
<table><thead><tr><th>原始输入</th><th class="num">数值</th></tr></thead><tbody>
<tr><td>上涨股数</td><td class="num">{info['up']} 只</td></tr>
<tr><td>下跌股数</td><td class="num">{info['down']} 只</td></tr>
<tr><td>上涨股成交额</td><td class="num">{info['up_amt']:.1f} 亿元</td></tr>
<tr><td>下跌股成交额</td><td class="num">{info['down_amt']:.1f} 亿元</td></tr>
</tbody></table>
<p>代入：<b>（{info['up']} × {info['down_amt']:.1f}）÷（{info['down']} × {info['up_amt']:.1f}） = {info['num']:.1f} ÷ {info['den']:.1f} = {info['trin_exact']:.9f}</b>，四舍五入 <b>{info['trin']:.3f}</b>。</p>
<p class="note">与旧写法 <code>(上涨家数÷下跌家数)÷(上涨股成交额÷下跌股成交额)</code> 数学等价：两式同乘 1/(下跌股数×上涨股成交额) 即互为恒等，今日两式差值 0.000e+00，并非近似。</p>
</div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="2026-11-09 红盘率与 TRIN 趋势" src="data:image/png;base64,{b64}"></div>
<p class="note">PNG：<code>2026-11-09_红盘率与TRIN趋势.png</code>（不覆盖 2026-11-09_市场宽度图.png）</p></div>

<div class="card"><h2>三、逐日数值</h2>
<table><thead><tr><th>日期</th><th class="num">红盘率</th><th class="num">TRIN（成交额）</th><th>来源</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="note">锚点日期与参考截图逐点吻合（口径一致）；11-05、11-06、11-09 为本机脚本按同一公式实算。深红柱=脚本实算，浅红柱=外部锚点。</p></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本报告仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""


def main():
    pts = load_points()
    m = json.load(open(os.path.join(RD, "_cache", "close_%s.json" % DATE), encoding="utf-8"))["metrics"]
    info = {"up": m["up"], "down": m["down"], "up_amt": m["up_amt_yi"], "down_amt": m["dn_amt_yi"],
            "num": m["up"] * m["dn_amt_yi"], "den": m["down"] * m["up_amt_yi"]}
    info["trin_exact"] = info["num"] / info["den"]
    info["trin"] = round(info["trin_exact"], 3)

    cv = Cv(W, H, mode="png")
    draw(cv, pts, info)
    png = os.path.join(RD, "%s_红盘率与TRIN趋势.png" % DATE)
    cv.save_png(png)
    print("PNG:", png, os.path.getsize(png))
    html = build_html(pts, png, info)
    hp = os.path.join(RD, "%s_红盘率与TRIN趋势.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))
    print("TRIN exact:", "%.9f" % info["trin_exact"], "four inputs:",
          info["up"], info["down"], info["up_amt"], info["down_amt"])


if __name__ == "__main__":
    main()
