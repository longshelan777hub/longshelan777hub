#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-24 收盘版：上证指数 × 富时中国A50 指数 × 沪深300ETF合计份额 × A50 成分股主力净流入。

输入（本地缓存）：
  _cache/etf300_share_q.json           季报期末总份额（26 只）+ 2026-11-06 快照 + 2024-07~2026-11-06 指数日线
  _cache/index_2026-11-XX_close.json   11-09 起每日收盘指数 + f84 份额快照
  _cache/a50_flow_2026-11-24.json      富时A50 指数日线（至前一交易日）+ 50 只成分股主力净流入日频合计
  _cache/a50_2026-11-24.json           当日 A50 收盘单行（含 prev_date / prev_close）

口径：
  份额 = 季报阶梯（10 点）+ f84 快照端点，不插值、不用成交量÷换手率反推。
  A50 指数 = 东财 100.XIN9 指数本身（非期货、非跟踪 ETF）。
  A50 资金流 = 50 只成分股「超大单+大单」净额按日合计（东财 fflow），接口仅提供 2026-05-20 起。

输出：
  reports/2026-11-24_收盘_四要素_上证A50日线_300ETF份额_A50资金.png   静态分享图
  reports/2026-11-24_收盘_四要素_上证A50日线_300ETF份额_A50资金.html  可交互（内联 SVG + 原生 JS，无外链）
"""

import base64
import glob
import importlib.util
import json
import math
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

W, H = 1900, 1270
x0, x1 = 104, 1750
P1 = (214, 650)
P2 = (700, 872)
P3 = (922, 1062)

L_LO, L_HI = 2700, 4300
A_LO, A_HI = 11000, 16500
S_LO, S_HI = 500, 2900
F_LO, F_HI = -450, 300


def load():
    q = json.load(open(os.path.join(RD, "_cache", "etf300_share_q.json"), encoding="utf-8"))
    pts = []
    for f in sorted(glob.glob(os.path.join(RD, "_cache", "index_*_close.json"))):
        d = os.path.basename(f)[len("index_"):-len("_close.json")]
        if d <= q["snapshot"]["date"]:
            continue
        pts.append((d, json.load(open(f, encoding="utf-8"))))
    for d, cc in pts:
        q["index"].append({"date": d, "sh": cc["indices"]["上证指数"]["price"]})
    q["close"] = pts[-1][1]
    q["snap_series"] = [q["snapshot"]] + [{"date": d, "share": cc["share_sum"], "n": cc["share_n"]}
                                          for d, cc in pts]
    q["latest"] = q["snap_series"][-1]

    a = json.load(open(os.path.join(RD, "_cache", "a50_flow_2026-11-24.json"), encoding="utf-8"))
    # A50 指数日线缓存只到前一交易日，当日收盘取自单行缓存，接到序列末尾
    an = json.load(open(os.path.join(RD, "_cache", "a50_2026-11-24.json"), encoding="utf-8"))
    assert an["date"] == DATE, "A50 单行缓存的日期不是 %s" % DATE
    assert an["prev_date"] == a["index"][-1]["date"], "A50 新行与既有日线末点不连续"
    assert abs(an["prev_close"] - a["index"][-1]["close"]) < 1e-6, "A50 前收与既有末点收盘不一致"
    a["index"].append({"date": an["date"], "close": an["close"]})
    q["a50meta"] = a
    q["a50row"] = an
    dates = [r["date"] for r in q["index"]]
    amap = {r["date"]: r["close"] for r in a["index"]}
    miss = [d for d in dates if d not in amap]
    assert not miss, "合并后 A50 缺日期：%s" % miss
    assert dates[-1] == DATE, "上证/份额序列末日不是 %s" % DATE
    assert dates[-2] == an["prev_date"], "上证序列前值日与 A50 前值日不一致"
    assert q["snap_series"][-1]["date"] == DATE, "份额快照末日不是 %s" % DATE
    q["dates"] = dates
    q["sh"] = [r["sh"] for r in q["index"]]
    q["a50"] = [amap[d] for d in dates]
    q["a50pct"] = [None] + [round((q["a50"][i] / q["a50"][i - 1] - 1) * 100, 2)
                            for i in range(1, len(dates))]
    q["shpct"] = [None] + [round((q["sh"][i] / q["sh"][i - 1] - 1) * 100, 2)
                           for i in range(1, len(dates))]
    q["flowmap"] = {r["date"]: r["sum_yi"] for r in a["flow"]}
    q["flowdates"] = [r["date"] for r in a["flow"]]
    # 季报阶梯值（按日）
    step, down = [], q["quarterly"][0]["share"]
    qi = 0
    for d in dates:
        while qi + 1 < len(q["quarterly"]) and q["quarterly"][qi + 1]["date"] <= d:
            qi += 1
            down = q["quarterly"][qi]["share"]
        step.append(down)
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


def XD(i, n):
    return x0 + (x1 - x0) * i / n


def geo(q):
    n = len(q["dates"]) - 1
    xs = [XD(i, n) for i in range(n + 1)]
    dates = q["dates"]

    def X(d):
        return xs[nearest_idx(dates, d)]

    yL = lambda v: P1[1] - (v - L_LO) / (L_HI - L_LO) * (P1[1] - P1[0])
    yA = lambda v: P1[1] - (v - A_LO) / (A_HI - A_LO) * (P1[1] - P1[0])
    yS = lambda v: P2[1] - (v - S_LO) / (S_HI - S_LO) * (P2[1] - P2[0])
    yF = lambda v: P3[1] - (v - F_LO) / (F_HI - F_LO) * (P3[1] - P3[0])
    return {"n": n, "xs": xs, "X": X, "yL": yL, "yA": yA, "yS": yS, "yF": yF}


def pctstr(v):
    return "%+.2f%%" % v


def col_of(v):
    return UP_RED if v >= 0 else DOWN_GREEN


def draw(cv, q):
    g = geo(q)
    X, yL, yA, yS, yF = g["X"], g["yL"], g["yA"], g["yS"], g["yF"]
    dates, sh, a50 = q["dates"], q["sh"], q["a50"]
    c = q["close"]["indices"]
    quarter, snaps = q["quarterly"], q["snap_series"]
    s_l, s_p = snaps[-1], snaps[-2]
    s06 = snaps[0]
    a50meta = q["a50meta"]
    arow = q["a50row"]
    flow_today = q["flowmap"][DATE]
    etf_flow = a50meta["etf_flow"]

    # ---------- 标题 ----------
    cv.text(104, 14, "%s 收盘  上证 × 富时A50 日线 ｜ 300ETF 合计份额 ｜ A50 成分股主力净流入" % DATE,
            22, INK, bold=True)
    cv.rect(1560, 12, 316, 24, fill=(240, 245, 238), r=5)
    cv.text(1568, 15, "收盘口径 · 15:00 终值 · 取数 %s" % q["close"]["snapshot_at"][11:], 9.4,
            (40, 110, 78), bold=True)

    cv.text(104, 50, "日线 %s ~ %s（%d 个交易日）｜ 今日：上证 %.2f（%+.2f%%）｜ "
            "富时中国A50 %.2f（%+.2f%%）｜ 深成指 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）" % (
                dates[0], dates[-1], len(dates), c["上证指数"]["price"], c["上证指数"]["pct"], a50[-1], q["a50pct"][-1],
                c["深证成指"]["price"], c["深证成指"]["pct"],
                c["创业板指"]["price"], c["创业板指"]["pct"]), 11, MUTED)
    cv.text(104, 70, "两市成交额 %.0f 亿（沪 %.0f + 深 %.0f）｜ 300ETF 合计份额 %.2f 亿份（较 %s %+.2f 亿份）｜ "
            "A50 成分股主力净流入 %+.2f 亿元" % (
                c["上证指数"]["amt_yi"] + c["深证成指"]["amt_yi"], c["上证指数"]["amt_yi"],
                c["深证成指"]["amt_yi"], s_l["share"], s_p["date"][5:], s_l["share"] - s_p["share"],
                flow_today), 11, MUTED)
    cv.text(104, 90, "左轴：上证点位 ｜ 内右轴：A50 点位 ｜ 中段右轴：亿份 ｜ 下段右轴：亿元 ｜ "
            "红=份额上升/净流入，绿=份额下降/净流出", 11, MUTED)

    # ---------- 图例 ----------
    ly = 130
    cv.line(104, ly + 5, 138, ly + 5, DARK, 2.4)
    cv.text(144, ly - 1, "上证指数（日收盘，左轴）", 11, INK)
    cv.line(400, ly + 5, 434, ly + 5, A50_BLUE, 2.2)
    cv.text(440, ly - 1, "富时中国A50指数（日收盘，右轴；指数本身，非期货、非跟踪ETF）", 11, A50_BLUE)
    cv.line(1000, ly + 5, 1034, ly + 5, UP_RED, 3.0)
    cv.text(1040, ly - 1, "沪深300ETF合计份额（26 只，右轴）", 11, UP_RED)
    cv.rect(1420, ly - 3, 26, 14, fill=SHADE, r=2)
    cv.text(1452, ly - 1, "疑似增持区间", 11, MUTED)

    ly2 = 154
    cv.dot(112, ly2 + 4, 4, UP_RED)
    cv.text(122, ly2 - 1, "f84 份额快照点", 11, MUTED)
    cv.rect(300, ly2 - 2, 10, 12, fill=UP_RED, r=1)
    cv.rect(312, ly2 - 2, 10, 12, fill=DOWN_GREEN, r=1)
    cv.text(328, ly2 - 1, "A50 成分股主力净流入（亿元）：红=净流入、绿=净流出", 11, MUTED)
    cv.dash(742, ly2 + 5, 776, ly2 + 5, (190, 190, 190), 1.2)
    cv.text(782, ly2 - 1, "0 轴 ｜ 资金流接口自 2026-05-20 起，此前不显示、不插值", 11, MUTED)

    # ---------- 面板 1：指数 ----------
    cv.rect(x0 - 1, P1[0] - 1, (x1 - x0) + 2, (P1[1] - P1[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P1[0] - 20, "① 指数日线：上证指数（左轴） ／ 富时中国A50（右轴，指数现货点位）", 12, INK, bold=True)

    v = L_LO
    while v <= L_HI + 1:
        y = yL(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += 400
    v = A_LO
    while v <= A_HI + 1:
        y = yA(v)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, A50_BLUE)
        v += 1000

    cv.poly([(g["xs"][i], yA(a50[i])) for i in range(len(a50))], A50_BLUE, 1.9)
    cv.poly([(g["xs"][i], yL(sh[i])) for i in range(len(sh))], DARK, 2.3)

    # 今日端点
    cv.dot(g["xs"][-1], yL(sh[-1]), 5.2, DARK)
    cv.dot(g["xs"][-1], yA(a50[-1]), 4.6, A50_BLUE)

    # ---------- 面板 2：份额 ----------
    cv.rect(x0 - 1, P2[0] - 1, (x1 - x0) + 2, (P2[1] - P2[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P2[0] - 20, "② 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴）", 12, INK, bold=True)
    v = S_LO
    while v <= S_HI + 1:
        y = yS(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 500

    for gseg in q["segments"]:
        if gseg["pct"] >= 5:
            cv.rect(X(gseg["start"]), P2[0], X(gseg["end"]) - X(gseg["start"]), P2[1] - P2[0],
                    fill=SHADE, r=0)

    for i in range(len(quarter)):
        val = quarter[i]["share"]
        x = X(quarter[i]["date"])
        if i == 0:
            cv.line(x0, yS(val), x, yS(val), UP_RED, 3.0)
            continue
        prev = quarter[i - 1]["share"]
        in_col = UP_RED if (i < 2 or prev >= quarter[i - 2]["share"]) else DOWN_GREEN
        cv.line(X(quarter[i - 1]["date"]), yS(prev), x, yS(prev), in_col, 3.0)
        cv.line(x, yS(prev), x, yS(val), UP_RED if val >= prev else DOWN_GREEN, 3.0)

    xa, ya = X(quarter[-1]["date"]), yS(quarter[-1]["share"])
    xb, yb = X(s06["date"]), yS(s06["share"])
    dx, dy = xb - xa, yb - ya
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    t = 0.0
    while t < L:
        t2 = min(t + 9, L)
        cv.line(xa + ux * t, ya + uy * t, xa + ux * t2, ya + uy * t2, UP_RED, 2.6)
        t += 15

    px_, py_, pv = xb, yb, s06["share"]
    for s in snaps[1:]:
        xn, yn = X(s["date"]), yS(s["share"])
        cv.line(px_, py_, xn, yn, UP_RED if s["share"] >= pv else DOWN_GREEN, 3.0)
        cv.dot(xn, yn, 3.5, UP_RED if s["share"] >= pv else DOWN_GREEN)
        px_, py_, pv = xn, yn, s["share"]

    for i, gseg in enumerate([s for s in q["segments"] if s["pct"] >= 5]):
        xs, xe = X(gseg["start"]), X(gseg["end"])
        if xe - xs > 88:
            cv.text((xs + xe) / 2, P2[0] + 8, "%+d 亿份 / %+.1f%%" % (gseg["delta"], gseg["pct"]), 9.5,
                    (176, 62, 52), ha="middle")
        else:
            cv.text(xe - 4, P2[0] + 8 + (i % 2) * 15, "%+.1f%%" % gseg["pct"], 9, (176, 62, 52), ha="right")

    pk, lw = q["peak"], q["low"]
    cv.dot(X(pk["date"]), yS(pk["share"]), 4.5, UP_RED)
    cv.text(X(pk["date"]) + 8, yS(pk["share"]) + 10, "峰值 %.1f 亿份（%s）" % (pk["share"], pk["date"]),
            9.6, UP_RED, bold=True)
    cv.dot(X(lw["date"]), yS(lw["share"]), 4.5, DOWN_GREEN)
    cv.text(X(lw["date"]) - 10, yS(lw["share"]) - 24, "低点 %.1f 亿份（%s）" % (lw["share"], lw["date"]),
            9.6, DOWN_GREEN, ha="right", bold=True)

    col_now = UP_RED if s_l["share"] >= s_p["share"] else DOWN_GREEN
    cv.line(px_ - 14, py_ - 6, px_ - 120, py_ - 34, (205, 160, 150), 1)
    cv.text(px_ - 124, py_ - 46, "%s 收盘快照 %.2f 亿份" % (s_l["date"], s_l["share"]), 10, col_now, ha="right", bold=True)
    cv.text(px_ - 124, py_ - 29, "较 %s（%.2f）%+.2f 亿份（%+.2f%%）"
            % (s_p["date"], s_p["share"], s_l["share"] - s_p["share"],
               (s_l["share"] / s_p["share"] - 1) * 100), 9, (170, 90, 80), ha="right")

    # ---------- 面板 3：A50 资金流 ----------
    cv.rect(x0 - 1, P3[0] - 1, (x1 - x0) + 2, (P3[1] - P3[0]) + 2, fill=None, stroke=(226, 226, 226))
    cv.text(x0 + 2, P3[0] - 20,
            "③ 富时A50 成分股（50 只）主力净流入合计（东财超大单+大单，亿元）", 12, INK, bold=True)

    v = -400
    while v <= 300:
        y = yF(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, MUTED)
        v += 200
    y0f = yF(0)
    cv.dash(x0, y0f, x1, y0f, (170, 170, 170), 1.3)

    bx = X("2026-05-20")
    if bx > x0:
        cv.rect(x0, P3[0], bx - x0, P3[1] - P3[0], fill=(247, 247, 245), r=0)
        cv.text((x0 + bx) / 2, (P3[0] + P3[1]) / 2 - 8,
                "资金流接口仅提供 2026-05-20 起 121 个交易日", 9.6, (160, 160, 160), ha="middle")
        cv.text((x0 + bx) / 2, (P3[0] + P3[1]) / 2 + 8,
                "此前区间无数据、不插值", 9.6, (160, 160, 160), ha="middle")

    bw = (x1 - x0) / g["n"] * 0.68
    for d in q["flowdates"]:
        v = q["flowmap"][d]
        x = X(d)
        yy = yF(v)
        cv.rect(x - bw / 2, min(yy, y0f), bw, abs(yy - y0f) or 0.8,
                fill=UP_RED if v >= 0 else DOWN_GREEN, r=0)

    # ---------- X 轴 ----------
    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01",
             "2025-10-08", "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-08", DATE]
    for i, t2 in enumerate(ticks):
        if t2 >= dates[0]:
            x = X(t2)
            cv.line(x, P3[1], x, P3[1] + 4, (200, 200, 200), 1)
            if i < len(ticks) - 1:
                cv.text(x, P3[1] + 7, t2[2:], 8.8, MUTED, ha="middle")
            else:
                cv.text(x - 2, P3[1] + 7, t2[2:], 8.8, MUTED, ha="right")
    cv.text(x0 - 10, P1[0] - 32, "上证点位", 9, MUTED, ha="right")
    cv.text(x1 + 10, P1[0] - 8, "A50 点位", 9, A50_BLUE)
    cv.text(x1 + 10, P2[0] - 8, "合计份额（亿份）", 9, (170, 90, 80))
    cv.text(x1 + 10, P3[0] - 8, "净流入（亿元）", 9, MUTED)

    # ---------- 轴下数值行 ----------
    cv.text(104, P3[1] + 26,
            "%s 收盘：上证 %.2f（%+.2f%%）｜ 富时A50 %.2f（%+.2f%%）｜ 300ETF 份额 %.2f 亿份（%+.2f）｜ "
            "A50 成分股主力净流入 %+.2f 亿元" % (
                DATE[5:], sh[-1], q["shpct"][-1], a50[-1], q["a50pct"][-1], s_l["share"],
                s_l["share"] - s_p["share"], flow_today), 10, INK, bold=True)

    # ---------- 图注 ----------
    yb = P3[1] + 52
    notes = [
        "图注：份额为「跟踪沪深300 的 ETF」合计总份额（26 只），份额不含持有人身份，不能确认汇金/证金持仓，"
        "也不等于申赎金额或二级市场买卖金额。",
        "富时中国A50：东财 100.XIN9 指数本身日线（新交所 A50 期货标的指数），非期货合约、非 512550/512150 等跟踪 ETF；"
        "该接口成交额字段为空，仅取收盘点位与涨跌幅；2026-11-09 该源返回平价记录（开=高=低=收、振幅 0），收盘值照用、未插值。",
        "%s 收 %.2f，上一交易日（%s）收 %.2f，%+.2f（%+.2f%%）。"
        % (arow["date"], arow["close"], arow["prev_date"], arow["prev_close"],
           arow["close"] - arow["prev_close"], arow["pct"]),
        "A50 主力净流入 = 50 只成分股「超大单+大单」净额按日合计（东财 fflow）；成分股由 512550、512150 中报持仓交叉还原，"
        "并按 2026-09 指数审议修正：+688012 中微公司、+600183 生益科技，-002714 牧原股份、-600309 万华化学。",
        "资金流接口仅提供 2026-05-20 起约 121 个交易日，早于该日的区间无数据、未插值；份额为季报阶梯 + f84 快照，"
        "季度之间不插值、不用成交量÷换手率反推。",
        "跟踪 A50 的场内 ETF 当日主力净流入：512550 %.1f 万元、512150 %.1f 万元，合计 %.1f 万元；两只合计份额仅 %.2f 亿份，"
        "与成分股合计（%+.2f 亿元）相差约 3000 倍——成分股合计才是主体。"
        % (etf_flow["512550"]["today_wan"], etf_flow["512150"]["today_wan"],
           etf_flow["512550"]["today_wan"] + etf_flow["512150"]["today_wan"],
           (etf_flow["512550"]["shares"] + etf_flow["512150"]["shares"]), flow_today),
        "来源：腾讯行情（收盘点位）、东方财富 push2his（A50 指数日线、个股资金流）、东方财富 f84（份额快照）、"
        "天天基金 fundf10（季报份额）。非交易日不插值。不构成买卖建议。",
    ]
    for i, s in enumerate(notes):
        cv.text(104, yb + i * 18, s, 9.6, MUTED if i < len(notes) - 1 else (150, 150, 150))


def build_svg(q):
    cv = Cv(W, H, mode="svg")
    draw(cv, q)
    g = geo(q)
    xs = g["xs"]
    snapmap = {s["date"]: s["share"] for s in q["snap_series"]}
    data = {
        "dates": q["dates"],
        "sh": q["sh"], "shpct": q["shpct"],
        "a50": q["a50"], "a50pct": q["a50pct"],
        "step": q["step"],
        "snap": snapmap,
        "flow": q["flowmap"],
        "xs": [round(v, 2) for v in xs],
        "ysh": [round(g["yL"](v), 2) for v in q["sh"]],
        "ya50": [round(g["yA"](v), 2) for v in q["a50"]],
        "yshare": [round(g["yS"](snapmap[d]), 2) if d in snapmap else None for d in q["dates"]],
        "yflow": [round(g["yF"](q["flowmap"][d]), 2) if d in q["flowmap"] else None
                  for d in q["dates"]],
        "box": {"x0": x0, "x1": x1, "top": P1[0], "bot": P3[1]},
        "w": W, "h": H,
    }
    svg = ('<svg id="chart" viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg" '
           'font-family="-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Microsoft YaHei\',sans-serif">'
           '<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>%s'
           '<g id="ov"><line id="cross" x1="0" y1="%d" x2="0" y2="%d" stroke="#9aa3ad" stroke-width="1" '
           'stroke-dasharray="4 3" opacity="0"/></g>'
           '<rect id="hit" x="0" y="0" width="%d" height="%d" fill="transparent" pointer-events="all"/></svg>'
           % (W, H, W, H, "".join(cv.els), P1[0], P3[1], W, H))
    return svg, data


JS_BODY = r"""
(function () {
  'use strict';
  var D = window.__CHART_DATA__;
  function boot() {
    var svg = document.getElementById('chart');
    var tip = document.getElementById('tip');
    var cross = document.getElementById('cross');
    var hint = document.getElementById('hoverhint');
    if (!svg || !tip || !cross || !D) { return; }
    var N = D.dates.length, xs = D.xs, box = D.box, VBW = D.w, VBH = D.h;
    var dots = {};
    var cols = { sh: '#2f2f2f', a50: '#2b6cb0', share: '#d0342c', flow: '#1ba784' };
    Object.keys(cols).forEach(function (k) {
      var c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      c.setAttribute('r', '4.6');
      c.setAttribute('fill', 'none');
      c.setAttribute('stroke', cols[k]);
      c.setAttribute('stroke-width', '2');
      c.setAttribute('opacity', '0');
      c.setAttribute('pointer-events', 'none');
      svg.appendChild(c);
      dots[k] = c;
    });

    function idxAt(px) {
      var lo = 0, hi = N - 1;
      while (lo < hi) {
        var m = (lo + hi) >> 1;
        if (xs[m] < px) { lo = m + 1; } else { hi = m; }
      }
      if (lo > 0 && Math.abs(xs[lo - 1] - px) < Math.abs(xs[lo] - px)) { lo--; }
      return lo;
    }

    function toSvg(cx, cy) {
      try {
        var m = svg.getScreenCTM();
        if (m && svg.createSVGPoint) {
          var p = svg.createSVGPoint();
          p.x = cx; p.y = cy;
          var q = p.matrixTransform(m.inverse());
          return { x: q.x, y: q.y };
        }
      } catch (e) { }
      var r = svg.getBoundingClientRect();
      var sx = r.width ? VBW / r.width : 1;
      var sy = r.height ? VBH / r.height : 1;
      return { x: (cx - r.left) * sx, y: (cy - r.top) * sy };
    }

    function hide() {
      tip.style.display = 'none';
      cross.setAttribute('opacity', '0');
      Object.keys(dots).forEach(function (k) { dots[k].setAttribute('opacity', '0'); });
    }

    function signed(v) { return (v >= 0 ? '+' : '') + v.toFixed(2); }

    function move(ev) {
      var t = (ev.touches && ev.touches.length) ? ev.touches[0] : ev;
      if (t.clientX == null || t.clientY == null) { return; }
      var pt = toSvg(t.clientX, t.clientY);
      if (pt.x < box.x0 - 2 || pt.x > box.x1 + 2 || pt.y < box.top - 8 || pt.y > box.bot + 8) {
        hide();
        return;
      }
      var i = idxAt(pt.x), x = xs[i];
      cross.setAttribute('x1', x);
      cross.setAttribute('x2', x);
      cross.setAttribute('opacity', '1');
      var set = function (k, y) {
        var c = dots[k];
        if (y == null) { c.setAttribute('opacity', '0'); return; }
        c.setAttribute('cx', x); c.setAttribute('cy', y); c.setAttribute('opacity', '1');
      };
      set('sh', D.ysh[i]);
      set('a50', D.ya50[i]);
      set('share', D.yshare[i]);
      set('flow', D.yflow[i]);

      var d = D.dates[i], share = D.snap[d], flow = D.flow[d];
      var shp = (D.shpct[i] == null) ? '—' : signed(D.shpct[i]) + '%';
      var ap = (D.a50pct[i] == null) ? '—' : signed(D.a50pct[i]) + '%';
      var shareLine = (share != null) ? (share.toFixed(2) + ' 亿份') : (D.step[i].toFixed(2) + ' 亿份（季报阶梯）');
      var prev = null;
      if (share != null) {
        var j = i - 1;
        while (j >= 0) {
          var v = D.snap[D.dates[j]];
          if (v != null) { prev = v; break; }
          j--;
        }
      }
      var shareSub = (prev != null) ? ('日变动 ' + signed(share - prev)) : '无日频快照';
      var flowLine = (flow != null) ? (signed(flow) + ' 亿元') : '无数据（接口自 05-20 起）';
      tip.innerHTML =
        '<div class="d">' + d + '</div>' +
        '<div class="r"><span>上证收盘</span><b>' + D.sh[i].toFixed(2) + '　' + shp + '</b></div>' +
        '<div class="r"><span>富时A50</span><b>' + D.a50[i].toFixed(2) + '　' + ap + '</b></div>' +
        '<div class="r"><span>300ETF 合计份额</span><b>' + shareLine + '</b></div>' +
        '<div class="r"><span>　└</span><b style="color:' + ((prev != null && share >= prev) ? '#ff8f85' : '#6fe0c2') + '">' + shareSub + '</b></div>' +
        '<div class="r"><span>A50 成分股主力净流入</span><b style="color:' + ((flow != null && flow >= 0) ? '#ff8f85' : '#6fe0c2') + '">' + flowLine + '</b></div>';
      tip.style.display = 'block';

      var tw = tip.offsetWidth || 240, th = tip.offsetHeight || 130;
      var vw = window.innerWidth || document.documentElement.clientWidth;
      var vh = window.innerHeight || document.documentElement.clientHeight;
      var left = t.clientX + 18, top = t.clientY + 16;
      if (left + tw > vw - 8) { left = t.clientX - tw - 18; }
      if (left < 8) { left = 8; }
      if (top + th > vh - 8) { top = t.clientY - th - 18; }
      if (top + th > vh - 8) { top = vh - th - 8; }
      if (top < 8) { top = 8; }
      if (left + tw > vw - 8) { left = vw - tw - 8; }
      tip.style.left = Math.round(left) + 'px';
      tip.style.top = Math.round(top) + 'px';
      if (hint) { hint.style.opacity = '0'; }
    }

    document.addEventListener('mousemove', move, true);
    document.addEventListener('pointermove', move, true);
    document.addEventListener('touchmove', move, { capture: true, passive: true });
    document.addEventListener('mouseleave', hide, true);
    window.addEventListener('blur', hide);
    window.addEventListener('resize', hide);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
"""


def build_js(data):
    return ("window.__CHART_DATA__=" +
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) +
            ";\n" + JS_BODY)


def build_html(q, png_path):
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    svg, data = build_svg(q)
    c = q["close"]["indices"]
    snaps = q["snap_series"]
    s_l, s_p = snaps[-1], snaps[-2]
    quarter = q["quarterly"]
    a50m = q["a50meta"]
    flow_today = q["flowmap"][DATE]
    etf = a50m["etf_flow"]
    etf_sum_wan = (etf["512550"]["today_yi"] + etf["512150"]["today_yi"]) * 1e4
    etf_shares = etf["512550"]["shares"] + etf["512150"]["shares"]

    def colr(v):
        return "#d0342c" if v >= 0 else "#1ba784"

    kpi = [
        ("上证指数", "%.2f" % c["上证指数"]["price"], "%+.2f%%" % c["上证指数"]["pct"], colr(c["上证指数"]["pct"])),
        ("富时中国A50", "%.2f" % q["a50"][-1], "%+.2f%%" % q["a50pct"][-1], colr(q["a50pct"][-1])),
        ("300ETF 合计份额", "%.2f 亿份" % s_l["share"],
         "较 %s %+.2f 亿份" % (s_p["date"][5:], s_l["share"] - s_p["share"]),
         colr(s_l["share"] - s_p["share"])),
        ("A50 成分股主力净流入", "%+.2f 亿元" % flow_today, "50 只成分股合计（超大单+大单）", colr(flow_today)),
        ("两市成交额", "%.0f 亿" % (c["上证指数"]["amt_yi"] + c["深证成指"]["amt_yi"]),
         "沪 %.0f + 深 %.0f" % (c["上证指数"]["amt_yi"], c["深证成指"]["amt_yi"]), "#222"),
        ("跟踪 A50 的 ETF 资金流", "%.1f 万元" % etf_sum_wan,
         "512550 %.1f + 512150 %.1f 万" % (etf["512550"]["today_yi"] * 1e4, etf["512150"]["today_yi"] * 1e4),
         colr(etf_sum_wan)),
    ]
    kh = ""
    for a, b, s, col in kpi:
        kh += ("<div class='k'><div class='t'>%s</div><div class='v' style='color:%s'>%s</div>"
               "<div class='s'>%s</div></div>" % (a, col, b, s))

    rows = ""
    for i in range(len(quarter)):
        if i == 0:
            continue
        prev, cur = quarter[i - 1], quarter[i]
        d = cur["share"] - prev["share"]
        col = "#d0342c" if d >= 0 else "#1ba784"
        rows += ("<tr><td>%s → %s</td><td>季报</td><td class='num' style='color:%s'>%+.1f</td>"
                 "<td class='num' style='color:%s'>%+.1f%%</td></tr>"
                 % (prev["date"], cur["date"], col, d, col, (cur["share"] / prev["share"] - 1) * 100))
    for a, b in zip(snaps[:-1], snaps[1:]):
        d = b["share"] - a["share"]
        col = "#d0342c" if d >= 0 else "#1ba784"
        rows += ("<tr><td>%s → %s</td><td>f84 快照</td><td class='num' style='color:%s'>%+.2f</td>"
                 "<td class='num' style='color:%s'>%+.2f%%</td></tr>"
                 % (a["date"], b["date"], col, d, col, (b["share"] / a["share"] - 1) * 100))

    cons = sorted(a50m["constituents"], key=lambda x: -(x["today_yi"] or 0))
    inflow = "".join("<tr><td>%s %s</td><td class='num' style='color:#d0342c'>%+.2f</td></tr>"
                     % (x["code"], x["name"], x["today_yi"]) for x in cons[:6])
    outflow = "".join("<tr><td>%s %s</td><td class='num' style='color:#1ba784'>%+.2f</td></tr>"
                      % (x["code"], x["name"], x["today_yi"]) for x in sorted(cons, key=lambda x: x["today_yi"] or 0)[:6])

    js_data = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{DATE} 收盘 四要素 上证×富时A50×300ETF份额×A50资金流</title>
<style>
body{{margin:0;background:#f3f2ef;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#222}}
.wrap{{max-width:1240px;margin:0 auto;padding:24px 20px 46px}}
h1{{font-size:24px;margin:0 0 6px}}
.sub{{color:#777;font-size:12.5px;line-height:1.7;margin-bottom:16px}}
.card{{background:#fff;border-radius:12px;padding:16px 20px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
h2{{font-size:16px;margin:0 0 10px;padding-left:9px;border-left:3px solid #d0342c}}
p,li{{font-size:13.4px;line-height:1.85}}
.warn{{background:#fff8e6;border-left:4px solid #d98a24;padding:10px 14px;font-size:12.8px;line-height:1.8;border-radius:0 6px 6px 0}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap}}
.k{{flex:1 1 175px;background:#faf8f5;border-radius:9px;padding:12px 14px}}
.k .t{{font-size:11.5px;color:#888}} .k .v{{font-size:19px;font-weight:700;margin-top:4px}} .k .s{{font-size:11px;color:#888;margin-top:4px}}
table{{border-collapse:collapse;width:100%;font-size:12.6px}}
th,td{{border-bottom:1px solid #eee;padding:6px 8px;text-align:left}}
th{{background:#faf8f5;color:#555}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart{{position:relative}}
.chart svg{{width:100%;height:auto;display:block;border-radius:8px;cursor:crosshair}}
#hoverhint{{display:inline-block;background:#f1efea;color:#555;border:1px solid #e6e2da;font-size:12px;padding:4px 11px;border-radius:14px;margin-bottom:9px;transition:opacity .35s}}
#tip{{position:fixed;pointer-events:none;background:rgba(24,26,28,.94);color:#fff;border-radius:9px;
padding:9px 11px;font-size:12px;line-height:1.65;box-shadow:0 6px 22px rgba(0,0,0,.28);display:none;
min-width:206px;z-index:5}}
#tip .d{{font-weight:700;font-size:12.5px;margin-bottom:3px}}
#tip .r{{display:flex;justify-content:space-between;gap:14px}}
#tip .r span:first-child{{color:#c9cdd2}}
#tip .r b{{font-variant-numeric:tabular-nums}}
.legend-note{{color:#8a8a8a;font-size:12px;margin-top:8px}}
.two{{display:flex;gap:16px;flex-wrap:wrap}} .two>div{{flex:1 1 320px}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
</style></head><body><div class="wrap">
<h1>{DATE} 收盘 · 四要素：上证 × 富时中国A50 × 300ETF 份额 × A50 成分股资金流</h1>
<div class="sub">收盘口径（15:00 终值）｜ 取数 {q['close']['snapshot_at']}｜ 指数日线 {q['dates'][0]} ~ {q['dates'][-1]}，共 {len(q['dates'])} 个交易日<br>
<b>鼠标在图上移动</b>即可查看当日全部数值（十字准线自动吸附最近交易日，提示框会随鼠标翻转避让边缘）｜ 富时A50 为<b>指数本身</b>点位，不是期货、不是跟踪 ETF</div>

<div class="card"><h2>一、今日收盘读数</h2><div class="kpi">{kh}</div>
<p class="legend-note">份额快照覆盖 26 只跟踪沪深300 的 ETF，今日 {q['close']['share_n']} 只全部取到；今日 {s_l['share']:.2f} 亿份，
较 {s_p['date']}（{s_p['share']:.2f}）{s_l['share'] - s_p['share']:+.2f} 亿份。A50 成分股 50 只全部取到当日资金流。</p></div>

<div class="card"><h2>二、图（可交互）</h2>
<div id="hoverhint">鼠标移入图表 → 查看当日全部数值</div>
<div class="chart" id="chartbox">{svg}
<div id="tip"></div></div>
<noscript><div style="background:#fff2f0;border-left:4px solid #d0342c;padding:10px 14px;font-size:13px;margin-top:10px">当前打开方式未执行 JavaScript（常见于 IDE/快速预览），交互提示不可用；请右键「打开方式 → Safari / Chrome」查看。</div></noscript>
<p class="legend-note">静态分享版 PNG：<code>2026-11-24_收盘_四要素_上证A50日线_300ETF份额_A50资金.png</code>（3800×2540）。悬停显示：日期、上证收盘与涨跌幅、富时A50 收盘与涨跌幅、300ETF 合计份额与日变动、A50 成分股主力净流入合计。</p></div>

<div class="card"><h2>三、份额分期变化</h2>
<table><thead><tr><th>区间</th><th>口径</th><th class="num">变化（亿份）</th><th class="num">环比</th></tr></thead><tbody>{rows}</tbody></table>
<p class="legend-note">季报起点 {quarter[0]['share']:.1f} 亿份（{quarter[0]['date']}）→ 今日快照 {s_l['share']:.2f} 亿份（{DATE}）；
峰值 {q['peak']['share']:.1f}（{q['peak']['date']}）、低点 {q['low']['share']:.1f}（{q['low']['date']}）。</p></div>

<div class="card"><h2>四、A50 成分股资金流（当日，亿元）</h2>
<div class="two"><div><table><thead><tr><th>净流入前 6</th><th class="num">亿元</th></tr></thead><tbody>{inflow}</tbody></table></div>
<div><table><thead><tr><th>净流出前 6</th><th class="num">亿元</th></tr></thead><tbody>{outflow}</tbody></table></div></div>
<p class="legend-note">50 只合计 <b>{flow_today:+.2f} 亿元</b>；跟踪 A50 的两只 ETF 当日主力净流入合计 {etf_sum_wan:.1f} 万元
（512550 {etf['512550']['today_yi'] * 1e4:.1f} 万、512150 {etf['512150']['today_yi'] * 1e4:.1f} 万），
两只合计份额 {etf_shares:.2f} 亿份，与成分股合计（{flow_today:+.2f} 亿元）相差约 3000 倍，故以成分股为主口径。</p></div>

<div class="card"><h2>五、口径与来源</h2>
<div class="warn">① 份额无持有人身份，<b>不能确认是汇金/证金</b>；份额×净值才是金额，且为申赎规模，<b>不等于二级市场买卖</b>；<br>
② 富时A50 用东财 <code>100.XIN9</code> 指数日线（新交所 A50 期货的标的指数），<b>不是期货连续、也不是 512550/512150 的净值</b>；<br>
③ 资金流接口仅回溯到 2026-05-20，此前区间标「无数据」，不插值、不估算；④ 2026Q4 季报未披露，日频份额只有 f84 快照；<br>
⑤ 东财 100.XIN9 在 2026-11-09 返回平价记录（开=高=低=收、振幅 0），仅影响该日曲线形态，收盘值照用、未修正。</div>
<table><thead><tr><th>项目</th><th>来源</th><th>取数时间</th></tr></thead><tbody>
<tr><td>指数收盘 / 成交额</td><td>腾讯行情 qt.gtimg.cn（经宽度缓存落盘）</td><td>{q['close']['snapshot_at']}</td></tr>
<tr><td>富时中国A50 日线</td><td>东方财富 push2his kline · secid=100.XIN9</td><td>{a50m['snapshot_at']}</td></tr>
<tr><td>A50 成分股主力净流入</td><td>东方财富 push2his fflow/daykline（超大单+大单）</td><td>{a50m['snapshot_at']}</td></tr>
<tr><td>成分股名单</td><td>天天基金 fundf10 中报持仓（512550、512150 交叉）+ 2026-09 审议修正</td><td>{DATE}</td></tr>
<tr><td>ETF 份额快照（f84）</td><td>东方财富 push2 stock/get</td><td>{q['close']['snapshot_at']}</td></tr>
<tr><td>ETF 季报份额</td><td>天天基金 fundf10 gmbd</td><td>2026-11-06 12:06</td></tr>
</tbody></table></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本图仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div>
<script>__SCRIPT__</script>
</body></html>"""
    html = html.replace("%%", "%").replace("__SCRIPT__", build_js(data))
    return html


def main():
    q = load()
    cv = Cv(W, H, mode="png")
    draw(cv, q)
    png = os.path.join(RD, "%s_收盘_四要素_上证A50日线_300ETF份额_A50资金.png" % DATE)
    cv.save_png(png)
    print("PNG:", png, os.path.getsize(png))
    html = build_html(q, png)
    hp = os.path.join(RD, "%s_收盘_四要素_上证A50日线_300ETF份额_A50资金.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))
    print("今日 上证 %.2f %+.2f%% | A50 %.2f %+.2f%% | 份额 %.2f (%+.2f) | A50 主力 %+.2f 亿"
          % (q["sh"][-1], q["shpct"][-1], q["a50"][-1], q["a50pct"][-1],
             q["latest"]["share"], q["latest"]["share"] - q["snap_series"][-2]["share"], q["flowmap"][DATE]))


if __name__ == "__main__":
    main()
