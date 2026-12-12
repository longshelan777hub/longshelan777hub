#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-11-26 银行股条件分析：指标计算 + 三张图。

依赖 reports/_cache/ 下已抓取的原始数据（东财日K、中证PE、蛋卷估值、国债收益率、分红明细）。
输出：reports/_cache/bank_analysis_metrics.json、bank_series.json、三张 PNG。

注意：本文件由 /tmp 下同源脚本执行后归档，未从工作区直接运行。
"""

# ================= 第一部分：指标计算 =================

# -*- coding: utf-8 -*-
"""银行股 2021-09-30 ~ 2026-11-25 条件分析：取数校验、指标计算、落盘 metrics。"""
import json, os, bisect, datetime, math
RD = "/Users/longshelan/Desktop/我的文件/每日大盘/reports/_cache"
J = lambda f: json.load(open(os.path.join(RD,f), encoding="utf-8"))
def em_kl(f):
    k=J(f)["data"]["klines"]; return [(x.split(",")[0], float(x.split(",")[2])) for x in k]
START, END = "2021-09-30", "2026-11-25"
def ann(cum,d0,d1):
    n=(datetime.date.fromisoformat(d1)-datetime.date.fromisoformat(d0)).days
    return (1+cum)**(365.0/n)-1
def mdd(s,d0):
    ds=[d for d in s if d>=d0]; pk=s[ds[0]]; pd_=ds[0]; w=0; info=None
    for d in ds:
        if s[d]>pk: pk=s[d]; pd_=d
        if s[d]/pk-1<w: w=s[d]/pk-1; info=(pd_,d)
    return w,info

bank=dict(em_kl("bank_bank399986_daily.json")); hs=dict(em_kl("bank_hs300_daily.json")); sh=dict(em_kl("bank_shcomp_daily.json"))
out={"index":{},"excess":{},"valuation":{},"dividend":{},"stock":{},"meta":{}}
for nm,s in [("中证银行399986",bank),("沪深300",hs),("上证指数",sh)]:
    c=s[END]/s[START]-1; w,info=mdd(s,START)
    out["index"][nm]={"start_close":s[START],"end_close":s[END],"cum":c,"ann":ann(c,START,END),"mdd":w,
                      "mdd_peak":info[0],"mdd_trough":info[1],
                      "days":(datetime.date.fromisoformat(END)-datetime.date.fromisoformat(START)).days}
b,h,s0=out["index"]["中证银行399986"],out["index"]["沪深300"],out["index"]["上证指数"]
out["excess"]={"vs_hs300_cum":b["cum"]-h["cum"],"vs_hs300_ann":b["ann"]-h["ann"],
               "vs_sh_cum":b["cum"]-s0["cum"],"vs_sh_ann":b["ann"]-s0["ann"]}

BANKS=[("601398","icbc","工商银行","大行"),("601939","ccb","建设银行","大行"),("601288","abc","农业银行","大行"),
       ("601988","boc","中国银行","大行"),("601328","bocom","交通银行","大行"),("601658","psbc","邮储银行","大行"),
       ("600036","cmb","招商银行","股份行"),("601166","ib","兴业银行","股份行"),("600000","spdb","浦发银行","股份行"),
       ("600016","cmbc","民生银行","股份行"),("601998","citic","中信银行","股份行"),("601818","ceb","光大银行","股份行"),
       ("002142","nbcb","宁波银行","城商行"),("600919","jscb","江苏银行","城商行"),("601838","cdb","成都银行","城商行"),
       ("600926","hzb","杭州银行","城商行"),("601009","njcb","南京银行","城商行"),("601229","bosc","上海银行","城商行")]
board={x["f12"]:x for x in J("bank_board_list.json")["data"]["diff"]}
unadj={k:dict(em_kl("bank_stk_%s.json"%k)) for _,k,_,_ in BANKS}
qfq={k:dict(em_kl("bank_qfq_%s.json"%k)) for _,k,_,_ in BANKS}
shares={c:(board[c]["f20"]/unadj[k][END]) for c,k,_,_ in BANKS}
mcov=sum(board[c]["f20"] for c,_,_,_ in BANKS)/sum(x["f20"] for x in board.values())

# 分红 + BVPS
divs={}; bvps={}
for c,k,_,_ in BANKS:
    rows=J("div_%s.json"%c)["result"]["data"] or []
    a={}; bv={}
    for r in rows:
        if r.get("ASSIGN_PROGRESS")!="实施分配": continue
        rep=(r.get("REPORT_DATE") or "")[:10]; ex=(r.get("EX_DIVIDEND_DATE") or "")[:10]
        if not rep or not ex: continue
        if r.get("PRETAX_BONUS_RMB") is not None:
            a.setdefault(rep[:4],[0.0,ex,""]); a[rep[:4]][0]+=float(r["PRETAX_BONUS_RMB"])/10.0
            if rep.endswith("-12-31"):
                if ex>a[rep[:4]][2]: a[rep[:4]][2]=ex
        if r.get("BVPS"):
            bv[rep]=float(r["BVPS"])
    divs[k]=sorted([(int(y),v[0],v[2]) for y,v in a.items()])   # 只有年报派息的财年才有 last_annual_ex
    bvps[k]=sorted([(d,v) for d,v in bv.items()])

def dps_fy(k,d):
    best=0.0
    for y,v,last in divs[k]:
        if last and last<=d: best=v
    return best
def bvps_at(k,d):
    xs=bvps[k]
    if not xs: return None
    ds=[x[0] for x in xs]; i=bisect.bisect_right(ds,d)-1
    return xs[max(i,0)][1] if i>=0 else xs[0][1]

dates=sorted(set().union(*[set(unadj[k]) for _,k,_,_ in BANKS])); dates=[d for d in dates if START<=d<=END]
Y={}; PB={}
for d in dates:
    num=den=0.0; bn=bd=0.0
    for c,k,_,_ in BANKS:
        if d not in unadj[k]: continue
        px=unadj[k][d]; sh=shares[c]; m=px*sh
        num+=dps_fy(k,d)*sh; den+=m
        bv=bvps_at(k,d)
        if bv: bn+=bv*sh; bd+=m
    Y[d]=num/den; PB[d]=bd/bn if bn else None

rows=[]
for f in ["bond_yield.json","bond_yield_p2.json","bond_yield_p3.json"]: rows+=J(f)["result"]["data"]
T={r["SOLAR_DATE"][:10]:r["EMM00166466"] for r in rows if r["EMM00166466"] is not None}
sp=[(d,Y[d]*100-T[d]) for d in dates if d in T]
def pct(a,d0,v):
    xs=[x for d,x in a if d>=d0]; return (sum(1 for x in xs if x<=v)/len(xs), len(xs))

# 蛋卷 PB/PE/ROE（周频，交叉校验）
def dj(f,key,vk):
    return [(datetime.datetime.utcfromtimestamp(x["ts"]/1000).strftime("%Y-%m-%d"), float(x[vk])) for x in J(f)["data"][key]]
pe_dj=dj("dj_pe.json","index_eva_pe_growths","pe"); pb_dj=dj("dj_pb.json","index_eva_pb_growths","pb"); roe_dj=dj("dj_roe.json","index_eva_roe_growths","roe")
def at(a,d):
    ds=[x[0] for x in a]; return a[bisect.bisect_right(ds,d)-1]
csi={r["tradeDate"]:r["peg"] for r in J("csi_pe.json")["data"]}

price_r=bank[END]/bank[START]
tr=1.0
for i in range(1,len(dates)): tr*=(1+Y[dates[i-1]]/252.0)
TR=price_r*tr
pb0d,pbnd=at(pb_dj,START),pb_dj[-1]
bv=sum(bvps_at(k,END)*shares[c] for c,k,_,_ in BANKS)/sum(bvps_at(k,START)*shares[c] for c,k,_,_ in BANKS)
pe_c0,pe_cn=csi["20210930"],csi["20261125"]; pechg=pe_cn/pe_c0
BVchg=bv-1; PBchg=PB[END]/PB[START]-1
out["valuation"]={
 "pb_bottomup":{"start":PB[START],"end":PB[END],"chg":PBchg,"pct_since_2021":pct([(d,v) for d,v in PB.items() if v],START,PB[END])[0]},
 "pb_danjuan":{"start":pb0d[1],"end":pbnd[1],"chg":pbnd[1]/pb0d[1]-1,"pct_2021":pct(pb_dj,START,pbnd[1])[0],"pct_2016":pct(pb_dj,"2016-01-01",pbnd[1])[0]},
 "pe_csi":{"start":pe_c0,"end":pe_cn,"chg":pechg-1},
 "pe_danjuan":{"start":at(pe_dj,START)[1],"end":pe_dj[-1][1],"chg":pe_dj[-1][1]/at(pe_dj,START)[1]-1,
               "pct_2016":pct(pe_dj,"2016-01-01",pe_dj[-1][1])[0]},
 "roe_danjuan":{"start":at(roe_dj,START)[1],"end":roe_dj[-1][1],"chg":roe_dj[-1][1]/at(roe_dj,START)[1]-1},
 "bvps_index":{"start":1.0,"end":bv,"chg":BVchg},
 "decomp":{"price_ret":price_r-1,"div_factor":tr,"total_ret":TR-1,"total_ret_ann":ann(TR-1,START,END),
           "pb_contrib":PBchg,"bvps_contrib":BVchg,"pe_contrib":pechg-1,"eps_contrib":TR/pechg-1,
           "log_share_pb":math.log(1+PBchg)/math.log(TR),"log_share_bvps":math.log(1+BVchg)/math.log(TR),
           "resid":math.log(TR)-math.log(1+PBchg)-math.log(1+BVchg)}}
yx=[(d,Y[d]) for d in dates]
out["dividend"]={"yield_start":Y[START],"yield_now":Y[END],"yield_max":max(Y.values()),"yield_min":min(Y.values()),
 "yield_pct_2021":pct(yx,START,Y[END]),"coverage_mcap":mcov,
 "teny_start":T[START],"teny_now":T[END],"teny_chg_bp":(T[END]-T[START])*100,
 "teny_max":max(T.values()),"teny_min":min(T.values()),
 "spread_start":sp[0][1],"spread_now":sp[-1][1],"spread_mean":sum(x[1] for x in sp)/len(sp),
 "spread_min":min(x[1] for x in sp),"spread_max":max(x[1] for x in sp),
 "spread_min_date":min(sp,key=lambda x:x[1])[0],"spread_max_date":max(sp,key=lambda x:x[1])[0],"n_obs":len(sp)}

stk=[]
for c,k,name,grp in BANKS:
    stk.append({"code":c,"name":name,"group":grp,"ret":qfq[k][END]/qfq[k][START]-1,"ret_price":unadj[k][END]/unadj[k][START]-1,
                "pb":board[c]["f23"],"pe":board[c]["f9"],"mcap":board[c]["f20"],
                "yield":dps_fy(k,END)/unadj[k][END]})
stk.sort(key=lambda x:-x["ret"])
out["stock"]={"list":stk}
for g in ["大行","股份行","城商行"]:
    xs=[x for x in stk if x["group"]==g]
    out["stock"][g]={"n":len(xs),"mean_ret":sum(x["ret"] for x in xs)/len(xs),
                     "mean_pb":sum(x["pb"] for x in xs)/len(xs),"mean_yield":sum(x["yield"] for x in xs)/len(xs)}
out["meta"]={"start":START,"end":END,"mcap_coverage":mcov,"n_banks":len(BANKS),
             "yield_samples":len(dates),"pb_start_date":START,"note":"PB/BVPS 为18家银行整体法（Σ总市值/Σ归母净资产），覆盖中证银行指数成分总市值 %.1f%%"%(mcov*100)}
json.dump(out,open(os.path.join(RD,"bank_analysis_metrics.json"),"w"),ensure_ascii=False,indent=1)
json.dump({"dates":dates,"yield":[Y[d] for d in dates],"teny":[T.get(d) for d in dates],
           "pb":[PB[d] for d in dates],
           "csi_pe":[[r["tradeDate"],r["peg"]] for r in J("csi_pe.json")["data"]]},
          open(os.path.join(RD,"bank_series.json"),"w"))

d=out["dividend"]; p=out["valuation"]
print("底稿PB %.3f→%.3f (%+.2f%%) 自2021分位%.1f%%"%(p["pb_bottomup"]["start"],p["pb_bottomup"]["end"],p["pb_bottomup"]["chg"]*100,p["pb_bottomup"]["pct_since_2021"]*100))
print("BVPS(18家) %+.2f%% | 价格%+.2f%% 分红因子%.4f 总回报%+.2f%% 年化%.2f%%"%(p["bvps_index"]["chg"]*100,p["decomp"]["price_ret"]*100,tr,p["decomp"]["total_ret"]*100,p["decomp"]["total_ret_ann"]*100))
print("分解 PB %+.2f%%(%.0f%%) BVPS %+.2f%%(%.0f%%) 残差%.4f"%(p["decomp"]["pb_contrib"]*100,p["decomp"]["log_share_pb"]*100,p["decomp"]["bvps_contrib"]*100,p["decomp"]["log_share_bvps"]*100,p["decomp"]["resid"]))
print("PE中证 %.2f→%.2f(%+.1f%%) EPS隐含%+.1f%% | ROE %.2f%%→%.2f%%"%(p["pe_csi"]["start"],p["pe_csi"]["end"],p["pe_csi"]["chg"]*100,p["decomp"]["eps_contrib"]*100,p["roe_danjuan"]["start"]*100,p["roe_danjuan"]["end"]*100))
print("蛋卷PB %.4f→%.4f(%+.1f%%) 分位2016 %.0f%%"%(p["pb_danjuan"]["start"],p["pb_danjuan"]["end"],p["pb_danjuan"]["chg"]*100,p["pb_danjuan"]["pct_2016"]*100))
print("股息率 %.2f%%→%.2f%% 分位%.1f%% (n=%d) 覆盖%.1f%%"%(d["yield_start"]*100,d["yield_now"]*100,d["yield_pct_2021"][0]*100,d["yield_pct_2021"][1],d["coverage_mcap"]*100))
print("10Y %.2f%%→%.2f%% 利差 %.2f→%.2fpp 均值%.2f 区间[%.2f,%.2f] 极值日 %s/%s"%(d["teny_start"],d["teny_now"],d["spread_start"],d["spread_now"],d["spread_mean"],d["spread_min"],d["spread_max"],d["spread_min_date"],d["spread_max_date"]))
for g in ["大行","股份行","城商行"]:
    x=out["stock"][g]; print(g,"均值涨幅%.1f%% 均值PB%.2f 均值股息率%.2f%%"%(x["mean_ret"]*100,x["mean_pb"],x["mean_yield"]*100))
print("个股:",[(x["name"],round(x["ret"]*100,1),x["pb"],round(x["yield"]*100,2)) for x in stk])


# ================= 第二部分：绘图 =================

# -*- coding: utf-8 -*-
import json, os, importlib.util, datetime, math
BASE="/Users/longshelan/Desktop/我的文件/每日大盘"; RD=os.path.join(BASE,"reports"); CD=os.path.join(RD,"_cache")
spec=importlib.util.spec_from_file_location("bw",os.path.join(RD,"2026-11-05_市场宽度脚本.py"))
bw=importlib.util.module_from_spec(spec); spec.loader.exec_module(bw); Cv=bw.Cv
J=lambda f: json.load(open(os.path.join(CD,f),encoding="utf-8"))
def em_kl(f):
    k=J(f)["data"]["klines"]; return [(x.split(",")[0],float(x.split(",")[2])) for x in k]
M=J("bank_analysis_metrics.json"); S=J("bank_series.json")
START,END="2021-09-30","2026-11-25"
bank=dict(em_kl("bank_bank399986_daily.json")); hs=dict(em_kl("bank_hs300_daily.json")); sh=dict(em_kl("bank_shcomp_daily.json"))
dates=sorted([d for d in bank if START<=d<=END])
UP=(208,52,44); DN=(27,167,132); INK=(34,34,34); MUT=(122,122,122); GRID=(238,238,238)
BLUE=(43,108,176); AMB=(217,138,36); PUR=(120,84,164); SHADE=(246,232,229)
def dashline(cv,x1,y1,x2,y2,color,sw=1.0,seg=8,gap=6):
    L=math.hypot(x2-x1,y2-y1)
    if L<=0: return
    ux,uy=(x2-x1)/L,(y2-y1)/L; t=0.0
    while t<L:
        t2=min(t+seg,L); cv.line(x1+ux*t,y1+uy*t,x1+ux*t2,y1+uy*t2,color,sw); t+=seg+gap
def xmap(ds,x0,x1):
    n=len(ds)-1; idx={d:i for i,d in enumerate(ds)}
    return (lambda d: x0+(x1-x0)*idx[d]/n), idx

def fig1():
    W,H=1900,980; x0,x1,y0,y1=110,1760,150,840
    cv=Cv(W,H,mode="png")
    cv.text(110,26,"银行股这轮行情：指数相对走势（2021-09-30 = 100，价格指数，不含分红）",22,INK,bold=True)
    cv.text(110,58,"数据：东方财富日K（399986 中证银行 / 000300 沪深300 / 000001 上证），2021-09-30 ~ 2026-11-25 收盘",11,MUT)
    X,_=xmap(dates,x0,x1)
    def norm(s): base=s[START]; return [s[d]/base*100 for d in dates]
    nb,nh,ns=norm(bank),norm(hs),norm(sh)
    allv=nb+nh+ns; lo=min(allv)-6; hi=max(allv)+8
    def Y(v): return y1-(v-lo)/(hi-lo)*(y1-y0)
    cv.rect(x0,y0,x1-x0,y1-y0,fill=None,stroke=(226,226,226))
    t=60
    while t<=hi:
        cv.line(x0,Y(t),x1,Y(t),GRID,1); cv.text(x0-10,Y(t)-4,"%d"%t,9,MUT,ha="right"); t+=20
    a,bd="2022-02-11","2022-10-31"
    cv.rect(X(a),y0,X(bd)-X(a),y1-y0,fill=SHADE,r=0)
    cv.text((X(a)+X(bd))/2,y0+6,"唯一一次趋势中断：-26.8%（2022-02-11→2022-10-31）",9.5,(176,62,52),ha="middle")
    for s,c,lw in [(nb,UP,2.6),(nh,BLUE,2.0),(ns,(130,130,130),1.6)]:
        cv.poly([(X(d),Y(v)) for d,v in zip(dates,s)],c,lw)
    for s,c,lab in [(nb,UP,"中证银行  "),(nh,BLUE,"沪深300  "),(ns,(110,110,110),"上证指数  ")]:
        ex,ey=X(END),Y(s[-1]); cv.dot(ex,ey,4.5,c)
        cv.text(ex-10,ey-6,"%s%.1f"%(lab,s[-1]),10.5,c,bold=True,ha="right")
    for d in ["2021-09-30","2022-06-30","2023-06-30","2024-06-28","2025-06-30","2026-06-30","2026-11-25"]:
        i=min(range(len(dates)),key=lambda k:abs((datetime.date.fromisoformat(dates[k])-datetime.date.fromisoformat(d)).days))
        cv.line(X(dates[i]),y1,X(dates[i]),y1+5,(200,200,200),1)
        cv.text(X(dates[i]),y1+9,dates[i][:7],9,MUT,ha="middle")
    cv.text(110,y1+36,"区间累计：中证银行 +30.9%（年化 5.4%）｜沪深300 -19.9%（年化 -4.2%）｜上证 -2.6%",12,INK,bold=True)
    cv.text(110,y1+60,"超额收益：对沪深300 +50.8pp（年化 +9.6pp）｜对上证 +33.4pp（年化 +5.9pp）｜最大回撤 -26.8%",12,INK,bold=True)
    cv.text(110,y1+88,"注：均为价格指数、不含分红。含分红的总回报估算 +68.3%（年化 10.6%），见报告正文。",9.8,MUT)
    cv.save_png(os.path.join(RD,"2026-11-26_银行股_相对走势.png")); print("fig1")

def fig2():
    W,H=1900,1080; x0,x1=120,1700
    A=(170,560); B=(680,940)
    cv=Cv(W,H,mode="png")
    ds=S["dates"]; Y=[v*100 for v in S["yield"]]; T=[v for v in S["teny"]]; X,_=xmap(ds,x0,x1)
    cv.text(120,26,"银行股息率 vs 10 年国债：利差已经压缩到区间最低",22,INK,bold=True)
    cv.text(120,58,"股息率 = 18 家上市银行（占中证银行指数成分总市值 93.8%）按总市值加权的「最近一个完整财年每股分红 / 当日股价」",11,MUT)
    cv.text(120,78,"10 年国债 = 中债国债到期收益率（东方财富 RPTA_WEB_TREASURYYIELD）｜日频，2021-09-30 ~ 2026-11-25",11,MUT)
    loA,hiA=2.0,7.0; loT,hiT=1.0,3.6
    yA=lambda v: A[1]-(v-loA)/(hiA-loA)*(A[1]-A[0])
    yT=lambda v: A[1]-(v-loT)/(hiT-loT)*(A[1]-A[0])
    cv.rect(x0,A[0]-1,x1-x0,A[1]-A[0]+2,fill=None,stroke=(226,226,226))
    t=2
    while t<=7.01:
        cv.line(x0,yA(t),x1,yA(t),GRID,1); cv.text(x0-10,yA(t)-4,"%.1f%%"%t,9,(176,62,52),ha="right"); t+=0.5
    t=1.0
    while t<=3.6:
        cv.text(x1+10,yT(t)-4,"%.1f%%"%t,9,BLUE); t+=0.5
    cv.text(x0-10,A[0]-14,"银行股息率（左轴，红）",10,(176,62,52))
    cv.text(x1+10,A[0]-14,"10Y 国债（右轴，蓝）",10,BLUE)
    cv.poly([(X(d),yA(v)) for d,v in zip(ds,Y)],UP,2.4)
    cv.poly([(X(d),yT(v)) for d,v in zip(ds,T)],BLUE,2.0)
    cv.dot(X(END),yA(Y[-1]),4.5,UP); cv.text(X(END)-8,yA(Y[-1])-8,"%.2f%%"%(Y[-1]),10.5,UP,bold=True,ha="right")
    cv.dot(X(END),yT(T[-1]),4.5,BLUE); cv.text(X(END)-8,yT(T[-1])+10,"%.2f%%"%(T[-1]),10.5,BLUE,bold=True,ha="right")
    cv.text(X(START)+6,yA(Y[0])-18,"起点 %.2f%%"%Y[0],10,(176,62,52))
    cv.text(X(START)+6,yT(T[0])+8,"起点 %.2f%%"%T[0],10,BLUE)
    # 面板B 利差
    sp=[(Y[i]-T[i]) for i in range(len(ds))]; loS,hiS=1.0,4.6
    yS=lambda v: B[1]-(v-loS)/(hiS-loS)*(B[1]-B[0])
    cv.rect(x0,B[0]-1,x1-x0,B[1]-B[0]+2,fill=None,stroke=(226,226,226))
    t=1.5
    while t<=4.5:
        cv.line(x0,yS(t),x1,yS(t),GRID,1); cv.text(x0-10,yS(t)-4,"%.1f"%t,9,MUT,ha="right"); t+=0.5
    cv.text(x0-10,B[0]-14,"股息率 − 10Y 国债（pp）",10,INK)
    mean=sum(sp)/len(sp)
    dashline(cv,x0,yS(mean),x1,yS(mean),(150,150,150),1.4,seg=7,gap=6)
    cv.text(x1-4,yS(mean)-15,"区间均值 %.2fpp"%mean,9.5,MUT,ha="right")
    cv.poly([(X(d),yS(v)) for d,v in zip(ds,sp)],PUR,2.2)
    cv.dot(X(END),yS(sp[-1]),5,UP)
    cv.text(X(END)-10,yS(sp[-1])-8,"当前 %.2fpp（区间最低 %.2f）"%(sp[-1],min(sp)),10.5,UP,bold=True,ha="right")
    imax=sp.index(max(sp))
    cv.dot(X(ds[imax]),yS(sp[imax]),4,AMB)
    cv.text(X(ds[imax])+8,yS(sp[imax])+4,"最高 %.2fpp（%s）"%(sp[imax],ds[imax]),9.5,AMB)
    for d in ["2021-09-30","2022-06-30","2023-06-30","2024-06-28","2025-06-30","2026-06-30","2026-11-25"]:
        i=min(range(len(ds)),key=lambda k:abs((datetime.date.fromisoformat(ds[k])-datetime.date.fromisoformat(d)).days))
        cv.line(X(ds[i]),B[1],X(ds[i]),B[1]+5,(200,200,200),1)
        cv.text(X(ds[i]),B[1]+9,ds[i][:7],9,MUT,ha="middle")
    cv.text(120,B[1]+38,"口径：股息率 5.09%→3.50%（-159bp）；10Y 国债 2.88%→1.59%（-129bp）；利差 2.21→1.91pp，已低于 2021-09 起点",11.5,INK,bold=True)
    cv.text(120,B[1]+62,"含义：股息率下行速度快于国债，靠「利差优势」支撑的估值修复空间已被消耗大半。",11,MUT)
    cv.save_png(os.path.join(RD,"2026-11-26_银行股_股息率与利差.png")); print("fig2")

def fig3():
    W,H=1900,1000; L=(130,880); R=(1060,1810)
    cv=Cv(W,H,mode="png")
    cv.text(120,26,"估值位置与个股分化（左：PB / PE；右：个股价格涨幅，不含分红）",22,INK,bold=True)
    cv.text(120,58,"左：PB 为 18 家银行整体法（Σ总市值/Σ归母净资产）；PE 为中证指数官方日频滚动市盈率。右：2021-09-30→2026-11-25 不复权价格涨幅",11,MUT)
    ds=S["dates"]; pb=S["pb"]; X,_=xmap(ds,L[0],L[1])
    A=(170,590); loP,hiP=0.60,0.90
    yP=lambda v: A[1]-(v-loP)/(hiP-loP)*(A[1]-A[0])
    csi=[(r[0][:4]+"-"+r[0][4:6]+"-"+r[0][6:],r[1]) for r in S["csi_pe"] if r[0]<="20261125"]
    loE,hiE=5.0,9.0; yE=lambda v: A[1]-(v-loE)/(hiE-loE)*(A[1]-A[0])
    cv.rect(L[0],A[0]-1,L[1]-L[0],A[1]-A[0]+2,fill=None,stroke=(226,226,226))
    t=0.60
    while t<=0.9001:
        cv.line(L[0],yP(t),L[1],yP(t),GRID,1); cv.text(L[0]-10,yP(t)-4,"%.2f"%t,9,UP,ha="right"); t+=0.05
    t=5
    while t<=9.01:
        cv.text(L[1]+10,yE(t)-4,"%d"%t,9,BLUE); t+=1
    cv.text(L[0],A[0]-40,"PB（左轴，红）",10,UP); cv.text(L[1],A[0]-40,"中证 PE（右轴，蓝）",10,BLUE,ha="right")
    cv.poly([(X(d),yP(v)) for d,v in zip(ds,pb) if v],UP,2.3)
    X2,idx2=xmap([d for d,_ in csi],L[0],L[1])
    cv.poly([(X2(d),yE(v)) for d,v in csi],BLUE,1.8)
    cv.dot(X(END),yP(pb[-1]),4.5,UP); cv.text(X(END)-8,yP(pb[-1])-8,"%.3f"%pb[-1],10.5,UP,bold=True,ha="right")
    cv.text(X(START)+6,yP(pb[0])+10,"起点 %.3f"%pb[0],9.5,UP)
    cv.text(L[0]+6,A[0]+8,"PB 0.666 → 0.819（+22.9%），为 2021-09 以来最高（分位 99.9%）",9.8,(176,62,52))
    # 右：个股条形
    stk=M["stock"]["list"]
    stk=sorted(stk,key=lambda x:x["ret_price"])
    yb=180; rowh=(880-yb)/len(stk); mid=L[0]+0  # 条形从 0% 基线
    xr0,xr1=R[0]+150,R[1]-70; vmax=180.0
    xv=lambda v: xr0+(v+30)/(vmax+30)*(xr1-xr0)
    cv.text(R[0],A[0]-40,"个股价格涨幅（2021-09-30→2026-11-25，%%，不含分红）",10,INK)
    cv.line(xv(0),yb-8,xv(0),880+4,(190,190,190),1)
    t=-30
    while t<=180:
        cv.line(xv(t),yb-4,xv(t),880+4,GRID,0.8); cv.text(xv(t),885,"%d"%t,8.5,MUT,ha="middle"); t+=30
    COL={"大行":UP,"股份行":BLUE,"城商行":AMB}
    for i,x in enumerate(stk):
        yy=yb+i*rowh; bh=rowh*0.62
        cv.text(R[0],yy-2,"%s"%x["name"],9.6,INK)
        v=x["ret_price"]*100
        cv.rect(xv(min(0,v)),yy,xv(max(0,v))-xv(min(0,v)),bh,fill=COL[x["group"]],r=1)
        cv.text(xv(v)+(4 if v>=0 else -4),yy+2,"%+.0f%%"%v,9.2,COL[x["group"]],bold=True,ha=("left" if v>=0 else "right"))
    for frac,lab in [(0.0,"2021-09"),(0.2,"2022-09"),(0.4,"2023-09"),(0.6,"2024-09"),(0.8,"2025-09"),(1.0,"2026-11")]:
        xx=L[0]+(L[1]-L[0])*frac
        cv.line(xx,A[1],xx,A[1]+5,(200,200,200),1); cv.text(xx,A[1]+9,lab,8.8,MUT,ha="middle")
    ly=918
    for k,c in COL.items():
        cv.rect(R[0]+300+list(COL).index(k)*150,ly,12,10,fill=c,r=2)
        cv.text(R[0]+318+list(COL).index(k)*150,ly-2,k,9.5,MUT)
    cv.text(120,950,"读数：涨的是大行和少数城商行；招行、兴业、浦发、民生、光大几乎没涨（价格口径），但它们在指数里权重不低，所以指数只有 +30.9%。",11.5,INK,bold=True)
    gm={g:[x for x in M["stock"]["list"] if x["group"]==g] for g in ["大行","股份行","城商行"]}
    txt="；".join("%s均值 %+.0f%%（价格）/ %+.0f%%（含分红再投）"%(g,sum(x["ret_price"] for x in gm[g])/len(gm[g])*100,sum(x["ret"] for x in gm[g])/len(gm[g])*100) for g in ["大行","股份行","城商行"])
    cv.text(120,974,txt+"。",10,MUT)
    cv.save_png(os.path.join(RD,"2026-11-26_银行股_估值与个股分化.png")); print("fig3")

fig1(); fig2(); fig3()
