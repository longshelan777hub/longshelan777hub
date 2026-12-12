#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-16：富时中国A50 指数日线（东财 100.XIN9）+ 50 只成分股主力净流入日频合计。

成分股 = 富时A50ETF汇安(512150) 2026 中报全部持仓 50 只（与嘉实 512550 中报交叉一致），
        并按 2026-09 指数审议结果修正：+688012 中微公司 +600183 生益科技
        -002714 牧原股份 -600309 万华化学。
主力净流入 = 东方财富「超大单 + 大单」净额（元），按日对 50 只求和。

输出：_cache/a50_flow_2026-11-16.json
"""

import json
import os
import time
import urllib.request
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"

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


def get(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Referer": "https://quote.eastmoney.com/"})
            return urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(2.0 * (i + 1))
    print("  失败", url[:100], last)
    return None


def index_klines():
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=100.XIN9"
         "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
         "&klt=101&fqt=0&end=20500101&lmt=900")
    d = json.loads(get(u))["data"]
    out = []
    for ln in d["klines"]:
        f = ln.split(",")
        out.append({"date": f[0], "close": float(f[2])})
    return d["name"], out


def flow(code):
    u = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=600&klt=101"
         "&secid=%s&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56" % secid(code))
    txt = get(u)
    if not txt:
        return {}
    try:
        dd = json.loads(txt).get("data")
    except Exception:
        return {}
    if not dd:
        return {}
    return {f[0]: float(f[1]) for f in (ln.split(",") for ln in dd["klines"])}


def etf_shares(code):
    """ETF 总份额（亿份）：东财 f84，与 26 只沪深300ETF 份额同一字段。"""
    u = ("https://push2.eastmoney.com/api/qt/stock/get?secid=%s&fields=f57,f58,f84" % secid(code))
    txt = get(u)
    if not txt:
        return None
    try:
        v = (json.loads(txt)["data"].get("f84") or 0) / 1e8
    except Exception:
        return None
    return round(v, 4) if v else None


def main():
    name, idx = index_klines()
    idx = [r for r in idx if r["date"] >= "2024-07-01"]
    print(name, "指数", len(idx), idx[0], idx[-1])

    flows, detail = {}, []
    for code, nm in CONSTITUENTS:
        m = flow(code)
        detail.append({"code": code, "name": nm, "days": len(m),
                       "today_yi": round(m.get("2026-11-16", 0.0) / 1e8, 2) if m else None})
        for d, v in m.items():
            flows.setdefault(d, []).append(v)
        time.sleep(0.9)

    rows = []
    for d in sorted(flows):
        vals = flows[d]
        rows.append({"date": d, "sum_yi": round(sum(vals) / 1e8, 2), "n": len(vals)})
    print("资金流区间", rows[0], rows[-1], "天数", len(rows))

    etf = {}
    for code, nm in (("512550", "富时A50ETF嘉实"), ("512150", "富时A50ETF汇安")):
        m = flow(code)
        etf[code] = {"name": nm, "today_yi": round(m.get("2026-11-16", 0.0) / 1e8, 2) if m else None,
                     "days": len(m), "shares": etf_shares(code)}
        time.sleep(0.9)

    out = {"snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "index_name": name, "index": idx,
           "flow": rows,
           "flow_source": "东方财富 push2his fflow/daykline（超大单+大单净额），个股按日汇总",
           "constituents": detail, "etf_flow": etf}
    p = os.path.join(CACHE, "a50_flow_2026-11-16.json")
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(p)
    print("today flow", rows[-1])
    print("etf", etf)
    top = sorted(detail, key=lambda x: -(x["today_yi"] or 0))[:5]
    bot = sorted(detail, key=lambda x: (x["today_yi"] or 0))[:5]
    print("top+", top)
    print("top-", bot)


if __name__ == "__main__":
    main()
