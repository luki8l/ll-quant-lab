"""Nullprobe zu Studie 11: 150 erfundene Märkte ohne jedes Muster. Wie oft verliert das Warten trotzdem? Aufruf: python -m research.dip.zufall"""
import numpy as np, pandas as pd
from lab.studien import dip
i=pd.bdate_range("1997-01-01",periods=7500); c=pd.Series(.02/252,i); out=[]
for s in range(150):
    rng=np.random.default_rng(1000+s)
    # unabhaengige Tage mit fetten Raendern und schwankender Vola wie bei Laender-ETFs (rund 24 % p. a.), Sharpe Ratio rund 0,3
    h=np.zeros(7500); z=rng.standard_t(5,7500)/np.sqrt(5/3)
    for t in range(1,7500): h[t]=.985*h[t-1]+.1*rng.standard_normal()
    v=.0137*np.exp(h-h.var()); r=.02/252+.3*.24/252+v*z
    k=dip.kurz(dip.markt(pd.Series(100*np.cumprod(1+r),i),c)); out.append((k["median"],k["zufall"],k["sharpe_halten"],k["zeit_im_markt"],k["schlechter"]))
o=np.array(out); d=o[:,0]-o[:,1]
print("Median-Diff Mittel",o[:,0].mean().round(3),"Anteil <0",(o[:,0]<0).mean(),"zufall",o[:,1].mean().round(3),"SR",o[:,2].mean().round(2),"Zeit",o[:,3].mean().round(2),"schlechter",o[:,4].mean().round(2))
print("median-zufall: Mittel",d.mean().round(3),"SE",(d.std()/150**.5).round(3),"Streuung",d.std().round(3),"Anteil>0",(d>0).mean())
