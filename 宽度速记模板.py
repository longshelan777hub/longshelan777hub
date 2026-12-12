#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宽度速记模板：单日「涨家占比 / 涨额占比 / 额价差 / TRIN（额）」速记表 + 结论判读。

口径（按 2026-11-13 截图锁定，与「市场宽度趋势模板.py」并列使用）：
  涨家占比 = 上涨家数 ÷（上涨 + 下跌）           —— 分母不含平盘
  涨额占比 = 上涨股成交额 ÷（上涨 + 下跌成交额）
  额价差   = 涨额占比 − 涨家占比（pp）
  TRIN_额  =（上涨家数 ÷ 下跌家数）÷（上涨额 ÷ 下跌额）
  振幅     =（最高 − 最低）÷ 昨收 × 100%

数据装配：
  宽度指标 ← _cache/close_<日期>.json 的 metrics（有效样本、up/down/flat、UA/DA、成交额）
  指数字段 ← 同文件 indices；上证最高/最低、北证50 等缺失项用腾讯 qt 实时接口补，
             且仅在接口行情日期 == 目标日期时采用（历史日期只认缓存，缺失标「未确认」）
不插值、不编造；单日缓存缺失直接报错退出。

用法：
  python3 宽度速记模板.py                # 默认取 _cache 中最新的 close_*.json
  python3 宽度速记模板.py 2026-11-19     # 指定日期
输出：
  控制台打印 Markdown（可直接贴对话）+ 写入 reports/<日期>_宽度速记.md
"""

import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
QT = "https://qt.gtimg.cn/q=sh000001,sz399006,sz399001,bj899050"
KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0&lmt=8&end=20500101")
IDX_SEC = {"1.000001": "sh", "0.399001": "sz399001", "0.399006": "sz399006", "0.899050": "bj899050"}
UNK = "未确认"

# 新增规则「位置 × 资金集中」参数（可改）
HIST_N = 250          # 上证收盘分位的回溯交易日数
POS_HI, POS_LO = 70.0, 30.0   # ≥70% 高位，≤30% 低位，中间中性
POS_SECID = "1.000001"


def latest_cached_date():
    ds = []
    for f in glob.glob(os.path.join(CACHE, "close_*.json")):
        m = re.search(r"close_(\d{4}-\d{2}-\d{2})", os.path.basename(f))
        if m:
            ds.append(m.group(1))
    if not ds:
        raise SystemExit("未找到任何 close_YYYY-MM-DD.json，请先运行当日宽度取数脚本")
    return max(ds)


def qt_snapshot():
    """腾讯 qt 收盘快照：返回 {代码: {price, prev, pct, high, low, amt_yi, date}}。"""
    try:
        p = subprocess.run(["curl", "-s", "--max-time", "15", "-A", UA,
                            "-H", "Referer: https://gu.qq.com/", QT], capture_output=True)
        txt = (p.stdout or b"").decode("gbk", "replace")
    except Exception:
        return {}
    out = {}
    for ln in txt.splitlines():
        if '="' not in ln:
            continue
        code = ln.split('="')[0].replace("v_", "").strip()
        f = ln.split('="')[1].split("~")
        if len(f) < 38:
            continue
        ts = f[30] if len(f) > 30 else ""
        out[code] = {"price": f[3], "prev": f[4], "pct": f[32], "high": f[33], "low": f[34],
                     "amt_yi": round((float(f[37]) if f[37] else 0) / 1e4, 1),
                     "date": "%s-%s-%s" % (ts[0:4], ts[4:6], ts[6:8]) if len(ts) >= 8 else ""}
    return out


def ez_kline(date):
    """历史日补取：东财日K逐行匹配 date，返回与 qt_snapshot 同结构的字典；取不到返回 {}。"""
    out = {}
    for sec, key in IDX_SEC.items():
        try:
            p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                                "-H", "Referer: https://quote.eastmoney.com/",
                                KLINE.format(secid=sec).replace("end=20500101", "end=" + date.replace("-", ""))],
                               capture_output=True)
            kl = [x.split(",") for x in json.loads((p.stdout or b"").decode("utf-8", "replace"))["data"]["klines"]]
        except Exception:
            continue
        for i, f in enumerate(kl):
            if f[0] != date:
                continue
            prev = float(kl[i - 1][2]) if i > 0 else None
            out[key] = {"date": f[0], "price": f[2], "prev": prev, "high": f[3], "low": f[4],
                        "pct": round((float(f[2]) / prev - 1) * 100, 2) if prev else None,
                        "amt_yi": round(float(f[6]) / 1e8, 1) if len(f) > 6 and f[6] else None}
            break
    return out


def sh_pos(date, n=HIST_N):
    """上证收盘在近 n 个交易日区间内的位置（min-max 归一）+ 百分位排名，用于新高/新低判读。

    分位 = (当日收盘 − 区间最低) ÷ (区间最高 − 区间最低) × 100%
    排名 = 低于当日收盘的交易日数 ÷ (样本数 − 1) × 100%
    返回 None 表示取数失败，不猜。
    """
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
           "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56&klt=101&fqt=0&lmt=%d&end=%s"
           % (POS_SECID, n + 20, date.replace("-", "")))
    try:
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: https://quote.eastmoney.com/", url], capture_output=True)
        kl = [x.split(",") for x in json.loads((p.stdout or b"").decode("utf-8", "replace"))["data"]["klines"]]
    except Exception:
        return None
    rows = [(f[0], float(f[2])) for f in kl if f[0] <= date]
    rows = rows[-n:]
    if not rows:
        return None
    cls = [c for _, c in rows]
    lo = min(rows, key=lambda x: x[1])
    hi = max(rows, key=lambda x: x[1])
    cur = cls[-1]
    rng = hi[1] - lo[1]
    return {"n": len(rows), "start": rows[0][0], "end": rows[-1][0], "lo": lo, "hi": hi,
            "cur": cur, "pos": round((cur - lo[1]) / rng * 100, 2) if rng else None,
            "rank": round(sum(1 for c in cls if c < cur) / (len(cls) - 1) * 100, 2)
            if len(cls) > 1 else None}


def fnum(x, nd=2):
    try:
        return round(float(x), nd)
    except (TypeError, ValueError):
        return None


def load(date):
    p = os.path.join(CACHE, "close_%s.json" % date)
    if not os.path.exists(p):
        raise SystemExit("缺少当日宽度缓存：%s\n请先运行 2026-11-19_宽度数据.py 一类的取数脚本，不插值、不回填。" % p)
    d = json.load(open(p, encoding="utf-8"))
    m = d.get("metrics") or {}
    need = ("up", "down", "up_amt_yi", "dn_amt_yi")
    miss = [k for k in need if m.get(k) is None]
    if miss:
        raise SystemExit("缓存 %s 的 metrics 缺字段 %s，标未确认，不补造。" % (date, ",".join(miss)))
    return d, m


def build(date):
    d, m = load(date)
    intra = bool(d.get("intraday"))   # 盘中截面缓存：标题、来源与成交额说明随之切换
    q = qt_snapshot()
    qd = {v["date"] for v in q.values() if v["date"]}

    idx = {x.get("name"): x for x in d.get("indices") or []}
    sh = idx.get("上证指数") or {}
    cyb = idx.get("创业板指") or {}
    szc = idx.get("深证成指") or {}
    bz50 = idx.get("北证50") or {}

    # 腾讯实时只对「接口行情日期 == 目标日期」有效，历史日一律不采用
    valid_qt = date in qd
    k = {} if valid_qt else ez_kline(date)   # 历史日期改用东财日K补（严格匹配目标日）
    sh_q = q.get("sh000001", {}) if valid_qt else k.get("sh", {})
    bz_q = q.get("bj899050", {}) if valid_qt else k.get("bj899050", {})
    kc, ks = k.get("sz399006", {}), k.get("sz399001", {})

    sh_high = fnum(sh_q.get("high")) if sh_q else None
    sh_low = fnum(sh_q.get("low")) if sh_q else None
    sh_close = fnum(sh.get("price")) if sh.get("price") is not None else fnum(sh_q.get("price"))
    sh_prev = fnum(sh.get("prev")) if sh.get("prev") is not None else fnum(sh_q.get("prev"))
    sh_pct = fnum(sh.get("pct")) if sh.get("pct") is not None else fnum(sh_q.get("pct"))
    amp = round((sh_high - sh_low) / sh_prev * 100, 2) if (sh_high and sh_low and sh_prev) else None

    pct_cyb = fnum(cyb.get("pct")) if cyb.get("pct") is not None else fnum(
        q.get("sz399006", {}).get("pct") if valid_qt else kc.get("pct"))
    pct_szc = fnum(szc.get("pct")) if szc.get("pct") is not None else fnum(
        q.get("sz399001", {}).get("pct") if valid_qt else ks.get("pct"))
    pct_bz = fnum(bz50.get("pct")) if bz50.get("pct") is not None else fnum(bz_q.get("pct"))

    up, dn, fl = m["up"], m["down"], m.get("flat") or 0
    ua, da = m["up_amt_yi"], m["dn_amt_yi"]
    pct_up = round(up / (up + dn) * 100, 2) if (up + dn) else None
    pct_ua = round(ua / (ua + da) * 100, 2) if (ua + da) else None
    gap = round(pct_ua - pct_up, 2) if (pct_up is not None and pct_ua is not None) else None
    raw_trin = (up / dn) / (ua / da) if (dn and da) else None
    trin = round(raw_trin, 3) if raw_trin is not None else None
    mult = round((pct_ua / pct_up) / ((100 - pct_ua) / (100 - pct_up)), 2) if pct_up else None
    amt_all = m.get("amt_all_yi")
    if valid_qt:
        qt_amt = round((fnum(q.get("sh000001", {}).get("amt_yi"), 1) or 0)
                       + (fnum(q.get("sz399001", {}).get("amt_yi"), 1) or 0), 1)
    elif k.get("sh") and k.get("sz399001"):
        qt_amt = round((fnum(k["sh"].get("amt_yi"), 1) or 0)
                       + (fnum(k["sz399001"].get("amt_yi"), 1) or 0), 1)
    else:
        qt_amt = None

    def v(x, suffix="", plus=False, unk=UNK):
        if x is None:
            return unk
        return ("%+.2f" % x if plus else "%.2f" % x) + suffix

    tag = "腾讯 qt 实时快照（盘中，仅当日至今）/ 东财日K（须日期等于目标日）" if intra else \
        "腾讯 qt 收盘快照 / 东财日K（均须日期等于目标日），否则未确认"
    rows = [
        ("上证最高", v(sh_high), tag),
        ("上证最低", v(sh_low), "同上"),
        ("上证收盘" if not intra else "上证最新", v(sh_close) + ("（%+.2f%%）" % sh_pct if sh_pct is not None else ""),
         "缓存 indices / 腾讯 qt / 东财日K（历史日）" + ("；盘中为最新价" if intra else "")),
        ("上证振幅", v(amp, "%"), "（最高 − 最低）÷ 昨收 × 100%"),
        ("创业板指", v(pct_cyb, "%", plus=True), "缓存 indices / 腾讯 qt / 东财日K（历史日）"),
        ("深证成指", v(pct_szc, "%", plus=True), "同上"),
        ("北证50", v(pct_bz, "%", plus=True), "同上"),
        ("上涨家数占比", v(pct_up, "%"), "上涨 %d ÷（上涨 + 下跌）%d，分母不含平盘" % (up, up + dn)),
        ("上涨股成交额占比", v(pct_ua, "%"), "UA %.1f ÷（UA + DA）%.1f 亿" % (ua, ua + da)),
        ("额价差", v(gap, "pp", plus=True), "涨额占比 − 涨家占比"),
        ("TRIN（额）", "%.3f" % trin if trin is not None else UNK,
         "（%d ÷ %d）÷（%.1f ÷ %.1f）= %.4f" % (up, dn, ua, da, raw_trin) if trin is not None else "输入缺失"),
        ("人均成交额倍数", ("%.2f 倍" % mult) if mult is not None else UNK, "（涨额占比/涨家占比）÷（跌额占比/跌家占比）"),
        ("全 A 成交额", ("%.1f 亿" % amt_all) if amt_all is not None else UNK,
         "宽度快照口径（涨+跌成交额）%s；两市场参考 %s" % ("，盘中为当日累计、非全天" if intra else "",
                                                       ("%.1f 亿" % qt_amt) if qt_amt else UNK)),
        ("样本", "有效 %d（上涨 %d / 下跌 %d / 平盘 %d）" % (m.get("total") or (up + dn + fl), up, dn, fl),
         "close_%s.json metrics" % date),
    ]

    # 结论判读：只锁定截图明确的规则
    if gap is None or sh_pct is None:
        verdict = ["关键输入缺失（额价差或上证涨跌幅），按截图口径无法判读，标未确认。"]
    else:
        trend = "上涨" if sh_pct > 0 else ("下跌" if sh_pct < 0 else "平盘")
        verdict = []
        if gap > 0:
            verdict.append("额价差 **%+.2fpp（正值）**：资金集中在少数上涨股，方向与截图中 11-13 的 +26.09pp 一致，"
                           "对应图中「**抱团**」标注成立。" % gap)
        elif gap < 0:
            verdict.append("额价差 **%+.2fpp（负值）**：上涨股家数占比高于其成交额占比，资金分散。"
                           "**截图中没有给出负值对应的结论表述，此情形判读未确认**。" % gap)
        else:
            verdict.append("额价差为 0，涨家与涨额同步；截图未涉及该情形，判读未确认。")
        if gap > 0 and sh_pct > 0:
            verdict.append("当日指数**上涨 %+.2f%%**，与截图中「指数新高、个股跟不上 → 反弹不可持续、不健康，回调在即」"
                           "的情形一致，可直接套用该结论表述。" % sh_pct)
        elif gap > 0 and sh_pct < 0:
            verdict.append("当日指数**下跌 %.2f%%**，与截图情形（指数上涨/新高）前提不同："
                           "「抱团」这层对应关系仍成立，但「指数新高、个股跟不上 → 反弹不可持续」的措辞前提不存在；"
                           "**截图未给出「指数下跌 + 额价差为正」的结论表述，此组合判读未确认**，不做外推。" % abs(sh_pct))
        verdict.append("仍属未确认：额价差的绝对值阈值（多少算极端）、负值情形判读，截图均未给出，本模板不自行设定。")

    # 新增规则：位置 × 资金集中（不改动上方既有字段与判读）
    hp = sh_pos(date)
    blue = idx.get("沪深300") or {}
    blue_pct = fnum(blue.get("pct"))
    blue_amt = fnum(blue.get("amount_yi"))
    blue_share = round(blue_amt / amt_all * 100, 1) if (blue_amt and amt_all) else None
    band = (("高位" if hp["pos"] >= POS_HI else "低位" if hp["pos"] <= POS_LO else "中性")
            if hp and hp["pos"] is not None else UNK)
    conc = (("集中（额价差 %+.2fpp > 0）" % gap) if gap is not None and gap > 0 else
            ("分散（额价差 %+.2fpp ≤ 0）" % gap) if gap is not None else UNK)
    if hp and hp["pos"] is not None:
        pos_rows = [
            ("回溯区间", "%s ~ %s（%d 个交易日）" % (hp["start"], hp["end"], hp["n"]),
             ("历史满 %d 日" % HIST_N) if hp["n"] >= HIST_N else "历史不足 %d 日，按实际 %d 日计算" % (HIST_N, hp["n"])),
            ("区间最高 / 最低", "%.2f（%s）/ %.2f（%s）" % (hp["hi"][1], hp["hi"][0], hp["lo"][1], hp["lo"][0]),
             "东财日K secid=%s，收盘价口径" % POS_SECID),
            ("当日收盘", "%.2f" % hp["cur"], "缓存 indices / 东财日K，收盘口径"),
            ("%d 日分位" % HIST_N,
             "%.2f%%（百分位排名口径 %.2f%%）" % (hp["pos"], hp["rank"]),
             "（收盘−最低）÷（最高−最低）；≥%.0f%% 高位、≤%.0f%% 低位、其间中性" % (POS_HI, POS_LO)),
            ("位置判定", band, "按上面的分位阈值"),
            ("资金集中代理", conc, "沿用额价差：涨额占比 > 涨家占比 即视为资金集中"),
            ("蓝筹佐证",
             ("沪深300 %+.2f%%，成交额 %.1f 亿、占全A %.1f%%" % (blue_pct, blue_amt, blue_share))
             if (blue_pct is not None and blue_amt and blue_share is not None)
             else "未取到沪深300 当日数据，仅用额价差代理，不编造",
             ("权重当日收正、全A 涨家占比仅 %.2f%%，属弱佐证（蓝筹未显著跑赢上证）" % pct_up)
             if (blue_pct is not None and blue_pct > 0 and pct_up is not None) else "仅作参考"),
        ]
    else:
        pos_rows = [("回溯区间", UNK, "东财日K取数失败，不猜")]

    if band == "高位" and gap is not None and gap > 0:
        v2 = ("位置 **高位（%d 日分位 %.2f%%）** + 资金集中（额价差 %+.2fpp）"
              "→ 判读「**上涨不能持续**」。" % (HIST_N, hp["pos"], gap))
    elif band == "低位" and gap is not None and gap > 0:
        v2 = ("位置 **低位（%d 日分位 %.2f%%）** + 资金集中（额价差 %+.2fpp）"
              "→ 判读「**反弹在即**」。" % (HIST_N, hp["pos"], gap))
    else:
        v2 = ("位置 %s + 资金 %s → 该组合（高位分散 / 低位分散 / 中性）模板未定义，"
              "沿用上方原有判读，不做新增外推。" % (band, conc))

    md = ["# %s 宽度速记（%s）" % (date, "盘中截面" if intra else "收盘口径"), ""]
    if intra:
        md += ["> **盘中截面**：取数 %s（A 股未收盘）。成交额为当日累计、上证最高/最低为当日至今，"
               "均非全天终值，收盘后数值会变化，不可与历史收盘值直接比较。"
               % (d.get("snapshot_at") or "未记录"), ""]
    md += [
          "| 项目 | 数值 | 计算或来源说明 |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % r for r in rows]
    md += ["", "## 结论判读（按截图口径）", ""]
    md += ["- " + v for v in verdict]
    md += ["", "## 位置 × 资金集中（新增规则）", "",
           "定义：位置分位 =（上证收盘 − 近 %d 个交易日最低）÷（区间最高 − 区间最低）×100%%，"
           "≥%.0f%% 判高位、≤%.0f%% 判低位、其间中性；资金集中沿用「额价差 > 0」作代理，"
           "蓝筹维度用沪深300 当日涨跌幅/成交额占比作弱佐证（取不到则只用额价差，不编造）。"
           % (HIST_N, POS_HI, POS_LO), ""]
    md += ["| 项目 | 数值 | 说明 |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % r for r in pos_rows]
    md += ["", "- " + v2]
    if band == "低位" and gap is not None and gap > 0 and sh_pct is not None and sh_pct > 0:
        md += ["- 口径提示：上方原判读里「指数新高、个股跟不上」措辞的前提是指数处于高位，"
               "本次 %d 日分位仅 %.2f%%（低位），该前提不成立；"
               "只保留「额价差为正 → 抱团/资金集中」这一层，方向性结论以上述新规则为准。"
               % (HIST_N, hp["pos"])]
    md += ["", "> 涨家占比分母不含平盘；额价差 = 涨额占比 − 涨家占比；TRIN_额 = (涨家/跌家)÷(涨额/跌额)。"
               "仅用于市场观察与信息整理，不构成投资建议。"]
    return "\n".join(md)


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else latest_cached_date()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        raise SystemExit("日期格式应为 YYYY-MM-DD，例如：python3 宽度速记模板.py 2026-11-19")
    md = build(date)
    out = os.path.join(RD, "%s_宽度速记.md" % date)
    open(out, "w", encoding="utf-8").write(md + "\n")
    print(md)
    print("\n已写入：%s（%s）" % (out, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


if __name__ == "__main__":
    main()
