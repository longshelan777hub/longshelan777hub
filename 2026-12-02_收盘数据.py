#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-02 收盘数据：在上一个交易日缓存基础上增量补齐。

- 上证 1.000001 / 富时中国A50 100.XIN9：东财日K，按已有 dates 对齐，仅追加新交易日
- 沪深300ETF 26 只：f84 份额快照（东财 quote），与上一快照逐只比对，全等则判定未更新
- 富时A50 50 只成分股：东财 fflow 超大单+大单净额，按日合计

输出：_cache/four_2026-12-02_data.json
"""
import json, os, subprocess, time
from datetime import datetime

RD = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RD, "_cache")
DATE, PREV = "2026-12-02", "2026-11-27"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0"
KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57&klt=101&fqt=0&lmt={lmt}&end=20500101")
QUOTE = "https://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f57,f58,f84,f86"
FFLOW = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt={n}&klt=101"
         "&secid={secid}&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56")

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


def get(url, tries=4, pause=1.4):
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-4", "-s", "--max-time", "20", "-A", UA,
                            "-H", "Referer: https://quote.eastmoney.com/", url],
                           capture_output=True, text=True)
        body = (p.stdout or "").strip()
        if p.returncode == 0 and body.startswith("{"):
            return body
        last = p.returncode or body[:50]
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


def main():
    base = json.load(open(os.path.join(CACHE, "five_2026-11-27_data.json"), encoding="utf-8"))
    dates = list(base["dates"]); SH = list(base["sh"]); A5 = list(base["a50"]); CY = list(base["cyb"])
    last = dates[-1]

    for code, arr, nm in (("1.000001", SH, "上证"), ("0.399006", CY, "创业板"),
                          ("100.XIN9", A5, "A50")):
        ks = klines(code)
        m = dict(ks)
        new = [(d, c) for d, c in ks if d > last]
        print("%s: 已有末值 %s=%s；接口末值 %s；新增 %d 日"
              % (nm, last, arr[-1], ks[-1] if ks else None, len(new)), flush=True)
        assert abs(m[last] - arr[-1]) < 0.02, "%s 与缓存末值不一致：%s vs %s" % (nm, m[last], arr[-1])
        for d, c in new:
            arr.append(c)
        if nm == "上证":
            dates.extend(d for d, _ in new)
        time.sleep(0.5)

    assert dates[-1] == DATE, "末交易日 %s != %s" % (dates[-1], DATE)

    # 份额快照（东财限流时放慢分轮重试）
    codes = [[d[0], d[1], d[2]] for d in
             json.load(open(os.path.join(CACHE, "index_2026-11-24_close.json"), encoding="utf-8"))["share_detail"]]
    shares = {}
    pending = [c for c, _, _ in codes]
    for rnd in range(4):
        still = []
        for code in pending:
            txt = get(QUOTE.format(secid=secid(code)), tries=3, pause=1.5 + rnd)
            val = None
            if txt:
                try:
                    val = (json.loads(txt)["data"].get("f84") or 0) / 1e8
                except Exception:
                    val = None
            if val:
                shares[code] = round(val, 2)
            else:
                still.append(code)
            time.sleep(0.6 + rnd * 0.4)
        if not still:
            break
        print("  份额第 %d 轮后仍缺 %d 只：%s" % (rnd + 1, len(still), still), flush=True)
        pending = still
        time.sleep(4)
    detail = [[code, name, shares.get(code)] for code, name, _ in codes]
    ok = len(shares)
    total = round(sum(shares.values()), 2)
    prev_snap = base["snaps"][-1]
    unchanged = (abs(total - prev_snap["share"]) < 0.005)
    print("份额合计 %.2f 亿份（n=%d/26，较 %s %+.2f）"
          % (total, ok, prev_snap["date"], total - prev_snap["share"]), flush=True)
    if unchanged and ok == prev_snap.get("n", 26):
        print("  [警告] 份额与上一快照完全一致，可能 f84 尚未更新", flush=True)

    # A50 成分股资金流：取最近 8 日
    flow_map, miss, n_ok = {}, [], 0
    done = {}
    pending = [c for c, _ in CONSTITUENTS]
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
    n_ok = len(done)
    miss = pending
    print("资金流：%d/50 只有 %s 数据；缺失 %s" % (n_ok, DATE, miss), flush=True)

    new_flows = [{"date": d, "sum_yi": round(v / 1e8, 2)}
                 for d, v in sorted(flow_map.items()) if d > base["flow"][-1]["date"]]
    flows = base["flow"] + new_flows
    print("新增资金流：", new_flows, flush=True)

    snaps = base["snaps"] + [{"date": DATE, "share": total, "n": ok, "src": "f84快照"}]
    q = base["quarterly"]
    out = {"dates": dates, "sh": SH, "cyb": CY, "a50": A5,
           "quarterly": q, "snaps": snaps, "flow": flows,
           "meta": {"dates_n": len(dates), "sh_last": SH[-1], "a50_last": A5[-1],
                    "share_last": total, "share_prev": prev_snap["share"],
                    "share_prev_date": prev_snap["date"], "missing": miss}}
    p = os.path.join(CACHE, "four_%s_data.json" % DATE)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print("写入", p)
    print("上证 %.2f（%+.2f%%）| A50 %.2f（%+.2f%%）| 份额 %.2f（%+.2f）| A50 主力净流入 %+.2f 亿"
          % (SH[-1], (SH[-1] / SH[-2] - 1) * 100, A5[-1], (A5[-1] / A5[-2] - 1) * 100,
             total, total - prev_snap["share"],
             next((f["sum_yi"] for f in flows if f["date"] == DATE), float("nan"))))


if __name__ == "__main__":
    main()
