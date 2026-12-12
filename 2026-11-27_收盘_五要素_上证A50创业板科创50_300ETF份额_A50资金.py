#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-26 收盘：上证 × 富时中国A50 日线 ｜ 300ETF 合计份额 ｜ A50 成分股主力净流入。

沿用 2026-11-24 四要素三面板版式；x 轴等比、不分段。
份额按方向染色：环比增加=红（加仓），减少=绿（减仓）；11-25 无 f84 快照，缺口用同向点划线连接。
输出 PNG + 自包含 HTML（内联 SVG + 悬停，外链 0）。
"""
import json, os, math, importlib.util

BASE = "/Users/longshelan/Desktop/我的文件/每日大盘"
RD = os.path.join(BASE, "reports")
DATE = "2026-11-27"
spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
bw = importlib.util.module_from_spec(spec); spec.loader.exec_module(bw); Cv = bw.Cv

D = json.load(open(os.path.join(RD, "_cache", "five_2026-11-27_data.json"), encoding="utf-8"))
dates, SH, A5 = D["dates"], D["sh"], D["a50"]
CYB, KC = D["cyb"], D["kc50"]
Q, SN = D["quarterly"], D["snaps"]
N = len(dates)
B0 = float(SH[0])
N_SH = [v / B0 * 100 for v in SH]
N_A5 = [v / A5[0] * 100 for v in A5]
N_CY = [v / CYB[0] * 100 for v in CYB]
N_KC = [v / KC[0] * 100 for v in KC]
COL_SH, COL_A5, COL_CY, COL_KC = (47,47,47), (43,108,176), (217,138,36), (126,87,194)

fm = {r["date"]: r["sum_yi"] for r in D["flow"]}
FLOW = [fm.get(d) for d in dates]

UP_RED = (208, 52, 44); DOWN_GREEN = (27, 167, 132)
RED_L = (225, 130, 120); GRN_L = (120, 190, 175)
INK = (34, 34, 34); DARK = (47, 47, 47); MUTED = (122, 122, 122)
GRID = (238, 238, 238); BLUE = (43, 108, 176); NEUT = (168, 168, 168)

W, H = 1900, 1400
X0, X1 = 108, 1640
P1 = (186, 566); P2 = (648, 946); P3 = (1028, 1330)

def pct(a, b): return (a / b - 1) * 100

qi = 0; step = []
for d in dates:
    while qi + 1 < len(Q) and Q[qi + 1]["date"] <= d:
        qi += 1
    step.append(Q[qi]["share"])
smap = {s["date"]: s for s in SN}
snapv = [smap[d]["share"] if d in smap else None for d in dates]

def bounds(vals, pad=0.04, grid=100):
    lo, hi = min(vals), max(vals)
    lo -= (hi - lo) * pad; hi += (hi - lo) * pad
    return int(lo // grid * grid), int(-(-hi // grid) * grid)

L_LO, L_HI = bounds(N_SH + N_A5 + N_CY + N_KC, 0.05, 20)
S_LO, S_HI = 400, 2900
fv = [v for v in FLOW if v is not None]
F_LO, F_HI = bounds(fv + [0], 0.08, 100)

xs = lambda i: X0 + (X1 - X0) * i / (N - 1)
yL = lambda v: P1[1] - (v - L_LO) / (L_HI - L_LO) * (P1[1] - P1[0])
yA = lambda v: P1[1] - (v - A_LO) / (A_HI - A_LO) * (P1[1] - P1[0])
yS = lambda v: P2[1] - (v - S_LO) / (S_HI - S_LO) * (P2[1] - P2[0])
yF = lambda v: P3[1] - (v - F_LO) / (F_HI - F_LO) * (P3[1] - P3[0])

def dashdot(cv, x1_, y1_, x2_, y2_, color, sw=1.3, pat=(7, 3, 2, 3)):
    L = math.hypot(x2_ - x1_, y2_ - y1_)
    if L <= 0: return
    ux, uy = (x2_ - x1_) / L, (y2_ - y1_) / L
    t = 0.0; k = 0
    while t < L:
        ln = pat[k % len(pat)]
        if k % 2 == 0:
            t2 = min(t + ln, L)
            cv.line(x1_ + ux * t, y1_ + uy * t, x1_ + ux * t2, y1_ + uy * t2, color, sw)
        t += ln; k += 1

def dotline(cv, x1_, y1_, x2_, y2_, color, step=3.4, r=0.95):
    L = math.hypot(x2_ - x1_, y2_ - y1_)
    if L <= 0: return
    ux, uy = (x2_ - x1_) / L, (y2_ - y1_) / L
    t = 0.0
    while t <= L:
        cv.dot(x1_ + ux * t, y1_ + uy * t, r, color)
        t += step


I_S0 = dates.index("2026-11-06")
SIDX_ALL = [i for i in range(N) if snapv[i] is not None]


def up_zones():
    """返回加仓（份额环比增加）的日期索引区间 [(i0,i1)]，连续段已合并。"""
    def ni(d):
        for i, x in enumerate(dates):
            if x >= d: return i
        return N - 1
    zs = []
    for k in range(1, len(Q)):
        if Q[k]["share"] > Q[k - 1]["share"] + 1e-9:
            end = ni(Q[k + 1]["date"]) if k + 1 < len(Q) else I_S0
            zs.append([ni(Q[k]["date"]), end])
    for a_, b_ in zip(SIDX_ALL, SIDX_ALL[1:]):
        if snapv[b_] > snapv[a_] + 1e-9:
            zs.append([a_, b_])
    zs.sort()
    out = []
    for a_, b_ in zs:
        if out and a_ <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b_)
        else:
            out.append([a_, b_])
    return out


UPZ = up_zones()


def dir_col(a, b, light=False):
    if b > a + 1e-9: return RED_L if light else UP_RED
    if b < a - 1e-9: return GRN_L if light else DOWN_GREEN
    return NEUT

# 份额分段：逐日方向
def share_segments():
    segs = []
    for i in range(1, N):
        a, b = step[i - 1], step[i]
        segs.append((i - 1, i, a, b, dir_col(a, b, light=True)))
    sidx = [i for i in range(N) if snapv[i] is not None]
    for a_, b_ in zip(sidx, sidx[1:]):
        segs.append((a_, b_, snapv[a_], snapv[b_], dir_col(snapv[a_], snapv[b_])))
    return segs

def draw_png():
    cv = Cv(W, H, mode="png")
    sh, a = SH[-1], A5[-1]
    ft = FLOW[-1]
    cv.text(104, 16, "2026-11-27 收盘  上证 × A50 × 创业板 × 科创50 ｜ 300ETF 合计份额 ｜ A50 主力净流入", 22, INK, bold=True)
    cv.rect(1520, 14, 216, 24, fill=(240, 245, 238), r=5)
    cv.text(1528, 17, "收盘 · 15:00 终值 · f84 26/26", 9.4, (40, 110, 78), bold=True)
    cv.text(104, 52, "上证 %.2f（%+.2f%%）｜ A50 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）｜ 科创50 %.2f（%+.2f%%）" % (
        sh, pct(sh, SH[-2]), a, pct(a, A5[-2]), CYB[-1], pct(CYB[-1], CYB[-2]), KC[-1], pct(KC[-1], KC[-2])), 11.5, MUTED)
    cv.text(104, 72, "四条线均以 2024-07-01 = 100 归一化后共用单轴（绝对点位相差 12 倍，硬分双轴会把科创50压平）；右侧卡片为绝对点位", 11, (150, 96, 40))
    cv.text(104, 92, "份额 = 季报阶梯 + f84 快照端点，不插值；按方向染色；9-30→11-06 为虚线，11-06 起为点线", 11, MUTED)
    cv.text(104, 110, "11-25 无 f84 快照，该日缺失，仅连接不插值", 11, (176, 96, 84))

    ly = 136
    cv.line(104, ly + 5, 138, ly + 5, COL_SH, 2.6); cv.text(146, ly - 1, "上证指数", 11, INK)
    cv.line(230, ly + 5, 264, ly + 5, COL_A5, 2.6); cv.text(272, ly - 1, "富时中国A50", 11, COL_A5)
    cv.line(400, ly + 5, 434, ly + 5, COL_CY, 2.6); cv.text(442, ly - 1, "创业板指", 11, COL_CY)
    cv.line(546, ly + 5, 580, ly + 5, COL_KC, 2.6); cv.text(588, ly - 1, "科创50", 11, COL_KC)
    cv.rect(682, ly - 2, 22, 13, fill=UP_RED, r=2); cv.text(710, ly - 1, "份额加仓", 11, UP_RED)
    cv.rect(792, ly - 2, 22, 13, fill=DOWN_GREEN, r=2); cv.text(820, ly - 1, "份额减仓", 11, DOWN_GREEN)
    cv.rect(902, ly - 3, 26, 15, fill=(252, 230, 226), r=2); cv.text(934, ly - 1, "浅红底 = 加仓区间", 11, (196, 96, 84))
    cv.line(1090, ly + 5, 1124, ly + 5, DARK, 2.6); cv.text(1132, ly - 1, "A50 主力净流入（红正绿负）", 11, MUTED)

    # ①
    cv.rect(X0, P1[0], X1 - X0, P1[1] - P1[0], fill=None, stroke=(226, 226, 226))
    cv.text(X0 + 2, P1[0] - 20, "① 上证 / 富时A50 / 创业板 / 科创50 日线（2024-07-01 = 100 归一化）", 12, INK, bold=True)
    v = L_LO
    while v <= L_HI + 0.1:
        y = yL(v); cv.line(X0, y, X1, y, GRID, 1)
        cv.text(X0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += (L_HI - L_LO) / 4
    for arr, col in ((N_SH, COL_SH), (N_A5, COL_A5), (N_CY, COL_CY), (N_KC, COL_KC)):
        cv.poly([(xs(i), yL(arr[i])) for i in range(N)], col, 1.7)
    cv.rect(1608, 246, 244, 104, fill=(255, 255, 255), r=6, stroke=(228, 228, 228))
    cv.text(1618, 262, "11-27 收盘（绝对点位）", 9.4, MUTED, bold=True)
    for k, (nm, raw, col) in enumerate((("上证", SH[-1], COL_SH), ("A50", A5[-1], COL_A5),
                                        ("创业板", CYB[-1], COL_CY), ("科创50", KC[-1], COL_KC))):
        yy = 282 + k * 19
        cv.line(1620, yy - 3, 1648, yy - 3, col, 2.6)
        cv.text(1656, yy, nm, 10, col)
        cv.text(1840, yy, "%.2f" % raw, 10, col, ha="right", bold=True)

    # ②
    cv.rect(X0, P2[0], X1 - X0, P2[1] - P2[0], fill=None, stroke=(226, 226, 226))
    cv.text(X0 + 2, P2[0] - 20, "② 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴，亿份）", 12, INK, bold=True)
    v = S_LO
    while v <= S_HI + 0.1:
        y = yS(v); cv.line(X0, y, X1, y, GRID, 1)
        cv.text(X1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 600
    _w = (X1 - X0) / (N - 1)
    for a_, b_ in UPZ:
        cv.rect(xs(a_) - _w / 2, P2[0] + 1, xs(b_) - xs(a_) + _w, P2[1] - P2[0] - 2,
                fill=(252, 230, 226), r=0)
    # 阶梯（浅色方向）
    i_s0 = dates.index("2026-11-06"); i_q3 = dates.index("2026-09-30")
    last_dir = 0
    for i in range(1, i_q3 + 1):
        dv = step[i] - step[i - 1]
        if dv > 1e-9: last_dir = 1
        elif dv < -1e-9: last_dir = -1
        hc_ = (RED_L if last_dir > 0 else GRN_L) if last_dir else NEUT
        cv.line(xs(i - 1), yS(step[i - 1]), xs(i), yS(step[i - 1]), hc_, 2.4)
        if dv != 0:
            cv.line(xs(i), yS(step[i - 1]), xs(i), yS(step[i]), UP_RED if dv > 0 else DOWN_GREEN, 2.4)
    # 季报末点 → 首个 f84 快照：虚线（仅连接，不插值）
    dashdot(cv, xs(i_q3), yS(step[i_q3]), xs(i_s0), yS(snapv[i_s0]), (205, 150, 120), 1.6, (9, 6))
    _mx = (xs(i_q3) + xs(i_s0)) / 2
    _my = (yS(step[i_q3]) + yS(snapv[i_s0])) / 2
    cv.text(_mx - 6, _my, "季报 → 快照", 8.6, (196, 140, 110), ha="right")
    cv.text(_mx - 6, _my + 12, "虚线·不插值", 8.2, (200, 155, 130), ha="right")
    sidx = [i for i in range(N) if snapv[i] is not None]
    for a_, b_ in zip(sidx, sidx[1:]):
        col = dir_col(snapv[a_], snapv[b_])
        dotline(cv, xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_]), col, 3.2, 1.05)
        if b_ - a_ > 1:
            cv.text(X1 - 6, yS(snapv[-1]) - 50, "11-25 缺失（点线仅连接）", 8.4, UP_RED, ha="right", bold=True)
    for i in sidx:
        cv.dot(xs(i), yS(snapv[i]), 3.2, dir_col(snapv[i - 1] if snapv[i - 1] is not None else snapv[i],
                                                   snapv[i]))
    up = snapv[sidx[-1]] - snapv[sidx[-2]]
    cv.text(xs(N - 1) - 14, yS(snapv[-1]) - 30, "%.2f 亿份（%s）" % (snapv[-1], dates[-1][5:]),
            10, UP_RED if up >= 0 else DOWN_GREEN, ha="right", bold=True)
    cv.text(xs(N - 1) - 14, yS(snapv[-1]) - 16, "较 %s %+.2f（%+.2f%%）" % (dates[sidx[-2]][5:], up, up / snapv[sidx[-2]] * 100),
            9, UP_RED if up >= 0 else DOWN_GREEN, ha="right")

    # ③
    cv.rect(X0, P3[0], X1 - X0, P3[1] - P3[0], fill=None, stroke=(226, 226, 226))
    cv.text(X0 + 2, P3[0] - 20, "③ 富时A50 成分股（50 只）主力净流入合计（东财超大单+大单，亿元）", 12, INK, bold=True)
    v = F_LO
    while v <= F_HI + 0.1:
        y = yF(v); cv.line(X0, y, X1, y, GRID, 1)
        cv.text(X0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += (F_HI - F_LO) / 4
    cv.line(X0, yF(0), X1, yF(0), (150, 150, 150), 1.2)
    wbar = max(1.4, (X1 - X0) / N * 0.62)
    for i in range(N):
        if FLOW[i] is None: continue
        y0 = yF(0); y1_ = yF(FLOW[i])
        cv.rect(xs(i) - wbar / 2, min(y0, y1_), wbar, max(abs(y1_ - y0), 0.8),
                fill=UP_RED if FLOW[i] >= 0 else DOWN_GREEN, r=0)
    if ft is not None:
        cv.text(X1 - 8, P3[0] + 16, "今日 %+.2f 亿元" % ft, 10.5, UP_RED if ft >= 0 else DOWN_GREEN, ha="right", bold=True)
    cv.text(X0 + 8, P3[0] + 16, "东财 fflow 日频，仅 2026-05-20 起有数据；此前留空，不补、不插值", 9, MUTED)

    # x 轴
    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01", "2025-10-09",
             "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-09", "2026-11-27"]
    for t in ticks:
        if t not in dates: continue
        i = dates.index(t)
        cv.line(xs(i), P3[1], xs(i), P3[1] + 4, (200, 200, 200), 1)
        cv.text(xs(i), P3[1] + 8, t[2:] if i == 0 else t[5:], 8.8, MUTED,
                ha="left" if i == 0 else "right" if i == N - 1 else "middle")

    cv.text(104, 1362, "11-27 收盘：上证 %.2f（%+.2f%%）｜ A50 %.2f（%+.2f%%）｜ 创业板 %.2f（%+.2f%%）｜ 科创50 %.2f（%+.2f%%）｜ 份额 %.2f 亿份（%+.2f）｜ A50 主力净流入 %+.2f 亿" % (
        sh, pct(sh, SH[-2]), a, pct(a, A5[-2]), CYB[-1], pct(CYB[-1], CYB[-2]), KC[-1], pct(KC[-1], KC[-2]),
        SN[-1]["share"], SN[-1]["share"] - SN[-2]["share"], ft), 10.5, INK, bold=True)
    cv.text(104, 1384, "注：份额为「跟踪沪深300 的 ETF」合计总份额，不含持有人身份，不等于申赎金额；A50 资金为 50 只成分股超大单+大单净额合计，非官方数据。不构成投资建议。", 9.5, MUTED)
    p = os.path.join(RD, "%s_收盘_五要素_上证A50创业板科创50_300ETF份额_A50资金.png" % DATE)
    cv.save_png(p)
    return p


# ---------------- SVG ----------------
def svg_path():
    sh, a = SH[-1], A5[-1]
    o = []
    o.append('<svg id="chart" viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" font-family="-apple-system,\'PingFang SC\',\'Microsoft YaHei\',sans-serif">' % (W, H))
    o.append('<rect width="%d" height="%d" fill="#fff"/>' % (W, H))
    o.append('<text x="104" y="34" font-size="24" font-weight="700" fill="#222">2026-11-26 收盘  上证 × 富时中国A50 日线 ｜ 300ETF 合计份额 ｜ A50 成分股主力净流入</text>')
    subs = ["上证 %.2f（%+.2f%%） ｜ A50 %.2f（%+.2f%%） ｜ 创业板 %.2f（%+.2f%%） ｜ 科创50 %.2f（%+.2f%%）" % (
        sh, pct(sh, SH[-2]), a, pct(a, A5[-2]), CYB[-1], pct(CYB[-1], CYB[-2]), KC[-1], pct(KC[-1], KC[-2])),
        "四条线均以 2024-07-01 = 100 归一化后共用单轴（绝对点位相差 12 倍，硬分双轴会把科创50压平）；右侧卡片为绝对点位",
        "份额 = 季报阶梯 + f84 快照端点，不插值；按方向染色；9-30→11-06 虚线，11-06 起为点线",
        "11-25 无 f84 快照，该日缺失，仅连接不插值；鼠标悬停查看五个要素"]
    for k, t in enumerate(subs):
        o.append('<text x="104" y="%d" font-size="11.5" fill="#7a7a7a">%s</text>' % (58 + k * 18, t))
    ly = 148
    ly = 148
    for x_, c_, t_ in ((104, "#2f2f2f", "上证指数"), (230, "#2b6cb0", "富时中国A50"),
                       (400, "#d98a24", "创业板指"), (546, "#7e57c2", "科创50")):
        o.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2.6"/><text x="%d" y="%d" font-size="11" fill="%s">%s</text>' % (x_, ly, x_ + 34, ly, c_, x_ + 42, ly - 3, c_, t_))
    o.append('<rect x="682" y="%d" width="22" height="13" rx="2" fill="#d0342c"/><text x="710" y="%d" font-size="11" fill="#d0342c">份额加仓</text>' % (ly - 5, ly - 3))
    o.append('<rect x="792" y="%d" width="22" height="13" rx="2" fill="#1ba784"/><text x="820" y="%d" font-size="11" fill="#1ba784">份额减仓</text>' % (ly - 5, ly - 3))
    o.append('<rect x="902" y="%d" width="26" height="15" rx="2" fill="#fce6e2"/><text x="934" y="%d" font-size="11" fill="#c46054">浅红底 = 加仓区间</text>' % (ly - 8, ly - 3))
    o.append('<line x1="1090" y1="%d" x2="1124" y2="%d" stroke="#2f2f2f" stroke-width="2.6"/><text x="1132" y="%d" font-size="11" fill="#7a7a7a">A50 主力净流入（红正绿负）</text>' % (ly, ly, ly - 3))

    # ①
    o.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#e2e2e2"/>' % (X0, P1[0], X1 - X0, P1[1] - P1[0]))
    o.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#222">① 上证 / 富时A50 / 创业板 / 科创50 日线（2024-07-01 = 100 归一化）</text>' % (X0 + 2, P1[0] - 20))
    v = L_LO
    while v <= L_HI + 0.1:
        y = yL(v)
        o.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (X0, y, X1, y))
        o.append('<text x="%d" y="%.1f" font-size="9" fill="#7a7a7a" text-anchor="end">%d</text>' % (X0 - 10, y - 4, v))
        v += (L_HI - L_LO) / 4
    for arr, c in ((N_SH, "#2f2f2f"), (N_A5, "#2b6cb0"), (N_CY, "#d98a24"), (N_KC, "#7e57c2")):
        pts = " ".join("%.1f,%.1f" % (xs(i), yL(arr[i])) for i in range(N))
        o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="1.7" stroke-linejoin="round"/>' % (pts, c))
    o.append('<rect x="1608" y="246" width="244" height="104" rx="6" fill="#fff" stroke="#e4e4e4"/>')
    o.append('<text x="1618" y="264" font-size="9.4" font-weight="700" fill="#7a7a7a">11-27 收盘（绝对点位）</text>')
    for k, (nm, raw, c) in enumerate((("上证", SH[-1], "#2f2f2f"), ("A50", A5[-1], "#2b6cb0"),
                                      ("创业板", CYB[-1], "#d98a24"), ("科创50", KC[-1], "#7e57c2"))):
        yy = 284 + k * 19
        o.append('<line x1="1620" y1="%d" x2="1648" y2="%d" stroke="%s" stroke-width="2.6"/>' % (yy - 3, yy - 3, c))
        o.append('<text x="1656" y="%d" font-size="10" fill="%s">%s</text>' % (yy, c, nm))
        o.append('<text x="1840" y="%d" font-size="10" font-weight="700" fill="%s" text-anchor="end">%.2f</text>' % (yy, c, raw))

    # ②
    o.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#e2e2e2"/>' % (X0, P2[0], X1 - X0, P2[1] - P2[0]))
    o.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#222">② 沪深300ETF 合计份额（26 只，季报阶梯 + f84 快照端点，右轴，亿份）</text>' % (X0 + 2, P2[0] - 20))
    v = S_LO
    while v <= S_HI + 0.1:
        y = yS(v)
        o.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (X0, y, X1, y))
        o.append('<text x="%d" y="%.1f" font-size="9" fill="#aa5a50">%d</text>' % (X1 + 10, y - 4, v))
        v += 600
    _w = (X1 - X0) / (N - 1)
    for a_, b_ in UPZ:
        o.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="#fce6e2"/>'
                 % (xs(a_) - _w / 2, P2[0] + 1, xs(b_) - xs(a_) + _w, P2[1] - P2[0] - 2))
    hx = {"r": "#d0342c", "g": "#1ba784", "n": "#a8a8a8"}
    def hc(a_, b_):
        return "r" if b_ > a_ + 1e-9 else ("g" if b_ < a_ - 1e-9 else "n")
    i_s0 = dates.index("2026-11-06"); i_q3 = dates.index("2026-09-30")
    last_dir = 0
    for i in range(1, i_q3 + 1):
        dv = step[i] - step[i - 1]
        if dv > 1e-9: last_dir = 1
        elif dv < -1e-9: last_dir = -1
        hc_ = ("#e18278" if last_dir > 0 else "#78beb0") if last_dir else "#a8a8a8"
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2.4"/>'
                 % (xs(i - 1), yS(step[i - 1]), xs(i), yS(step[i - 1]), hc_))
        if dv != 0:
            o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2.4"/>'
                     % (xs(i), yS(step[i - 1]), xs(i), yS(step[i]), "#d0342c" if dv > 0 else "#1ba784"))
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#cd9678" stroke-width="1.6" stroke-dasharray="9 6"/>'
             % (xs(i_q3), yS(step[i_q3]), xs(i_s0), yS(snapv[i_s0])))
    o.append('<text x="%.1f" y="%.1f" font-size="8.6" fill="#c48c6e" text-anchor="end">季报 → 快照·虚线不插值</text>'
             % ((xs(i_q3) + xs(i_s0)) / 2 - 6, (yS(step[i_q3]) + yS(snapv[i_s0])) / 2))
    sidx = [i for i in range(N) if snapv[i] is not None]
    for a_, b_ in zip(sidx, sidx[1:]):
        c = hx[hc(snapv[a_], snapv[b_])]
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2.6" stroke-dasharray="1.5 3" stroke-linecap="round"/>'
                 % (xs(a_), yS(snapv[a_]), xs(b_), yS(snapv[b_]), c))
        if b_ - a_ > 1:
            o.append('<text x="%.1f" y="%.1f" font-size="8.4" font-weight="700" fill="#d0342c" text-anchor="end">11-25 缺失（点线仅连接）</text>'
                     % (X1 - 6, yS(snapv[-1]) - 50))
    for i in sidx:
        o.append('<circle cx="%.1f" cy="%.1f" r="3.2" fill="%s"/>' % (xs(i), yS(snapv[i]), hx[hc(snapv[i - 1] if snapv[i - 1] is not None else snapv[i], snapv[i])]))

    # ③
    o.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#e2e2e2"/>' % (X0, P3[0], X1 - X0, P3[1] - P3[0]))
    o.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#222">③ 富时A50 成分股（50 只）主力净流入合计（东财超大单+大单，亿元）</text>' % (X0 + 2, P3[0] - 20))
    v = F_LO
    while v <= F_HI + 0.1:
        y = yF(v)
        o.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (X0, y, X1, y))
        o.append('<text x="%d" y="%.1f" font-size="9" fill="#7a7a7a" text-anchor="end">%d</text>' % (X0 - 10, y - 4, v))
        v += (F_HI - F_LO) / 4
    o.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#969696"/>' % (X0, yF(0), X1, yF(0)))
    wbar = max(1.4, (X1 - X0) / N * 0.62)
    for i in range(N):
        if FLOW[i] is None: continue
        y0 = yF(0); y1_ = yF(FLOW[i])
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>'
                 % (xs(i) - wbar / 2, min(y0, y1_), wbar, max(abs(y1_ - y0), 0.8), "#d0342c" if FLOW[i] >= 0 else "#1ba784"))

    ticks = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01", "2025-10-09",
             "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-09", "2026-11-27"]
    for t in ticks:
        if t not in dates: continue
        i = dates.index(t)
        o.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#c8c8c8"/>' % (xs(i), P3[1], xs(i), P3[1] + 4))
        o.append('<text x="%.1f" y="%d" font-size="8.8" fill="#7a7a7a" text-anchor="%s">%s</text>'
                 % (xs(i), P3[1] + 18, "start" if i == 0 else "end" if i == N - 1 else "middle", t[2:] if i == 0 else t[5:]))

    o.append('<line id="vh" x1="0" y1="%d" x2="0" y2="%d" stroke="#999" stroke-width="1" stroke-dasharray="4 4" opacity="0"/>' % (P1[0], P3[1]))
    for k in range(4):
        o.append('<circle id="d%d" r="5" fill="none" stroke-width="1.6" opacity="0"/>' % k)
    o.append('<rect id="hit" x="%d" y="%d" width="%d" height="%d" fill="transparent" style="cursor:crosshair"/>'
             % (X0, P1[0], X1 - X0, P3[1] - P1[0]))
    o.append('</svg>')
    return "".join(o)


def build_html():
    data = {"dates": dates, "sh": SH, "a50": A5, "cyb": CYB, "kc50": KC,
            "step": [round(v, 2) for v in step],
            "snap": None if False else [None if v is None else round(v, 2) for v in snapv],
            "flow": [None if v is None else round(v, 2) for v in FLOW],
            "X": [round(xs(i), 1) for i in range(N)],
            "ysh": [round(yL(v), 1) for v in N_SH], "ya": [round(yL(v), 1) for v in N_A5],
            "ycy": [round(yL(v), 1) for v in N_CY], "ykc": [round(yL(v), 1) for v in N_KC],
            "ys": [round(yS(v), 1) for v in step],
            "ysn": [None if v is None else round(yS(v), 1) for v in snapv],
            "yf0": round(yF(0), 1),
            "x0": X0, "x1": X1, "n": N}
    js = json.dumps(data, ensure_ascii=False)
    return """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>2026-11-26 四要素：上证×A50 与 300ETF 份额、A50 资金</title>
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
const D=__DATA__;
const svg=document.getElementById('chart'),hit=document.getElementById('hit');
const tip=document.getElementById('tip'),vh=document.getElementById('vh');
const dots=[0,1,2,3].map(k=>document.getElementById('d'+k));
const SIDX=D.snap.map((v,k)=>v!==null?k:-1).filter(k=>k>=0);
const SF=D.dates[SIDX[0]],SL=D.dates[SIDX[SIDX.length-1]];
const fmt=v=>v.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
const pc=(a,b)=>((a/b-1)*100>=0?'+':'')+((a/b-1)*100).toFixed(2)+'%';
function idxFrom(e){const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;
  const q=p.matrixTransform(svg.getScreenCTM().inverse());let best=0,bd=1e9;
  for(let k=0;k<D.X.length;k++){const dd=Math.abs(D.X[k]-q.x);if(dd<bd){bd=dd;best=k;}}return best;}
function move(e){const i=idxFrom(e),x=D.X[i],d=D.dates[i];
  vh.setAttribute('x1',x);vh.setAttribute('x2',x);vh.setAttribute('opacity','1');
  [[D.ysh[i],'#2f2f2f'],[D.ya[i],'#2b6cb0'],[D.ycy[i],'#d98a24'],[D.ykc[i],'#7e57c2']].forEach((t,k)=>{dots[k].setAttribute('cx',x);dots[k].setAttribute('cy',t[0]);dots[k].setAttribute('stroke',t[1]);dots[k].setAttribute('opacity','1');});
  const sv=D.snap[i];
  if(sv!==null){dots[2].setAttribute('cx',x);dots[2].setAttribute('cy',D.ysn[i]);dots[2].setAttribute('stroke','#d0342c');dots[2].setAttribute('opacity','1');}
  else{dots[2].setAttribute('opacity','0');}
  const shp=i?pc(D.sh[i],D.sh[i-1]):'—', ap=i?pc(D.a50[i],D.a50[i-1]):'—';
  let share='<b>'+fmt(D.step[i])+'</b> 亿份（季报阶梯）';
  if(sv!==null)share='<b>'+fmt(sv)+'</b> 亿份（f84 快照）';
  else if(d>SF&&d<SL)share='缺失（当日无 f84 快照）';
  const fl=D.flow[i];const flt=fl===null?'—':(fl>=0?'+':'')+fl.toFixed(2)+' 亿元';
  tip.innerHTML='<div style="font-size:12.5px;font-weight:700;margin-bottom:3px">'+d+'</div>'
   +'上证 <b>'+fmt(D.sh[i])+'</b> '+shp+'<br>'
   +'A50 <b>'+fmt(D.a50[i])+'</b> '+ap+'<br>'
   +'创业板 <b>'+fmt(D.cyb[i])+'</b> '+(i?pc(D.cyb[i],D.cyb[i-1]):'—')+'<br>'
   +'科创50 <b>'+fmt(D.kc50[i])+'</b> '+(i?pc(D.kc50[i],D.kc50[i-1]):'—')+'<br>'
   +'份额 '+share+'<br>'
   +'A50 主力净流入 <b>'+flt+'</b>';
  tip.style.display='block';
  const w=tip.offsetWidth,h=tip.offsetHeight;let lx=e.clientX+16,ly=e.clientY-h-14;
  if(lx+w>window.innerWidth-8)lx=e.clientX-w-16;if(ly<8)ly=e.clientY+18;
  tip.style.left=lx+'px';tip.style.top=ly+'px';}
hit.addEventListener('mousemove',move);
hit.addEventListener('mouseleave',()=>{tip.style.display='none';vh.setAttribute('opacity','0');dots.forEach(d=>d.setAttribute('opacity','0'));});
</script></body></html>""".replace("__SVG__", svg_path()).replace("__DATA__", js)


if __name__ == "__main__":
    p = draw_png()
    hp = os.path.join(RD, "%s_收盘_五要素_上证A50创业板科创50_300ETF份额_A50资金.html" % DATE)
    open(hp, "w", encoding="utf-8").write(build_html())
    print("PNG", p, os.path.getsize(p))
    print("HTML", hp, os.path.getsize(hp))
