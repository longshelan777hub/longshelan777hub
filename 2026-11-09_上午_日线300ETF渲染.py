#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-09 上午：上证指数日线 × 沪深300ETF合计份额（复刻 11-06 版式）。

数据：
  _cache/etf300_share_q.json          季报期末总份额（26 只跟踪沪深300 的 ETF）+ 2026-11-06 快照 + 指数日线
  _cache/index_2026-11-09_am.json     2026-11-09 11:30 半日收盘指数点位（今日新增，仅指数；ETF 份额未更新）

口径：份额=季报披露值阶梯线 + 11-06 快照端点，不插值、不用成交量÷换手率反推；
      今日（11-09）只有指数半日点，份额「今日暂未确认」，故份额线止于 11-06。
      半日数值不可与全天直接比较。
输出：reports/2026-11-09_上午_大盘日线与300ETF份额.png / .html
"""

import base64
import importlib.util
import json
import math
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-09"

spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv

UP_RED = (208, 52, 44)
DOWN_GREEN = (27, 167, 132)
INK = (34, 34, 34)
MUTED = (122, 122, 122)
GRID = (238, 238, 238)
SHADE = (251, 233, 230)
GRAY_IDX = (154, 163, 173)
AMBER = (217, 138, 36)

W, H = 1900, 1050


def load():
    q = json.load(open(os.path.join(RD, "_cache", "etf300_share_q.json"), encoding="utf-8"))
    am = json.load(open(os.path.join(RD, "_cache", "index_2026-11-09_am.json"), encoding="utf-8"))
    # 今日半日点接入（仅指数）
    q["index"].append({"date": DATE,
                       "sh": am["indices"]["上证指数"]["price"],
                       "hs300": am["indices"]["沪深300"]["price"]})
    q["am"] = am
    return q


def nearest_idx(dates, d):
    k = 0
    for i, x in enumerate(dates):
        if x <= d:
            k = i
        else:
            break
    return k


def draw(cv, q):
    quarter, snap = q["quarterly"], q["snapshot"]
    series = quarter + [snap]
    idx = q["index"]
    dates = [r["date"] for r in idx]
    am = q["am"]["indices"]
    x0, x1 = 104, 1796
    y0, y1 = 196, 856
    n = len(dates) - 1

    def X(d):
        return x0 + (x1 - x0) * nearest_idx(dates, d) / n

    lo_l, hi_l = 2700, 5100
    lo_r, hi_r = 500, 2900

    def YL(v):
        return y1 - (v - lo_l) / (hi_l - lo_l) * (y1 - y0)

    def YR(v):
        return y1 - (v - lo_r) / (hi_r - lo_r) * (y1 - y0)

    # 标题
    cv.text(104, 16, "2026-11-09 上午  上证指数日线 × 沪深300ETF合计份额（国家队申赎代理）", 24, "#222222", bold=True)
    cv.rect(1600, 14, 300, 22, fill=(253, 240, 224), r=5)
    cv.text(1608, 16, "半日截面 · 11:30 收盘 · 数值会随收盘变化", 9.6, (166, 92, 12), bold=True)

    sh_am, hs_am = am["上证指数"], am["沪深300"]
    cv.text(104, 54, "日线区间 2024-07-01 ~ 2026-11-06 ｜ 今日半日：上证 %.2f（%+.2f%%）｜ 沪深300 %.2f（%+.2f%%）｜ "
            "半日成交额 上证 %.0f 亿 / 深市 %.0f 亿" % (sh_am["price"], sh_am["pct"], hs_am["price"], hs_am["pct"],
                                                    sh_am["amt_yi"], am["深证成指"]["amt_yi"]), 11, MUTED)
    cv.text(104, 74, "份额口径：跟踪沪深300 的 26 只 ETF 季报期末总份额加总（2024Q2~2026Q3）+ 2026-11-06 f84 快照；"
            "今日份额暂未更新，份额线止于 11-06", 11, MUTED)
    cv.text(104, 94, "左轴：点 ｜ 右轴：亿份 ｜ 红=份额上升（增持语义）绿=份额下降 ｜ 阴影=疑似增持区间（季末环比 ≥ +5%）"
            " ｜ 半日指数点 ≠ 全天", 11, MUTED)

    # 图例
    ly = 136
    cv.line(104, ly + 5, 138, ly + 5, "#2f2f2f", 2.4)
    cv.text(144, ly - 1, "上证指数（日收盘，左轴）", 11, INK)
    cv.line(372, ly + 5, 406, ly + 5, GRAY_IDX, 1.8)
    cv.text(412, ly - 1, "沪深300（日收盘，左轴，辅助）", 11, GRAY_IDX)
    cv.line(660, ly + 5, 694, ly + 5, UP_RED, 3.0)
    cv.text(700, ly - 1, "沪深300ETF合计份额（国家队申赎代理，右轴）", 11, UP_RED)
    cv.rect(1076, ly - 3, 26, 14, fill=SHADE, r=2)
    cv.text(1108, ly - 1, "疑似增持区间（阴影）", 11, MUTED)

    # 绘图区
    cv.rect(x0 - 1, y0 - 1, (x1 - x0) + 2, (y1 - y0) + 2, fill=None, stroke=(226, 226, 226), sw=1)

    v = lo_l
    while v <= hi_l + 1:
        y = YL(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += 500
    v = lo_r
    while v <= hi_r + 1:
        y = YR(v)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 500

    segs = q["segments"]
    for g in segs:
        if g["pct"] >= 5:
            cv.rect(X(g["start"]), y0, X(g["end"]) - X(g["start"]), y1 - y0, fill=SHADE, r=0)

    cv.poly([(X(r["date"]), YL(r["hs300"])) for r in idx if r.get("hs300")], GRAY_IDX, 1.7)
    cv.poly([(X(r["date"]), YL(r["sh"])) for r in idx], "#2f2f2f", 2.3)

    # 份额阶梯线（末端虚线衔接 11-06 快照）
    for i in range(len(series)):
        val = series[i]["share"]
        x = X(series[i]["date"])
        if i == 0:
            cv.line(x0, YR(val), x, YR(val), UP_RED, 3.0)
            continue
        prev = series[i - 1]["share"]
        if i == len(series) - 1:
            break
        in_col = UP_RED if (i >= 2 and prev >= series[i - 2]["share"] or i < 2) else DOWN_GREEN
        cv.line(X(series[i - 1]["date"]), YR(prev), x, YR(prev), in_col, 3.0)
        cv.line(x, YR(prev), x, YR(val), UP_RED if val >= prev else DOWN_GREEN, 3.0)

    xl, xr = X(series[-2]["date"]), X(series[-1]["date"])
    yl_, yr_ = YR(series[-2]["share"]), YR(series[-1]["share"])
    dx, dy = xr - xl, yr_ - yl_
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    t = 0.0
    while t < L:
        t2 = min(t + 9, L)
        cv.line(xl + ux * t, yl_ + uy * t, xl + ux * t2, yl_ + uy * t2, UP_RED, 2.6)
        t += 15

    # 阴影标签
    for i, g in enumerate([s for s in segs if s["pct"] >= 5]):
        xs, xe = X(g["start"]), X(g["end"])
        if xe - xs > 76:
            cv.text((xs + xe) / 2, y0 + 10, "%+d 亿份 / %+.1f%%" % (g["delta"], g["pct"]), 9.5,
                    (176, 62, 52), ha="middle")
        else:
            cv.text(xe - 4, y0 + 10 + (i % 2) * 16, "%+.1f%%" % g["pct"], 9, (176, 62, 52), ha="right")

    # 峰值 / 低点 / 最新（快照）
    pk, lw, lt = q["peak"], q["low"], q["latest"]
    for item, name, col, dy2 in ((pk, "峰值", UP_RED, -26), (lw, "低点", DOWN_GREEN, 20)):
        x, y = X(item["date"]), YR(item["share"])
        cv.dot(x, y, 4.5, col)
        cv.text(x + 8, y + dy2, "%s %.1f 亿份（%s）" % (name, item["share"], item["date"]), 10, col, bold=True)
    x, y = X(lt["date"]), YR(lt["share"])
    cv.dot(x, y, 4.5, UP_RED)
    cv.text(x - 10, y - 40, "最新 %.1f 亿份（11-06 快照）" % lt["share"], 10, UP_RED, ha="right", bold=True)

    big = min([g for g in segs if g["kind"] == "q"], key=lambda g: g["pct"])
    cv.text((X(big["start"]) + X(big["end"]) / 1) / 2, YR(big["share_start"]) + 16,
            "最大减持段 %s→%s：%+.1f 亿份（%+.1f%%）" % (big["start"], big["end"], big["delta"], big["pct"]),
            9.5, DOWN_GREEN, ha="middle")

    cv.text(xr - 12, yr_ - 44, "", 9, MUTED)

    # 今日半日点标注
    xa, ya = X(DATE), YL(sh_am["price"])
    cv.dot(xa, ya, 5.5, AMBER)
    cv.text(xa - 12, ya - 46, "11-09 半日 %.2f（%+.2f%%）" % (sh_am["price"], sh_am["pct"]), 10, (166, 92, 12),
            ha="right", bold=True)
    cv.text(xa - 12, ya - 32, "11:30 收盘 · 非全天", 8.6, (166, 92, 12), ha="right")

    # X 轴
    for t2 in ("2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01",
               "2025-10-08", "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-08", "2026-11-09"):
        if t2 >= dates[0]:
            x = X(t2)
            cv.line(x, y1, x, y1 + 4, (200, 200, 200), 1)
            cv.text(x, y1 + 8, t2[2:], 8.8, MUTED, ha="middle")
    cv.text(x0 - 10, y0 - 8, "上证点位", 9, MUTED, ha="right")
    cv.text(x1 + 10, y0 - 8, "合计份额（亿份）", 9, (170, 90, 80))

    # 图注
    yb = 942
    cv.text(104, yb, "图注：份额为「跟踪沪深300 的 ETF」合计期末总份额（26 只），份额不含持有人身份，不能确认汇金/证金持股，"
            "也不等于申赎金额或二级市场买卖金额。", 9.6, MUTED)
    cv.text(104, yb + 18, "识别阈值：季末环比增幅 ≥ +5% 判为疑似增持区间；日频份额无公开接口（换手率反推法经校验失效），"
            "季度之间为阶梯直线、非逐日观测。", 9.6, MUTED)
    cv.text(104, yb + 36, "今日为半日截面（11:30 收盘，取数 %s），半日成交额与涨跌幅不可与全天直接比较；"
            "ETF 份额今日暂未更新，份额线止于 2026-11-06。" % q["am"]["snapshot_at"][11:], 9.6, MUTED)
    cv.text(104, yb + 54, "来源：天天基金 fundf10 gmbd（季报）、东方财富 f84（2026-11-06 快照）、腾讯行情（11-09 半日点位）、"
            "东方财富 push2his（2024-07~2026-11-06 日线）。非交易日不插值。不构成买卖建议。", 9.6, (150, 150, 150))


def build_html(q, png_path):
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    quarter, snap = q["quarterly"], q["snapshot"]
    am = q["am"]["indices"]
    rows = ""
    for g in q["segments"]:
        col = "#d0342c" if g["delta"] > 0 else "#1ba784"
        rows += ("<tr><td>%s → %s</td><td>%s</td><td class='num' style='color:%s'>%+.1f</td>"
                 "<td class='num' style='color:%s'>%+.1f%%</td></tr>"
                 % (g["start"], g["end"], "季报" if g["kind"] == "q" else "快照", col, g["delta"], col, g["pct"]))
    first, pk, lw, lt = quarter[0], q["peak"], q["low"], q["latest"]
    sh_now = am["上证指数"]
    lead = [("上证 11-09 半日", "%.2f" % sh_now["price"], "%+.2f%%｜半日" % sh_now["pct"]),
            ("沪深300 半日", "%.2f" % am["沪深300"]["price"], "%+.2f%%｜半日" % am["沪深300"]["pct"]),
            ("ETF 合计份额（11-06）", "%.1f 亿份" % lt["share"], "季报峰值 %.1f（%s）" % (pk["share"], pk["date"]),
             ),
            ("半日两市成交额", "%.0f 亿" % (sh_now["amt_yi"] + am["深证成指"]["amt_yi"]), "不可与全天直接比较")]
    kpi = ""
    for a, b, c in lead:
        kpi += ("<div class='k'><div class='t'>%s</div><div class='v'>%s</div><div class='s'>%s</div></div>"
                % (a, b, c))
    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-09 上午 大盘日线与300ETF份额</title>
<style>
body{{margin:0;background:#f3f2ef;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#222}}
.wrap{{max-width:1180px;margin:0 auto;padding:24px 20px 46px}}
h1{{font-size:24px;margin:0 0 6px}}
.sub{{color:#777;font-size:12.5px;line-height:1.7;margin-bottom:16px}}
.card{{background:#fff;border-radius:12px;padding:16px 20px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
h2{{font-size:16px;margin:0 0 10px;padding-left:9px;border-left:3px solid #d0342c}}
p,li{{font-size:13.4px;line-height:1.85}}
.warn{{background:#fff8e6;border-left:4px solid #d98a24;padding:10px 14px;font-size:12.8px;line-height:1.8;border-radius:0 6px 6px 0}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap}}
.k{{flex:1 1 180px;background:#faf8f5;border-radius:9px;padding:12px 14px}}
.k .t{{font-size:11.5px;color:#888}} .k .v{{font-size:20px;font-weight:700;margin-top:4px}} .k .s{{font-size:11px;color:#888;margin-top:4px}}
table{{border-collapse:collapse;width:100%;font-size:12.6px}}
th,td{{border-bottom:1px solid #eee;padding:6px 8px;text-align:left}}
th{{background:#faf8f5;color:#555}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.foot{{color:#8a8a8a;font-size:12px;margin-top:8px}}
</style></head><body><div class="wrap">
<h1>2026-11-09 上午 · 上证指数日线 × 沪深300ETF合计份额</h1>
<div class="sub">半日截面（11:30 收盘，午后未开盘）｜ 取数 {q['am']['snapshot_at']}｜ 日线区间 2024-07-01 ~ 2026-11-06，今日仅加指数半日点<br>
份额为「国家队申赎代理」，<b>不是汇金持仓</b>；份额线止于 2026-11-06。</div>

<div class="card"><h2>一、半日读数</h2><div class="kpi">{kpi}</div>
<p class="foot">今日 ETF 份额暂未更新（日频份额无公开接口），图中份额端点为 2026-11-06 快照 1297.1 亿份。</p></div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="2026-11-09 上午 大盘日线与300ETF份额" src="data:image/png;base64,{b64}"></div>
<div class="foot">原图 PNG：<code>2026-11-09_上午_大盘日线与300ETF份额.png</code></div></div>

<div class="card"><h2>三、分期份额变化（季报口径）</h2>
<table><thead><tr><th>区间</th><th>口径</th><th class="num">份额变化（亿份）</th><th class="num">环比</th></tr></thead><tbody>{rows}</tbody></table>
<p class="foot">份额起 {('%.1f' % first['share'])} 亿份（2024-06-30）→ 末 {('%.1f' % lt['share'])} 亿份（2026-11-06 快照）。</p></div>

<div class="card"><h2>四、口径与来源</h2>
<div class="warn">① 份额无持有人身份，<b>不能确认是汇金/证金</b>；② 份额×净值才是金额，且为申赎规模，<b>不等于二级市场买卖</b>；<br>
③ 今日为半日截面，成交额、涨跌幅<b>不可与全天直接比较</b>；④ 2026Q4 只有快照端点，日频份额「暂未确认」。</div>
<p>份额线：季报期末总份额（10 个点）阶梯线 + 11-06 f84 快照，季度间不插值；「成交量÷换手率」反推法经季报校验失效，未采用。</p>
<table><thead><tr><th>项目</th><th>来源</th><th>取数时间</th></tr></thead><tbody>
<tr><td>上证/沪深300 半日点位</td><td>腾讯行情 qt.gtimg.cn</td><td>{q['am']['snapshot_at']}</td></tr>
<tr><td>指数日线 2024-07-01~2026-11-06</td><td>东方财富 push2his kline</td><td>2026-11-06 12:01</td></tr>
<tr><td>ETF 季报份额</td><td>天天基金 fundf10 gmbd</td><td>2026-11-06 12:06</td></tr>
<tr><td>ETF 快照份额</td><td>东方财富 f84</td><td>2026-11-06</td></tr>
</tbody></table></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本图仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""
    return html.replace("%%", "%")


def main():
    q = load()
    cv = Cv(W, H, mode="png")
    draw(cv, q)
    png = os.path.join(RD, "%s_上午_大盘日线与300ETF份额.png" % DATE)
    cv.save_png(png)
    print("PNG:", png)
    html = build_html(q, png)
    hp = os.path.join(RD, "%s_上午_大盘日线与300ETF份额.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))


if __name__ == "__main__":
    main()
