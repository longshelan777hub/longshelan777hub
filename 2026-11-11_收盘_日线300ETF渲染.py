#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-11 收盘（全天）版：上证指数日线 × 沪深300ETF合计份额。

输入（本地缓存）：
  _cache/etf300_share_q.json          季报期末总份额（26 只）+ 2026-11-06 快照 + 2024-07~2026-11-06 指数日线
  _cache/index_2026-11-09_close.json   2026-11-09 收盘指数 + f84 份额快照
  _cache/index_2026-11-10_close.json   2026-11-10 收盘指数 + f84 份额快照
  _cache/index_2026-11-11_close.json   2026-11-11 收盘指数 + f84 份额快照（今日）

口径：份额=季报阶梯线（10 点）+ f84 快照端点（11-06、11-09、11-10、11-11），不插值、不用成交量÷换手率反推。
输出：reports/2026-11-11_收盘_大盘日线与300ETF份额.png / .html
"""

import base64
import importlib.util
import json
import math
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-11"
PREV = "2026-11-10"
PREV2 = "2026-11-09"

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

W, H = 1900, 1050


def load():
    q = json.load(open(os.path.join(RD, "_cache", "etf300_share_q.json"), encoding="utf-8"))
    c9 = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV2), encoding="utf-8"))
    c10 = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % PREV), encoding="utf-8"))
    c = json.load(open(os.path.join(RD, "_cache", "index_%s_close.json" % DATE), encoding="utf-8"))
    for d, cc in ((PREV2, c9), (PREV, c10), (DATE, c)):
        q["index"].append({"date": d, "sh": cc["indices"]["上证指数"]["price"],
                           "hs300": cc["indices"]["沪深300"]["price"]})
    q["close"] = c
    q["snap_series"] = [q["snapshot"],
                        {"date": PREV2, "share": c9["share_sum"], "n": c9["share_n"]},
                        {"date": PREV, "share": c10["share_sum"], "n": c10["share_n"]},
                        {"date": DATE, "share": c["share_sum"], "n": c["share_n"]}]
    q["latest"] = q["snap_series"][-1]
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
    quarter = q["quarterly"]
    snaps = q["snap_series"]
    idx = q["index"]
    dates = [r["date"] for r in idx]
    c = q["close"]["indices"]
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

    sh_c, hs_c = c["上证指数"], c["沪深300"]
    s06, s09, s10, s11 = snaps[0], snaps[1], snaps[2], snaps[3]

    cv.text(104, 14, "2026-11-11 收盘  上证指数日线 × 沪深300ETF合计份额（国家队申赎代理）", 24, "#222222", bold=True)
    cv.rect(1488, 13, 388, 23, fill=(240, 245, 238), r=5)
    cv.text(1496, 15, "收盘口径 · 15:00 终值 · 取数 %s" % q["close"]["snapshot_at"][11:], 9.6, (40, 110, 78), bold=True)

    cv.text(104, 52, "日线区间 2024-07-01 ~ 2026-11-11 ｜ 今日收盘：上证 %.2f（%+.2f%%）｜ 沪深300 %.2f（%+.2f%%）｜ "
            "深成指 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）" % (
                sh_c["price"], sh_c["pct"], hs_c["price"], hs_c["pct"],
                c["深证成指"]["price"], c["深证成指"]["pct"], c["创业板指"]["price"], c["创业板指"]["pct"]), 11, MUTED)
    cv.text(104, 72, "两市成交额 %.0f 亿（沪 %.0f + 深 %.0f）｜ 份额：26 只跟踪沪深300 的 ETF，季报 2024Q2~2026Q3 + "
            "快照 11-06、11-09、11-10、11-11，共 %d 个披露/快照点" % (
                sh_c["amt_yi"] + c["深证成指"]["amt_yi"], sh_c["amt_yi"], c["深证成指"]["amt_yi"],
                len(quarter) + len(snaps)), 11, MUTED)
    cv.text(104, 92, "左轴：点 ｜ 右轴：亿份 ｜ 红=份额上升（增持语义）绿=份额下降 ｜ 阴影=疑似增持区间（季末环比 ≥ +5%）", 11, MUTED)

    ly = 134
    cv.line(104, ly + 5, 138, ly + 5, "#2f2f2f", 2.4)
    cv.text(144, ly - 1, "上证指数（日收盘，左轴）", 11, INK)
    cv.line(372, ly + 5, 406, ly + 5, GRAY_IDX, 1.8)
    cv.text(412, ly - 1, "沪深300（日收盘，左轴，辅助）", 11, GRAY_IDX)
    cv.line(660, ly + 5, 694, ly + 5, UP_RED, 3.0)
    cv.text(700, ly - 1, "沪深300ETF合计份额（国家队申赎代理，右轴）", 11, UP_RED)
    cv.rect(1076, ly - 3, 26, 14, fill=SHADE, r=2)
    cv.text(1108, ly - 1, "疑似增持区间（阴影）", 11, MUTED)
    cv.dot(1290, ly + 4, 4, UP_RED)
    cv.text(1300, ly - 1, "f84 份额快照点", 11, MUTED)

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

    # 季报阶梯
    for i in range(len(quarter)):
        val = quarter[i]["share"]
        x = X(quarter[i]["date"])
        if i == 0:
            cv.line(x0, YR(val), x, YR(val), UP_RED, 3.0)
            continue
        prev = quarter[i - 1]["share"]
        in_col = UP_RED if (i < 2 or prev >= quarter[i - 2]["share"]) else DOWN_GREEN
        cv.line(X(quarter[i - 1]["date"]), YR(prev), x, YR(prev), in_col, 3.0)
        cv.line(x, YR(prev), x, YR(val), UP_RED if val >= prev else DOWN_GREEN, 3.0)

    # 季报 -> 11-06 快照：虚线（口径不同）
    xa, ya = X(quarter[-1]["date"]), YR(quarter[-1]["share"])
    xb, yb = X(s06["date"]), YR(s06["share"])
    dx, dy = xb - xa, yb - ya
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    t = 0.0
    while t < L:
        t2 = min(t + 9, L)
        cv.line(xa + ux * t, ya + uy * t, xa + ux * t2, ya + uy * t2, UP_RED, 2.6)
        t += 15

    # 11-06 -> 11-09 -> 11-10 -> 11-11：同口径（f84 收盘快照）实线
    xc, yc = X(s09["date"]), YR(s09["share"])
    xd, yd2 = X(s10["date"]), YR(s10["share"])
    xf, yf = X(s11["date"]), YR(s11["share"])
    cv.line(xb, yb, xc, yc, UP_RED if s09["share"] >= s06["share"] else DOWN_GREEN, 3.0)
    cv.line(xc, yc, xd, yd2, UP_RED if s10["share"] >= s09["share"] else DOWN_GREEN, 3.0)
    cv.line(xd, yd2, xf, yf, UP_RED if s11["share"] >= s10["share"] else DOWN_GREEN, 3.0)

    for i, g in enumerate([s for s in segs if s["pct"] >= 5]):
        xs, xe = X(g["start"]), X(g["end"])
        if xe - xs > 76:
            cv.text((xs + xe) / 2, y0 + 10, "%+d 亿份 / %+.1f%%" % (g["delta"], g["pct"]), 9.5,
                    (176, 62, 52), ha="middle")
        else:
            cv.text(xe - 4, y0 + 10 + (i % 2) * 16, "%+.1f%%" % g["pct"], 9, (176, 62, 52), ha="right")

    pk, lw = q["peak"], q["low"]
    for item, name, col2 in ((pk, "峰值", UP_RED), (lw, "低点", DOWN_GREEN)):
        x, y = X(item["date"]), YR(item["share"])
        cv.dot(x, y, 4.5, col2)
        if name == "峰值":
            cv.text(x + 8, y - 26, "%s %.1f 亿份（%s）" % (name, item["share"], item["date"]), 10, col2, bold=True)
        else:
            cv.text(x - 10, y - 30, "%s %.1f 亿份（%s）" % (name, item["share"], item["date"]), 10, col2,
                    ha="right", bold=True)

    col11 = UP_RED if s11["share"] >= s10["share"] else DOWN_GREEN
    cv.dot(xb, yb, 3.5, UP_RED)
    cv.dot(xc, yc, 3.5, UP_RED)
    cv.dot(xd, yd2, 3.5, UP_RED if s10["share"] >= s09["share"] else DOWN_GREEN)
    cv.dot(xf, yf, 5.0, col11)
    cv.line(xf - 150, yf + 66, xf - 8, yf + 6, (205, 160, 150), 1)
    cv.text(xf - 154, yf + 60, "11-11 收盘快照 %.2f 亿份" % s11["share"], 10.2, col11, ha="right", bold=True)
    cv.text(xf - 154, yf + 77, "较 11-10（%.2f）%+.2f 亿份（%+.2f%%）"
            % (s10["share"], s11["share"] - s10["share"], (s11["share"] / s10["share"] - 1) * 100),
            9, (170, 90, 80), ha="right")

    big = min([g for g in segs if g["kind"] == "q"], key=lambda g: g["pct"])
    cv.text(X(big["end"]) - 14, YR(big["share_start"]) + 26,
            "最大减持段 %s→%s：%+.1f 亿份（%+.1f%%）" % (big["start"], big["end"], big["delta"], big["pct"]),
            9.5, DOWN_GREEN, ha="right")

    # 今日收盘点
    x_e, y_e = X(DATE), YL(sh_c["price"])
    cv.dot(x_e, y_e, 5.5, "#2f2f2f")
    cv.text(x1, y1 + 22, "11-11 收盘：上证 %.2f（%+.2f%%）｜ 沪深300 %.2f（%+.2f%%）" % (
        sh_c["price"], sh_c["pct"], hs_c["price"], hs_c["pct"]), 9.6, INK, ha="right", bold=True)

    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01",
             "2025-10-08", "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-08", "2026-11-11"]
    for i, t2 in enumerate(ticks):
        if t2 >= dates[0]:
            x = X(t2)
            cav = dict(ha="middle") if i < len(ticks) - 1 else dict(ha="right")
            cv.line(x, y1, x, y1 + 4, (200, 200, 200), 1)
            cv.text(x if i < len(ticks) - 1 else x - 2, y1 + 8, t2[2:], 8.8, MUTED, **cav)
    cv.text(x0 - 10, y0 - 8, "上证点位", 9, MUTED, ha="right")
    cv.text(x1 + 10, y0 - 8, "合计份额（亿份）", 9, (170, 90, 80))

    yb2 = 942
    cv.text(104, yb2, "图注：份额为「跟踪沪深300 的 ETF」合计总份额（26 只），份额不含持有人身份，不能确认汇金/证金持股，"
            "也不等于申赎金额或二级市场买卖金额。", 9.6, MUTED)
    cv.text(104, yb2 + 18, "识别阈值：季末环比增幅 ≥ +5% 判为疑似增持区间；日频份额无公开接口（换手率反推法经季报校验失效），"
            "季度之间为阶梯直线、非逐日观测。", 9.6, MUTED)
    cv.text(104, yb2 + 36, "衔接方式：2026-09-30（季报）→ 11-06（f84 快照）为虚线（口径不同）；11-06 → 11-09 → 11-10 → 11-11 为同口径实线"
            "（均为 f84 收盘快照，份额数据截止 11-11）。", 9.6, MUTED)
    cv.text(104, yb2 + 54, "来源：天天基金 fundf10 gmbd（季报）、东方财富 f84（份额快照）、腾讯行情（收盘点位）、"
            "东方财富 push2his（日线）。非交易日不插值。不构成买卖建议。", 9.6, (150, 150, 150))


def build_html(q, png_path):
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    c = q["close"]["indices"]
    quarter, snaps = q["quarterly"], q["snap_series"]
    pk, lw, lt = q["peak"], q["low"], q["latest"]
    s06, s09, s10, s11 = snaps[0], snaps[1], snaps[2], snaps[3]
    rows = ""
    for g in q["segments"]:
        col = "#d0342c" if g["delta"] > 0 else "#1ba784"
        rows += ("<tr><td>%s → %s</td><td>%s</td><td class='num' style='color:%s'>%+.1f</td>"
                 "<td class='num' style='color:%s'>%+.1f%%</td></tr>"
                 % (g["start"], g["end"], "季报" if g["kind"] == "q" else "快照", col, g["delta"], col, g["pct"]))
    for a, b in ((s06, s09), (s09, s10), (s10, s11)):
        col = "#d0342c" if b["share"] >= a["share"] else "#1ba784"
        rows += ("<tr><td>%s → %s</td><td>快照→快照</td>"
                 "<td class='num' style='color:%s'>%+.2f</td><td class='num' style='color:%s'>%+.2f%%</td></tr>"
                 % (a["date"], b["date"], col, b["share"] - a["share"], col,
                    (b["share"] / a["share"] - 1) * 100))

    def colr(v):
        return "#d0342c" if v >= 0 else "#1ba784"

    kpi = [
        ("上证指数", "%.2f" % c["上证指数"]["price"], "%+.2f%%" % c["上证指数"]["pct"], colr(c["上证指数"]["pct"])),
        ("深证成指", "%.2f" % c["深证成指"]["price"], "%+.2f%%" % c["深证成指"]["pct"], colr(c["深证成指"]["pct"])),
        ("创业板指", "%.2f" % c["创业板指"]["price"], "%+.2f%%" % c["创业板指"]["pct"], colr(c["创业板指"]["pct"])),
        ("沪深300", "%.2f" % c["沪深300"]["price"], "%+.2f%%" % c["沪深300"]["pct"], colr(c["沪深300"]["pct"])),
        ("两市成交额", "%.0f 亿" % (c["上证指数"]["amt_yi"] + c["深证成指"]["amt_yi"]),
         "沪 %.0f + 深 %.0f" % (c["上证指数"]["amt_yi"], c["深证成指"]["amt_yi"]), "#222"),
        ("ETF 合计份额", "%.2f 亿份" % lt["share"],
         "11-10 %.2f → %+.2f" % (s10["share"], s11["share"] - s10["share"]), colr(s11["share"] - s10["share"])),
    ]
    kh = ""
    for a, b, s, col in kpi:
        kh += ("<div class='k'><div class='t'>%s</div><div class='v' style='color:%s'>%s</div>"
               "<div class='s'>%s</div></div>" % (a, col, b, s))

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-11 收盘 大盘日线与300ETF份额</title>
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
.k{{flex:1 1 175px;background:#faf8f5;border-radius:9px;padding:12px 14px}}
.k .t{{font-size:11.5px;color:#888}} .k .v{{font-size:20px;font-weight:700;margin-top:4px}} .k .s{{font-size:11px;color:#888;margin-top:4px}}
table{{border-collapse:collapse;width:100%;font-size:12.6px}}
th,td{{border-bottom:1px solid #eee;padding:6px 8px;text-align:left}}
th{{background:#faf8f5;color:#555}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.foot{{color:#8a8a8a;font-size:12px;margin-top:8px}}
</style></head><body><div class="wrap">
<h1>2026-11-11 收盘 · 上证指数日线 × 沪深300ETF合计份额</h1>
<div class="sub">收盘口径（15:00 终值）｜ 取数 {q['close']['snapshot_at']}｜ 日线 2024-07-01 ~ 2026-11-06 + 11-09、11-10、11-11 收盘点<br>
份额为「国家队申赎代理」，<b>不是汇金持仓</b>｜份额数据截止 <b>2026-11-11</b>（f84 当日收盘快照）</div>

<div class="card"><h2>一、今日收盘读数</h2><div class="kpi">{kh}</div>
<p class="foot">份额快照覆盖 26 只跟踪沪深300 的 ETF，今日 {q['close']['share_n']} 只全部取到；收盘口径，与季报口径不同。
今日份额 {s11['share']:.2f} 亿份，较 11-10（{s10['share']:.2f}）{s11['share'] - s10['share']:+.2f} 亿份。</p></div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="2026-11-11 收盘 大盘日线与300ETF份额" src="data:image/png;base64,{b64}"></div>
<div class="foot">原图 PNG：<code>2026-11-11_收盘_大盘日线与300ETF份额.png</code>（3800×2100）</div></div>

<div class="card"><h2>三、份额分期变化</h2>
<table><thead><tr><th>区间</th><th>口径</th><th class="num">变化（亿份）</th><th class="num">环比</th></tr></thead><tbody>{rows}</tbody></table>
<p class="foot">季报起点 {('%.1f' % quarter[0]['share'])} 亿份（2024-06-30）→ 今日快照 {('%.2f' % lt['share'])} 亿份（2026-11-11）；峰值 {pk['share']:.1f}（{pk['date']}）、低点 {lw['share']:.1f}（{lw['date']}）。</p></div>

<div class="card"><h2>四、口径与来源</h2>
<div class="warn">① 份额无持有人身份，<b>不能确认是汇金/证金</b>；② 份额×净值才是金额，且为申赎规模，<b>不等于二级市场买卖</b>；<br>
③ 份额为季报点 + f84 快照端点，季度之间不插值；④ 2026Q4 尚未披露，日频份额「暂未确认」。</div>
<table><thead><tr><th>项目</th><th>来源</th><th>取数时间</th></tr></thead><tbody>
<tr><td>收盘点位 / 成交额</td><td>腾讯行情 qt.gtimg.cn（经宽度缓存落盘）</td><td>{q['close']['snapshot_at']}</td></tr>
<tr><td>ETF 份额快照（f84）</td><td>东方财富 push2 stock/get</td><td>{q['close']['snapshot_at']}</td></tr>
<tr><td>ETF 季报份额</td><td>天天基金 fundf10 gmbd</td><td>2026-11-06 12:06</td></tr>
<tr><td>指数日线</td><td>东方财富 push2his kline</td><td>2026-11-06 12:01</td></tr>
</tbody></table></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本图仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""
    return html.replace("%%", "%")


def main():
    q = load()
    cv = Cv(W, H, mode="png")
    draw(cv, q)
    png = os.path.join(RD, "%s_收盘_大盘日线与300ETF份额.png" % DATE)
    cv.save_png(png)
    print("PNG:", png, os.path.getsize(png))
    html = build_html(q, png)
    hp = os.path.join(RD, "%s_收盘_大盘日线与300ETF份额.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))


if __name__ == "__main__":
    main()
