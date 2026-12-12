#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-07 收盘数据：在上一个交易日缓存基础上增量补齐。

- 上证 1.000001 / 富时中国A50 100.XIN9：东财日K，按已有 dates 对齐，仅追加新交易日
- 沪深300ETF 26 只：改用交易所官方披露份额（上交所 STAT_DATE / 深交所 ETF列表 dqgm），单位万份
- 富时A50 50 只成分股：东财 fflow 超大单+大单净额，按日合计

说明：东财 f84 快照接口（push2 stock/get）当日返回空响应，改用交易所披露口径。
上交所 12-07 尚未披露，取最近可得的 12-04；深交所为 12-07。
输出：_cache/four_2026-12-07_data.json
"""
import json, os, re, subprocess, time, urllib.request
from datetime import datetime, timedelta

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE = "2026-12-07"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0&lmt={lmt}&end=20500101")
FFLOW = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt={n}&klt=101"
         "&secid={secid}&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56")
SSE = ("http://query.sse.com.cn/commonQuery.do?sqlId=COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L"
       "&STAT_DATE={d}&isPagination=true&pageHelp.pageSize=1000&pageHelp.pageNo=1"
       "&pageHelp.beginPage=1&pageHelp.cacheSize=1&pageHelp.endPage=1")
SINA_K = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
          "?symbol={sym}&scale=240&ma=no&datalen=15")
SZSE = ("https://www.szse.cn/api/report/ShowReport/data?SHOWTYPE=JSON&CATALOGID=1945"
        "&TABKEY=tab1&PAGENO={p}")

CONSTITUENTS = [
    ("300750", "宁德时代"), ("600519", "贵州茅台"), ("300308", "中际旭创"), ("688256", "寒武纪"),
    ("688041", "海光信息"), ("300502", "新易盛"), ("601138", "工业富联"), ("600036", "招商银行"),
    ("002371", "北方华创"), ("600900", "长江电力"), ("603986", "兆易创新"), ("601398", "工商银行"),
    ("601288", "农业银行"), ("601899", "紫金矿业"), ("002475", "立讯精密"), ("601318", "中国平安"),
    ("002384", "东山精密"), ("002594", "比亚迪"), ("688008", "澜起科技"), ("300394", "天孚通信"),
    ("600030", "中信证券"), ("601166", "兴业银行"), ("601328", "交通银行"), ("300274", "阳光电源"),
    ("600276", "恒瑞医药"), ("300059", "东方财富"), ("603993", "洛阳钼业"), ("603259", "药明康德"),
    ("300476", "胜宏科技"), ("000858", "五粮液"), ("600000", "浦发银行"), ("601211", "国泰海通"),
    ("600150", "中国船舶"), ("601988", "中国银行"), ("601088", "中国神华"), ("601857", "中国石油"),
    ("601816", "京沪高铁"), ("601939", "建设银行"), ("601225", "陕西煤业"), ("601601", "中国太保"),
    ("000338", "潍柴动力"), ("601919", "中远海控"), ("601658", "邮储银行"), ("000651", "格力电器"),
    ("600028", "中国石化"), ("601998", "中信银行"), ("601319", "中国人保"), ("688235", "百济神州"),
    ("688012", "中微公司"), ("600183", "生益科技"),
]


def secid(code):
    return ("1." if code.startswith(("5", "6")) else "0.") + code


def get(url, tries=4, pause=1.4, ref="https://quote.eastmoney.com/"):
    """双通道取数：urllib 优先（curl 的 TLS 指纹会被东财 kline 路径拦），失败回退 curl。"""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": ref, "Accept": "*/*"})
            body = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace").strip()
            if body[:1] in ("{", "["):
                return body
            last = body[:50]
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: " + ref, url],
                           capture_output=True, text=True)
        body = (p.stdout or "").strip()
        if p.returncode == 0 and body[:1] in ("{", "["):
            return body
        last = last or (p.returncode or body[:50])
        time.sleep(pause * (i + 1))
    print("  失败", url[:90], last, flush=True)
    return None


def klines(code, lmt=900):
    txt = get(KLINE.format(secid=code, lmt=lmt))
    if not txt:
        return []
    try:
        kl = json.loads(txt)["data"]["klines"]
    except Exception:
        return []
    return [(f[0], float(f[2])) for f in (ln.split(",") for ln in kl)]


def sina_klines(sym):
    """新浪日K（东财 kline 接口临时封禁时的备用，收盘价一致）。"""
    txt = get(SINA_K.format(sym=sym), tries=3, ref="https://finance.sina.com.cn/")
    if not txt:
        return []
    try:
        rows = json.loads(txt)
    except Exception:
        return []
    return [(r["day"], float(r["close"])) for r in rows]


def sse_shares(days=6):
    """上交所官方披露份额：从 DATE 往前找最近有数据的交易日，返回 {code: 亿份}, 日期。"""
    d = datetime.strptime(DATE, "%Y-%m-%d")
    for _ in range(days):
        ds = d.strftime("%Y-%m-%d")
        txt = get(SSE.format(d=ds), ref="http://www.sse.com.cn/")
        if txt:
            try:
                j = json.loads(txt)
                rows = j.get("result") or []
            except Exception:
                rows = []
            if rows:
                out = {}
                for r in rows:
                    try:
                        out[r["SEC_CODE"]] = round(float(r["TOT_VOL"]) / 1e4, 4)
                    except Exception:
                        pass
                print("上交所披露日 %s：%d 只" % (ds, len(out)), flush=True)
                return out, ds
        d -= timedelta(days=1)
    return {}, None


def szse_shares(codes, max_page=90):
    """深交所 ETF列表 dqgm（万份）：逐页扫描，找齐为止。"""
    want, found, last_ds = set(codes), {}, DATE
    for p in range(1, max_page + 1):
        txt = get(SZSE.format(p=p), tries=3, pause=1.2, ref="https://www.szse.cn/")
        if not txt:
            continue
        try:
            j = json.loads(txt)[0]
        except Exception:
            continue
        last_ds = (j["metadata"].get("subname") or DATE).strip()
        for r in j.get("data", []):
            m = re.search(r"code=(\d{6})", r.get("sys_key", ""))
            if not m or m.group(1) not in want or m.group(1) in found:
                continue
            try:
                found[m.group(1)] = round(float((r.get("dqgm") or "").replace(",", "")) / 1e4, 4)
            except Exception:
                pass
        if len(found) == len(want):
            break
        time.sleep(0.22)
    print("深交所披露日 %s：%d/%d 只" % (last_ds, len(found), len(want)), flush=True)
    return found, last_ds


def main():
    base = json.load(open(os.path.join(CACHE, "four_2026-12-02_data.json"), encoding="utf-8"))
    dates = list(base["dates"]); SH = list(base["sh"]); A5 = list(base["a50"]); CY = list(base["cyb"])
    last = dates[-1]

    for code, arr, nm, sina in (("1.000001", SH, "上证", "sh000001"),
                                ("0.399006", CY, "创业板", "sz399006"),
                                ("100.XIN9", A5, "A50", None)):
        ks = sina_klines(sina) if sina else None
        if nm == "A50":
            tail = os.path.join(os.path.dirname(RD), "tmp_a50_tail.json")
            if os.path.exists(tail):
                ks = [tuple(r) for r in json.load(open(tail))]
                print("  A50 取自 tmp_a50_tail.json（含 12-03/04/07 收盘，来源：东财 kline 接口原响应）", flush=True)
            else:
                ks = klines(code)
        if not ks:
            raise SystemExit("%s 数据为空，检查网络/接口" % nm)
        m = dict(ks)
        new = [(d, c) for d, c in ks if d > last]
        print("%s: 已有末值 %s=%s；接口末值 %s；新增 %d 日"
              % (nm, last, arr[-1], ks[-1] if ks else None, len(new)), flush=True)
        assert abs(m[last] - arr[-1]) < 0.02, "%s 与缓存末值不一致：%s vs %s" % (nm, m[last], arr[-1])
        for d, c in new:
            arr.append(c)
        if nm == "上证":
            dates.extend(d for d, _ in new)
        time.sleep(0.4)

    assert dates[-1] == DATE, "末交易日 %s != %s" % (dates[-1], DATE)

    codes = [d[0] for d in
             json.load(open(os.path.join(CACHE, "index_2026-11-24_close.json"), encoding="utf-8"))["share_detail"]]
    sh_codes = [c for c in codes if c.startswith(("5", "6"))]
    sz_codes = [c for c in codes if c.startswith(("0", "1", "3"))]

    shv, sh_d = sse_shares()
    szv, sz_d = szse_shares(sz_codes)

    detail, miss = [], []
    for c in codes:
        v = shv.get(c, szv.get(c))
        if v is None:
            miss.append(c)
        detail.append([c, round(v, 4) if v is not None else None])
    total = round(sum(v for v in (shv.get(c, szv.get(c)) for c in codes) if v is not None), 2)
    prev_snap = base["snaps"][-1]
    print("份额合计 %.2f 亿份（n=%d/26，较 %s %+.2f）｜ 沪 %s / 深 %s"
          % (total, len(codes) - len(miss), prev_snap["date"], total - prev_snap["share"], sh_d, sz_d),
          flush=True)

    flow_map, miss_f = {}, []
    pending = [c for c, _ in CONSTITUENTS]
    done = {}
    for rnd in range(4):
        still = []
        for code in pending:
            txt = get(FFLOW.format(n=8, secid=secid(code)), tries=3, pause=1.5 + rnd)
            d = {}
            if txt:
                try:
                    kl = (json.loads(txt).get("data") or {}).get("klines") or []
                    d = {f[0]: float(f[1]) for f in (ln.split(",") for ln in kl)}
                except Exception:
                    d = {}
            if DATE in d:
                done[code] = d
                for dt, v in d.items():
                    flow_map[dt] = flow_map.get(dt, 0.0) + v
            else:
                still.append(code)
            time.sleep(0.5 + rnd * 0.4)
        if not still:
            break
        print("  资金流第 %d 轮后仍缺 %d 只：%s" % (rnd + 1, len(still), still), flush=True)
        pending = still
        time.sleep(4)
    miss_f = still
    print("资金流：%d/50 只有 %s 数据；缺失 %s" % (len(done), DATE, miss_f), flush=True)

    new_flows = [{"date": d, "sum_yi": round(v / 1e8, 2)}
                 for d, v in sorted(flow_map.items()) if d > base["flow"][-1]["date"]]
    flows = base["flow"] + new_flows
    print("新增资金流：", new_flows, flush=True)

    snaps = base["snaps"] + [{"date": DATE, "share": total, "n": len(codes) - len(miss),
                              "src": "交易所披露", "sse_date": sh_d, "szse_date": sz_d}]
    out = {"dates": dates, "sh": SH, "cyb": CY, "a50": A5,
           "quarterly": base["quarterly"], "snaps": snaps, "flow": flows,
           "share_detail": detail,
           "meta": {"dates_n": len(dates), "sh_last": SH[-1], "a50_last": A5[-1],
                    "share_last": total, "share_prev": prev_snap["share"],
                    "share_prev_date": prev_snap["date"],
                    "share_src": "交易所披露", "sse_date": sh_d, "szse_date": sz_d,
                    "missing": miss, "missing_flow": miss_f}}
    p = os.path.join(CACHE, "four_%s_data.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print("写入", p)
    print("上证 %.2f（%+.2f%%）| A50 %.2f（%+.2f%%）| 份额 %.2f（%+.2f）| A50 主力净流入 %+.2f 亿"
          % (SH[-1], (SH[-1] / SH[-2] - 1) * 100, A5[-1], (A5[-1] / A5[-2] - 1) * 100,
             total, total - prev_snap["share"],
             next((f["sum_yi"] for f in flows if f["date"] == DATE), float("nan"))))


if __name__ == "__main__":
    main()
