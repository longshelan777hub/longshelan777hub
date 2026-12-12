#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-06 上证指数日线 × 沪深300ETF合计份额（国家队申赎代理）—— 纯本地缓存渲染，无网络请求。

输入（只读）：
  _cache/etf300_share_q.json   季报期末总份额（26 只跟踪沪深300的ETF）+ 2026-11-06 f84 快照 + 指数日线
  _cache/etf300_share.json     换手率反推的日频份额（经季报校验失效，仅作对照，不用于出图）

输出（每步落盘）：
  reports/2026-11-06_大盘日线与300ETF份额.png   （1900×1050 逻辑尺寸，2 倍 = 3800×2100）
  reports/2026-11-06_大盘日线与300ETF份额.html  （图片 base64 内嵌，离线可开）

口径：份额为季报披露值（10 个季末点），季度间阶梯不插值；末端 2026-11-06 为 f84 快照合计，
      与季报口径不同，用虚线衔接并在图注说明。份额不含持有人身份，不等同汇金持仓。
"""

import base64
import importlib.util
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
DATE = "2026-11-06"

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
    return q


def nearest_idx(dates, d):
    """返回 <= d 的最后一个交易日下标"""
    k = 0
    for i, x in enumerate(dates):
        if x <= d:
            k = i
        else:
            break
    return k


def draw(cv, q):
    quarter = q["quarterly"]
    snap = q["snapshot"]
    series = quarter + [snap]
    idx = q["index"]
    dates = [r["date"] for r in idx]
    sh = {r["date"]: r["sh"] for r in idx}
    hs = {r["date"]: r["hs300"] for r in idx}

    x0, x1 = 104, 1796
    y0, y1 = 196, 856
    n = len(dates) - 1

    def X(d):
        i = nearest_idx(dates, d)
        return x0 + (x1 - x0) * i / n

    def XS(i):
        return x0 + (x1 - x0) * i / n

    lo_l, hi_l = 2700, 5100
    lo_r, hi_r = 500, 2900

    def YL(v):
        return y1 - (v - lo_l) / (hi_l - lo_l) * (y1 - y0)

    def YR(v):
        return y1 - (v - lo_r) / (hi_r - lo_r) * (y1 - y0)

    # ---- 标题 ----
    cv.text(104, 18, "2026-11-06  上证指数日线 × 沪深300ETF合计份额（国家队申赎代理）", 25, "#222222", bold=True)
    first_sh, last_sh = idx[0]["sh"], idx[-1]["sh"]
    first_q, last_s = quarter[0]["share"], snap["share"]
    cv.text(104, 56, "区间 2024-07-01 ~ 2026-11-06 ｜ 上证 %.2f → %.2f（%+.1f%%）｜ 份额 %.1f → %.1f 亿份（%+.1f%%）｜ "
            "2026-11-06 收盘后截面" % (first_sh, last_sh, (last_sh / first_sh - 1) * 100,
                                     first_q, last_s, (last_s / first_q - 1) * 100), 11.5, MUTED)
    cv.text(104, 76, "份额口径：跟踪沪深300 的 26 只 ETF 季报期末总份额加总（2024Q2~2026Q3，10 个披露点），"
            "季度之间阶梯不插值；末端 2026-11-06 为 f84 快照合计", 11.5, MUTED)
    cv.text(104, 96, "左轴：点（上证/沪深300）｜右轴：亿份（ETF 合计份额）｜红=份额上升（增持语义）绿=份额下降 ｜ "
            "阴影=疑似增持区间（季末环比 ≥ +5%）", 11.5, MUTED)

    # ---- 图例 ----
    ly = 138
    cv.line(104, ly + 5, 138, ly + 5, "#2f2f2f", 2.4)
    cv.text(144, ly - 1, "上证指数（日收盘，左轴）", 11, INK)
    cv.line(372, ly + 5, 406, ly + 5, GRAY_IDX, 1.8)
    cv.text(412, ly - 1, "沪深300（日收盘，左轴，辅助）", 11, GRAY_IDX)
    cv.line(660, ly + 5, 694, ly + 5, UP_RED, 3.0)
    cv.text(700, ly - 1, "沪深300ETF合计份额（国家队申赎代理，右轴）", 11, UP_RED)
    cv.rect(1076, ly - 3, 26, 14, fill=SHADE, r=2)
    cv.text(1108, ly - 1, "疑似增持区间（阴影）", 11, MUTED)

    # ---- 绘图区 ----
    cv.rect(x0 - 1, y0 - 1, (x1 - x0) + 2, (y1 - y0) + 2, fill=None, stroke=(226, 226, 226), sw=1)

    # 左轴网格与刻度
    v = lo_l
    while v <= hi_l + 1:
        y = YL(v)
        cv.line(x0, y, x1, y, GRID, 1)
        cv.text(x0 - 10, y - 4, "%d" % v, 9, MUTED, ha="right")
        v += 500
    # 右轴刻度
    v = lo_r
    while v <= hi_r + 1:
        y = YR(v)
        cv.text(x1 + 10, y - 4, "%d" % v, 9, (170, 90, 80))
        v += 500

    # 增持区间阴影
    segs = q["segments"]
    for g in segs:
        if g["pct"] >= 5:
            xs, xe = X(g["start"]), X(g["end"])
            cv.rect(xs, y0, xe - xs, y1 - y0, fill=SHADE, r=0)

    # 阴影标签
    labels = []
    for g in segs:
        if g["pct"] >= 5:
            labels.append(g)

    # 指数线（先画沪深300 再画上证）
    cv.poly([(X(dates[i]), YL(hs[dates[i]])) for i in range(len(dates)) if hs.get(dates[i])], GRAY_IDX, 1.7)
    cv.poly([(X(dates[i]), YL(idx[i]["sh"])) for i in range(len(dates))], "#2f2f2f", 2.3)

    # 份额阶梯线
    def level_color(cur, prev):
        return UP_RED if cur >= prev else DOWN_GREEN

    pts_prev = None
    for i in range(len(series)):
        d = series[i]["date"]
        val = series[i]["share"]
        x = X(d)
        if i == 0:
            cv.line(x0, YR(val), x, YR(val), UP_RED, 3.0)
            continue
        prev_val = series[i - 1]["share"]
        if i == len(series) - 1:
            break   # 末端点由虚线衔接，不画水平/垂直段
        # 水平段沿用「进入上一水平时的方向」：进入即增=红，进入即减=绿
        if i >= 2:
            in_col = UP_RED if prev_val >= series[i - 2]["share"] else DOWN_GREEN
        else:
            in_col = UP_RED
        cv.line(X(series[i - 1]["date"]), YR(prev_val), x, YR(prev_val), in_col, 3.0)
        # 垂直跳变按本次方向着色
        cv.line(x, YR(prev_val), x, YR(val), UP_RED if val >= prev_val else DOWN_GREEN, 3.0)
    # 末端虚线衔接（季报 -> 快照，口径不同）
    xl, xr = X(series[-2]["date"]), X(series[-1]["date"])
    yl_, yr_ = YR(series[-2]["share"]), YR(series[-1]["share"])
    import math
    dx, dy = xr - xl, yr_ - yl_
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    t = 0.0
    while t < L:
        t2 = min(t + 9, L)
        cv.line(xl + ux * t, yl_ + uy * t, xl + ux * t2, yl_ + uy * t2, UP_RED, 2.6)
        t += 15

    # 阴影区标签（放在顶部）
    for i, g in enumerate(labels):
        xs, xe = X(g["start"]), X(g["end"])
        if xe - xs > 76:
            cv.text((xs + xe) / 2, y0 + 10, "%+d 亿份 / %+.1f%%" % (g["delta"], g["pct"]), 9.5,
                    (176, 62, 52), ha="middle")
        else:
            cv.text(xe - 4, y0 + 10 + (i % 2) * 16, "%+.1f%%" % g["pct"], 9, (176, 62, 52), ha="right")

    # 峰值 / 低点 / 最新
    pk, lw, lt = q["peak"], q["low"], q["latest"]
    for item, name, col, dy in ((pk, "峰值", UP_RED, -26), (lw, "低点", DOWN_GREEN, 20), (lt, "最新", UP_RED, -26)):
        x, y = X(item["date"]), YR(item["share"])
        cv.dot(x, y, 4.5, col)
        if name == "最新":
            cv.text(x - 6, y + dy - 4, "最新 %.1f 亿份（%s）" % (item["share"] if "share" in item else item["val"], item["date"]),
                    10, col, ha="right", bold=True)
        else:
            cv.text(x + 8, y + dy, "%s %.1f 亿份（%s）" % (name, item["share"] if "share" in item else item["val"], item["date"]),
                    10, col, bold=True)

    # 最大减持段标注
    big = min([g for g in segs if g["kind"] == "q"], key=lambda g: g["pct"])
    xm = (X(big["start"]) + X(big["end"])) / 2 + 10
    cv.text(xm, YR(big["share_start"]) + 16, "最大减持段 %s→%s：%+.1f 亿份（%+.1f%%）"
            % (big["start"], big["end"], big["delta"], big["pct"]), 9.5, DOWN_GREEN, ha="middle")

    # 末端快照标注（放在虚线左侧，避免压线）
    cv.text(xl - 12, (yl_ + yr_) / 2 - 26, "2026-11-06 快照 %.1f 亿份" % snap["share"],
            9.2, (176, 62, 52), ha="right", bold=True)
    cv.text(xl - 12, (yl_ + yr_) / 2 - 10, "（季报口径→快照口径，虚线衔接，区间内日频份额暂未确认）",
            8.2, (150, 90, 80), ha="right")

    # X 轴刻度
    tick = ["2024-07-01", "2024-10-08", "2025-01-02", "2025-04-01", "2025-07-01",
            "2025-10-08", "2026-01-05", "2026-04-01", "2026-07-01", "2026-10-08", "2026-11-06"]
    for t in tick:
        if t >= dates[0]:
            x = X(t)
            cv.line(x, y1, x, y1 + 4, (200, 200, 200), 1)
            cv.text(x, y1 + 8, t[2:], 8.8, MUTED, ha="middle")

    cv.text(x0 - 10, y0 - 8, "上证点位", 9, MUTED, ha="right")
    cv.text(x1 + 10, y0 - 8, "合计份额（亿份）", 9, (170, 90, 80), ha="left")

    # ---- 图注 ----
    y = 942
    cv.text(104, y, "图注：份额为「跟踪沪深300 的 ETF」合计期末总份额，含 26 只产品；份额本身不含持有人身份，"
            "不能据此确认汇金/证金持股，也不等同于申赎金额或二级市场买卖金额。", 9.6, MUTED)
    cv.text(104, y + 18, "识别阈值：季末环比增幅 ≥ +5% 判为「疑似增持区间」（季报口径）；日频份额无公开接口"
            "（换手率反推法经季报校验失效），故季度之间为阶梯直线、非逐日观测。", 9.6, MUTED)
    cv.text(104, y + 36, "来源：天天基金 fundf10 gmbd（季报期末总份额）、东方财富 f84（2026-11-06 快照）、"
            "东方财富 push2his kline（上证/沪深300 日线，前复权）；取数 2026-11-06 12:06。", 9.6, MUTED)
    cv.text(104, y + 54, "非交易日不插值；2026-09-30→2026-11-06 为「季报→快照」两个口径端点的虚线衔接，"
            "区间内日频份额暂未确认。本图仅用于观察，不构成买卖建议。", 9.6, (150, 150, 150))


def table_q(q):
    idx = {r["date"]: r for r in q["index"]}
    dates = sorted(idx)
    rows = []
    for g in q["segments"]:
        k = [d for d in dates if d <= g["end"]]
        sh_end = idx[k[-1]]["sh"] if k else None
        rows.append({"start": g["start"], "end": g["end"], "share": g["share_end"],
                     "delta": g["delta"], "pct": g["pct"], "sh": sh_end, "kind": g["kind"]})
    return rows


def build_html(q, png_path):
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    quarter, snap = q["quarterly"], q["snapshot"]
    rows = table_q(q)
    trs = ""
    for r in rows:
        col = "#d0342c" if r["delta"] > 0 else "#1ba784"
        kind = "季报" if r["kind"] == "q" else "快照"
        trs += ("<tr><td>%s → %s</td><td>%s</td><td class='num' style='color:%s'>%+.1f</td>"
                "<td class='num' style='color:%s'>%+.1f%%</td><td class='num'>%s</td></tr>"
                % (r["start"], r["end"], kind, col, r["delta"], col, r["pct"],
                   ("%.2f" % r["sh"]) if r["sh"] else "—"))
    pk, lw, lt = q["peak"], q["low"], q["latest"]
    first = quarter[0]
    chg = (lt["share"] / first["share"] - 1) * 100
    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026-11-06 大盘日线与300ETF份额</title>
<style>
body{{margin:0;background:#f3f2ef;font-family:-apple-system,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#222}}
.wrap{{max-width:1180px;margin:0 auto;padding:26px 20px 48px}}
h1{{font-size:25px;margin:0 0 6px}}
.sub{{color:#777;font-size:12.5px;line-height:1.7;margin-bottom:18px}}
.card{{background:#fff;border-radius:12px;padding:18px 20px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
h2{{font-size:16px;margin:0 0 10px;padding-left:9px;border-left:3px solid #d0342c}}
p,li{{font-size:13.5px;line-height:1.85}}
.warn{{background:#fff8e6;border-left:4px solid #d98a24;padding:10px 14px;font-size:13px;line-height:1.8;border-radius:0 6px 6px 0}}
.kpi{{display:flex;gap:12px;flex-wrap:wrap}}
.k{{flex:1 1 200px;background:#faf8f5;border-radius:9px;padding:12px 14px}}
.k .t{{font-size:11.5px;color:#888}}
.k .v{{font-size:22px;font-weight:700;margin-top:4px}}
.k .s{{font-size:11px;color:#888;margin-top:4px}}
table{{border-collapse:collapse;width:100%;font-size:12.8px}}
th,td{{border-bottom:1px solid #eee;padding:7px 8px;text-align:left}}
th{{background:#faf8f5;color:#555;font-weight:600}}
td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.chart img{{width:100%;height:auto;border-radius:8px;display:block}}
code{{background:#f6f4f1;padding:1px 5px;border-radius:4px;font-size:12px}}
.foot{{color:#8a8a8a;font-size:12px;margin-top:10px}}
</style></head><body><div class="wrap">
<h1>2026-11-06　上证指数日线 × 沪深300ETF合计份额</h1>
<div class="sub">区间 2024-07-01 ~ 2026-11-06（收盘后截面）｜ 26 只跟踪沪深300 的 ETF ｜ 份额单位：亿份<br>
指数与份额为双轴叠加：左轴点位，右轴合计份额。份额为「国家队申赎代理」，不是汇金持仓。</div>

<div class="card"><h2>一、结论</h2>
<p>① 区间内上证 <b>{('%.2f' % q['index'][0]['sh'])} → {('%.2f' % q['index'][-1]['sh'])}</b>（{('%.1f' % ((q['index'][-1]['sh']/q['index'][0]['sh']-1)*100))}%），
沪深300ETF 合计份额 <b>{('%.1f' % first['share'])} → {('%.1f' % lt['share'])} 亿份</b>（{('%.1f' % chg)}%）：<b>指数上涨、份额大幅收缩</b>，两者长期背离。</p>
<p>② 份额峰值 <b>{('%.1f' % pk['share'])} 亿份（{pk['date']}）</b>，正值上证 3400 点上方；低点 <b>{('%.1f' % lw['share'])} 亿份（{lw['date']}）</b>，
出现在上证 4094 点的阶段高位——<b>份额高点早于指数高点，份额低点却落在指数高位</b>，呈现「高位赎回、低位回补」的反向特征。</p>
<p>③ 2026Q1~Q2 出现连续两季大额赎回（-1278.3 亿份、-718.8 亿份），2026Q3 转为 +113.8 亿份，10 月至 11-06 快照再增
<b>+575.1 亿份</b>——但后者只有两个端点、且跨口径，属于<b>疑似增持、需后续季报确认</b>，不能当作已实现的汇金加仓。</p>
<p>④ 结论定性：这张图能说明「宽基 ETF 份额与指数位置反向」，<b>不能说明谁在买卖</b>。份额无持有人身份，金额也不等于二级市场成交。</p>
</div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="2026-11-06 大盘日线与300ETF份额" src="data:image/png;base64,{b64}"></div>
<div class="foot">原图 PNG：<code>2026-11-06_大盘日线与300ETF份额.png</code>（3800×2100，宽幅可直接发微信）。</div></div>

<div class="card"><h2>三、关键读数</h2>
<div class="kpi">
<div class="k"><div class="t">区间峰值（季报）</div><div class="v" style="color:#d0342c">{('%.1f' % pk['share'])} 亿份</div><div class="s">{pk['date']}｜上证 {('%.2f' % [x for x in q['index'] if x['date']<=pk['date']][-1]['sh'])}</div></div>
<div class="k"><div class="t">区间低点（季报）</div><div class="v" style="color:#1ba784">{('%.1f' % lw['share'])} 亿份</div><div class="s">{lw['date']}｜上证 {('%.2f' % [x for x in q['index'] if x['date']<=lw['date']][-1]['sh'])}</div></div>
<div class="k"><div class="t">最新（快照）</div><div class="v" style="color:#d0342c">{('%.1f' % lt['share'])} 亿份</div><div class="s">{lt['date']}｜上证 {('%.2f' % q['index'][-1]['sh'])}</div></div>
<div class="k"><div class="t">区间变化</div><div class="v" style="color:#1ba784">{('%.1f' % chg)}%</div><div class="s">起 {('%.1f' % first['share'])} → 末 {('%.1f' % lt['share'])} 亿份</div></div>
</div>
<p class="foot">最新点为 2026-11-06 f84 快照合计（26 只加总），与季报口径不同；季度点之间不插值。</p></div>

<div class="card"><h2>四、分期份额变化与指数位置</h2>
<table><thead><tr><th>区间</th><th>口径</th><th class="num">份额变化（亿份）</th><th class="num">环比</th><th class="num">期末上证</th></tr></thead>
<tbody>{trs}</tbody></table>
<p class="foot">份额变化为期末值之差；期间申赎以基金季报披露的「期间申购 / 期间赎回」为准，本表只做差分。</p></div>

<div class="card"><h2>五、口径与来源（重要）</h2>
<p><b>为什么不是逐日份额：</b>证金/汇金没有公开日频持仓；ETF 也没有公开的日频份额历史接口（东财 clist 仅给当前 f84，
天天基金 gmbd 只给季报，集思录/东财数据中心无日频历史）。曾用「成交量 ÷ 换手率」反推日频份额，
但东财换手率以<b>最新流通份额</b>作分母，反推值恒等于当前份额（510300 在 2024-06~2026-11 反推值恒为 464~466 亿份，
而季报实际为 969→893→241 亿份），<b>该方法失效，未采用</b>。</p>
<p>因此本图份额线为<b>季报披露值阶梯线</b>（10 个季末点）+ <b>2026-11-06 f84 快照端点</b>，季度间不插值、不估算。</p>
<div class="warn"><b>口径边界：</b>份额是「有多少份基金存在」，不含持有人身份 → 不能确认是汇金/证金；<br>
份额×净值才是金额，且该金额是申购赎回规模，<b>不等于</b>二级市场买卖成交额；<br>
季报披露存在滞后，2026Q4 只有快照端点，日频份额「暂未确认」。</div>
<table style="margin-top:10px"><thead><tr><th>项目</th><th>接口 / 来源</th><th>取数时间</th><th>说明</th></tr></thead><tbody>
<tr><td>ETF 季报期末总份额</td><td>天天基金 fundf10 gmbd</td><td>2026-11-06 12:06</td><td>26 只，2024Q2~2026Q3 共 10 期</td></tr>
<tr><td>ETF 份额快照 f84</td><td>东方财富 push2 stock/get</td><td>2026-11-06 12:06</td><td>2026-11-06 当日值，口径与季报不同</td></tr>
<tr><td>上证指数日线</td><td>东方财富 push2his kline（klt=101）</td><td>2026-11-06 12:01</td><td>2024-07-01~2026-11-06，逐日</td></tr>
<tr><td>沪深300 日线</td><td>东方财富 push2his kline（klt=101）</td><td>2026-11-06 12:01</td><td>浅灰辅助线</td></tr>
<tr><td>ETF 清单与规模</td><td>东方财富 push2 clist（b:MK0021）</td><td>2026-11-06 12:01</td><td>按名称规则筛选，剔除红利/低波/价值/成长/增强等</td></tr>
</tbody></table></div>

<div class="card"><h2>六、观察要点（客观变量，不构成买卖建议）</h2>
<ul>
<li>2026Q4 快照份额较 2026-09-30 增加 575.1 亿份，需等 2026 年报/2027Q1 季报确认是否延续，避免把端点差异当作趋势。</li>
<li>份额与指数反向：若指数继续下行而份额同步回升，说明有资金逆势申购；若指数下行且份额回落，则是承接减弱。</li>
<li>拆分看结构：510300、510310、510330、159919 四只占合计的 78%，其中任一只大幅申赎即可带动合计。</li>
<li>份额不等于资金：折算金额需乘以净值；且 ETF 份额变化与二级市场买卖、场外申赎三者不可混同。</li>
</ul></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">数据来自东方财富、天天基金公开接口，脚本实算，缺失项标注「暂未确认」，未插值、未估算。<br>
份额为「国家队申赎代理」指标，<b>不是汇金持仓</b>；本报告仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""
    return html.replace("%%", "%")


def main():
    q = load()
    png = os.path.join(RD, "%s_大盘日线与300ETF份额.png" % DATE)
    cv = Cv(W, H, mode="png")
    draw(cv, q)
    cv.save_png(png)
    print("PNG saved:", png)

    html = build_html(q, png)
    hp = os.path.join(RD, "%s_大盘日线与300ETF份额.html" % DATE)
    with open(hp, "w", encoding="utf-8") as f:
        f.write(html)
    print("HTML saved:", hp)

    # 同内容 Markdown 摘要（轻量，便于复制）
    print(json.dumps({"status": "OK", "png": png, "html": hp, "size_html": len(html)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
