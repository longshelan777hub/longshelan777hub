#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""市场宽度图 · 参考截图版式（默认模板）

版式（已固化，后续出图直接用，不再确认）：
  左轴 0~100% 红盘率柱，柱底标一位小数；深红=脚本实算，浅红=历史锚点
  右轴 TRIN 蓝色折线，每点标两位小数，横向灰虚线=TRIN 1；右轴上限按区间最大值自适应
  图例四项：红盘率（左轴，%）、TRIN（右轴）、历史锚点（外部提供）、虚线=TRIN 1
  底部按原式书写 TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额），并列 U / D / UA / DA
  A股红涨绿跌；Cv 自绘，不用 matplotlib；输出 PNG + 自包含 HTML（base64 内嵌）

用法：
  python3 市场宽度趋势模板.py              # 默认取最新可用收盘日
  python3 市场宽度趋势模板.py 2026-11-10   # 指定日期

数据：breadth_history.json（锚点）+ _cache/close_YYYY-MM-DD.json、_cache/review_YYYY-MM-DD.json（脚本实算）
输出：reports/<日期>_红盘率与TRIN趋势.png / .html（不覆盖其他版本）
"""

import base64
import glob
import importlib.util
import json
import os
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(BASE, "reports")
CACHE = os.path.join(RD, "_cache")

# 参考截图未收录的两个锚点（2015 年旧样本、09-21 与 09-22 重复口径），模板保持一致
SKIP_ANCHORS = {"2015-12-16", "2026-09-21"}
START = "2025-12-16"

BAR_DARK = (176, 48, 38)
BAR_LIGHT = (229, 183, 175)
LINE_BLUE = (43, 108, 176)
INK = (34, 34, 34)
MUTED = (128, 128, 128)
GRID = (232, 232, 232)
AXIS = (150, 150, 150)
RED_TXT = (198, 86, 74)

W, H = 2400, 1088


def _bw():
    spec = importlib.util.spec_from_file_location("bw", os.path.join(RD, "2026-11-05_市场宽度脚本.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def axis_max(vmax):
    """右轴上限 = 区间最大值 × 1.15，四等分（与参考截图一致），刻度两位小数。
    参考图：max 2.25 → 上限 2.59，刻度 0.65/1.30/1.95/2.59。"""
    tmax = round(max(vmax, 0.1) * 1.15, 2)
    return tmax, round(tmax / 4, 2)


def load_points(limit_date):
    hist = json.load(open(os.path.join(BASE, "breadth_history.json"), encoding="utf-8"))
    dates = sorted(d for d in hist if START <= d <= limit_date and d not in SKIP_ANCHORS)
    pts = [{"d": d, "red": hist[d].get("red_pct"), "trin": hist[d].get("trin"),
            "src": hist[d].get("src") or "外部锚点", "dark": False} for d in dates]

    computed = {}
    for pat in ("close_*.json", "review_*.json"):
        for f in glob.glob(os.path.join(CACHE, pat)):
            d = os.path.basename(f).split("_", 1)[1][:-5]
            if d > limit_date:
                continue
            key = "close" if pat.startswith("close") else "review"
            # close 优先于 review
            if d in computed and computed[d][0] == "close":
                continue
            try:
                m = json.load(open(f, encoding="utf-8"))["metrics"]
            except Exception:
                continue
            if m.get("red_pct") is None or m.get("trin_amt") is None:
                continue
            computed[d] = (key, m)

    # 只并入截图版式允许的时间窗；历史锚点之后用脚本实算值覆盖同日期
    by_date = {p["d"]: p for p in pts}
    for d, (_, m) in computed.items():
        if d < START or d > limit_date:
            continue
        by_date[d] = {"d": d, "red": m["red_pct"], "trin": m["trin_amt"],
                      "src": "脚本实算", "dark": True,
                      "up": m.get("up"), "down": m.get("down"),
                      "ua": m.get("up_amt_yi"), "da": m.get("dn_amt_yi")}
    out = [by_date[d] for d in sorted(by_date)]
    # 深红：脚本实算段（自 2026-11-02 起），浅红为更早的外部锚点，与参考截图一致
    for p in out:
        p["dark"] = p["d"] >= "2026-11-02"
    return out


def fmt_x(d):
    return d[2:] if d.startswith("2025") else d[5:]


def draw(cv, pts, today, tmax, step, info):
    n = len(pts)
    x0, x1 = 130, 2260
    y0, y1 = 160, 812
    pw, ph = x1 - x0, y1 - y0
    slot = pw / n
    bar_w = min(slot * 0.58, 40)

    def yp(v):
        return y1 - v / tmax * ph

    def xc(i):
        return x0 + slot * (i + 0.5)

    cv.text(60, 22, "%s A股 红盘率（左轴）与 TRIN（右轴）趋势" % today, 30, INK, bold=True)
    cv.text(60, 66, "红盘率 = 上涨家数 ÷（上涨+下跌+平盘）；TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）"
                    "｜收盘口径", 13, (90, 90, 90))
    cv.text(x1, 68, "共 %d 个交易日 ｜ %s → %s" % (n, pts[0]["d"], pts[-1]["d"]), 12.5, MUTED, ha="right")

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
    cv.dot(878, ly + 7, 3.6, (255, 255, 255), ring=(150, 150, 150))
    cv.text(892, ly + 1, "空心点 = TRIN 缺失", 12, (70, 70, 70))

    for k in range(0, 6):
        v = k * 20
        y = y1 - v / 100 * ph
        cv.line(x0, y, x1, y, GRID, 1.2)
        cv.text(x0 - 14, y - 5, "%d%%" % v, 11.5, (110, 110, 110), ha="right")
    for k in range(0, 5):
        y = y1 - ph * k / 4
        val = tmax if k == 4 else step * k
        cv.text(x1 + 14, y - 5, "%.2f" % val, 11.5, (110, 110, 110))
    cv.line(x0, y1, x1, y1, AXIS, 1.4)
    cv.line(x1, y0, x1, y1, AXIS, 1.2)
    cv.line(x0, y0, x0, y1, AXIS, 1.2)
    yt1 = yp(1.0)
    cv.dash(x0, yt1, x1, yt1, (110, 110, 130), 1.4, seg=7, gap=5)

    for i, p in enumerate(pts):
        cx = xc(i)
        h = (p["red"] or 0) / 100 * ph
        cv.rect(cx - bar_w / 2, y1 - h, bar_w, max(h, 1), fill=BAR_DARK if p["dark"] else BAR_LIGHT, r=2)
        cv.text(cx, y1 + 8, "%.1f" % (p["red"] or 0), 10.6,
                (176, 48, 38) if p["dark"] else RED_TXT, ha="middle")
        cv.text(cx, y1 + 27, fmt_x(p["d"]), 11, (60, 60, 60), ha="middle")

    # TRIN 折线：缺失日断开，不跨越连线；缺失处画灰色空心点
    segs, cur = [], []
    for i, p in enumerate(pts):
        if p["trin"] is None:
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append((xc(i), yp(p["trin"])))
    if cur:
        segs.append(cur)
    for s in segs:
        cv.poly(s, LINE_BLUE, 2.2)
    for i, p in enumerate(pts):
        if p["trin"] is None:
            cv.dot(xc(i), y1 - 14, 3.6, (255, 255, 255), ring=(150, 150, 150))
            cv.text(xc(i), y1 - 26, "缺", 10, (150, 150, 150), ha="middle")
            continue
        x, y = xc(i), yp(p["trin"])
        cv.dot(x, y, 3.8, LINE_BLUE, ring=(255, 255, 255))
        txt = "%.2f" % p["trin"]
        ty = y - 22 if y - 22 > y0 else y - 10
        prev_tr = pts[i - 1]["trin"] if i else None
        steep_drop = prev_tr is not None and prev_tr - p["trin"] > 0.8
        bar_top = y1 - (p["red"] or 0) / 100 * ph
        if steep_drop:
            # 急跌点：标签放到圆点下方（柱内用白字、柱外空白用蓝字），避免压住下行折线
            ty2 = y + 8
            in_bar = p["dark"] and ty2 > bar_top
            cv.text(x, ty2, txt, 11.2, (255, 255, 255) if in_bar else LINE_BLUE,
                    ha="middle", bold=in_bar)
        else:
            in_dark_bar = p["dark"] and bar_top <= ty <= y1 - 6
            if in_dark_bar and ty < bar_top + 8:
                ty = bar_top + 8   # 让白字完整落在深色柱内，避免压到柱顶边缘
            cv.text(x, ty, txt, 11.2, (255, 255, 255) if in_dark_bar else LINE_BLUE,
                    ha="middle", bold=in_dark_bar)

    # 底部：原式 + 四个原始输入
    cy = 876
    cv.rect(60, cy, x1 - 40, 150, fill=(250, 247, 242), r=10)
    cv.rect(60, cy, 4, 150, fill=BAR_DARK, r=2)
    cv.text(80, cy + 12, "TRIN 原式与今日输入（%s 收盘，脚本实算）" % today, 13, (120, 60, 50), bold=True)
    cv.text(80, cy + 38, "TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）", 17, INK, bold=True)
    if info:
        cv.text(80, cy + 72, "上涨股数 %d  ｜  下跌股数 %d  ｜  上涨股成交额 %.1f 亿元  ｜  下跌股成交额 %.1f 亿元"
                % (info["up"], info["down"], info["ua"], info["da"]), 13, INK)
        cv.text(80, cy + 96, "= （{:,} × {:.1f}）÷（{:,} × {:.1f}）= {:,.1f} ÷ {:,.1f} = {:.4f}  →  {:.3f}"
                .format(info["up"], info["da"], info["down"], info["ua"],
                        info["num"], info["den"], info["exact"], info["trin"]), 13, LINE_BLUE, bold=True)
    else:
        cv.text(80, cy + 72, "该日四输入缓存缺失，标「暂未确认」", 13, MUTED)
    cv.text(80, cy + 120, "与 (上涨家数÷下跌家数)÷(上涨额÷下跌额) 代数恒等：两式同乘 1/(下跌股数×上涨股成交额) 后完全相等。",
            11, (95, 95, 95))

    cv.text(60, 1044, "右轴上限 = 区间最大值 × 1.15 = %.2f（四等分，刻度 %.2f）。深红=脚本实算（11-02 起，含今日）；"
                      "浅红=历史锚点/外部提供，锚点数值与参考截图逐点一致。" % (tmax, step), 10, MUTED)
    cv.text(60, 1064, "本图仅用于市场观察与信息整理，不构成投资建议。", 10, (150, 150, 150))


def build_html(pts, png, today, info, tmax, step):
    b64 = base64.b64encode(open(png, "rb").read()).decode()
    rows = ""
    for p in pts:
        tag = "今日" if p["d"] == today else ("脚本实算" if p["src"] == "脚本实算" else "外部锚点")
        rows += ("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%s</td><td>%s</td></tr>"
                 % (p["d"], "%.2f%%" % p["red"] if p["red"] is not None else "—",
                    "%.3f" % p["trin"] if p["trin"] is not None else "—", tag))
    if info:
        calc = ("（{:,} × {:.1f}）÷（{:,} × {:.1f}） = {:,.1f} ÷ {:,.1f} = <b>{:.6f}</b>，四舍五入 <b>{:.3f}</b>"
                .format(info["up"], info["da"], info["down"], info["ua"], info["num"], info["den"],
                        info["exact"], info["trin"]))
        inputs = ("<tr><td>U 上涨股数</td><td class='num'>%d 只</td></tr>"
                  "<tr><td>D 下跌股数</td><td class='num'>%d 只</td></tr>"
                  "<tr><td>UA 上涨股成交额</td><td class='num'>%.1f 亿元</td></tr>"
                  "<tr><td>DA 下跌股成交额</td><td class='num'>%.1f 亿元</td></tr>") % (
            info["up"], info["down"], info["ua"], info["da"])
    else:
        calc, inputs = "该日四输入缓存缺失，暂未确认。", "<tr><td>—</td><td class='num'>暂未确认</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{today} 红盘率与 TRIN 趋势</title>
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
<h1>{today}：红盘率与 TRIN 趋势（截图版式）</h1>
<div class="sub">左轴红盘率柱、右轴 TRIN 折线（上限 {tmax:.2f}，自适应）、灰虚线 TRIN=1 ｜ {pts[0]['d']} → {pts[-1]['d']} 共 {len(pts)} 个交易日 ｜ 收盘口径</div>

<div class="card"><h2>一、今日 TRIN：按原式重算</h2>
<div class="formula">TRIN =（上涨股数 × 下跌股成交额）÷（下跌股数 × 上涨股成交额）</div>
<table><thead><tr><th>原始输入</th><th class="num">数值</th></tr></thead><tbody>{inputs}</tbody></table>
<p>代入：{calc}。</p>
<p class="note">与 <code>(上涨家数÷下跌家数)÷(上涨额÷下跌额)</code> 数学等价：(U/D)÷(UA/DA)=(U×DA)/(D×UA)，恒等而非近似。</p></div>

<div class="card"><h2>二、图</h2><div class="chart"><img alt="{today} 红盘率与 TRIN 趋势" src="data:image/png;base64,{b64}"></div>
<p class="note">PNG：<code>{today}_红盘率与TRIN趋势.png</code></p></div>

<div class="card"><h2>三、逐日数值</h2>
<table><thead><tr><th>日期</th><th class="num">红盘率</th><th class="num">TRIN（成交额）</th><th>来源</th></tr></thead>
<tbody>{rows}</tbody></table></div>

<div class="card"><p style="margin:0;color:#888;font-size:12.5px">本报告仅用于市场观察与信息整理，<b>不构成投资建议</b>。</p></div>
</div></body></html>"""


def main():
    today = sys.argv[1] if len(sys.argv) > 1 else None
    pts = load_points(today or "2999-12-31")
    if not today:
        today = pts[-1]["d"]
        pts = [p for p in pts if p["d"] <= today]
    if pts[-1]["d"] != today:
        raise SystemExit("缺少 %s 的数据点（需 _cache/close_%s.json）" % (today, today))

    vmax = max((p["trin"] or 0) for p in pts)
    tmax, step = axis_max(vmax)

    info = None
    cf = os.path.join(CACHE, "close_%s.json" % today)
    if os.path.exists(cf):
        m = json.load(open(cf, encoding="utf-8"))["metrics"]
        info = {"up": m["up"], "down": m["down"], "ua": m["up_amt_yi"], "da": m["dn_amt_yi"]}
        info["num"] = info["up"] * info["da"]
        info["den"] = info["down"] * info["ua"]
        info["exact"] = info["num"] / info["den"]
        info["trin"] = round(info["exact"], 3)

    cv = _bw().Cv(W, H, mode="png")
    draw(cv, pts, today, tmax, step, info)
    png = os.path.join(RD, "%s_红盘率与TRIN趋势.png" % today)
    cv.save_png(png)
    hp = os.path.join(RD, "%s_红盘率与TRIN趋势.html" % today)
    open(hp, "w", encoding="utf-8").write(build_html(pts, png, today, info, tmax, step))
    print("PNG:", png, os.path.getsize(png))
    print("HTML:", hp, os.path.getsize(hp))
    print("points:", len(pts), "| right axis:", tmax, "step", step,
          "| today:", today, "| TRIN", info and info["exact"])


if __name__ == "__main__":
    main()
