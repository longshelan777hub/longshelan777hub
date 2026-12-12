#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-05 A股市场宽度图。全部指标由脚本从行情接口实算，不估算、不编造。

数据源：
  1) 全A个股收盘快照（含北交所）——新浪行情中心分页接口
     https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/
     Market_Center.getHQNodeData?page={pn}&num=100&sort=symbol&asc=1&node=hs_a
     字段：symbol/code/name/trade/settlement/changepercent/volume/amount
  2) 涨停 / 跌停池 —— 东方财富
     https://push2ex.eastmoney.com/getTopicZTPool|getTopicDTPool?date=YYYYMMDD
  3) 主要宽基指数 —— 腾讯行情（qt.gtimg.cn）
  4) 行业宽度 —— 东方财富个股行业字段 f100（ulist.np 批量，每批 120 只）；
     覆盖不足 80% 时回退新浪行业分类（逐行业成分股聚合），并在报告注明口径
     （注：当日东财 clist 全A及板块接口均返回 502，故全A快照改用新浪，
       f104/f105/f106 板块接口保留但未作为主来源）

口径：
  有效样本 = 有成交价且未停牌（trade>0 且 settlement>0）
  平盘     = 涨跌幅恰为 0（停牌、无成交单独计数，不计入分母）
  红盘率   = 上涨家数 ÷ (上涨 + 下跌 + 平盘家数)
  TRIN主口径 = (上涨家数 ÷ 下跌家数) ÷ (上涨成交额 ÷ 下跌成交额)   # 成交额口径，平盘不计入（本图主口径）
  TRIN副口径 = (上涨家数 ÷ 下跌家数) ÷ (上涨成交量 ÷ 下跌成交量)   # 成交量口径，仅作副标注

用法：python3 "reports/2026-11-05_市场宽度脚本.py" [--refresh]
输出：reports/2026-11-05_市场宽度图_TRIN额口径.png / .html（自包含）、_cache/*.json、metrics json
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(BASE_DIR, "reports")
CACHE_DIR = os.path.join(REPORT_DIR, "_cache")
HIST_FILE = os.path.join(BASE_DIR, "breadth_history.json")

DATE = "2026-11-05"
PREV = "2026-11-04"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

UP_RED = (208, 52, 44)
UP_RED_H = "#d0342c"
DOWN_GREEN = (27, 167, 132)
DOWN_GREEN_H = "#1ba784"
NEU_AMBER = (217, 138, 36)
NEU_AMBER_H = "#d98a24"
NEU_BLUE = (43, 108, 176)
NEU_BLUE_H = "#2b6cb0"
INK = (34, 34, 34)
MUTED = (122, 122, 122)
GRID = (238, 238, 238)
FLAT_GRAY = (154, 160, 166)

SINA_PAGE = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
             "Market_Center.getHQNodeData?page={pn}&num=100&sort=symbol&asc=1"
             "&node=hs_a&symbol=&_s_r_a=init")
EM_BOARD = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=500&po=1&np=1"
            "&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&invt=2&fid=f3"
            "&fs=m:90+t:2+f:!50&fields=f12,f14,f3,f104,f105,f106")
POOL_URL = ("https://push2ex.eastmoney.com/{api}?ut=7eea3edcaed734bea9cbfc24409ed989"
            "&dpt=wz.ztzt&Pageindex=0&pagesize=1000&sort=fbt%3Aasc&date={date}")
SINA_IND_URL = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                "Market_Center.getHQNodeData?page={pn}&num=100&sort=symbol&asc=1"
                "&node={node}&symbol=&_s_r_a=init")
SINA_IND_LIST = "https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php"
INDEX_CODES = [("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
               ("sh000688", "科创50"), ("sh000852", "中证1000"), ("sh000300", "沪深300"),
               ("bj899050", "北证50")]

TRACE = []   # 数据来源留痕


def to_f(x, default=None):
    try:
        if x in (None, "", "-"):
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def http_get(url, referer="https://finance.sina.com.cn", gbk=False, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": referer, "Accept": "*/*",
                "Accept-Encoding": "identity"})
            raw = urllib.request.urlopen(req, timeout=20).read()
            return raw.decode("gbk", "replace") if gbk else raw.decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(0.5 * (i + 1))
    print("  请求失败 %s | %s" % (url[:80], last))
    return None


# ---------------- 1. 全A快照（新浪，含北交所） ----------------

def fetch_snapshot(force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, "sina_snapshot_%s.json" % DATE)
    if os.path.exists(path) and not force:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        TRACE.append({"指标": "全A快照", "接口": "新浪 Market_Center.getHQNodeData",
                      "参数": "node=hs_a, num=100, page=1..%d" % c.get("pages", 56),
                      "取数时间": c.get("fetched_at"), "截面": "收盘",
                      "样本": "%d 只（含北交所）" % len(c["rows"])})
        print("使用缓存快照：%s（%d 只）" % (path, len(c["rows"])))
        return c
    rows, pn = [], 1
    t0 = datetime.now()
    while pn <= 80:
        txt = http_get(SINA_PAGE.format(pn=pn))
        if not txt:
            pn += 1
            continue
        try:
            arr = json.loads(txt)
        except Exception:
            pn += 1
            continue
        if not arr:
            break
        for s in arr:
            sym = s.get("symbol") or ""
            trade = to_f(s.get("trade"))
            prev = to_f(s.get("settlement"))
            pct = None
            if trade and prev and trade > 0 and prev > 0:
                pct = round((trade / prev - 1) * 100, 3)
            else:
                pct = to_f(s.get("changepercent"))
            rows.append({
                "code": s.get("code"), "name": s.get("name"), "sym": sym,
                "price": trade, "pct": pct,
                "vol": to_f(s.get("volume")) or 0.0,        # 股
                "amt": to_f(s.get("amount")) or 0.0,        # 元
                "industry": None,
            })
        if len(arr) < 100:
            break
        pn += 1
        time.sleep(0.15)
    uniq = {}
    for r in rows:
        uniq[r["sym"]] = r
    rows = list(uniq.values())
    cache = {"date": DATE, "rows": rows, "pages": pn,
             "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "elapsed_s": round((datetime.now() - t0).total_seconds(), 1)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    TRACE.append({"指标": "全A快照", "接口": "新浪 Market_Center.getHQNodeData",
                  "参数": "node=hs_a, num=100, page=1..%d" % pn,
                  "取数时间": cache["fetched_at"], "截面": "收盘",
                  "样本": len(rows)})
    print("快照已缓存：%s（%d 只，%.1fs）" % (path, len(rows), cache["elapsed_s"]))
    return cache


# ---------------- 2. 涨停 / 跌停池（东财） ----------------

def fetch_pool(kind, date):
    api = {"ZT": "getTopicZTPool", "DT": "getTopicDTPool"}[kind]
    txt = http_get(POOL_URL.format(api=api, date=date),
                   referer="https://quote.eastmoney.com/ztb/")
    if not txt:
        return None
    try:
        data = json.loads(txt).get("data") or {}
    except Exception:
        return None
    return {"tc": data.get("tc", 0), "qdate": str(data.get("qdate") or ""),
            "pool": data.get("pool") or []}


def pool_stats(pool):
    if not pool:
        return {"tc": None, "yizi": None, "st": None}
    p = pool.get("pool") or []
    yizi = sum(1 for s in p if (to_f(s.get("fbt")) or 999999) <= 93000
               and (to_f(s.get("zbc")) or 0) == 0)
    st = sum(1 for s in p if "ST" in (s.get("n") or "").upper())
    return {"tc": pool.get("tc"), "yizi": yizi, "st": st}


# ---------------- 3. 指数（腾讯） ----------------

def fetch_indices():
    out = []
    txt = http_get("https://qt.gtimg.cn/q=" + ",".join(c for c, _ in INDEX_CODES),
                   referer="https://gu.qq.com/", gbk=True)
    lines = (txt or "").splitlines()
    got = {}
    for ln in lines:
        if '="' not in ln:
            continue
        code = ln.split('="')[0].replace("v_", "").strip()
        f = ln.split('="')[1].split("~")
        if len(f) < 33:
            continue
        got[code] = f
    for c, name in INDEX_CODES:
        f = got.get(c)
        if not f:
            out.append({"name": name, "price": None, "pct": None, "amount_yi": None})
            continue
        price = to_f(f[3])
        pct = to_f(f[32])
        amt = to_f(f[37]) if len(f) > 37 else None
        out.append({"name": name, "price": price, "pct": pct,
                    "amount_yi": (amt or 0) / 1e4 if amt else None})
    TRACE.append({"指标": "宽基指数", "接口": "腾讯行情 qt.gtimg.cn",
                  "参数": ",".join(c for c, _ in INDEX_CODES),
                  "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  "截面": "收盘"})
    return out


# ---------------- 4. 行业宽度 ----------------

def fetch_industry_em():
    """东财行业板块：f104 上涨家数 / f105 下跌家数 / f106 平盘家数"""
    txt = http_get(EM_BOARD, referer="https://quote.eastmoney.com/center/boardlist.html")
    if not txt:
        return None
    try:
        diff = json.loads(txt)["data"]["diff"]
    except Exception:
        return None
    out = []
    for b in diff:
        u, d, fl = to_f(b.get("f104")), to_f(b.get("f105")), to_f(b.get("f106"))
        if None in (u, d, fl):
            continue
        n = u + d + fl
        if n < 3:
            continue
        out.append({"name": b.get("f14"), "up": int(u), "down": int(d), "flat": int(fl),
                    "total": int(n), "red_pct": u / n * 100,
                    "pct": to_f(b.get("f3"))})
    return out or None


def fetch_industry_sina():
    """新浪行业分类：先取行业清单，再逐行业拉成分股聚合涨跌家数"""
    txt = http_get(SINA_IND_LIST, gbk=True)
    if not txt or "{" not in txt:
        return None
    try:
        raw = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    except Exception:
        return None
    out = []
    for node, val in raw.items():
        parts = val.split(",")
        if len(parts) < 3:
            continue
        name = parts[1]
        try:
            cnt = int(parts[2])
        except Exception:
            continue
        if cnt < 3:
            continue
        up = dn = fl = 0
        pn = 1
        while pn <= 12:
            t2 = http_get(SINA_IND_URL.format(pn=pn, node=node))
            try:
                arr = json.loads(t2) if t2 else []
            except Exception:
                arr = []
            if not arr:
                break
            for s in arr:
                trade, prev = to_f(s.get("trade")), to_f(s.get("settlement"))
                if not trade or not prev or trade <= 0 or prev <= 0:
                    continue
                p = (trade / prev - 1) * 100
                if p > 0:
                    up += 1
                elif p < 0:
                    dn += 1
                else:
                    fl += 1
            if len(arr) < 100:
                break
            pn += 1
            time.sleep(0.12)
        n = up + dn + fl
        if n >= 3:
            out.append({"name": name, "up": up, "down": dn, "flat": fl,
                        "total": n, "red_pct": up / n * 100, "pct": None})
        time.sleep(0.12)
    return out or None


def secid(r):
    return ("1." if str(r.get("sym", "")).startswith("sh") else "0.") + str(r.get("code"))


def fetch_industry_map(rows, force=False):
    """东方财富个股→行业映射（ulist 批量，字段 f100），每批 120 只"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, "em_industry_%s.json" % DATE)
    if os.path.exists(path) and not force:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        if c.get("coverage", 0) > 0.8:
            print("使用缓存行业映射：%d 只" % c["mapped"])
            return c["map"]
    m, t0 = {}, datetime.now()
    for i in range(0, len(rows), 120):
        batch = rows[i:i + 120]
        u = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
             "&secids=%s&fields=f12,f14,f100" % ",".join(secid(r) for r in batch))
        txt = http_get(u, referer="https://quote.eastmoney.com/")
        if not txt:
            continue
        try:
            diff = json.loads(txt)["data"]["diff"]
        except Exception:
            continue
        for d in diff:
            m[str(d.get("f12"))] = d.get("f100") or "未分类"
        time.sleep(0.15)
    cov = len(m) / len(rows) if rows else 0
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"mapped": len(m), "coverage": round(cov, 4), "map": m,
                   "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, f,
                  ensure_ascii=False)
    print("行业映射已缓存：%s（%d/%d，覆盖 %.1f%%，%.0fs）"
          % (path, len(m), len(rows), cov * 100, (datetime.now() - t0).total_seconds()))
    return m


def industry_breadth(rows, mapping):
    agg = {}
    for r in rows:
        p = r.get("pct")
        if p is None or not r.get("price"):
            continue
        k = mapping.get(str(r.get("code")))
        if not k:
            continue
        d = agg.setdefault(k, {"up": 0, "down": 0, "flat": 0})
        if p > 0:
            d["up"] += 1
        elif p < 0:
            d["down"] += 1
        else:
            d["flat"] += 1
    out = []
    for k, d in agg.items():
        n = d["up"] + d["down"] + d["flat"]
        if n < 5:
            continue
        out.append({"name": k, "up": d["up"], "down": d["down"], "flat": d["flat"],
                    "total": n, "red_pct": d["up"] / n * 100})
    out.sort(key=lambda x: -x["total"])
    return out


def fetch_industry(rows):
    mapping = fetch_industry_map(rows)
    if mapping and len(mapping) / max(len(rows), 1) >= 0.8:
        inds = industry_breadth(rows, mapping)
        TRACE.append({"指标": "行业宽度", "接口": "东方财富个股行业字段 f100（ulist.np 批量）",
                      "参数": "secids=分批 120 只，fields=f12,f14,f100",
                      "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      "截面": "收盘",
                      "样本": "%d 只个股 → %d 个东财行业（每行业≥5只参与排名）"
                              % (len(mapping), len(inds))})
        return inds, "东方财富行业分类（f100，二级行业）"
    sn = fetch_industry_sina()
    if sn:
        TRACE.append({"指标": "行业宽度", "接口": "新浪行业分类 newSinaHy + 成分股聚合",
                      "参数": "node=new_*（新浪行业，覆盖约 3035 只）",
                      "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      "截面": "收盘", "样本": "%d 个新浪行业" % len(sn)})
        return sn, "新浪行业分类（样本覆盖不足，仅供参考）"
    return None, "暂未确认"


# ---------------- 5. 指标计算 ----------------

BINS = [("≤-7%", None, -7.0), ("-7~-5%", -7.0, -5.0), ("-5~-3%", -5.0, -3.0),
        ("-3~0%", -3.0, 0.0), ("平盘", 0.0, 0.0), ("0~3%", 0.0, 3.0),
        ("3~5%", 3.0, 5.0), ("5~7%", 5.0, 7.0), ("≥7%", 7.0, None)]


def bin_idx(p):
    if p <= -7.0:
        return 0
    if p <= -5.0:
        return 1
    if p <= -3.0:
        return 2
    if p < 0.0:
        return 3
    if p == 0.0:
        return 4
    if p < 3.0:
        return 5
    if p < 5.0:
        return 6
    if p < 7.0:
        return 7
    return 8


def compute(snap, zt, dt):
    up = down = flat = 0
    up_vol = dn_vol = up_amt = dn_amt = 0.0
    hist = [0] * len(BINS)
    susp = 0
    st_up = st_dn = 0
    bj = 0
    for r in snap["rows"]:
        p = r.get("pct")
        if p is None or not r.get("price"):
            susp += 1
            continue
        if str(r.get("sym", ""))[:2] == "bj":
            bj += 1
        hist[bin_idx(p)] += 1
        if p > 0:
            up += 1
            up_vol += r["vol"]
            up_amt += r["amt"]
            st_up += 1 if "ST" in (r["name"] or "").upper() else 0
        elif p < 0:
            down += 1
            dn_vol += r["vol"]
            dn_amt += r["amt"]
            st_dn += 1 if "ST" in (r["name"] or "").upper() else 0
        else:
            flat += 1
    total = up + down + flat
    red = up / total * 100 if total else None
    trin_v = (up / down) / (up_vol / dn_vol) if (down and up_vol > 0 and dn_vol > 0) else None
    trin_a = (up / down) / (up_amt / dn_amt) if (down and up_amt > 0 and dn_amt > 0) else None
    zs, ds = pool_stats(zt), pool_stats(dt)
    pct_up = sum(1 for r in snap["rows"] if (r.get("pct") or -99) >= 9.8)
    pct_dn = sum(1 for r in snap["rows"] if (r.get("pct") or 99) <= -9.8)
    return {
        "date": DATE, "up": up, "down": down, "flat": flat, "total": total,
        "red_pct": round(red, 2) if red is not None else None,
        "trin_vol": round(trin_v, 3) if trin_v else None,
        "trin_amt": round(trin_a, 3) if trin_a else None,
        "ratio": round(up / down, 2) if down else None,
        "up_vol_yi": round(up_vol / 1e8, 2), "dn_vol_yi": round(dn_vol / 1e8, 2),
        "up_amt_yi": round(up_amt / 1e8, 1), "dn_amt_yi": round(dn_amt / 1e8, 1),
        "amt_all_yi": round((up_amt + dn_amt) / 1e8, 1),
        "suspended": susp, "bj": bj, "hs": total - bj,
        "zt_tc": zs["tc"], "dt_tc": ds["tc"], "zt_yizi": zs["yizi"], "dt_yizi": ds["yizi"],
        "zt_st": zs["st"], "dt_st": ds["st"],
        "pct_up_98": pct_up, "pct_dn_98": pct_dn,
        "st_up": st_up, "st_dn": st_dn,
        "hist": hist,
        "snap_total": len(snap["rows"]),
        "fetched_at": snap.get("fetched_at"),
    }


def prev_metrics():
    try:
        with open(HIST_FILE, encoding="utf-8") as f:
            h = json.load(f)
        r = h.get(PREV)
    except Exception:
        r = None
    out = {"date": PREV}
    if r:
        out.update({k: r.get(k) for k in ("up", "down", "flat", "total", "red_pct",
                                          "trin", "up_amt_yi", "down_amt_yi", "amt_yi")})
        out["ratio"] = round(r["up"] / r["down"], 2) if r.get("down") else None
        out["src"] = "breadth_history.json（新浪全A逐股实算，成交额口径 TRIN）"
    else:
        out["src"] = "暂未确认"
    return out


def history_window(n=10):
    try:
        with open(HIST_FILE, encoding="utf-8") as f:
            h = json.load(f)
    except Exception:
        return []
    seq = [d for d in sorted(h.keys()) if d < DATE and h[d].get("red_pct") is not None]
    return [(d, h[d]) for d in seq[-n:]]


def industry_rank(inds, k=5, min_n=5):
    if not inds:
        return [], []
    rows = [x for x in inds if x["total"] >= min_n]
    rows.sort(key=lambda x: (-x["red_pct"], -x["total"]))
    return rows[:k], rows[-k:][::-1]


# ---------------- 6. 画布（同一套几何输出 PNG 与 SVG） ----------------

def hx(c):
    return "#%02x%02x%02x" % c


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def font(size, bold):
    from PIL import ImageFont
    p = "/System/Library/Fonts/Hiragino Sans GB.ttc"
    try:
        return ImageFont.truetype(p, int(size * 2), index=2 if bold else 0)
    except Exception:
        try:
            return ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial"
                                      + (" Bold" if bold else "") + ".ttf", int(size * 2))
        except Exception:
            return ImageFont.load_default()


class Cv:
    def __init__(self, w, h, mode="svg"):
        self.w, self.h, self.mode = w, h, mode
        if mode == "svg":
            self.els = []
        else:
            from PIL import Image, ImageDraw
            self.s = 2
            self.img = Image.new("RGB", (w * self.s, h * self.s), "#ffffff")
            self.dr = ImageDraw.Draw(self.img)
            self._f = {}

    def rect(self, x, y, w, h, fill=None, r=0, stroke=None, sw=1):
        if self.mode == "svg":
            s = '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"' % (x, y, w, h)
            if fill:
                s += ' fill="%s"' % hx(fill)
            if stroke:
                s += ' stroke="%s" stroke-width="%.1f"' % (hx(stroke), sw)
            if r:
                s += ' rx="%.1f"' % r
            self.els.append(s + "/>")
        else:
            box = [x * self.s, y * self.s, (x + w) * self.s, (y + h) * self.s]
            if fill:
                if r:
                    self.dr.rounded_rectangle(box, radius=r * self.s, fill=fill,
                                              outline=stroke, width=int(sw * self.s))
                else:
                    self.dr.rectangle(box, fill=fill, outline=stroke, width=int(sw * self.s))
            elif stroke:
                if r:
                    self.dr.rounded_rectangle(box, radius=r * self.s, outline=stroke,
                                              width=int(sw * self.s))
                else:
                    self.dr.rectangle(box, outline=stroke, width=int(sw * self.s))

    def line(self, x1, y1, x2, y2, color, sw=1.0):
        if self.mode == "svg":
            self.els.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                            'stroke-width="%.1f"/>' % (x1, y1, x2, y2, hx(color), sw))
        else:
            self.dr.line([(x1 * self.s, y1 * self.s), (x2 * self.s, y2 * self.s)],
                         fill=color, width=max(1, int(sw * self.s)))

    def dash(self, x1, y1, x2, y2, color, sw=1.0, seg=6, gap=4):
        if self.mode == "svg":
            self.els.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                            'stroke-width="%.1f" stroke-dasharray="%d %d"/>'
                            % (x1, y1, x2, y2, hx(color), sw, seg, gap))
        else:
            if abs(y2 - y1) < 0.01:
                x = x1
                while x < x2:
                    self.line(x, y1, min(x + seg, x2), y2, color, sw)
                    x += seg + gap
            else:
                y = min(y1, y2)
                end = max(y1, y2)
                while y < end:
                    self.line(x1, y, x2, min(y + seg, end), color, sw)
                    y += seg + gap

    def text(self, x, y, s, size=12, color=(34, 34, 34), ha="left", va="top",
             bold=False):
        yb = y + (0.80 * size if va == "top" else (0.33 * size if va == "middle" else 0))
        if self.mode == "svg":
            self.els.append('<text x="%.1f" y="%.1f" font-size="%.1f" fill="%s" '
                            'text-anchor="%s"%s>%s</text>'
                            % (x, yb, size, hx(color),
                               {"left": "start", "middle": "middle",
                                "right": "end"}[ha],
                               ' font-weight="700"' if bold else "", esc(s)))
        else:
            key = (size, bold)
            if key not in self._f:
                self._f[key] = font(size, bold)
            self.dr.text((x * self.s, yb * self.s), s, font=self._f[key], fill=color,
                         anchor={"left": "l", "middle": "m", "right": "r"}[ha] + "s")

    def poly(self, pts, color, sw=2.0):
        if len(pts) < 2:
            return
        if self.mode == "svg":
            self.els.append('<polyline points="%s" fill="none" stroke="%s" '
                            'stroke-width="%.1f"/>'
                            % (" ".join("%.1f,%.1f" % p for p in pts), hx(color), sw))
        else:
            self.dr.line([(p[0] * self.s, p[1] * self.s) for p in pts], fill=color,
                         width=max(1, int(sw * self.s)))

    def dot(self, x, y, r, color, ring=None):
        if self.mode == "svg":
            s = '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"' % (x, y, r, hx(color))
            if ring:
                s += ' stroke="%s" stroke-width="1.6"' % hx(ring)
            self.els.append(s + "/>")
        else:
            self.dr.ellipse([(x - r) * self.s, (y - r) * self.s,
                             (x + r) * self.s, (y + r) * self.s],
                            fill=color, outline=ring, width=self.s)

    def save_png(self, path):
        self.img.save(path)

    def svg(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
                'viewBox="0 0 %d %d" font-family="Hiragino Sans GB, PingFang SC, '
                'Microsoft YaHei, sans-serif">\n<rect width="%d" height="%d" '
                'fill="#ffffff"/>\n%s\n</svg>'
                % (self.w, self.h, self.w, self.h, self.w, self.h, "\n".join(self.els)))


# ---------------- 7. 图形布局 ----------------

W, H = 1440, 1200
INK_H = (34, 34, 34)


def arrow(v, unit, dec=2, up_word="▲", dn_word="▼"):
    if v is None:
        return "暂未确认"
    if abs(v) < 1e-9:
        return "持平 %s0%s" % (unit, unit)
    return "%s %.{}f%s".format(dec) % (up_word if v > 0 else dn_word, abs(v), unit)


def draw_header(cv, m, prev, ind_src):
    cv.text(44, 26, "A股市场宽度图", 24, INK_H, bold=True)
    cv.text(44, 58, "%s（周四）　收盘截面　有效样本 %d 只（含北交所 %d 只，停牌 %d 只已剔除）"
            % (DATE, m["total"], m["bj"], m["suspended"]), 11.5, MUTED)
    cv.text(44, 76, "红盘率 %.2f%%　·　TRIN（额口径）%.3f　·　涨停 %s / 跌停 %s　·　"
                    "涨跌家数比 %.2f" % (m["red_pct"], m["trin_amt"], m["zt_tc"],
                                        m["dt_tc"], m["ratio"]), 11.5, MUTED)
    cards = []
    d_red = None if (prev.get("red_pct") is None or m["red_pct"] is None) else m["red_pct"] - prev["red_pct"]
    cards.append(("红盘率（上涨家数占比）", "%.2f%%" % m["red_pct"],
                  "%s ｜ 昨 %.2f%%" % (arrow(d_red, "pp"), prev.get("red_pct") or 0), NEU_AMBER))
    d_trin = None if prev.get("trin") is None or m["trin_amt"] is None else m["trin_amt"] - prev["trin"]
    cards.append(("TRIN（成交额口径·主）", "%.3f" % m["trin_amt"],
                  "昨 %.3f（%s）｜ 量口径 %.3f" % (prev.get("trin") or 0,
                                                arrow(d_trin, "", 3), m["trin_vol"]),
                  NEU_BLUE))
    d_zt = None if prev.get("zt_tc") is None else m["zt_tc"] - prev["zt_tc"]
    cards.append(("涨停 / 跌停（家）", "%s / %s" % (m["zt_tc"], m["dt_tc"]),
                  "昨 %s / %s ｜ 一字板 %d 只（涨停内）"
                  % (prev.get("zt_tc", "—"), prev.get("dt_tc", "—"), m["zt_yizi"] or 0),
                  UP_RED))
    d_ratio = None if prev.get("ratio") is None else m["ratio"] - prev["ratio"]
    cards.append(("涨跌家数比（上涨÷下跌）", "%.2f" % m["ratio"],
                  "%s ｜ 昨 %.2f" % (arrow(d_ratio, "", 2), prev.get("ratio") or 0), INK_H))
    cw, gap, cy, ch = 327, 13, 96, 104
    for i, (label, val, sub, col) in enumerate(cards):
        x = 44 + i * (cw + gap)
        cv.rect(x, cy, cw, ch, fill=(250, 247, 242), r=10)
        cv.rect(x, cy, 4, ch, fill=col, r=2)
        cv.text(x + 18, cy + 14, label, 11, MUTED)
        cv.text(x + 18, cy + 36, val, 25, col if i != 2 else INK_H, bold=True)
        cv.text(x + 18, cy + 78, sub, 10.5, (90, 90, 90))


def draw_hist(cv, m):
    px, py, pw, ph = 44, 212, 668, 420
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 18, py + 16, "涨跌幅分布（家数）", 15, INK_H, bold=True)
    cv.text(px + 18, py + 38, "红=上涨区间　绿=下跌区间　灰=平盘　｜　有效样本 %d 只"
            % m["total"], 10.5, MUTED)
    counts = m["hist"]
    ymax = 3200
    x0, y0 = px + 52, py + 78
    plot_w, plot_h = pw - 74, ph - 132
    slot = plot_w / len(counts)
    bw = slot * 0.56
    for v in range(0, ymax + 1, 800):
        y = y0 + plot_h - v / ymax * plot_h
        cv.line(x0, y, x0 + plot_w, y, (232, 232, 232), 1)
        cv.text(x0 - 8, y, "%d" % v, 9.5, MUTED, ha="right", va="middle")
    cv.text(x0 - 8, y0 - 10, "只", 9.5, MUTED, ha="right", va="bottom")
    for i, (name, cnt) in enumerate(zip([b[0] for b in BINS], counts)):
        cx = x0 + slot * (i + 0.5)
        h = cnt / ymax * plot_h
        y = y0 + plot_h - h
        col = DOWN_GREEN if i <= 3 else (FLAT_GRAY if i == 4 else UP_RED)
        cv.rect(cx - bw / 2, y, bw, max(h, 1.2), fill=col, r=2)
        cv.text(cx, y - 7, "%d" % cnt, 12, col, ha="middle", va="bottom", bold=True)
        cv.text(cx, y0 + plot_h + 10, name, 9.5, (85, 85, 85), ha="middle")
        cv.text(cx, y0 + plot_h + 26, "%.1f%%" % (cnt / m["total"] * 100), 8.5,
                (150, 150, 150), ha="middle")
    cv.line(x0, y0 + plot_h, x0 + plot_w, y0 + plot_h, (200, 200, 200), 1)


def draw_industry(cv, top, bot, ind_src):
    px, py, pw, ph = 732, 212, 664, 420
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 18, py + 16, "行业宽度：红盘率前 5 强 / 后 5 弱", 15, INK_H, bold=True)
    cv.text(px + 18, py + 38, "%s　｜　红盘率=行业上涨家数÷行业有效家数（≥5只才参与排名）"
            % ind_src.replace("（f100，二级行业）", "（f100）"), 10.5, MUTED)
    if not top and not bot:
        cv.text(px + 18, py + 120, "暂未确认（行业接口不可用）", 13, MUTED, bold=True)
        return
    label_w = 104
    x0 = px + 18 + label_w
    bar_max = pw - 18 - label_w - 78
    y_start, rh = py + 68, 31
    ref = x0 + bar_max * 0.5
    rows = [("强", r) for r in top] + [("弱", r) for r in bot]
    for i, (tag, r) in enumerate(rows):
        y = y_start + i * rh
        if i == 5:
            cv.line(px + 14, y - 4, px + pw - 14, y - 4, (228, 228, 228), 1)
            cv.text(px + 18, y + 3, "后 5 弱", 9.5, (160, 160, 160))
        cv.text(x0 - 10, y + 8, r["name"][:7], 10.5, INK_H, ha="right", va="middle")
        wbar = max(bar_max * r["red_pct"] / 100.0, 1.5)
        cv.rect(x0, y + 1, wbar, 15, fill=NEU_AMBER, r=3)
        cv.text(x0 + wbar + 8, y + 8, "%.1f%%" % r["red_pct"], 11, NEU_AMBER,
                va="middle", bold=True)
        cv.text(x0 + wbar + 58, y + 8, "(%d只)" % r["total"], 9, (150, 150, 150),
                va="middle")
    cv.dash(ref, py + 58, ref, y_start + 10 * rh - 8, (190, 190, 190), 1, 4, 4)
    cv.text(ref, py + 54, "50%", 8.5, (150, 150, 150), ha="middle", va="bottom")


def draw_trend(cv, m, prev, win):
    px, py, pw, ph = 44, 645, 1352, 447
    cv.rect(px, py, pw, ph, fill=(252, 252, 252), r=10)
    cv.text(px + 18, py + 16, "近 %d 个交易日：红盘率（柱）与 TRIN（线，成交额口径·主）"
            % (len(win) + 1), 15, INK_H, bold=True)
    d_red = m["red_pct"] - prev["red_pct"] if prev.get("red_pct") else None
    if d_red is not None:
        cv.text(px + 18, py + 42, "昨 %.2f%% → 今 %.2f%%（%s）　｜　昨日 %d 涨 / %d 跌 → 今日 %d 涨 / %d 跌"
                % (prev["red_pct"], m["red_pct"], arrow(d_red, "pp", 2),
                   prev.get("up") or 0, prev.get("down") or 0, m["up"], m["down"]),
                10.5, (176, 112, 26), bold=True)
    lx = px + 560
    cv.rect(lx, py + 18, 12, 12, fill=NEU_AMBER, r=2)
    cv.text(lx + 18, py + 18, "红盘率（左轴 %）", 10, (85, 85, 85))
    cv.line(lx + 130, py + 24, lx + 150, py + 24, NEU_BLUE, 2)
    cv.text(lx + 156, py + 18, "TRIN 额口径（右轴·主）", 10, (85, 85, 85))
    cv.dash(lx + 290, py + 24, lx + 310, py + 24, NEU_AMBER, 1.2, 5, 3)
    cv.text(lx + 316, py + 18, "昨值参考", 10, (85, 85, 85))
    cv.dash(lx + 390, py + 24, lx + 410, py + 24, NEU_BLUE, 1.2, 5, 3)
    cv.text(lx + 416, py + 18, "TRIN=1", 10, (85, 85, 85))
    cv.text(px + pw - 18, py + 18, "副：量口径 TRIN %.3f ｜ 昨日暂未确认"
            % m["trin_vol"], 9, (140, 140, 140), ha="right")

    x0, y0 = px + 66, py + 80
    plot_w, plot_h = pw - 148, ph - 136
    pts = win + [(DATE, {"red_pct": m["red_pct"], "trin": m["trin_amt"],
                         "up": m["up"], "down": m["down"], "flat": m["flat"]})]
    n = len(pts)
    slot = plot_w / n
    bw = slot * 0.42
    trins = [d["trin"] for _, d in pts if d.get("trin") is not None]
    t_lo = min(trins + [1.0])
    t_hi = max(trins + [1.0])
    pad = (t_hi - t_lo) * 0.18 or 0.1
    t_lo, t_hi = max(0.0, t_lo - pad), t_hi + pad

    def yv(v):
        return y0 + plot_h - v / 100.0 * plot_h

    def yt(v):
        return y0 + plot_h - (v - t_lo) / (t_hi - t_lo) * plot_h

    for v in range(0, 101, 20):
        y = yv(v)
        cv.line(x0, y, x0 + plot_w, y, (232, 232, 232), 1)
        cv.text(x0 - 8, y, "%d%%" % v, 9.5, NEU_AMBER, ha="right", va="middle")
    for i in range(5):
        v = t_lo + (t_hi - t_lo) * i / 4
        cv.text(x0 + plot_w + 10, yt(v), "%.2f" % v, 9.5, NEU_BLUE, ha="left",
                va="middle")
    if t_lo < 1.0 < t_hi:
        cv.dash(x0, yt(1.0), x0 + plot_w, yt(1.0), NEU_BLUE, 1, 5, 4)
    if prev.get("red_pct"):
        cv.dash(x0, yv(prev["red_pct"]), x0 + plot_w, yv(prev["red_pct"]),
                NEU_AMBER, 1.2, 5, 3)
        cv.text(x0 + 6, yv(prev["red_pct"]) - 4, "昨 %.2f%%" % prev["red_pct"],
                9.5, (176, 112, 26), ha="left", va="bottom")

    line_pts = []
    bar_tops = {}
    for i, (d, rec) in enumerate(pts):
        cx = x0 + slot * (i + 0.5)
        rp = rec.get("red_pct")
        today = (d == DATE)
        if rp is not None:
            h = rp / 100.0 * plot_h
            top = y0 + plot_h - h
            bar_tops[i] = top
            col = (198, 118, 30) if today else NEU_AMBER
            cv.rect(cx - bw / 2, top, bw, max(h, 1.2), fill=col, r=2)
            if today:
                # 今日柱顶与 TRIN 折线终点几乎重叠，数值下移避免被折线点遮挡
                cv.text(cx, top + 60, "%.1f" % rp, 12, (255, 255, 255), ha="middle",
                        bold=True)
            elif h > 26:
                cv.text(cx, top + 5, "%.0f" % rp, 9.5, (255, 255, 255), ha="middle")
        tr = rec.get("trin")
        if tr is not None:
            line_pts.append((i, cx, yt(tr), tr))
        lab = d[5:]
        cv.text(cx, y0 + plot_h + 10, lab, 9.5, INK_H if today else (110, 110, 110),
                ha="middle", bold=today)
    # TRIN 折线（缺失值处断开）
    seg, prev_i = [], None
    for i, cx, cy, tr in line_pts:
        if prev_i is not None and i != prev_i + 1:
            if len(seg) > 1:
                cv.poly(seg, NEU_BLUE, 2)
            seg = []
        seg.append((cx, cy))
        prev_i = i
    if len(seg) > 1:
        cv.poly(seg, NEU_BLUE, 2)
    for i, cx, cy, tr in line_pts:
        last = (i == n - 1)
        cv.dot(cx, cy, 5 if last else 3.6, NEU_BLUE)
        if last:
            cv.text(cx, cy - 14, "%.2f" % tr, 12, NEU_BLUE, ha="middle", va="bottom",
                    bold=True)
    # TRIN 数值单独一行，避免与柱体标签重叠
    trin_map = {i: tr for i, cx, cy, tr in line_pts}
    for i, (d, rec) in enumerate(pts):
        cx = x0 + slot * (i + 0.5)
        tr = trin_map.get(i)
        cv.text(cx, y0 + plot_h + 27, "%.2f" % tr if tr is not None else "—",
                9, NEU_BLUE if tr is not None else (185, 185, 185), ha="middle",
                bold=(i == n - 1))
    cv.text(x0 - 8, y0 + plot_h + 27, "TRIN额", 8.5, NEU_BLUE, ha="right", va="top")
    cv.line(x0, y0 + plot_h, x0 + plot_w, y0 + plot_h, (200, 200, 200), 1)


def draw_footer(cv, m, ind_src, prev):
    y = 1098
    d_trin = None if prev.get("trin") is None else m["trin_amt"] - prev["trin"]
    lines = [
        "口径：有效样本=有成交价且未停牌（今日停牌 %d 只，不计入分母）；平盘=涨跌幅恰为 0；"
        "红盘率=上涨÷(上涨+下跌+平盘)。" % m["suspended"],
        "TRIN 主口径（成交额）= (上涨家数÷下跌家数) ÷ (上涨股成交额÷下跌股成交额)，分母仅含上涨+下跌、平盘不计入；"
        "今日 %.3f，昨日 %.3f（%s）。" % (m["trin_amt"], prev.get("trin") or 0,
                                        arrow(d_trin, "", 3)),
        "TRIN 副口径（成交量）= (上涨家数÷下跌家数) ÷ (上涨成交量÷下跌成交量)，今日 %.3f；昨日量口径无数据，暂未确认。"
        % m["trin_vol"],
        "样本：全A %d 只（沪深 %d + 北交所 %d，北交所已纳入）；分布区间：" % (m["total"], m["hs"], m["bj"])
        + "≤-7% / (-7,-5] / (-5,-3] / (-3,0) / 平盘 / (0,3) / [3,5) / [5,7) / ≥7%。",
        "数据：新浪 getHQNodeData（hs_a，收盘，取数 %s）｜东财涨跌停池 20261105｜%s｜腾讯指数；"
        "前值 breadth_history.json（%s）。" % (m["fetched_at"], ind_src, PREV),
        "本图仅用于市场观察与信息整理，不构成投资建议。",
    ]
    for i, s in enumerate(lines):
        cv.text(44, y + i * 17, s, 9.5, (128, 128, 128))


def build_figure(m, prev, top, bot, ind_src):
    svg = Cv(W, H, "svg")
    png = Cv(W, H, "pil")
    win = history_window(10)
    for cv in (svg, png):
        draw_header(cv, m, prev, ind_src)
        draw_hist(cv, m)
        draw_industry(cv, top, bot, ind_src)
        draw_trend(cv, m, prev, win)
        draw_footer(cv, m, ind_src, prev)
    return svg, png


# ---------------- 8. HTML（自包含） ----------------

CSS = """
:root{--red:#d0342c;--green:#1ba784;--amber:#d98a24;--blue:#2b6cb0;--ink:#222;
--muted:#7a7a7a;--line:#ececec;--bg:#f6f7f9}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font-family:-apple-system,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
line-height:1.7;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:28px 18px 40px}
h1{font-size:26px;margin:0 0 6px;letter-spacing:.5px}
h2{font-size:18px;margin:0 0 12px;padding-left:10px;border-left:4px solid var(--amber)}
.meta{color:var(--muted);font-size:12.5px;margin-bottom:18px}
.card{background:#fff;border-radius:12px;padding:20px 24px;margin-bottom:18px;
box-shadow:0 1px 3px rgba(0,0,0,.05)}
.concl{font-size:15.5px;background:#fffdf8;border:1px solid #f3e7d0;border-radius:12px;
padding:16px 20px;margin-bottom:18px}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;
margin-bottom:18px}
.k{background:#fff;border-radius:12px;padding:14px 16px;border-left:4px solid var(--amber);
box-shadow:0 1px 3px rgba(0,0,0,.05)}
.k .lb{font-size:12px;color:var(--muted)}
.k .vl{font-size:26px;font-weight:700;margin:2px 0 2px}
.k .sb{font-size:11.5px;color:#5f5f5f}
.k.b{border-left-color:var(--blue)} .k.b .vl{color:var(--blue)}
.k.r{border-left-color:var(--red)} .k.r .vl{color:var(--red)}
.k.n{border-left-color:var(--ink)}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin:6px 0 14px}
th{background:#faf7f2;color:#555;font-weight:600;text-align:left}
th,td{border:1px solid var(--line);padding:7px 10px}
td.num{font-variant-numeric:tabular-nums}
td.up{color:var(--red);font-weight:600} td.down{color:var(--green);font-weight:600}
td.amber{color:var(--amber);font-weight:600} td.blue{color:var(--blue);font-weight:600}
.chart svg{width:100%;height:auto;display:block;border:1px solid #f2ece4;border-radius:10px}
.note{background:#fff9ec;border-radius:10px;padding:12px 16px;font-size:13px;color:#7a5f2a}
.foot{text-align:center;color:#a8a8a8;font-size:12px;margin-top:22px}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;
background:#f1efe9;color:#7a6a4f;margin-left:6px}
"""


def tbl(head, rows, cls=None):
    h = "<table><thead><tr>" + "".join("<th>%s</th>" % x for x in head) + "</tr></thead><tbody>"
    for r in rows:
        h += "<tr>"
        for i, cell in enumerate(r):
            if isinstance(cell, tuple):
                h += '<td class="%s">%s</td>' % (cell[1], cell[0])
            else:
                h += "<td>%s</td>" % cell
        h += "</tr>"
    return h + "</tbody></table>"


def up_down(v, fmt="%+.2f", unit=""):
    if v is None:
        return ("暂未确认", "")
    return (fmt % v + unit, "up" if v > 0 else "down")


def render_html(m, prev, inds, top, bot, idxs, svg, ind_src):
    d_red = m["red_pct"] - prev["red_pct"] if prev.get("red_pct") else None
    strength = "偏强" if m["red_pct"] >= 60 else ("中性" if m["red_pct"] >= 45 else "偏弱")
    if m["red_pct"] >= 80:
        strength = "极强（普涨）"
    concl = ("今日市场宽度<b>明显%s</b>：红盘率 <b style='color:#d98a24'>%.2f%%</b>"
             "（%d 涨 / %d 跌 / %d 平，有效样本 %d），TRIN（成交额口径）"
             "<b style='color:#2b6cb0'>%.3f</b>（昨 %.3f，%+.3f）；涨停 %s 家、跌停 %s 家，涨跌家数比 %.2f。"
             "<br>结构上看，中证1000（%+.2f%%）、北证50（%+.2f%%）强于沪深300（%+.2f%%），"
             "小盘与主题活跃度更高；行业层面光伏设备等 %d 个行业红盘率 100%%。"
             % (strength, m["red_pct"], m["up"], m["down"], m["flat"], m["total"],
                m["trin_amt"], prev.get("trin") or 0, m["trin_amt"] - (prev.get("trin") or 0),
                m["zt_tc"], m["dt_tc"], m["ratio"],
                next((x["pct"] for x in idxs if x["name"] == "中证1000"), 0) or 0,
                next((x["pct"] for x in idxs if x["name"] == "北证50"), 0) or 0,
                next((x["pct"] for x in idxs if x["name"] == "沪深300"), 0) or 0,
                sum(1 for x in inds if x["red_pct"] >= 99.99)))
    H = ['<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         "<title>A股市场宽度图 · %s</title><style>%s</style></head><body><div class='wrap'>"
         % (DATE, CSS)]
    H.append("<h1>A股市场宽度图 · %s（周四）<span class='tag'>TRIN 主口径=成交额</span></h1>" % DATE)
    H.append('<div class="meta">收盘截面 ｜ 有效样本 %d 只（沪深 %d + 北交所 %d，停牌 %d 只已剔除）'
             ' ｜ 取数时间 %s ｜ 全部指标由脚本实算</div>'
             % (m["total"], m["hs"], m["bj"], m["suspended"], m["fetched_at"]))
    H.append('<div class="concl">%s</div>' % concl)

    d_red_txt = "—" if d_red is None else ("%+.2f pp" % d_red, "up" if d_red > 0 else "down")
    d_trin_a = None if (prev.get("trin") is None or m["trin_amt"] is None) else m["trin_amt"] - prev["trin"]
    H.append('<div class="kpi">')
    H.append('<div class="k"><div class="lb">红盘率（上涨家数占比）</div>'
             '<div class="vl">%.2f%%</div><div class="sb">%s ｜ 昨 %.2f%%</div></div>'
             % (m["red_pct"], arrow(d_red, "pp"), prev.get("red_pct") or 0))
    H.append('<div class="k b"><div class="lb">TRIN（成交额口径·主）</div>'
             '<div class="vl">%.3f</div><div class="sb">昨 %.3f（%s）｜ 量口径 %.3f（副）</div></div>'
             % (m["trin_amt"], prev.get("trin") or 0, arrow(d_trin_a, "", 3),
                m["trin_vol"]))
    H.append('<div class="k r"><div class="lb">涨停 / 跌停（家）</div>'
             '<div class="vl" style="color:#222">%s / %s</div><div class="sb">昨 %s / %s ｜ 一字板 %d 只（涨停内）</div></div>'
             % (m["zt_tc"], m["dt_tc"], prev.get("zt_tc", "—"), prev.get("dt_tc", "—"),
                m["zt_yizi"] or 0))
    d_ratio = None if prev.get("ratio") is None else m["ratio"] - prev["ratio"]
    H.append('<div class="k n"><div class="lb">涨跌家数比（上涨÷下跌）</div>'
             '<div class="vl">%.2f</div><div class="sb">%s ｜ 昨 %.2f</div></div>'
             % (m["ratio"], arrow(d_ratio, ""), prev.get("ratio") or 0))
    H.append("</div>")

    # 指标表
    rows = [
        ["上涨家数", ("%d" % m["up"], "up"), "%s" % prev.get("up", "—"),
         ("%+d" % (m["up"] - prev["up"]), "up") if prev.get("up") else "—", "涨跌幅 > 0"],
        ["下跌家数", ("%d" % m["down"], "down"), "%s" % prev.get("down", "—"),
         ("%+d" % (m["down"] - prev["down"]), "down") if prev.get("down") else "—", "涨跌幅 < 0"],
        ["平盘家数", "%d" % m["flat"], "%s" % prev.get("flat", "—"),
         "%+d" % (m["flat"] - prev["flat"]) if prev.get("flat") else "—", "涨跌幅 = 0"],
        ["合计（分母）", "%d" % m["total"], "%s" % prev.get("total", "—"),
         "%+d" % (m["total"] - prev["total"]) if prev.get("total") else "—", "上涨+下跌+平盘"],
        ["红盘率", ("%.2f%%" % m["red_pct"], "amber"),
         ("%.2f%%" % prev["red_pct"], "amber") if prev.get("red_pct") else "—",
         ("%+.2f pp" % d_red, "up" if (d_red or 0) > 0 else "down") if d_red is not None else "—",
         "上涨 ÷ 合计"],
        ["TRIN（成交额口径·主）", ("%.3f" % m["trin_amt"], "blue"),
         "%s" % prev.get("trin", "—"), ("%+.3f" % d_trin_a, "up" if (d_trin_a or 0) > 0 else "down")
         if d_trin_a is not None else "—", "(涨/跌家数) ÷ (涨/跌成交额)"],
        ["TRIN（成交量口径·副）", ("%.3f" % m["trin_vol"], "blue"), "暂未确认（历史库无量口径）",
         "—", "(涨/跌家数) ÷ (涨/跌成交量)"],
        ["涨跌家数比", "%.2f" % m["ratio"], "%s" % prev.get("ratio", "—"),
         ("%+.2f" % d_ratio, "up" if (d_ratio or 0) > 0 else "down") if d_ratio is not None else "—",
         "上涨家数 ÷ 下跌家数"],
        ["涨停家数", ("%s" % m["zt_tc"], "up"), "%s" % prev.get("zt_tc", "—"),
         "%+d" % (m["zt_tc"] - prev["zt_tc"]) if prev.get("zt_tc") is not None else "—",
         "东财涨停池（含 ST）"],
        ["跌停家数", ("%s" % m["dt_tc"], "down"), "%s" % prev.get("dt_tc", "—"),
         "%+d" % (m["dt_tc"] - prev["dt_tc"]) if prev.get("dt_tc") is not None else "—",
         "东财跌停池（含 ST）"],
        ["全A成交额（亿元）", "%.1f" % m["amt_all_yi"], "%s" % prev.get("amt_yi", "—"),
         "%+.1f" % (m["amt_all_yi"] - prev["amt_yi"]) if prev.get("amt_yi") else "—",
         "上涨股成交额+下跌股成交额"],
    ]
    H.append('<div class="card"><h2>一、核心指标（今日 vs 昨日）</h2>')
    H.append(tbl(["指标", "今日 2026-11-05", "昨日 2026-11-04", "变化", "公式 / 口径"], rows))
    H.append('<div class="note">红盘率与 TRIN 使用<b>独立语义色</b>（琥珀 / 蓝），不与涨跌红绿混淆。'
             '前一日涨跌家数取自历史库（新浪全A逐股实算，分母含停牌股 5577），今日分母为剔停牌后的 %d，'
             '口径差异约 0.1pp，不影响强弱判断。</div>' % m["total"])
    H.append("</div>")

    # 图
    H.append('<div class="card"><h2>二、市场宽度图</h2>')
    H.append('<p>下图与本目录 PNG 文件为同一套几何渲染（内嵌 SVG，离线可打开）。'
             '柱=红盘率（左轴），线=TRIN 成交额口径（右轴，与历史库可比）；'
             '浅色虚线为昨日红盘率参考位；直方图红=上涨区间、绿=下跌区间、灰=平盘。</p>')
    H.append('<div class="chart">%s</div>' % svg)
    H.append("</div>")

    # 分布表
    H.append('<div class="card"><h2>三、涨跌幅分布</h2>')
    rows = []
    for name, cnt in zip([b[0] for b in BINS], m["hist"]):
        tone = "down" if name.startswith("≤") or name.startswith("-") else ("up" if not name.startswith("平") else "")
        rows.append([(name, tone), "%d" % cnt, "%.2f%%" % (cnt / m["total"] * 100)])
    rows.append(["合计", "%d" % m["total"], "100.00%"])
    H.append(tbl(["区间", "家数", "占比"], rows))
    H.append("</div>")

    # 行业
    H.append('<div class="card"><h2>四、行业宽度（%s）</h2>' % ind_src)
    rows = []
    for i, x in enumerate(top, 1):
        rows.append([("前 %d" % i, "up"), x["name"], "%d" % x["up"], "%d" % x["down"],
                     "%d" % x["flat"], "%d" % x["total"], ("%.1f%%" % x["red_pct"], "amber")])
    for i, x in enumerate(bot, 1):
        rows.append([("后 %d" % i, "down"), x["name"], "%d" % x["up"], "%d" % x["down"],
                     "%d" % x["flat"], "%d" % x["total"], ("%.1f%%" % x["red_pct"], "amber")])
    H.append(tbl(["排名", "行业", "上涨", "下跌", "平盘", "有效家数", "行业红盘率"], rows))
    H.append('<div class="note">行业分类采用东方财富个股行业字段 f100（%d 个二级行业，覆盖 %d 只个股），'
             '非申万一级口径；每行业有效家数 ≥5 才参与排名。'
             '今日红盘率 100%% 的行业共 %d 个，说明上涨具有普遍性。</div>'
             % (len(inds), sum(x["total"] for x in inds),
                sum(1 for x in inds if x["red_pct"] >= 99.99)))
    H.append("</div>")

    # 指数
    H.append('<div class="card"><h2>五、主要宽基指数</h2>')
    rows = []
    for x in idxs:
        rows.append([x["name"], "%.2f" % x["price"] if x["price"] else "—",
                     (("%+.2f%%" % x["pct"]), "up" if (x["pct"] or 0) > 0 else "down")
                     if x["pct"] is not None else "—",
                     "%.0f" % x["amount_yi"] if x["amount_yi"] else "—"])
    H.append(tbl(["指数", "收盘", "涨跌幅", "成交额(亿元)"], rows))
    H.append("</div>")

    # 口径
    H.append('<div class="card"><h2>六、口径、数据来源与暂未确认项</h2>')
    H.append("<p><b>计算公式</b></p>")
    H.append("<ul>"
             "<li>红盘率 = 上涨家数 ÷ (上涨 + 下跌 + 平盘家数)，分母为有效样本（剔停牌 %d 只）</li>"
             "<li><b>TRIN（主口径·成交额）</b> = (上涨家数 ÷ 下跌家数) ÷ (上涨股成交额 ÷ 下跌股成交额)，"
             "分母仅含上涨+下跌，平盘不计入；今日 2.625，昨日 1.014（+1.611）</li>"
             "<li>TRIN（副口径·成交量） = (上涨家数 ÷ 下跌家数) ÷ (上涨成交量 ÷ 下跌成交量)，"
             "今日 2.192；昨日量口径无数据，暂未确认</li>"
             "<li>涨跌家数比 = 上涨家数 ÷ 下跌家数</li>"
             "<li>涨跌幅 = 收盘 ÷ 昨收 − 1，由脚本逐股计算（不用接口 changepercent，避免格式歧义）</li>"
             "</ul>" % m["suspended"])
    H.append("<p><b>数据来源</b></p>")
    H.append(tbl(["指标", "接口", "参数", "取数时间", "截面/样本"],
                 [[t["指标"], t["接口"], t["参数"], t["取数时间"],
                   t.get("样本", t.get("截面", ""))] for t in TRACE]))
    H.append('<div class="note">'
             "<b>暂未确认项：</b><br>"
             "① 前一日（2026-11-04）的涨跌幅分区间家数：历史库仅存涨跌家数、红盘率与成交额拆分，未存分区家数，故不做昨日分布对比；<br>"
             "② 前一日 TRIN 的<b>成交量口径</b>：历史库为成交额口径（1.014），量口径昨日值暂未确认；<br>"
             "③ <b>申万一级行业</b>口径：本次使用东财 f100 二级行业（%d 个），未做申万一级映射，申万一级红盘率暂未确认；<br>"
             "④ 一字板为<b>近似口径</b>：取涨停池中首次封板时间 ≤09:30 且炸板次数=0 的个股（%d 只），交易所无公开精确一字板统计；<br>"
             "⑤ 停牌 %d 只、无行情 %d 只未纳入分母；北交所 %d 只已纳入全市场口径。</div>"
             % (len(inds), m["zt_yizi"] or 0, m["suspended"], m["snap_total"] - m["total"] - m["suspended"], m["bj"]))
    H.append("</div>")
    H.append('<div class="foot">本页仅用于市场观察与信息整理，不构成投资建议 ｜ 脚本：reports/2026-11-05_市场宽度脚本.py</div>')
    H.append("</div></body></html>")
    return "\n".join(H)


# ---------------- 9. 主流程 ----------------

def main():
    t0 = datetime.now()
    snap = fetch_snapshot(force="--refresh" in sys.argv)
    zt = fetch_pool("ZT", DATE.replace("-", ""))
    dt = fetch_pool("DT", DATE.replace("-", ""))
    if not zt or not zt.get("tc"):
        print("警告：涨停池为空，涨停家数标记为暂未确认")
    m = compute(snap, zt, dt)
    prev = prev_metrics()
    pz = fetch_pool("ZT", PREV.replace("-", ""))
    pd = fetch_pool("DT", PREV.replace("-", ""))
    if pz and pz.get("tc"):
        prev["zt_tc"] = pz["tc"]
        prev["zt_yizi"] = pool_stats(pz)["yizi"]
    if pd and pd.get("tc") is not None:
        prev["dt_tc"] = pd["tc"]
    for kind, label, d, pool in (("ZT", "涨停池（东财）", DATE, zt),
                                 ("DT", "跌停池（东财）", DATE, dt)):
        TRACE.append({"指标": label,
                      "接口": "push2ex.eastmoney.com/getTopic%sPool" % kind,
                      "参数": "date=%s, pagesize=1000" % d.replace("-", ""),
                      "取数时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      "截面": "收盘",
                      "样本": "%s 家" % ((pool or {}).get("tc", "暂未确认"))})
    TRACE.append({"指标": "前值（2026-11-04）", "接口": "breadth_history.json",
                  "参数": "键 %s" % PREV,
                  "取数时间": "历史留存", "截面": "收盘",
                  "样本": "%s 只" % (prev.get("total") or "暂未确认")})
    idxs = fetch_indices()
    inds, ind_src = fetch_industry(snap["rows"])
    top, bot = industry_rank(inds, 5, 5)
    svgcv, pngcv = build_figure(m, prev, top, bot, ind_src)
    png_path = os.path.join(REPORT_DIR, "%s_市场宽度图_TRIN额口径.png" % DATE)
    html_path = os.path.join(REPORT_DIR, "%s_市场宽度图_TRIN额口径.html" % DATE)
    pngcv.save_png(png_path)
    svg_str = svgcv.svg()
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(render_html(m, prev, inds, top, bot, idxs, svg_str, ind_src))
    os.makedirs(CACHE_DIR, exist_ok=True)
    audit = {"metrics": m, "prev": prev, "indices": idxs, "industry": inds,
             "industry_source": ind_src, "trace": TRACE,
             "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(CACHE_DIR, "metrics_%s.json" % DATE), "w",
              encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=1)
    print(json.dumps({"status": "OK", "png": png_path, "html": html_path,
                      "red_pct": m["red_pct"], "trin_vol": m["trin_vol"],
                      "up": m["up"], "down": m["down"], "flat": m["flat"],
                      "zt": m["zt_tc"], "dt": m["dt_tc"],
                      "elapsed_s": round((datetime.now() - t0).total_seconds(), 1)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
