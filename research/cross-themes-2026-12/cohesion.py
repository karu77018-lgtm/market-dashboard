"""Do candidate themes move together? Local research, 2026-12-24. Inputs (not stored): tvnames.json, frame.pkl."""
import json,pandas as pd,numpy as np
N=json.load(open('tvnames.json')); T={r['ticker']:r for r in json.load(open('seed/theme_membership_2026-09-16.json'))['rows']}
c={
'耐量子暗号（PQC）':"LAES ARQQ LSCC RMBS FFIV FTNT NET PANW CSCO IBM AKAM ZS CHKP QLYS",
'サイバーセキュリティ（総合）':"PANW CRWD FTNT ZS NET OKTA S RBRK NTSK VRNS QLYS TENB SAIL RPD CHKP RDWR TLS OSPN CVLT ATEN",
'ネオクラウド／AIデータセンター':"CRWV NBIS IREN CIFR WULF APLD HUT CORZ SHAZ GLXY KEEL IOND BRUN WYFI CSQR RIOT CLSK BTDR MARA",
'AIメモリ・ストレージ':"MU SNDK WDC STX NTAP P PENG RMBS",
'AI光通信・接続':"LITE COHR CIEN AAOI VIAV POET LPTH GLW FN MTSI SMTC CRDO ALAB ANET MRVL AXTI TSEM",
'データセンター電源・自家発電':"GEV BE FPS INIO EROC SEI FCEL PSIX POWL VRT ETN HUBB NVT CAT CMI GNRC VICR",
'AI電力（発電会社）':"VST CEG TLN NRG ETR",
'データセンター冷却':"VRT MOD NVT FIX AAON MAIR JCI TT CARR",
'データセンター建設・電設工事':"FIX EME PWR MTZ PRIM MYRG IESC STRL AGX DY ECG WLDN MWH LGN",
'フィジカルAI・ヒューマノイド':"AGLT TSLA SERV SYM TER OUST AEVA ROK CGNX ZBRA AMBA MBLY NOVT ALNT INDI RR PDYN",
'自動運転・ロボタクシー':"TSLA UBER LYFT MBLY AUR OUST AEVA INDI APTV",
'宇宙':"SPCX RKLB ASTS LUNR FLY VOYG RDW PL BKSY HAWK SATL ECHO GSAT VSAT YSS SPCE SPIR SIDU",
'ドローン・無人機':"AVAV KTOS ONDS RCAT UMAC AVEX SWMR DRS KRMN",
'重要鉱物・レアアース':"MP USAR CRML ALM UAMY TMC NB IDR PPTA LAC ALB IE",
'原子力・SMR・ウラン':"OKLO SMR NNE XE BWXT LEU UEC UROY ASPI",
'量子コンピューター':"IONQ RGTI QBTS QUBT INFQ QNT XNDU LAES ARQQ PSQL",
'ステーブルコイン・トークン化':"CRCL COIN HOOD FIGR SECZ GLXY BLSH BKKT PYPL",
'暗号資産の保有会社':"MSTR BMNR ASST SBET PURR CYPH",
'予測市場・個人向け取引':"HOOD DKNG FLUT IBKR CME CBOE ETOR BULL",
'BNPL・AI融資':"AFRM UPST SEZL DAVE KLAR SOFI PGY CHYM ENVA LC OPFI",
'AI創薬・医療AI':"TEM RXRX ABSI SDGR CERT ABCL DOCS HTFL",
'肥満症・GLP-1':"LLY VKTX ALT AMGN PFE WVE SKYE HIMS",
'タンカー':"FRO DHT INSW STNG TNK NAT ECO TRMD ASC",
'航空エンジン・整備':"GE HWM TDG HEI FTAI SARO LOAR AIR VSEC ATI CRS WWD HONA",
'電力半導体・800V':"NVTS WOLF ON MPWR POWI VICR AOSL ALGM",
'AIデータ基盤ソフト':"SNOW MDB DDOG DT ESTC NET CFLT NTNX GTLB",
}
f=pd.read_pickle('frame.pkl'); C=f.pivot_table(index='date',columns='ticker',values='close').sort_index(); V=f.pivot_table(index='date',columns='ticker',values='volume').sort_index(); dv=(C*V).tail(50).mean()
R=C.pct_change(fill_method=None).clip(-.3,.3).tail(180); L=[t for t in C if dv[t]>=2e7]; M=R[L].mean(axis=1); q=[t for t in L if (T.get(t) or {}).get('major_theme','x')[:2] in('1.','2.','8.')]; X=pd.DataFrame({'m':M,'q':R[q].mean(axis=1)})
def res(t):
    y=R[t];k=y.notna();A=np.c_[np.ones(k.sum()),X[k]];e=y.copy();e[k]=y[k]-A@np.linalg.lstsq(A,y[k],rcond=None)[0];return e
allt=[t for t in C if dv[t]>=3e6 and R[t].notna().sum()>=40]; E=pd.DataFrame({t:res(t) for t in allt}); 
rng=np.random.default_rng(0); b=[]
KL=E[[t for t in L if t in E]].corr(min_periods=40).values; iu=np.triu_indices(len(KL),1); print('無作為2銘柄の平均相関 %.3f'%np.nanmean(KL[iu]))
rnd=[np.nanmean((lambda s:KL[np.ix_(s,s)][np.triu_indices(10,1)])(rng.choice(len(KL),10,False))) for _ in range(2000)]; print('無作為10銘柄 95%%点 %.3f 99.9%% %.3f'%(np.quantile(rnd,.95),np.quantile(rnd,.999)))
ex=[]
for th in set(r['theme_id'] for r in T.values()):
    m=[t for t,r in T.items() if r['theme_id']==th and t in E and t in L]
    if len(m)>=5: k=E[m].corr(min_periods=40).values; ex.append(np.nanmean(k[np.triu_indices(len(m),1)]))
print('既存テーマ(5銘柄以上)',len(ex),'中央値 %.2f 下位25%% %.2f'%(np.median(ex),np.quantile(ex,.25)))
for n,s in c.items():
    m=[t for t in s.split()]; miss=[t for t in m if t not in E]; m=[t for t in m if t in E]; k=E[m].corr(min_periods=40); a=k.values; av=np.nanmean(a[np.triu_indices(len(m),1)])
    each={t:round(float(np.nanmean(k[t].drop(t))),2) for t in m}; th=len({(T.get(t) or {}).get('theme_id') for t in m})
    print(n,len(m),'相関%.2f'%av,'今の分類',th,'個に分散','| 弱い',{t:v for t,v in each.items() if v<.12},'| なし',miss)
print('--- 12/1以降')
E2=E['2026-12-01':]; KL2=E2[[t for t in L if t in E2]].corr(min_periods=12).values
r2=[np.nanmean((lambda s:KL2[np.ix_(s,s)][np.triu_indices(12,1)])(rng.choice(len(KL2),12,False))) for _ in range(2000)]; print('無作為12銘柄 95%% %.3f'%np.quantile(r2,.95))
for n in ('耐量子暗号（PQC）','サイバーセキュリティ（総合）','フィジカルAI・ヒューマノイド','量子コンピューター'):
    m=[t for t in c[n].split() if t in E2]; k=E2[m].corr(min_periods=12); print(n,'%.2f'%np.nanmean(k.values[np.triu_indices(len(m),1)]),{t:round(float(np.nanmean(k[t].drop(t))),2) for t in m})
for n in ('耐量子暗号（PQC）',):
    m=[t for t in c[n].split() if t in C]; x=C[m]; d='2026-12-02'; print('12/2,12/3の上昇率',{t:round(float(x[t]['2026-12-03']/x[t]['2026-12-01']-1)*100,1) for t in m},'全体中央値',round(float((C[L].loc['2026-12-03']/C[L].loc['2026-12-01']-1).median()*100),1))
