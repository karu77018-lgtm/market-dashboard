s=open('ac3.py').read();i=s.index("V={'今 +10/+20'");p=s[:i]
p=p.replace("body=body.replace('PM[i,jj]','PM[i,j]')","body=body.replace('PM[i,jj]','PM[i,j]');u=body.rindex('PM[i,j]');body=body[:u]+'P2[i,j]'+body[u+7:];body=body.replace('run2(PM,SA,','run2(PM,P2,SA,')").replace("def sx(c,PM=ONE,SA=0,drop=None)","def sx(c,PM=ONE,P2=ONE,SA=0,drop=None)").replace("run2(PM,SA,m","run2(PM,P2,SA,m")
exec(p)
A=np.ascontiguousarray(Zc('vc')<=.9);A5=np.ascontiguousarray(Zc('vc')<=.95);A1=np.ascontiguousarray(Zc('vc')<=1.);NO=np.zeros(Cx.shape,bool);A85=np.ascontiguousarray(Zc('vc')<=.85)
V={'今':(ONE,ONE,.2),'両方0.9以下':(A,A,.2),'10だけ0.9・20なし':(A,NO,.2),'10は0.9・20は条件なし':(A,ONE,.2),'10条件なし・20は0.9':(ONE,A,.2),'10条件なし・20なし':(ONE,NO,.2),'10と15 両方0.9':(A,A,.15),'10と25 両方0.9':(A,A,.25),'10と30 両方0.9':(A,A,.3),'両方0.85以下':(A85,A85,.2),'両方0.95以下':(A5,A5,.2),'両方1.0以下':(A1,A1,.2)}
for n,(a,b,x) in V.items():
    o=fx(.1,x);p=sx(dict(CUR,**o),a,b);R=pd.DataFrame([sx(dict(q,**o),a,b,0,d) for q,d in JB])
    if base is None:base=R
    d=R['at']-base['at'];print(f"{n:<16} そのまま{p['at']:.0f}%/{p['dd']:.0f} ｜{R['at'].median():.1f}% 下位1割{R['at'].quantile(.1):.1f} DD{R.dd.median():.0f} 勝つ{(d>0).mean()*100:.0f}% 差{d.median():+.1f} 期間差{[int(round((R[f'b{q}']-base[f'b{q}']).median())) for q in range(4)]}",flush=True)
