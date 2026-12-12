#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上证50 现货（000016）vs IH 主力连续 · 基差走势（2026-01-05 → 2026-11-24）

数据：
  现货  东财 push2his kline secid=1.000016（fqt=0，日收盘）
  期货  新浪 InnerFuturesNewService.getDailyKLine symbol=IH0（IH 主力连续）
        换月日由「IH0 收盘 == 哪个具体合约收盘（±0.06）」逐日反推，118/118 天全部匹配到真实合约
口径：基差 = 现货 − 期货（点）；基差% = 基差 ÷ 现货 × 100；未平滑，换月处保留跳变
输出：PNG + 单文件 HTML（内联 SVG + 原生 JS，零外链）
"""

import base64
import math
import importlib.util
import json
import os
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-11-24"
UA = "Mozilla/5.0"

W, H = 1900, 1088
x0, x1 = 120, 1740
P1 = (214, 648)      # 基差面板
P2 = (706, 898)      # 现货 / 期货 面板
INK = (34, 34, 34)
MUTED = (128, 128, 128)
GRID = (232, 232, 232)
AXIS = (150, 150, 150)
RED = (176, 48, 38)      # 现货 / 正基差（A股红涨）
BLUE = (43, 108, 176)    # 期货
GREEN = (44, 140, 88)    # 负基差
AMBER = (196, 138, 22)


def cvmod():
    spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load():
    d = json.load(open(os.path.join(CACHE, "ih_basis_%s_ytd.json" % DATE), encoding="utf-8"))
    cons = d["contracts"]
    rows = [r for r in d["rows"] if r.get("ih0") and r["d"] >= "2026-01-01"]
    for r in rows:   # 用 IH0（主力连续）的收盘，并反推它当天对应哪个真实合约
        m = [c for c, v in cons.items() if r["d"] in v and abs(v[r["d"]] - r["ih0"]) < 0.06]
        r["c"] = sorted(m)[0] if m else None
        r["fut"] = r["ih0"]
    dates = [r["d"] for r in rows]
    spot = [r["spot"] for r in rows]
    fut = [r["fut"] for r in rows]
    basis = [round(s - f, 2) for s, f in zip(spot, fut)]
    pct = [round(b / s * 100, 3) for b, s in zip(basis, spot)]
    rolls = []
    prev = None
    for i, r in enumerate(rows):
        c = r.get("c")
        if prev and c and c != prev:
            rolls.append({"i": i, "d": dates[i], "frm": prev, "to": c})
        prev = c or prev
    return {"dates": dates, "spot": spot, "fut": fut, "basis": basis, "pct": pct,
            "rolls": rolls, "rows": rows,
            "spot_src": d.get("spot_src", "东财 kline fqt=0"),
            "matched": sum(1 for r in rows if r.get("c")),
            "contracts": sorted({r["c"] for r in rows if r.get("c")}),
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M")}


def nice(vmin, vmax, n=5):
    span = vmax - vmin or 1.0
    raw = span / n
    mag = 10 ** len(str(int(abs(raw)))) if abs(raw) >= 1 else 1
    for m in (1, 2, 2.5, 5, 10):
        st = m * mag / 10 if mag >= 10 else m * mag
        if st >= raw:
            break
    lo = math.floor(vmin / st) * st
    hi = lo + st * n
    while hi < vmax:
        hi += st
    return lo, hi, st


def geo(q):
    n = len(q["dates"])
    slot = (x1 - x0) / n
    bmin, bmax = min(q["basis"]), max(q["basis"])
    lo, hi, st = nice(min(bmin, -1) - 4, bmax + 4, 5)
    pmin, pmax = min(q["pct"]), max(q["pct"])
    pl, ph, pst = nice(min(pmin, -0.5) - 0.4, pmax + 0.4, 5)
    t1, b1 = P1
    t2, b2 = P2
    smin, smax = min(min(q["spot"]), min(q["fut"])), max(max(q["spot"]), max(q["fut"]))
    sl, sh, sst = nice(smin - 20, smax + 20, 5)

    def xc(i):
        return x0 + slot * (i + 0.5)

    def yB(v):
        return b1 - (v - lo) / (hi - lo) * (b1 - t1)

    def yP(v):
        return b1 - (v - pl) / (ph - pl) * (b1 - t1)

    def yS(v):
        return b2 - (v - sl) / (sh - sl) * (b2 - t2)

    return {"slot": slot, "xc": xc, "yB": yB, "yP": yP, "yS": yS,
            "savg": sum(q["spot"]) / len(q["spot"]),
            "brange": (lo, hi, st), "prange": (pl, ph, pst), "srange": (sl, sh, sst)}


def draw(cv, q):
    g = geo(q)
    dates, spot, fut, basis = q["dates"], q["spot"], q["fut"], q["basis"]
    n = len(dates)
    t1, b1 = P1
    t2, b2 = P2
    lo, hi, st = g["brange"]
    pl, ph, pst = g["prange"]
    sl, sh, sst = g["srange"]

    cv.text(60, 26, "上证50 现货（000016）× IH 主力连续 · 基差走势（年初至今）",
            28, INK, bold=True)
    cv.text(60, 70, "区间 %s → %s（年初至今）｜ 基差 = 现货 − 期货（点），右轴为基差 ÷ 现货 ｜ 日收盘、未平滑" % (dates[0], DATE),
            13, (90, 90, 90))
    cv.text(x1, 70, "共 %d 个交易日 ｜ 取数 %s" % (n, q["fetched_at"]), 12.5, MUTED, ha="right")

    # 图例
    ly = 112
    cv.rect(60, ly, 14, 14, fill=RED, r=2)
    cv.text(82, ly + 1, "基差（左轴，点）", 12, (70, 70, 70))
    cv.line(232, ly + 7, 262, ly + 7, BLUE, 2.4)
    cv.text(270, ly + 1, "现货 000016 ／ IH 主力连续（下方面板）", 12, (70, 70, 70))
    cv.dash(600, ly + 7, 636, ly + 7, AMBER, 1.6, seg=6, gap=4)
    cv.text(644, ly + 1, "换月日（未平滑）", 12, (70, 70, 70))
    cv.text(830, ly + 1, "零轴以上 = 现货升水（期货贴水）", 11.5, MUTED)

    # ---- 面板 1：基差 ----
    for k in range(6):
        v = lo + st * k
        y = g["yB"](v)
        cv.line(x0, y, x1, y, GRID, 1.2)
        cv.text(x0 - 14, y - 5, "%.0f" % v, 11.5, (110, 110, 110), ha="right")
        cv.text(x1 + 14, y - 5, "%.2f%%" % (v / g["savg"] * 100), 11.5, (110, 110, 110))
    zero = g["yB"](0)
    cv.line(x0, zero, x1, zero, (120, 120, 120), 1.6)
    if lo < 0:
        cv.text(x0 - 14, zero - 5, "0", 11.5, (80, 80, 80), ha="right", bold=True)

    # 基差柱（正红负绿，浅色填充）+ 折线
    bw = max(g["slot"] * 0.62, 2.0)
    for i, b in enumerate(basis):
        yy = g["yB"](b)
        cv.rect(g["xc"](i) - bw / 2, min(yy, zero), bw, max(abs(zero - yy), 1),
                fill=(246, 226, 222) if b >= 0 else (222, 238, 228), r=1)
    cv.poly([(g["xc"](i), g["yB"](b)) for i, b in enumerate(basis)], RED, 2.2)

    # 换月线
    for r in q["rolls"]:
        x = g["xc"](r["i"])
        cv.dash(x, t1 - 8, x, b2, AMBER, 1.5, seg=5, gap=4)
        cv.text(x + 5, t1 - 22, "换月 %s→%s" % (r["frm"][-4:], r["to"][-4:]), 10.5, AMBER, bold=True)

    # 极值与末值
    imax = max(range(n), key=lambda i: basis[i])
    imin = min(range(n), key=lambda i: basis[i])
    for i, tag in ((imax, "高"), (imin, "低")):
        x, y = g["xc"](i), g["yB"](basis[i])
        cv.dot(x, y, 4.0, RED if basis[i] >= 0 else GREEN, ring=(255, 255, 255))
        cv.text(x, y - 22, "%s %.2f（%s）" % (tag, basis[i], dates[i][5:]),
                11, (150, 40, 30) if basis[i] >= 0 else GREEN, ha="middle", bold=True)
    x, y = g["xc"](n - 1), g["yB"](basis[-1])
    cv.dot(x, y, 5.4, RED, ring=(255, 255, 255))
    lab = "%s 收盘 %+.2f 点（%+.2f%%）" % (dates[-1], basis[-1], q["pct"][-1])
    tw = 12 * 0.56 * len(lab) + 10
    bx, by = g["xc"](n - 1) - 10 - tw, y + 14
    cv.rect(bx, by, tw, 20, fill=(255, 255, 255), r=4)
    cv.text(bx + tw - 5, by + 3, lab, 12, (150, 40, 30), ha="right", bold=True)
    cv.line(g["xc"](n - 1) - 4, by, g["xc"](n - 1), y + 6, (200, 140, 130), 1.0)

    # ---- 面板 2：现货 / 期货 ----
    for k in range(6):
        v = sl + sst * k
        y = g["yS"](v)
        cv.line(x0, y, x1, y, GRID, 1.2)
        cv.text(x0 - 14, y - 5, "%.0f" % v, 11.5, (110, 110, 110), ha="right")
    cv.line(x0, b2, x1, b2, AXIS, 1.4)
    cv.poly([(g["xc"](i), g["yS"](v)) for i, v in enumerate(spot)], RED, 2.4)
    cv.poly([(g["xc"](i), g["yS"](v)) for i, v in enumerate(fut)], BLUE, 2.2)
    cv.text(x1 - 4, g["yS"](spot[-1]) - 17, "现货 %.2f" % spot[-1], 11.5, RED, ha="right", bold=True)
    cv.text(x1 - 4, g["yS"](fut[-1]) + 4, "期货 %.2f" % fut[-1], 11.5, BLUE, ha="right", bold=True)
    cv.text(x1, t2 - 26, "现货 000016 与 IH 主力连续（左轴，点）", 12, (70, 70, 70), ha="right", bold=True)

    # x 轴
    step_i = max(1, n // 12)
    for i in range(0, n, step_i):
        cv.text(g["xc"](i), b2 + 10, dates[i][5:], 10.5, (90, 90, 90), ha="middle")
    cv.text(g["xc"](n - 1), b2 + 10, dates[-1][5:], 10.5, INK, ha="middle", bold=True)
    cv.line(x0, b2, x1, b2, AXIS, 1.4)

    # 图注
    notes = [
        "数据：现货 000016 收盘（%s）；期货 新浪 IH0 日K（主力连续，季月合约，换月 %s）。取数 %s。"
        % (q["spot_src"], "、".join("%s %s→%s" % (r["d"][5:], r["frm"], r["to"]) for r in q["rolls"]), q["fetched_at"]),
        "换月处保留原始跳变、未做平滑；跳变来自两合约价差，不等于基差自身变化。年初至今共 %d 个交易日，今日 %s 为 15:00 收盘值、已纳入；缺失日不插值。" % (len(q["dates"]), dates[-1]),
        "不可比提示：现货为 50 只成分股的指数点位（含分红再投资口径差异），期货为 IH 合约定价（含资金成本与分红预期）；"
        "两者收盘同为 15:00，但期货存在流动性/展期溢价，基差长期偏离不代表可直接套利。",
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(notes):
        cv.text(60, 944 + i * 22, s, 10.2, MUTED if i < 3 else (150, 150, 150))


def build_html(q, png):
    cm = cvmod()
    cv = cm.Cv(W, H, mode="svg")
    draw(cv, q)
    g = geo(q)
    data = {"dates": q["dates"], "spot": q["spot"], "fut": q["fut"],
            "basis": q["basis"], "pct": q["pct"],
            "xs": [round(g["xc"](i), 2) for i in range(len(q["dates"]))],
            "ys": [round(g["yS"](v), 2) for v in q["spot"]],
            "yf": [round(g["yS"](v), 2) for v in q["fut"]],
            "yb": [round(g["yB"](v), 2) for v in q["basis"]],
            "box": {"x0": x0, "x1": x1, "top": P1[0] - 8, "bot": P2[1]},
            "w": W, "h": H,
            "rolls": [{"i": r["i"], "d": r["d"], "frm": r["frm"], "to": r["to"]} for r in q["rolls"]]}
    b64 = base64.b64encode(open(png, "rb").read()).decode()
    js = """
(function(){
  var D = window.__CHART_DATA__;
  var svg = document.querySelector('#chart svg');
  var tip = document.getElementById('tip');
  var guide = document.getElementById('guide');
  if (!svg || !tip) return;
  var hit = document.getElementById('hit');
  function nearest(x){
    var xs = D.xs, best = 0, bd = 1e9;
    for (var i=0;i<xs.length;i++){ var d=Math.abs(xs[i]-x); if(d<bd){bd=d;best=i;} }
    return best;
  }
  function px(evt){
    var m = svg.getScreenCTM();
    if (!m) return null;
    var p = svg.createSVGPoint();
    p.x = evt.clientX; p.y = evt.clientY;
    var q = p.matrixTransform(m.inverse());
    return {x: q.x, y: q.y};
  }
  function show(evt){
    var p = px(evt); if (!p) return;
    if (p.x < D.box.x0 - 10 || p.x > D.box.x1 + 10) { hide(); return; }
    var i = nearest(p.x);
    guide.setAttribute('x1', D.xs[i]); guide.setAttribute('x2', D.xs[i]);
    guide.setAttribute('y1', D.box.top); guide.setAttribute('y2', D.box.bot);
    guide.style.display = 'block';
    document.getElementById('mk-s').setAttribute('cx', D.xs[i]);
    document.getElementById('mk-s').setAttribute('cy', D.ys[i]);
    document.getElementById('mk-f').setAttribute('cx', D.xs[i]);
    document.getElementById('mk-f').setAttribute('cy', D.yf[i]);
    document.getElementById('mk-b').setAttribute('cx', D.xs[i]);
    document.getElementById('mk-b').setAttribute('cy', D.yb[i]);
    ['mk-s','mk-f','mk-b'].forEach(function(id){document.getElementById(id).style.display='block';});
    var roll = '';
    for (var k=0;k<D.rolls.length;k++){ if (D.rolls[k].i === i) roll = '<div class="r">换月：'+D.rolls[k].frm+' → '+D.rolls[k].to+'</div>'; }
    tip.innerHTML = '<div class="d">'+D.dates[i]+'</div>'+
      '<div class="row"><span>现货 000016</span><b>'+D.spot[i].toFixed(2)+'</b></div>'+
      '<div class="row"><span>IH 主力连续</span><b>'+D.fut[i].toFixed(2)+'</b></div>'+
      '<div class="row"><span>基差（现货−期货）</span><b class="'+(D.basis[i]>=0?'up':'dn')+'">'+(D.basis[i]>=0?'+':'')+D.basis[i].toFixed(2)+' 点</b></div>'+
      '<div class="row"><span>基差 / 现货</span><b class="'+(D.pct[i]>=0?'up':'dn')+'">'+(D.pct[i]>=0?'+':'')+D.pct[i].toFixed(2)+'%</b></div>'+ roll;
    tip.style.display = 'block';
    var r = tip.getBoundingClientRect();
    var lx = evt.clientX + 16, ly = evt.clientY + 16;
    if (lx + r.width > window.innerWidth - 8) lx = evt.clientX - r.width - 16;
    if (ly + r.height > window.innerHeight - 8) ly = evt.clientY - r.height - 16;
    tip.style.left = lx + 'px'; tip.style.top = ly + 'px';
  }
  function hide(){
    tip.style.display = 'none'; guide.style.display = 'none';
    ['mk-s','mk-f','mk-b'].forEach(function(id){document.getElementById(id).style.display='none';});
  }
  document.addEventListener('mousemove', show, true);
  document.addEventListener('pointermove', show, true);
  document.addEventListener('touchmove', function(e){ if(e.touches[0]) show(e.touches[0]); }, true);
  document.addEventListener('mouseleave', hide, true);
  if (hit) { hit.addEventListener('mouseleave', hide); }
})();
"""
    rows = "".join(
        "<tr><td>%s</td><td class='num'>%.2f</td><td class='num'>%.2f</td>"
        "<td class='num'>%+.2f</td><td class='num'>%+.2f%%</td></tr>"
        % (d, s, f, b, p) for d, s, f, b, p in
        zip(q["dates"], q["spot"], q["fut"], q["basis"], q["pct"]))
    html = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s 上证50 现货 × IH 主力连续 基差走势（年初至今）</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f4f0;color:#222;font:14px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1140px;margin:0 auto;padding:20px 16px 40px}
.card{background:#fff;border:1px solid #e8e4dc;border-radius:12px;padding:14px;margin-bottom:14px;
      box-shadow:0 2px 10px rgba(0,0,0,.04)}
#chart svg{width:100%%;height:auto;display:block}
#tip{position:fixed;display:none;z-index:99;pointer-events:none;background:rgba(28,28,30,.94);
     color:#fff;border-radius:8px;padding:9px 11px;font-size:12.5px;line-height:1.55;
     box-shadow:0 6px 20px rgba(0,0,0,.25);min-width:190px}
#tip .d{font-weight:700;margin-bottom:4px;letter-spacing:.3px}
#tip .row{display:flex;justify-content:space-between;gap:14px}
#tip .row span{color:#b9b9bd}
#tip b.up{color:#ff8b7a}#tip b.dn{color:#6fd39a}
#tip .r{margin-top:4px;color:#ffd479;font-size:11.5px}
table{width:100%%;border-collapse:collapse;font-size:12.5px}
th,td{padding:6px 8px;border-bottom:1px solid #eee;text-align:left}
th{background:#faf8f4;font-weight:600;color:#555;position:sticky;top:0}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.scroll{max-height:420px;overflow:auto;border:1px solid #eee;border-radius:8px}
h2{font-size:16px;margin:2px 0 10px}
.muted{color:#888;font-size:12.5px}
</style></head><body>
<div class="wrap">
<div class="card"><div id="chart">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">
<line id="guide" x1="0" x2="0" y1="0" y2="0" stroke="#8a8a8a" stroke-width="1" stroke-dasharray="4 3" style="display:none"/>
<circle id="mk-s" r="4.2" fill="#b03026" stroke="#fff" stroke-width="1.5" style="display:none"/>
<circle id="mk-f" r="4.2" fill="#2b6cb0" stroke="#fff" stroke-width="1.5" style="display:none"/>
<circle id="mk-b" r="4.6" fill="#c48a16" stroke="#fff" stroke-width="1.5" style="display:none"/>
%s
<rect id="hit" x="%d" y="%d" width="%d" height="%d" fill="transparent" style="cursor:crosshair"/>
</svg></div>
<div class="muted" style="margin-top:8px">鼠标在图上移动即可查看当日现货、期货、基差与基差占比；换月日在提示框内单独标注。</div>
</div>
<div class="card"><h2>逐日数据（%d 个交易日）</h2>
<div class="scroll"><table><thead><tr><th>日期</th><th class="num">现货 000016</th><th class="num">IH 主力连续</th>
<th class="num">基差（点）</th><th class="num">基差/现货</th></tr></thead><tbody>%s</tbody></table></div></div>
<div class="card"><h2>口径与数据源</h2>
<table><tbody>
<tr><td>现货</td><td>上证50 指数 000016 日收盘</td><td>%s</td></tr>
<tr><td>期货</td><td>IH 主力连续（新浪 IH0，季月合约主力，非当月连续）</td><td>新浪 InnerFuturesNewService 日K</td></tr>
<tr><td>基差</td><td>现货 − 期货（点）；基差%% = 基差 ÷ 现货 × 100</td><td>脚本计算，未平滑</td></tr>
<tr><td>换月</td><td>%s</td><td>由 IH0 收盘与各合约收盘逐日比对反推（%d/%d 天匹配，容差 ±0.06）</td></tr>
<tr><td>区间</td><td>2026-01-01 → %s（实际首交易日 %s，共 %d 个交易日；今日为 15:00 收盘值，已纳入）</td><td>取数 %s</td></tr>
</tbody></table>
<p class="muted" style="margin:10px 0 0">不可比提示：现货是指数点位（成分股按自由流通市值加权），期货是 IH 合约定价（含资金成本、分红预期与展期溢价），两者同于 15:00 收盘但定价机制不同；基差长期偏离不等于无风险套利空间。缺失日不插值、不补造。本图仅用于市场观察与信息整理，不构成投资建议。</p>
</div>
<div id="tip"></div>
</div>
<script>window.__CHART_DATA__=%s;</script>
<script>%s</script>
</body></html>""" % (
        DATE, W, H, W, H, cv.svg(), int(x0), int(P1[0] - 8), int(x1 - x0), int(P2[1] - P1[0] + 8),
        len(q["dates"]), rows, q["spot_src"],
        "、".join("%s %s→%s" % (r["d"], r["frm"], r["to"]) for r in q["rolls"]),
        q["matched"], len(q["dates"]),
        DATE, q["dates"][0], len(q["dates"]), q["fetched_at"], json.dumps(data, ensure_ascii=False), js)
    return html


def main():
    q = load()
    cm = cvmod()
    cv = cm.Cv(W, H, mode="png")
    draw(cv, q)
    png = os.path.join(RD, "%s_上证50_现货期货基差_年初至今含当日.png" % DATE)
    cv.save_png(png)
    print("PNG:", png, os.path.getsize(png))
    html = build_html(q, png)
    hp = os.path.join(RD, "%s_上证50_现货期货基差_年初至今含当日.html" % DATE)
    open(hp, "w", encoding="utf-8").write(html)
    print("HTML:", hp, len(html))
    b = q["basis"]
    print("区间 %s → %s 共 %d 日 | 末值 %+.2f (%.2f%%) | 高 %.2f(%s) 低 %.2f(%s)"
          % (q["dates"][0], q["dates"][-1], len(b), b[-1], q["pct"][-1],
             max(b), q["dates"][b.index(max(b))], min(b), q["dates"][b.index(min(b))]))
    print("换月", [(r["d"], r["frm"], r["to"]) for r in q["rolls"]])


if __name__ == "__main__":
    main()
