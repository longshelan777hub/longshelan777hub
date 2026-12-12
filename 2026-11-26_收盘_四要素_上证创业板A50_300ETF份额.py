#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-26 收盘：上证 × 创业板指 × 富时中国A50 日线 + 沪深300ETF 合计份额（26 只）。

输出 PNG + 自包含 HTML（内联 SVG + 原生 JS 悬停，外链 0）。
份额口径：季报阶梯 + f84 快照端点，不插值；11-25 无 f84 快照，图注标注缺口。
"""
import json, os, math, importlib.util

BASE = "/Users/longshelan/Desktop/我的文件/每日大盘"
RD = os.path.join(BASE, "reports")
DATE = "2026-11-26"
spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec); spec.loader.exec_module(bw); Cv = bw.Cv

D = json.load(open(os.path.join(RD, "_cache", "four_2026-11-26_data.json"), encoding="utf-8"))
dates, SH, CY, A5 = D["dates"], D["sh"], D["cyb"], D["a50"]
Q, SN = D["quarterly"], D["snaps"]
M = D["meta"]

UP_RED = (208, 52, 44); DOWN_GREEN = (27, 167, 132); INK = (34, 34, 34)
DARK = (47, 47, 47); MUTED = (122, 122, 122); GRID = (238, 238, 238)
BLUE = (43, 108, 176); SHADE = (251, 233, 230); AMB = (200, 120, 40)
GAP = (224, 123, 112)

W, H = 1900, 1180
X0, X1 = 108, 1640
P1 = (188, 610); P2 = (700, 966)

def pct(a, b):
    return (a / b - 1) * 100

# ---------- 份额：季报阶梯 + 快照 ----------
N = len(dates)
qi = 0; step = []
for d in dates:
    while qi + 1 < len(Q) and Q[qi + 1]["date"] <= d:
        qi += 1
    step.append(Q[qi]["share"])
smap = {s["date"]: s for s in SN}
snapv = [smap[d]["share"] if d in smap else None for d in dates]

def bounds(vals, pad=0.03, grid=100):
    lo = min(vals); hi = max(vals)
    lo -= (hi - lo) * pad; hi += (hi - lo) * pad
    return int(lo // grid * grid), int(-(-hi // grid) * grid)

L_LO, L_HI = bounds(SH + CY, 0.04, 200)
A_LO, A_HI = bounds(A5, 0.04, 1000)
S_LO, S_HI = 500, 2900

# x 轴：2026-11-06 起按 26px/日拉开（末段 15 个交易日），其前按比例压缩。
# 目的：让 11-24→11-26 的缺口有足够像素画出可辨认的点划线；两面板共用同一 XS，保持对齐。
STRETCH_FROM = "2026-11-06"
_I0 = dates.index(STRETCH_FROM)
_SP = 26.0
_SEG = (N - 1 - _I0) * _SP
_PRE = (X1 - X0) - _SEG
XS = [X0 + i * (_PRE / _I0) if i <= _I0 else X0 + _PRE + (i - _I0) * _SP for i in range(N)]


def xs(i): return XS[i]
yL = lambda v: P1[1] - (v - L_LO) / (L_HI - L_LO) * (P1[1] - P1[0])
yA = lambda v: P1[1] - (v - A_LO) / (A_HI - A_LO) * (P1[1] - P1[0])
yS = lambda v: P2[1] - (v - S_LO) / (S_HI - S_LO) * (P2[1] - P2[0])

lab = {"sh": "上证指数", "cyb": "创业板指", "a50": "富时中国A50"}


def dashdot(cv, x1_, y1_, x2_, y2_, color, sw=1.3, pat=(8, 3, 2, 3)):
    """点划线：长划-空-短划-空，按方向切段。"""
    L = math.hypot(x2_ - x1_, y2_ - y1_)
    if L <= 0:
        return
    ux, uy = (x2_ - x1_) / L, (y2_ - y1_) / L
    t = 0.0; k = 0
    while t < L:
        ln = pat[k % len(pat)]
        if k % 2 == 0:
            t2 = min(t + ln, L)
            cv.line(x1_ + ux * t, y1_ + uy * t, x1_ + ux * t2, y1_ + uy * t2, color, sw)
        t += ln; k += 1


def dashline(cv, x1_, y1_, x2_, y2_, color, sw=1.0, seg=7, gap=5):
    L = math.hypot(x2_ - x1_, y2_ - y1_)
    if L <= 0:
        return
    ux, uy = (x2_ - x1_) / L, (y2_ - y1_) / L
    t = 0.0
    while t < L:
        t2 = min(t + seg, L)
        cv.line(x1_ + ux * t, y1_ + uy * t, x1_ + ux * t2, y1_ + uy * t2, color, sw)
        t += seg + gap


def draw_png():
    cv = Cv(W, H, mode="png")
    cv.text(104, 16, "2026-11-26 收盘  上证 × 创业板指 ｜ 富时中国A50 日线 ｜ 沪深300ETF 合计份额（26 只）", 22, INK, bold=True)
    cv.rect(1500, 14, 236, 24, fill=(240, 245, 238), r=5)
    cv.text(1508, 17, "收盘口径 · 15:00 终值 · f84 已更新", 9.4, (40, 110, 78), bold=True)
    sh, cy, a = SH[-1], CY[-1], A5[-1]
    cv.text(104, 52, "上证 %.2f（%+.2f%%）｜ 创业板指 %.2f（%+.2f%%）｜ 富时中国A50 %.2f（%+.2f%%）｜ "
            "300ETF 合计份额 %.2f 亿份（较 %s %+.2f）" % (
                sh, pct(sh, SH[-2]), cy, pct(cy, CY[-2]), a, pct(a, A5[-2]), SN[-1]["share"],
                SN[-2]["date"][5:], SN[-1]["share"] - SN[-2]["share"]), 11.5, MUTED)
    cv.text(104, 72, "日线 2024-07-01 ~ 2026-11-26（%d 个交易日）｜ 左轴：上证 / 创业板指 ｜ 右轴：富时中国A50；份额面板右轴为亿份" % N, 11, MUTED)
    cv.text(104, 92, "份额 = 季报期末总份额阶梯 + f84 每日快照端点，不插值、不用成交量÷换手率反推；11-25 无 f84 快照，该日份额缺失（未补）", 11, MUTED)
    cv.text(104, 110, "注：x 轴非等比——2026-11-06 起按 26px/交易日拉开（前段相应压缩）；11-24→11-26 的点划线仅表示跨过缺失日，非插值", 11, (176, 96, 84))

    ly = 132
    cv.line(104, ly + 5, 138, ly + 5, DARK, 2.6); cv.text(146, ly - 1, "上证指数（左轴）", 11, INK)
    cv.line(300, ly + 5, 334, ly + 5, UP_RED, 2.6); cv.text(342, ly - 1, "创业板指（左轴）", 11, UP_RED)
    cv.line(500, ly + 5, 534, ly + 5, BLUE, 2.6); cv.text(542, ly - 1, "富时中国A50（右轴）", 11, BLUE)
    cv.line(748, ly + 5, 782, ly + 5, AMB, 3.0); cv.text(790, ly - 1, "300ETF 合计份额（右轴，亿份）", 11, AMB)
    cv.dot(1200, ly + 5, 4, AMB); cv.text(1210, ly - 1, "f84 份额快照点", 11, MUTED)

    # 面板1
    cv.rect(X0, P1[0], X1 - X0, P1[1] - P1[0], fill=None, stroke=(226, 226, 226))
    cv.text(X0 + 2, P1[0] - 20, "① 上证指数 / 创业板指（左轴） 与 富时中国A50（右轴）日线", 12, INK, bold=True)
    v = L_LO
    while v <= L_HI:
        y = yL(v); cv.line(X0, y, X1, y, GRID, 1)
        cv.text(X0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += (L_HI - L_LO) / 4
    v = A_LO
    while v <= A_HI:
        y = yA(v); cv.text(X1 + 10, y - 4, "%d" % v, 9, (90, 120, 170))
        v += (A_HI - A_LO) / 4
    cv.poly([(xs(i), yL(SH[i])) for i in range(N)], DARK, 1.8)
    cv.poly([(xs(i), yL(CY[i])) for i in range(N)], UP_RED, 1.8)
    cv.poly([(xs(i), yA(A5[i])) for i in range(N)], BLUE, 1.6)
    ends = [(yL(sh), DARK, "上证 %.2f" % sh), (yL(cy), UP_RED, "创业板 %.2f" % cy), (yA(a), BLUE, "A50 %.2f" % a)]
    ends.sort(key=lambda t: t[0])
    placed = []
    for y0, col, name in ends:
        ty = y0 - 10
        while any(abs(ty - p) < 15 for p in placed):
            ty += 15
        placed.append(ty)
        cv.dot(xs(N - 1), y0, 5, col)
        cv.text(xs(N - 1) - 8, ty, name, 10, col, ha="right", bold=True)
        if abs(ty - (y0 - 10)) > 1:
            cv.line(xs(N - 1) - 6, y0 - 3, xs(N - 1) - 6, ty + 9, col, 0.8)

    # 面板2
    cv.rect(X0, P2[0], X1 - X0, P2[1] - P2[0], fill=None, stroke=(226, 226, 226))
    cv.text(X0 + 2, P2[0] - 20, "② 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴，亿份）", 12, INK, bold=True)
    v = S_LO
    while v <= S_HI:
        y = yS(v); cv.line(X0, y, X1, y, GRID, 1)
        cv.text(X1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 600
    px, py, pv = xs(0), yS(step[0]), step[0]
    for i in range(1, N):
        cv.line(px, py, xs(i), py, AMB, 2.8)
        if step[i] != pv:
            cv.line(xs(i), yS(pv), xs(i), yS(step[i]), AMB, 2.8)
        px, py, pv = xs(i), yS(step[i]), step[i]
    s_idx = [i for i in range(N) if snapv[i] is not None]
    sx = [xs(i) for i in s_idx]; sy = [yS(snapv[i]) for i in s_idx]
    for a_, b_ in zip(s_idx, s_idx[1:]):
        if b_ - a_ == 1:
            cv.line(xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_]), DOWN_GREEN, 2.4)
        else:
            xa_, ya_, xb_, yb_ = xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_])
            mx_, my_ = (xa_ + xb_) / 2, (ya_ + yb_) / 2
            dashdot(cv, xa_, ya_, xb_, yb_, GAP, 1.3)
            up = (snapv[b_] / snapv[a_] - 1) * 100
            bw_, bh_ = 118, 30
            bx_ = min(mx_ - bw_ / 2, X1 - bw_ - 6)
            cv.rect(bx_, my_ + 12, bw_, bh_, fill=(255, 255, 255), r=3, stroke=(238, 206, 200))
            cv.text(bx_ + bw_ / 2, my_ + 20, "%+.2f%%（%+.2f 亿份）" % (up, snapv[b_] - snapv[a_]), 8.6, GAP, ha="middle", bold=True)
            cv.text(bx_ + bw_ / 2, my_ + 33, "11-25 无快照·仅连接", 8.2, (150, 120, 115), ha="middle")
    for x, y in zip(sx, sy):
        cv.dot(x, y, 3.4, DOWN_GREEN)
    cv.dot(sx[-1], sy[-1], 5, DOWN_GREEN)
    cv.text(sx[-1] - 10, sy[-1] - 26, "%.2f 亿份（%s）" % (SN[-1]["share"], SN[-1]["date"][5:]), 10,
            (20, 130, 100), ha="right", bold=True)

    allp = [(q_["date"], q_["share"]) for q_ in Q] + [(s_["date"], s_["share"]) for s_ in SN]
    pk = max(allp, key=lambda t: t[1]); lw = min(allp, key=lambda t: t[1])
    cv.dot(xs(dates.index(pk[0])), yS(pk[1]), 4, (170, 110, 40))
    cv.text(xs(dates.index(pk[0])), yS(pk[1]) + 16, "峰值 %.1f（%s）" % (pk[1], pk[0]), 9.2, (170, 110, 40), ha="middle")
    cv.dot(xs(dates.index(lw[0])), yS(lw[1]), 4, (150, 90, 60))
    cv.text(xs(dates.index(lw[0])), yS(lw[1]) - 12, "低点 %.1f（%s）" % (lw[1], lw[0]), 9.2, (150, 90, 60), ha="middle")

    # x 轴
    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01", "2025-10-09",
             "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-09", "2026-11-26"]
    for t in ticks:
        if t < dates[0] or t > dates[-1]:
            continue
        i = min(range(N), key=lambda k: abs((dates[k] > t) - (dates[k] < t)) if dates[k] != t else 0)
        i = dates.index(t) if t in dates else i
        cv.line(xs(i), P2[1], xs(i), P2[1] + 4, (200, 200, 200), 1)
        cv.text(xs(i), P2[1] + 8, t[2:] if i == 0 else t[5:], 8.8, MUTED,
                ha="left" if i == 0 else "middle")

    cv.text(104, P2[1] + 34, "11-26 收盘：上证 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）｜ A50 %.2f（%+.2f%%）｜ "
            "300ETF 份额 %.2f 亿份（较 %s %+.2f，26 只中 %d 只有变动）" % (
                sh, pct(sh, SH[-2]), cy, pct(cy, CY[-2]), a, pct(a, A5[-2]), SN[-1]["share"],
                SN[-2]["date"][5:], SN[-1]["share"] - SN[-2]["share"], M["changed"]), 10.5, INK, bold=True)
    cv.save_png(os.path.join(RD, "%s_收盘_四要素_上证创业板A50_300ETF份额.png" % DATE))
    return os.path.join(RD, "%s_收盘_四要素_上证创业板A50_300ETF份额.png" % DATE)


# ---------------- SVG + 交互 ----------------
def svg_path():
    out = []
    out.append('<svg id="chart" viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" font-family="-apple-system,\'PingFang SC\',\'Microsoft YaHei\',sans-serif">' % (W, H))
    out.append('<rect width="%d" height="%d" fill="#fff"/>' % (W, H))
    out.append('<text x="104" y="34" font-size="24" font-weight="700" fill="#222">2026-11-26 收盘  上证 × 创业板指 ｜ 富时中国A50 日线 ｜ 沪深300ETF 合计份额（26 只）</text>')
    sub = ["日线 2024-07-01 ~ 2026-11-26（%d 个交易日）｜ 左轴：上证 / 创业板指 ｜ 右轴：富时中国A50；份额面板右轴为亿份" % N,
           "份额 = 季报阶梯 + f84 快照端点，不插值；11-25 无 f84 快照，11-24→11-26 用点划线相连（仅连接，非插值）。x 轴 2026-11-06 起按 26px/日拉开，非等比",
           "鼠标在图上移动可查看当日各项数值"]
    for k, t in enumerate(sub):
        out.append('<text x="104" y="%d" font-size="11.5" fill="#7a7a7a">%s</text>' % (58 + k * 20, t))
    # 图例
    ly = 140
    leg = [("#2f2f2f", "上证指数（左轴）", 104), ("#d0342c", "创业板指（左轴）", 300),
           ("#2b6cb0", "富时中国A50（右轴）", 500), ("#c87828", "300ETF 合计份额（右轴，亿份）", 748)]
    for c, t, x in leg:
        out.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2.6"/>' % (x, ly + 5, x + 34, ly + 5, c))
        out.append('<text x="%d" y="%d" font-size="11" fill="#222">%s</text>' % (x + 42, ly + 2, t))
    out.append('<circle cx="1042" cy="%d" r="4" fill="#c87828"/><text x="1054" y="%d" font-size="11" fill="#7a7a7a">f84 份额快照点</text>' % (ly + 5, ly + 2))

    # 面板1
    out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#e2e2e2"/>' % (X0, P1[0], X1 - X0, P1[1] - P1[0]))
    out.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#222">① 上证指数 / 创业板指（左轴） 与 富时中国A50（右轴）日线</text>' % (X0 + 2, P1[0] - 20))
    v = L_LO
    while v <= L_HI + 0.1:
        y = yL(v)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (X0, y, X1, y))
        out.append('<text x="%d" y="%.1f" font-size="9" fill="#7a7a7a" text-anchor="end">%d</text>' % (X0 - 10, y - 4, v))
        v += (L_HI - L_LO) / 4
    v = A_LO
    while v <= A_HI + 0.1:
        out.append('<text x="%d" y="%.1f" font-size="9" fill="#5a78aa">%d</text>' % (X1 + 10, yA(v) - 4, v))
        v += (A_HI - A_LO) / 4
    for arr, fn, c in [(SH, yL, "#2f2f2f"), (CY, yL, "#d0342c"), (A5, yA, "#2b6cb0")]:
        pts = " ".join("%.1f,%.1f" % (xs(i), fn(arr[i])) for i in range(N))
        out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-linejoin="round"/>' % (pts, c, 1.8 if c != "#2b6cb0" else 1.6))
    _ends = sorted([(yL(SH[-1]), "#2f2f2f", "上证 %.2f" % SH[-1]), (yL(CY[-1]), "#d0342c", "创业板 %.2f" % CY[-1]),
                    (yA(A5[-1]), "#2b6cb0", "A50 %.2f" % A5[-1])], key=lambda t: t[0])
    _pl = []
    for _y0, _c, _t in _ends:
        _ty = _y0 - 10
        while any(abs(_ty - _p) < 15 for _p in _pl):
            _ty += 15
        _pl.append(_ty)
        out.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="%s"/>' % (xs(N - 1), _y0, _c))
        out.append('<text x="%.1f" y="%.1f" font-size="10" font-weight="700" fill="%s" text-anchor="end">%s</text>' % (xs(N - 1) - 8, _ty, _c, _t))

    # 面板2
    out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#e2e2e2"/>' % (X0, P2[0], X1 - X0, P2[1] - P2[0]))
    out.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#222">② 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴，亿份）</text>' % (X0 + 2, P2[0] - 20))
    v = S_LO
    while v <= S_HI + 0.1:
        y = yS(v)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (X0, y, X1, y))
        out.append('<text x="%d" y="%.1f" font-size="9" fill="#aa5a50">%d</text>' % (X1 + 10, y - 4, v))
        v += 600
    dpath = ["M %.1f %.1f" % (xs(0), yS(step[0]))]
    for i in range(1, N):
        dpath.append("L %.1f %.1f" % (xs(i), yS(step[i - 1])))
        dpath.append("L %.1f %.1f" % (xs(i), yS(step[i])))
    out.append('<path d="%s" fill="none" stroke="#c87828" stroke-width="2.8"/>' % " ".join(dpath))
    s_idx = [i for i in range(N) if snapv[i] is not None]
    for a_, b_ in zip(s_idx, s_idx[1:]):
        if b_ - a_ > 1:
            xa_, ya_, xb_, yb_ = xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_])
            mx_, my_ = (xa_ + xb_) / 2, (ya_ + yb_) / 2
            _up = (snapv[b_] / snapv[a_] - 1) * 100
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#e07b70" stroke-width="1.3" stroke-dasharray="8 3 2 3"/>' % (xa_, ya_, xb_, yb_))
            bx_ = min(mx_ - 59, X1 - 124)
            out.append('<rect x="%.1f" y="%.1f" width="118" height="30" rx="3" fill="#fff" stroke="#eecec8"/>' % (bx_, my_ + 12))
            out.append('<text x="%.1f" y="%.1f" font-size="8.6" font-weight="700" fill="#c9685c" text-anchor="middle">%+.2f%%（%+.2f 亿份）</text>' % (bx_ + 59, my_ + 23, _up, snapv[b_] - snapv[a_]))
            out.append('<text x="%.1f" y="%.1f" font-size="8.2" fill="#967873" text-anchor="middle">11-25 无快照·仅连接</text>' % (bx_ + 59, my_ + 36))
        else:
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#1ba784" stroke-width="2.4"/>'
                       % (xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_])))
    for i in range(N):
        if snapv[i] is not None:
            out.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="#1ba784"/>' % (xs(i), yS(snapv[i])))


    # x 轴
    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01", "2025-10-09",
             "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-09", "2026-11-26"]
    for t in ticks:
        if t not in dates:
            continue
        i = dates.index(t)
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#c8c8c8"/>' % (xs(i), P2[1], xs(i), P2[1] + 4))
        out.append('<text x="%.1f" y="%d" font-size="8.8" fill="#7a7a7a" text-anchor="%s">%s</text>'
                   % (xs(i), P2[1] + 16, "start" if i == 0 else "middle", t[2:] if i == 0 else t[5:]))

    # 交互层
    out.append('<line id="vh" x1="0" y1="%d" x2="0" y2="%d" stroke="#999" stroke-width="1" stroke-dasharray="4 4" opacity="0"/>' % (P1[0], P2[1]))
    for k in range(4):
        out.append('<circle id="d%d" r="5.2" fill="none" stroke="#333" stroke-width="1.6" opacity="0"/>' % k)
    out.append('<rect id="hit" x="%d" y="%d" width="%d" height="%d" fill="transparent" style="cursor:crosshair"/>'
               % (X0, P1[0], X1 - X0, P2[1] - P1[0]))
    out.append('</svg>')
    return "".join(out)


def build_html():
    X = [round(xs(i), 1) for i in range(N)]
    ysh = [round(yL(v), 1) for v in SH]
    ycy = [round(yL(v), 1) for v in CY]
    ya = [round(yA(v), 1) for v in A5]
    ys = [round(yS(v), 1) for v in step]
    ysn = [round(yS(v), 1) if v is not None else None for v in snapv]
    data = {"dates": dates, "sh": SH, "cyb": CY, "a50": A5, "step": step, "snap": snapv,
            "X": X, "ysh": ysh, "ycy": ycy, "ya": ya, "ys": ys, "ysn": ysn,
            "snapMeta": {s["date"]: s for s in SN},
            "x0": X0, "x1": X1, "n": N}
    js = json.dumps(data, ensure_ascii=False)
    return """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-26 四要素：上证×创业板×A50 与 300ETF 份额</title>
<style>
body{margin:0;background:#f4f3f0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#222}
.wrap{max-width:1280px;margin:0 auto;padding:18px 16px 40px}
.card{background:#fff;border-radius:12px;padding:10px 12px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
#tip{position:fixed;pointer-events:none;background:rgba(30,30,30,.94);color:#fff;font-size:12px;line-height:1.7;
  padding:8px 11px;border-radius:7px;display:none;z-index:99;white-space:nowrap}
#tip b{color:#ffd9a0;font-weight:600}
.note{color:#888;font-size:12px;line-height:1.9;margin:10px 4px 0}
</style></head><body><div class="wrap"><div class="card">__SVG__</div>
<div class="note">悬停查看当日数值；份额为季报阶梯 + f84 快照，11-25 无快照故该日缺失。本图仅用于市场观察，不构成投资建议。</div>
<div id="tip"></div>
<script>
const D = __DATA__;
const svg = document.getElementById('chart'), hit = document.getElementById('hit');
const tip = document.getElementById('tip'), vh = document.getElementById('vh');
const dots = [0,1,2,3].map(k=>document.getElementById('d'+k));
const SIDX = D.snap.map((v,k)=>v!==null?k:-1).filter(k=>k>=0);
const SFIRST = D.dates[SIDX[0]], SLAST = D.dates[SIDX[SIDX.length-1]];
const fmt = v => v.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
const pc = (a,b) => ((a/b-1)*100>=0?'+':'')+((a/b-1)*100).toFixed(2)+'%';
function idxFrom(e){
  const p = svg.createSVGPoint(); p.x = e.clientX; p.y = e.clientY;
  const q = p.matrixTransform(svg.getScreenCTM().inverse());
  let best = 0, bd = 1e9;
  for (let k = 0; k < D.X.length; k++) { const dd = Math.abs(D.X[k] - q.x); if (dd < bd) { bd = dd; best = k; } }
  return best;
}
function move(e){
  const i = idxFrom(e);
  const x = D.X[i], d = D.dates[i];
  vh.setAttribute('x1', x); vh.setAttribute('x2', x); vh.setAttribute('opacity','1');
  const ys = [D.ysh[i], D.ycy[i], D.ya[i]];
  const cols = ['#2f2f2f','#d0342c','#2b6cb0'];
  ys.forEach((y,k)=>{ dots[k].setAttribute('cx',x); dots[k].setAttribute('cy',y);
    dots[k].setAttribute('stroke',cols[k]); dots[k].setAttribute('opacity','1'); });
  const sv = D.snap[i];
  if (sv!==null){ dots[3].setAttribute('cx',x); dots[3].setAttribute('cy',D.ysn[i]);
    dots[3].setAttribute('stroke','#1ba784'); dots[3].setAttribute('opacity','1'); }
  else { dots[3].setAttribute('opacity','0'); }
  const shp = i? pc(D.sh[i],D.sh[i-1]) : '—';
  const cyp = i? pc(D.cyb[i],D.cyb[i-1]) : '—';
  const ap  = i? pc(D.a50[i],D.a50[i-1]) : '—';
  let shareTxt = '<b>'+fmt(D.step[i])+'</b> 亿份（季报阶梯）';
  if (sv!==null) shareTxt = '<b>'+fmt(sv)+'</b> 亿份（f84 快照）';
  else if (d > SFIRST && d < SLAST) shareTxt = '缺失（当日无 f84 快照）';
  tip.innerHTML = '<div style="font-size:12.5px;font-weight:700;margin-bottom:3px">'+d+'</div>'
    + '上证 <b>'+fmt(D.sh[i])+'</b> '+shp+'<br>'
    + '创业板 <b>'+fmt(D.cyb[i])+'</b> '+cyp+'<br>'
    + 'A50 <b>'+fmt(D.a50[i])+'</b> '+ap+'<br>'
    + '份额 '+shareTxt;
  tip.style.display='block';
  const w = tip.offsetWidth, h = tip.offsetHeight;
  let lx = e.clientX + 16, ly = e.clientY - h - 14;
  if (lx + w > window.innerWidth - 8) lx = e.clientX - w - 16;
  if (ly < 8) ly = e.clientY + 18;
  tip.style.left = lx+'px'; tip.style.top = ly+'px';
}
hit.addEventListener('mousemove', move);
hit.addEventListener('mouseleave', ()=>{ tip.style.display='none';
  vh.setAttribute('opacity','0'); dots.forEach(d=>d.setAttribute('opacity','0')); });
</script></body></html>""".replace("__SVG__", svg_path()).replace("__DATA__", js)


if __name__ == "__main__":
    p = draw_png()
    hp = os.path.join(RD, "%s_收盘_四要素_上证创业板A50_300ETF份额.html" % DATE)
    open(hp, "w", encoding="utf-8").write(build_html())
    print("PNG", p, os.path.getsize(p))
    print("HTML", hp, os.path.getsize(hp))
