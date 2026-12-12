#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-18 麦克连指标 MCL 走势图（上证A股口径，Cv 自绘）。

口径（截图定义）：DIF=上涨家数-下跌家数；EMA1=EMA(DIF,19)；EMA2=EMA(DIF,39)；
MCL=EMA1-EMA2（通达信递推 EMA_t=(2X_t+(N-1)E_{t-1})/(N+1)，首值=序列首日 DIF）。
数据：_cache/mcl_series_2026-11-18.json 的「沪市A股」序列（197 个交易日）。

输出：2026-11-18_MCL走势.png / .html（不覆盖其他文件）
"""

import base64
import importlib.util
import json
import os

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE, TODAY = "2026-11-18", "20261118"

INK = (34, 34, 34)
MUTED = (128, 128, 128)
GRID = (232, 232, 232)
AXIS = (150, 150, 150)
RED = (176, 48, 38)
BLUE = (43, 108, 176)
BROWN = (150, 108, 58)
ZERO = (95, 95, 115)

W, H = 1900, 1088


def _bw():
    spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fmt_d(d):
    return "%s-%s-%s" % (d[:4], d[4:6], d[6:])


def load():
    r = json.load(open(os.path.join(CACHE, "mcl_series_%s.json" % DATE), encoding="utf-8"))["沪市A股"]
    ds, s = r["dates"], r["series"]
    return {"dates": ds,
            "dif": [s[d]["dif"] for d in ds],
            "up": [s[d]["up"] for d in ds],
            "down": [s[d]["down"] for d in ds],
            "flat": [s[d]["flat"] for d in ds],
            "ema19": r["ema19"], "ema39": r["ema39"], "mcl": r["mcl"]}


def draw(cv, d):
    ds, m, e1, e2 = d["dates"], d["mcl"], d["ema19"], d["ema39"]
    n = len(ds)
    x0, x1, y0, y1 = 130, 1760, 160, 812
    pw, ph = x1 - x0, y1 - y0
    vmin, vmax = -560.0, 440.0

    def yp(v):
        return y1 - (v - vmin) / (vmax - vmin) * ph

    def xc(i):
        return x0 + pw * i / (n - 1)

    hi = max(range(n), key=lambda i: m[i])
    lo = min(range(n), key=lambda i: m[i])

    cv.text(60, 22, "%s 上证A股 麦克连指标 MCL 走势（N1=%d / N2=%d）" % (DATE, 19, 39), 30, INK, bold=True)
    cv.text(60, 66, "DIF = 上涨家数 - 下跌家数；MANCL1 = EMA(DIF,19)；MANCL2 = EMA(DIF,39)；"
                    "MCL = MANCL1 - MANCL2 ｜ 沪市A股 ｜ 收盘口径", 13, (90, 90, 90))
    cv.text(x1, 68, "共 %d 个交易日 ｜ %s → %s" % (n, fmt_d(ds[0]), fmt_d(ds[-1])), 12.5, MUTED, ha="right")

    ly = 112
    cv.line(60, ly + 7, 92, ly + 7, RED, 3.0)
    cv.text(100, ly + 1, "MCL 主线（=EMA19-EMA39）", 12, (70, 70, 70))
    cv.line(430, ly + 7, 462, ly + 7, BLUE, 2.2)
    cv.text(470, ly + 1, "MANCL1：EMA19（快线）", 12, (70, 70, 70))
    cv.line(710, ly + 7, 742, ly + 7, BROWN, 1.9)
    cv.text(750, ly + 1, "MANCL2：EMA39（慢线）", 12, (70, 70, 70))
    cv.dash(1000, ly + 7, 1032, ly + 7, ZERO, 1.6, seg=7, gap=4)
    cv.text(1040, ly + 1, "零轴（MCL=0）", 12, (70, 70, 70))

    # 零轴上下色带
    yz = yp(0)
    cv.rect(x0, y0, pw, yz - y0, fill=(253, 243, 240), r=0)
    cv.rect(x0, yz, pw, y1 - yz, fill=(241, 248, 243), r=0)

    # 网格与刻度
    v = -400
    while v <= 400:
        y = yp(v)
        cv.line(x0, y, x1, y, GRID, 1.2)
        cv.text(x0 - 14, y - 5, "%+d" % v if v else "0", 11.5, (110, 110, 110), ha="right")
        v += 200
    cv.line(x0, y0, x0, y1, AXIS, 1.2)
    cv.line(x0, y1, x1, y1, AXIS, 1.4)
    cv.dash(x0, yz, x1, yz, ZERO, 1.8, seg=8, gap=5)
    cv.text(x0, 134, "零轴含义：MCL > 0 快线在慢线上方（宽度转强）；MCL < 0 快线在慢线下方（宽度转弱）",
            11, ZERO)

    # 三条线
    cv.poly([(xc(i), yp(e2[i])) for i in range(n)], BROWN, 1.9)
    cv.poly([(xc(i), yp(e1[i])) for i in range(n)], BLUE, 2.2)
    cv.poly([(xc(i), yp(m[i])) for i in range(n)], RED, 2.7)

    # x 轴日期
    for i in range(n):
        if i % 20 == 0 or i == n - 1:
            cv.text(xc(i), y1 + 9, fmt_d(ds[i])[5:], 10.5 if i != n - 1 else 11.5,
                    (60, 60, 60) if i != n - 1 else INK, ha="middle", bold=i == n - 1)

    # 区间高低点
    for idx, tag, anchor in ((hi, "高点", -1), (lo, "低点", 1)):
        x, y = xc(idx), yp(m[idx])
        cv.dot(x, y, 4.2, RED, ring=(255, 255, 255))
        txt = "%s %s  %+.2f" % (tag, fmt_d(ds[idx])[5:], m[idx])
        ty = y - 22 if anchor < 0 else y + 8
        tw = 12.0 * len(txt) * 0.62 + 8
        tx = min(max(x - tw / 2, x0 + 2), x1 - 4)
        cv.rect(tx, ty - 3, tw, 17, fill=(255, 255, 255), r=4)
        cv.text(tx + 4, ty, txt, 11.4, RED, bold=True)

    # 最新值
    x, y = xc(n - 1), yp(m[-1])
    cv.dot(x, y, 5.4, RED, ring=(255, 255, 255))
    t1 = "11-18  MCL %.2f" % m[-1]
    t2 = "前值 %.2f（%+.2f）" % (m[-2], m[-1] - m[-2])
    tw = 12.6 * len(t1) * 0.62 + 12
    tx = x1 - tw - 6
    ty = y0 + 12
    cv.rect(tx, ty, tw, 42, fill=(255, 255, 255), r=6)
    cv.text(tx + 7, ty + 6, t1, 12.6, RED, bold=True)
    cv.text(tx + 7, ty + 24, t2, 11.4, (90, 90, 90))
    cv.line(x, y - 7, tx + tw - 8, ty + 43, (205, 175, 170), 1.2)

    # 底部：当日逐项
    cy = 876
    cv.rect(60, cy, 1780, 150, fill=(250, 247, 242), r=10)
    cv.rect(60, cy, 4, 150, fill=RED, r=2)
    cv.text(80, cy + 12, "今日逐项代入（%s 收盘，沪市A股，脚本实算）" % DATE, 13, (120, 60, 50), bold=True)
    cv.text(80, cy + 38, "DIF = %d - %d = %d    →    MANCL1 = EMA(DIF,19) = %.6f    →    MANCL2 = EMA(DIF,39) = %.6f"
            % (d["up"][-1], d["down"][-1], d["dif"][-1], e1[-1], e2[-1]), 14, INK)
    cv.text(80, cy + 66, "MCL = MANCL1 - MANCL2 = %.6f - (%.6f) = %.6f"
            % (e1[-1], e2[-1], m[-1]), 16, RED, bold=True)
    cv.text(80, cy + 96, "EMA 递推：EMA_t = (2×DIF_t + (N-1)×EMA_{t-1}) ÷ (N+1)，首值取序列首日 DIF = %+d；"
                         "EMA39 首值在今日的权重 %.1e" % (d["dif"][0], (1 - 2 / 40) ** (n - 1)), 12, (90, 90, 90))
    cv.text(80, cy + 120, "样本：沪市A股（6 开头，含 688/605；不含北交所；ST 计入，当日无成交不计）｜"
                          "当日上涨 %d / 下跌 %d / 平盘 %d = %d 只"
            % (d["up"][-1], d["down"][-1], d["flat"][-1],
               d["up"][-1] + d["down"][-1] + d["flat"][-1]), 12, (90, 90, 90))

    cv.text(60, 1044, "数据源：同花顺日K（/02/ 后复权）逐只回补 197 个交易日，2026-01-23 → 2026-11-18；"
                      "取数 2026-11-19。图上未规定市场/初始值，按「上证A股 + 首日DIF为种子」执行。", 10, MUTED)
    cv.text(60, 1064, "本图仅用于市场观察与信息整理，不构成投资建议。", 10, (150, 150, 150))


def build_html(d, png):
    b64 = base64.b64encode(open(png, "rb").read()).decode()
    ds, m, e1, e2 = d["dates"], d["mcl"], d["ema19"], d["ema39"]
    n = len(ds)
    hi = max(range(n), key=lambda i: m[i])
    lo = min(range(n), key=lambda i: m[i])
    rows = ""
    for i in range(n - 1, -1, -1):
        cls = " class='today'" if i == n - 1 else ""
        rows += ("<tr%s><td>%s</td><td class='num'>%d</td><td class='num'>%d</td><td class='num'>%d</td>"
                 "<td class='num'>%.6f</td><td class='num'>%.6f</td><td class='num'>%.2f</td></tr>"
                 % (cls, fmt_d(ds[i]), d["up"][i], d["down"][i], d["dif"][i], e1[i], e2[i], m[i]))
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{DATE} 上证A股 MCL 走势</title>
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
tr.today td{{background:#fdf3f1;font-weight:700}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.note{{color:#777;font-size:12px;line-height:1.8}}
.scroll{{max-height:520px;overflow:auto}}
</style></head><body><div class="wrap">
<h1>{DATE}：上证A股 麦克连指标 MCL 走势</h1>
<div class="sub">N1=19、N2=39、DIF=上涨家数-下跌家数、MCL=EMA19(DIF)-EMA39(DIF) ｜ 沪市A股 ｜
{fmt_d(ds[0])} → {fmt_d(ds[-1])} 共 {n} 个交易日 ｜ 收盘口径 ｜ 取数 2026-11-19</div>

<div class="card"><h2>一、当日逐项</h2>
<div class="formula">MCL = EMA(DIF,19) - EMA(DIF,39)</div>
<table><thead><tr><th>项目</th><th class="num">数值</th></tr></thead><tbody>
<tr><td>上涨家数</td><td class="num">{d['up'][-1]} 只</td></tr>
<tr><td>下跌家数</td><td class="num">{d['down'][-1]} 只</td></tr>
<tr><td>DIF = 上涨 - 下跌</td><td class="num">{d['dif'][-1]}</td></tr>
<tr><td>MANCL1 = EMA(DIF,19)</td><td class="num">{e1[-1]:.6f}</td></tr>
<tr><td>MANCL2 = EMA(DIF,39)</td><td class="num">{e2[-1]:.6f}</td></tr>
<tr><td><b>MCL = MANCL1 - MANCL2</b></td><td class="num"><b>{m[-1]:.6f}</b></td></tr>
<tr><td>前值（{fmt_d(ds[-2])}）</td><td class="num">{m[-2]:.6f}</td></tr>
<tr><td>当日变化</td><td class="num">{m[-1] - m[-2]:+.6f}</td></tr>
</tbody></table>
<p class="note">EMA 递推：<code>EMA_t = (2×DIF_t + (N-1)×EMA_(t-1)) ÷ (N+1)</code>，首值取 {fmt_d(ds[0])} 的 DIF（截图未规定初始值，此处为首日 DIF 种子）。</p></div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="{DATE} 上证A股 MCL 走势" src="data:image/png;base64,{b64}"></div>
<p class="note">红线 MCL 主线、蓝线 MANCL1（EMA19）、棕线 MANCL2（EMA39）；灰虚线为零轴，上方浅红带表示快线在慢线上方、下方浅绿带表示快线在慢线下方。
区间高点 {fmt_d(ds[hi])} {m[hi]:+.2f}，区间低点 {fmt_d(ds[lo])} {m[lo]:+.2f}。</p></div>

<div class="card"><h2>三、口径与未确认项</h2>
<ul>
<li>样本：沪市A股（代码 6 开头，含 688/605；不含北交所；ST 计入；当日无成交不计），{DATE} 合计 {d['up'][-1] + d['down'][-1] + d['flat'][-1]} 只。</li>
<li>数据源：同花顺 v6 日K（<code>/02/</code> 后复权）逐只回补，197 个交易日；11-05 等缺口由同一批历史数据补齐。</li>
<li>未确认：截图未规定市场范围与 EMA 初始值；本图按用户确认的上证（沪市A股）口径与首日 DIF 种子执行，EMA39 首值权重 {(1 - 2 / 40) ** (n - 1):.1e}，影响 &lt; 0.01 点。</li>
</ul></div>

<div class="card"><h2>四、逐日数据（{n} 个交易日）</h2><div class="scroll">
<table><thead><tr><th>日期</th><th class="num">上涨</th><th class="num">下跌</th><th class="num">DIF</th>
<th class="num">EMA19</th><th class="num">EMA39</th><th class="num">MCL</th></tr></thead><tbody>{rows}</tbody></table></div></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本报告仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""


def main():
    d = load()
    cv = _bw().Cv(W, H, mode="png")
    draw(cv, d)
    png = os.path.join(RD, "%s_MCL走势.png" % DATE)
    cv.save_png(png)
    hp = os.path.join(RD, "%s_MCL走势.html" % DATE)
    open(hp, "w", encoding="utf-8").write(build_html(d, png))
    print("PNG:", png, os.path.getsize(png))
    print("HTML:", hp, os.path.getsize(hp))
    print("points:", len(d["dates"]), "| MCL", round(d["mcl"][-1], 4),
          "| high", round(max(d["mcl"]), 2), "| low", round(min(d["mcl"]), 2))


if __name__ == "__main__":
    main()
