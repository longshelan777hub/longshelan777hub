#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-24 收盘版（三面板）：上证指数日线 / 富时中国A50 日线 / 沪深300ETF 合计份额。

口径：
  份额 = 季报阶梯（10 点）+ f84 快照端点，不插值、不用成交量÷换手率反推。
  A50  = 东财 100.XIN9 指数本身日线（新交所 A50 期货标的指数），非期货合约、非跟踪 ETF。
  前值日期一律读缓存里的实际快照日期，不硬编码。

输出：
  reports/2026-11-24_收盘_三面板_上证A50与300ETF份额.png
  reports/2026-11-24_收盘_三面板_上证A50与300ETF份额.html
"""

import base64
import glob
import importlib.util
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-24"

spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)
Cv = bw.Cv

UP_RED = (208, 52, 44)
DOWN_GREEN = (27, 167, 132)
INK = (34, 34, 34)
DARK = (47, 47, 47)
MUTED = (122, 122, 122)
GRID = (238, 238, 238)
SHADE = (251, 233, 230)
A50_BLUE = (43, 108, 176)

W, H = 1900, 1450
x0, x1 = 104, 1750
P1 = (200, 560)
P2 = (620, 900)
P3 = (960, 1290)

L_LO, L_HI = 2700, 4300
A_LO, A_HI = 11000, 16500
S_LO, S_HI = 500, 2900


def load():
    q = json.load(open(os.path.join(RD, "_cache", "etf300_share_q.json"), encoding="utf-8"))
    idx = {r["date"]: r["sh"] for r in q["index"]}
    pts = []
    for f in sorted(glob.glob(os.path.join(RD, "_cache", "index_*_close.json"))):
        d = os.path.basename(f)[len("index_"):-len("_close.json")]
        if d <= q["snapshot"]["date"] or d > DATE:
            continue
        pts.append((d, json.load(open(f, encoding="utf-8"))))
    snap_series = [{"date": q["snapshot"]["date"], "share": q["snapshot"]["share"], "n": q["snapshot"]["n"]}]
    for d, cc in pts:
        idx[d] = cc["indices"]["上证指数"]["price"]
        snap_series.append({"date": d, "share": cc["share_sum"], "n": cc["share_n"], "changed": cc.get("f84_changed")})
    q["close"] = pts[-1][1]
    q["dates"] = sorted(idx)
    q["sh"] = [idx[d] for d in q["dates"]]
    q["snap_series"] = snap_series
    q["shpct"] = [None] + [round((q["sh"][i] / q["sh"][i - 1] - 1) * 100, 2) for i in range(1, len(q["sh"]))]

    # A50：既有缓存日线（至 11-23）+ 11-24 收盘单行缓存，按日期对齐、不重复不跳空
    ab = json.load(open(os.path.join(RD, "_cache", "a50_flow_2026-11-23.json"), encoding="utf-8"))
    an = json.load(open(os.path.join(RD, "_cache", "a50_2026-11-24.json"), encoding="utf-8"))
    amap = {r["date"]: r["close"] for r in ab["index"]}
    last = ab["index"][-1]
    assert an["date"] == DATE and an["prev_date"] == last["date"], "A50 新行与既有曲线不连续"
    assert abs(an["prev_close"] - last["close"]) < 1e-6, "A50 前收与既有末点不一致"
    amap[an["date"]] = an["close"]
    miss = [d for d in q["dates"] if d not in amap]
    assert not miss, "A50 缺日期：%s" % miss
    q["a50"] = [amap[d] for d in q["dates"]]
    q["a50pct"] = [None] + [round((q["a50"][i] / q["a50"][i - 1] - 1) * 100, 2) for i in range(1, len(q["dates"]))]
    q["a50meta"] = an
    q["a50snap"] = ab["snapshot_at"]

    step, qi = [], 0
    for d in q["dates"]:
        while qi + 1 < len(q["quarterly"]) and q["quarterly"][qi + 1]["date"] <= d:
            qi += 1
        step.append(q["quarterly"][qi]["share"])
    q["step"] = step
    return q


def nearest_idx(dates, d):
    k = 0
    for i, x in enumerate(dates):
        if x <= d:
            k = i
        else:
            break
    return k


def geo(q):
    n = len(q["dates"]) - 1
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    dates = q["dates"]

    def X(d):
        return xs[nearest_idx(dates, d)]

    yL = lambda v: P1[1] - (v - L_LO) / (L_HI - L_LO) * (P1[1] - P1[0])
    yA = lambda v: P2[1] - (v - A_LO) / (A_HI - A_LO) * (P2[1] - P2[0])
    yS = lambda v: P3[1] - (v - S_LO) / (S_HI - S_LO) * (P3[1] - P3[0])
    return {"n": n, "xs": xs, "X": X, "yL": yL, "yA": yA, "yS": yS}


def text_w(s, size):
    """粗略估算文本像素宽：中文按 1.0×字号，西文按 0.55×字号。"""
    return sum(size * (1.0 if ord(ch) > 127 else 0.55) for ch in s)


def dashline(cv, x1_, y1_, x2_, y2_, color, sw=1.0, seg=8, gap=6):
    """按线段方向切段绘制虚线。Cv.dash 在 PNG 模式对斜线按 y 步进，会画成横条阶梯。"""
    import math
    L = math.hypot(x2_ - x1_, y2_ - y1_)
    if L <= 0:
        return
    ux, uy = (x2_ - x1_) / L, (y2_ - y1_) / L
    t = 0.0
    while t < L:
        t2 = min(t + seg, L)
        cv.line(x1_ + ux * t, y1_ + uy * t, x1_ + ux * t2, y1_ + uy * t2, color, sw)
        t += seg + gap


def draw(cv, q):
    g = geo(q)
    X, yL, yA, yS = g["X"], g["yL"], g["yA"], g["yS"]
    dates, sh, a50 = q["dates"], q["sh"], q["a50"]
    c = q["close"]["indices"]
    quarter, snaps = q["quarterly"], q["snap_series"]
    s_l, s_p = snaps[-1], snaps[-2]
    s06 = snaps[0]
    am = q["a50meta"]

    cv.text(104, 14, "2026-11-24 收盘  上证指数 ｜ 富时中国A50 ｜ 沪深300ETF 合计份额（26 只）", 22, INK, bold=True)
    cv.rect(1560, 12, 316, 24, fill=(240, 245, 238), r=5)
    cv.text(1568, 15, "收盘口径 · 15:00 终值 · 取数 %s" % q["close"]["snapshot_at"][11:], 9.4,
            (40, 110, 78), bold=True)

    cv.text(104, 50, "日线 2024-07-01 ~ %s（%d 个交易日）｜ 今日：上证 %.2f（%+.2f%%）｜ "
            "富时A50 %.2f（%+.2f%%）｜ 深成指 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）" % (
                dates[-1], len(dates), sh[-1], q["shpct"][-1], a50[-1], q["a50pct"][-1],
                c["深证成指"]["price"], c["深证成指"]["pct"],
                c["创业板指"]["price"], c["创业板指"]["pct"]), 11, MUTED)
    cv.text(104, 70, "两市成交额 %.0f 亿（沪 %.0f + 深 %.0f）｜ 300ETF 合计份额 %.2f 亿份（较 %s %+.2f 亿份）" % (
        c["上证指数"]["amt_yi"] + c["深证成指"]["amt_yi"], c["上证指数"]["amt_yi"],
        c["深证成指"]["amt_yi"], s_l["share"], s_p["date"][5:], s_l["share"] - s_p["share"]), 11, MUTED)
    cv.text(104, 90, "①左轴：上证点位 ｜ ②右轴：A50 点位 ｜ ③右轴：亿份 ｜ 红=份额上升，绿=份额下降 ｜ "
            "份额为季报阶梯 + f84 快照端点，不插值", 11, MUTED)

    ly = 130
    cv.line(104, ly + 5, 138, ly + 5, DARK, 2.4)
    cv.text(144, ly - 1, "上证指数（日收盘，左轴）", 11, INK)
    cv.line(356, ly + 5, 390, ly + 5, A50_BLUE, 2.4)
    cv.text(396, ly - 1, "富时中国A50（右轴）", 11, A50_BLUE)
    cv.line(580, ly + 5, 614, ly + 5, UP_RED, 3.0)
    cv.text(620, ly - 1, "沪深300ETF合计份额（26 只，右轴）", 11, UP_RED)
    cv.rect(916, ly - 3, 26, 14, fill=SHADE, r=2)
    cv.text(948, ly - 1, "单季增持 > 5% 的区间", 11, MUTED)
    cv.dot(112, 158, 4, UP_RED)
    cv.text(122, 154, "f84 份额快照点", 11, MUTED)

    # ---------- 面板 1：上证 ----------
    cv.rect(x0 - 1, P1[0] - 1, (x1 - x0) + 2, (P1[1] - P1[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P1[0] - 20, "① 上证指数日线（左轴）", 12, INK, bold=True)
    v = L_LO
    while v <= L_HI + 1:
        y = yL(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += 400
    cv.poly([(g["xs"][i], yL(sh[i])) for i in range(len(sh))], DARK, 1.9)
    cv.dot(g["xs"][-1], yL(sh[-1]), 5.2, DARK)
    cv.text(g["xs"][-1] - 14, yL(sh[-1]) + 18, "%.2f" % sh[-1], 11, DARK, ha="right", bold=True)
    cv.text(x0 - 10, P1[0] - 20, "上证点位", 9, MUTED, ha="right")

    # ---------- 面板 2：富时中国A50 ----------
    cv.rect(x0 - 1, P2[0] - 1, (x1 - x0) + 2, (P2[1] - P2[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P2[0] - 20, "② 富时中国A50 日线（东财 100.XIN9 指数本身，非期货，右轴）", 12, INK, bold=True)
    v = A_LO
    while v <= A_HI + 1:
        y = yA(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, (70, 110, 155))
        v += 1000
    cv.poly([(g["xs"][i], yA(a50[i])) for i in range(len(a50))], A50_BLUE, 1.7)
    cv.dot(g["xs"][-1], yA(a50[-1]), 5.0, A50_BLUE)
    cv.text(g["xs"][-1] - 14, yA(a50[-1]) + 20, "%.2f  %+.2f%%" % (a50[-1], q["a50pct"][-1]),
            10.5, A50_BLUE, ha="right", bold=True)
    cv.text(x1 + 10, P2[0] - 20, "A50 点位", 9, (70, 110, 155))

    # ---------- 面板 3：300ETF 合计份额 ----------
    cv.rect(x0 - 1, P3[0] - 1, (x1 - x0) + 2, (P3[1] - P3[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P3[0] - 20, "③ 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴）", 12, INK, bold=True)
    v = S_LO
    while v <= S_HI + 1:
        y = yS(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 500

    for gseg in q["segments"]:
        if gseg["pct"] >= 5:
            cv.rect(X(gseg["start"]), P3[0], X(gseg["end"]) - X(gseg["start"]), P3[1] - P3[0],
                    fill=SHADE, r=0)

    for i in range(len(quarter)):
        val = quarter[i]["share"]
        x = X(quarter[i]["date"])
        if i == 0:
            cv.line(x0, yS(val), x, yS(val), UP_RED, 3.0)
            continue
        pv = quarter[i - 1]["share"]
        incol = UP_RED if (i < 2 or pv >= quarter[i - 2]["share"]) else DOWN_GREEN
        cv.line(X(quarter[i - 1]["date"]), yS(pv), x, yS(pv), incol, 3.0)
        cv.line(x, yS(pv), x, yS(val), UP_RED if val >= pv else DOWN_GREEN, 3.0)

    # 季报末点 → 11-06 快照：虚线连接（不插值，仅示意）
    xa, ya = X(quarter[-1]["date"]), yS(quarter[-1]["share"])
    xb, yb2 = X(s06["date"]), yS(s06["share"])
    dashline(cv, xa, ya, xb, yb2, (200, 150, 145), 2.0, seg=8, gap=6)
    cv.text(xa - 10, ya - 20, "季报 → 快照（虚线，不插值）", 9, (170, 110, 100), ha="right")

    px_, py_, pv = xb, yb2, s06["share"]
    for s in snaps[1:]:
        xn, yn = X(s["date"]), yS(s["share"])
        cv.line(px_, py_, xn, yn, UP_RED if s["share"] >= pv else DOWN_GREEN, 3.0)
        cv.dot(xn, yn, 3.5, UP_RED if s["share"] >= pv else DOWN_GREEN)
        px_, py_, pv = xn, yn, s["share"]

    for i, gseg in enumerate([s for s in q["segments"] if s["pct"] >= 5]):
        xs, xe = X(gseg["start"]), X(gseg["end"])
        if xe - xs > 88:
            cv.text((xs + xe) / 2, P3[0] + 8, "%+d 亿份 / %+.1f%%" % (gseg["delta"], gseg["pct"]), 9.5,
                    (176, 62, 52), ha="middle")
        else:
            cv.text(xe - 4, P3[0] + 8 + (i % 2) * 15, "%+.1f%%" % gseg["pct"], 9, (176, 62, 52), ha="right")

    pk, lw = q["peak"], q["low"]
    cv.dot(X(pk["date"]), yS(pk["share"]), 4.5, UP_RED)
    cv.text(X(pk["date"]) + 8, yS(pk["share"]) + 8, "峰值 %.1f 亿份（%s）" % (pk["share"], pk["date"]),
            9.6, UP_RED, bold=True)
    cv.dot(X(lw["date"]), yS(lw["share"]), 4.5, DOWN_GREEN)
    cv.text(X(lw["date"]) - 10, yS(lw["share"]) - 22, "低点 %.1f 亿份（%s）" % (lw["share"], lw["date"]),
            9.6, DOWN_GREEN, ha="right", bold=True)

    # 快照端点标注：白底放末点左上方（11-06 起快照在末段挤成竖条），避开曲线与右轴刻度
    col_now = UP_RED if s_l["share"] >= s_p["share"] else DOWN_GREEN
    lab1 = "%s 收盘快照 %.2f 亿份" % (s_l["date"], s_l["share"])
    lab2 = ("较 %s（%.2f）%+.2f 亿份（%+.2f%%）"
            % (s_p["date"], s_p["share"], s_l["share"] - s_p["share"],
               (s_l["share"] / s_p["share"] - 1) * 100))
    tw = max(text_w(lab1, 10), text_w(lab2, 9)) + 16
    bx, by = px_ - 26 - tw, py_ - 50
    cv.rect(bx, by, tw, 34, fill=(255, 255, 255), r=4, stroke=(224, 214, 210))
    cv.text(bx + tw - 7, by + 4, lab1, 10, col_now, ha="right", bold=True)
    cv.text(bx + tw - 7, by + 19, lab2, 9, (170, 90, 80), ha="right")
    cv.line(bx + tw, by + 33, px_ - 2, py_ - 4, (205, 160, 150), 1)

    # ---------- X 轴 ----------
    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01",
             "2025-10-08", "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-08",
             "2026-11-24"]
    for i, t2 in enumerate(ticks):
        if t2 < dates[0]:
            continue
        x = X(t2)
        cv.line(x, P3[1], x, P3[1] + 4, (200, 200, 200), 1)
        if i < len(ticks) - 1:
            cv.text(x, P3[1] + 7, t2[2:], 8.8, MUTED, ha="middle")
        else:
            cv.text(x - 2, P3[1] + 7, t2[2:], 8.8, MUTED, ha="right")
    cv.text(x1 + 10, P3[0] - 20, "合计份额（亿份）", 9, (170, 90, 80))

    # ---------- 轴下数值行 ----------
    cv.text(104, P3[1] + 26,
            "11-24 收盘：上证 %.2f（%+.2f%%）｜ A50 %.2f（%+.2f%%）｜ 300ETF 份额 %.2f 亿份"
            "（较 %s %+.2f 亿份）｜ 26 只有 %s 只当日份额变动" % (
                sh[-1], q["shpct"][-1], a50[-1], q["a50pct"][-1], s_l["share"], s_p["date"][5:],
                s_l["share"] - s_p["share"], s_l.get("changed", "—")), 10, INK, bold=True)

    # ---------- 图注 ----------
    yb = P3[1] + 52
    notes = [
        "富时中国A50：东财 100.XIN9 指数本身日线（新交所 A50 期货标的指数），非期货合约、非 512550/512150 跟踪 ETF；"
        "%s 收 %.2f，较 %s 的 %.2f %+.2f（%+.2f%%）。" % (
            am["date"], am["close"], am["prev_date"], am["prev_close"],
            am["close"] - am["prev_close"], am["pct"]),
        "份额：跟踪沪深300 的 ETF 合计总份额（26 只），不含持有人身份，不能确认汇金/证金持仓，也不等于申赎金额；"
        "份额 = 季报期末总份额阶梯 + f84 每日快照端点，季度之间不插值。",
        "数据来源：腾讯行情（上证收盘）、东方财富 push2his kline（A50 日线 secid=100.XIN9）、"
        "东方财富 f84（份额快照）、天天基金 fundf10（季报份额）。非交易日不插值。",
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(notes):
        cv.text(104, yb + i * 18, s, 9.6, MUTED if i < len(notes) - 1 else (150, 150, 150))


JS = r"""
(function () {
  'use strict';
  var D = window.__CHART_DATA__;
  function boot() {
    var svg = document.getElementById('chart'), tip = document.getElementById('tip'),
        cross = document.getElementById('cross'), hit = document.getElementById('hit');
    if (!svg || !tip || !D || !hit) { return; }
    var N = D.dates.length, xs = D.xs, box = D.box;
    function px(e) {
      var p = svg.createSVGPoint();
      p.x = e.clientX; p.y = e.clientY;
      return p.matrixTransform(svg.getScreenCTM().inverse());
    }
    function idxAt(x) {
      var lo = 0, hi = N - 1;
      if (x <= xs[0]) { return 0; }
      if (x >= xs[N - 1]) { return N - 1; }
      while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (xs[mid] <= x) { lo = mid; } else { hi = mid; } }
      return (x - xs[lo] < xs[hi] - x) ? lo : hi;
    }
    function pct(v) { return v == null ? '—' : (v >= 0 ? '+' : '') + v.toFixed(2) + '%'; }
    function show(i) {
      var d = D.dates[i], share = D.snap[d];
      cross.setAttribute('x1', xs[i]); cross.setAttribute('x2', xs[i]);
      cross.setAttribute('y1', box.top); cross.setAttribute('y2', box.bot);
      cross.setAttribute('opacity', '1');
      var lines = '<div class="h">' + d + '</div>' +
        '<div class="r"><span>上证指数</span><b>' + D.sh[i].toFixed(2) + '  ' + pct(D.shpct[i]) + '</b></div>' +
        '<div class="r"><span>富时中国A50</span><b style="color:#8fb8e6">' + D.a50[i].toFixed(2) + '  ' + pct(D.a50pct[i]) + '</b></div>';
      if (share != null) {
        lines += '<div class="r"><span>300ETF 合计份额</span><b style="color:#ff8f85">' + share.toFixed(2) + ' 亿份</b></div>';
      } else {
        lines += '<div class="r"><span>300ETF 合计份额</span><b>季报阶梯（当日无快照）</b></div>';
      }
      tip.innerHTML = lines;
      tip.style.display = 'block';
      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var tx = e0.clientX + 16, ty = e0.clientY + 14;
      if (tx + tw > window.innerWidth - 8) { tx = e0.clientX - tw - 16; }
      if (ty + th > window.innerHeight - 8) { ty = e0.clientY - th - 14; }
      tip.style.left = tx + 'px'; tip.style.top = ty + 'px';
    }
    var e0 = { clientX: 0, clientY: 0 };
    function move(e) {
      e0 = e;
      var p = px(e);
      if (p.x < box.x0 || p.x > box.x1) { hide(); return; }
      show(idxAt(p.x));
    }
    function hide() { tip.style.display = 'none'; cross.setAttribute('opacity', '0'); }
    document.addEventListener('mousemove', move, true);
    document.addEventListener('pointermove', move, true);
    document.addEventListener('touchmove', function (e) {
      if (e.touches && e.touches[0]) { move(e.touches[0]); }
    }, true);
    document.addEventListener('mouseleave', hide, true);
    svg.addEventListener('mouseleave', hide);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else { boot(); }
})();
"""


def build(q):
    cv = Cv(W, H, mode="png")
    draw(cv, q)
    png = os.path.join(RD, "%s_收盘_三面板_上证A50与300ETF份额.png" % DATE)
    cv.img.save(png)

    sv = Cv(W, H, mode="svg")
    draw(sv, q)
    g = geo(q)
    snapmap = {s["date"]: s["share"] for s in q["snap_series"]}
    data = {"dates": q["dates"], "sh": q["sh"], "shpct": q["shpct"],
            "a50": q["a50"], "a50pct": q["a50pct"],
            "snap": snapmap,
            "xs": [round(v, 2) for v in g["xs"]],
            "box": {"x0": x0, "x1": x1, "top": P1[0], "bot": P3[1]},
            "w": W, "h": H}
    svg = ('<svg id="chart" viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg" '
           'font-family="-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Microsoft YaHei\',sans-serif">'
           '<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>%s'
           '<g id="ov"><line id="cross" x1="0" y1="0" x2="0" y2="0" stroke="#9aa3ad" stroke-width="1" '
           'stroke-dasharray="4 3" opacity="0"/></g>'
           '<rect id="hit" x="0" y="0" width="%d" height="%d" fill="transparent" pointer-events="all"/></svg>'
           % (W, H, W, H, "".join(sv.els), W, H))

    b64 = base64.b64encode(open(png, "rb").read()).decode()
    c = q["close"]["indices"]
    s_l, s_p = q["snap_series"][-1], q["snap_series"][-2]
    am = q["a50meta"]
    rows = ""
    for s in reversed(q["snap_series"]):
        rows += ("<tr><td>%s</td><td class='num'>%.2f</td><td class='num'>%d</td></tr>"
                 % (s["date"], s["share"], s["n"]))
    html = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@DATE@@ 收盘 三面板 上证·A50·300ETF合计份额</title>
<style>
:root{--ink:#222;--muted:#7a7a7a;--red:#d0342c;--blue:#2b6cb0;--line:#e6e6e6}
*{box-sizing:border-box}
body{margin:0;background:#f6f6f4;color:var(--ink);
 font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1900px;margin:0 auto;padding:18px}
.card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px 18px;
 box-shadow:0 1px 3px rgba(0,0,0,.04)}
h1{font-size:19px;margin:6px 0 10px}
.sub{color:var(--muted);font-size:12.5px;line-height:1.7;margin-bottom:6px}
svg{width:100%;height:auto;display:block}
#tip{position:fixed;display:none;z-index:99;background:rgba(30,30,32,.94);color:#fff;
 font-size:12px;line-height:1.6;padding:8px 10px;border-radius:8px;pointer-events:none;
 box-shadow:0 4px 14px rgba(0,0,0,.18);white-space:nowrap}
#tip .h{font-weight:700;margin-bottom:3px;color:#cfd8e3}
#tip .r{display:flex;justify-content:space-between;gap:14px}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin-top:8px}
th,td{border-bottom:1px solid #eee;padding:5px 8px;text-align:left}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.note{color:var(--muted);font-size:12px;line-height:1.7;margin-top:10px}
img{width:100%;height:auto;border:1px solid var(--line);border-radius:10px;margin-top:10px}
details{margin-top:10px}summary{cursor:pointer;color:var(--muted);font-size:12.5px}
@media (max-width:760px){h1{font-size:16px}.wrap{padding:8px}}
</style></head><body><div class="wrap"><div class="card">
<h1>@@DATE@@ 收盘 ｜ 上证指数 · 富时中国A50 · 沪深300ETF 合计份额（26 只）</h1>
<div class="sub">上证 <b>@@SH@@（@@SHPCT@@）</b>｜A50 <b>@@A50@@（@@A50PCT@@）</b>｜深成指 @@SZ@@（@@SZPCT@@）｜创业板 @@CY@@（@@CYPCT@@）｜两市成交额 @@AMT@@ 亿<br>
300ETF 合计份额 <b>@@SHARE@@ 亿份</b>（26 只，较 @@PREVDATE@@ @@PREVSHARE@@ @@DIFF@@ 亿份）｜A50 较 @@A50PREVDATE@@ @@A50PREV@@ @@A50DIFF@@｜收盘口径 · 15:00 终值 · 取数 @@AT@@</div>
<div id="tip"></div>
<noscript><div class="note">当前浏览器未启用 JavaScript，悬停交互不可用；可查看文末折叠的静态图，或直接打开同名 PNG 文件。</div></noscript>
@@SVG@@
<div class="note">鼠标在图上移动：竖线对齐当日，提示框显示当日上证点位、A50 点位与份额。A50 为东财 100.XIN9 指数本身（非期货、非跟踪 ETF）；份额为季报阶梯 + f84 快照端点，季度之间不插值。</div>
<h1 style="font-size:16px;margin-top:18px">逐日份额快照</h1>
<table><thead><tr><th>日期</th><th class="num">合计份额（亿份）</th><th class="num">只数</th></tr></thead>
<tbody>@@ROWS@@</tbody></table>
<div class="note">来源：腾讯行情（上证收盘）、东方财富 push2his kline（A50 日线 secid=100.XIN9）、东方财富 f84（份额快照）、天天基金 fundf10（季报份额）。非交易日不插值。
本图仅用于市场观察与信息整理，不构成投资建议。</div>
<details><summary>静态图（PNG，便于转发）</summary><img alt="静态图" src="data:image/png;base64,@@B64@@"></details>
</div></div>
<script>window.__CHART_DATA__=@@DATA@@;</script>
<script>@@JS@@</script>
</body></html>"""
    html = (html
            .replace("@@DATE@@", DATE)
            .replace("@@SH@@", "%.2f" % c["上证指数"]["price"])
            .replace("@@SHPCT@@", "%+.2f%%" % c["上证指数"]["pct"])
            .replace("@@A50@@", "%.2f" % am["close"])
            .replace("@@A50PCT@@", "%+.2f%%" % am["pct"])
            .replace("@@SZ@@", "%.2f" % c["深证成指"]["price"])
            .replace("@@SZPCT@@", "%+.2f%%" % c["深证成指"]["pct"])
            .replace("@@CY@@", "%.2f" % c["创业板指"]["price"])
            .replace("@@CYPCT@@", "%+.2f%%" % c["创业板指"]["pct"])
            .replace("@@AMT@@", "%.0f" % (c["上证指数"]["amt_yi"] + c["深证成指"]["amt_yi"]))
            .replace("@@SHARE@@", "%.2f" % s_l["share"])
            .replace("@@PREVDATE@@", s_p["date"])
            .replace("@@PREVSHARE@@", "%.2f" % s_p["share"])
            .replace("@@DIFF@@", "%+.2f" % (s_l["share"] - s_p["share"]))
            .replace("@@A50PREVDATE@@", am["prev_date"])
            .replace("@@A50PREV@@", "%.2f" % am["prev_close"])
            .replace("@@A50DIFF@@", "%+.2f" % (am["close"] - am["prev_close"]))
            .replace("@@AT@@", q["close"]["snapshot_at"])
            .replace("@@SVG@@", svg)
            .replace("@@ROWS@@", rows)
            .replace("@@B64@@", b64)
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False))
            .replace("@@JS@@", JS))
    hp = os.path.join(RD, "%s_收盘_三面板_上证A50与300ETF份额.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("PNG:", png, os.path.getsize(png))
    print("HTML:", hp, os.path.getsize(hp))
    print("今日 上证 %.2f %+.2f%% | A50 %.2f %+.2f%% (%+.2f) | 份额 %.2f (%+.2f) | "
          "份额前值 %s %.2f | A50 前值 %s %.2f | 有变动 %s/26" % (
              q["sh"][-1], q["shpct"][-1], q["a50"][-1], q["a50pct"][-1],
              q["a50"][-1] - q["a50meta"]["prev_close"],
              s_l["share"], s_l["share"] - s_p["share"], s_p["date"], s_p["share"],
              am["prev_date"], am["prev_close"], s_l.get("changed")))


if __name__ == "__main__":
    build(load())
