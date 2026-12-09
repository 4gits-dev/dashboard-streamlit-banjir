"""Analisis tambahan untuk naskah: (1) metrik A-D pada ambang bawaan 0,5; (2) seleksi fitur pada data latih.
Model aplikasi (R1) dan model utama D tidak diubah. Jalankan dari folder paket: python analisis_tambahan.py"""
import sys; sys.path.insert(0,'.')
import warnings; warnings.filterwarnings('ignore')
import pandas as pd,numpy as np
import train_revisi as T
from model_pipeline import *
from sklearn.model_selection import TimeSeriesSplit
raw,y,_=load_data(); el=raw.index[7:-1]
split=raw.index[:-1][int(len(raw.index[:-1])*.8)]
train=el[el<split-pd.Timedelta(days=1)]; test=el[el>=split]
med=fit_medians(raw,train[-1]); F=make_features(raw,med)
Xtr=F.loc[train]; ytr=y.loc[train].astype(int)
# 1 korelasi
c=Xtr.corr(method='spearman').abs(); cols=list(Xtr.columns)
pairs=[(a,b,c.loc[a,b]) for i,a in enumerate(cols) for b in cols[i+1:] if c.loc[a,b]>=.95]
print('pairs>=.95',len(pairs)); 
for p in sorted(pairs,key=lambda x:-x[2])[:12]:print(p)
# drop redundant: keep one with higher |spearman| to target
tc=Xtr.apply(lambda s:abs(s.corr(ytr,method='spearman')))
drop=set()
for a,b,_ in sorted(pairs,key=lambda x:-x[2]):
    if a in drop or b in drop: continue
    drop.add(a if tc[a]<tc[b] else b)
print('drop',sorted(drop))
keep1=[x for x in cols if x not in drop]; print(len(keep1))
# 2 gain on train (model D)
m=T.fit_model(Xtr,ytr,'D','fs'); g=pd.Series(m.get_booster().get_score(importance_type='gain')).reindex(cols).fillna(0).sort_values(ascending=False)
print(g.head(15))
rank=list(g.index)
def run(feats,tag):
    oo=[]
    for k,(tr,va) in enumerate(TimeSeriesSplit(n_splits=5,gap=1).split(train),1):
        td,vd=train[tr],train[va]; md=fit_medians(raw,td[-1]); FF=make_features(raw.loc[:vd[-1]],md)[feats]
        mm=T.fit_model(FF.loc[td],y.loc[td].astype(int),'D','x'); oo.append(pd.DataFrame({'y':y.loc[vd],'s':mm.predict_proba(FF.loc[vd])[:,1]}))
    o=pd.concat(oo); t,v=T.threshold(o.y,o.s)
    mm=T.fit_model(F.loc[train,feats],ytr,'D','x'); p=mm.predict_proba(F.loc[test,feats])[:,1]
    r=T.metrics(y.loc[test],p,t); r.update(tag=tag,n=len(feats),thr=t,oof=v); return r
rows=[run(cols,'semua 38')]
for k in [30,25,20,15,10,5]: rows.append(run(rank[:k],f'top-{k} gain'))
rows.append(run(keep1,f'korelasi<.95 ({len(keep1)})'))
# RFE sederhana: eliminasi 20% terendah per iterasi dgn gain pada latih
cur=cols[:];
while len(cur)>10:
    m2=T.fit_model(Xtr[cur],ytr,'D','r'); gg=pd.Series(m2.get_booster().get_score(importance_type='gain')).reindex(cur).fillna(0).sort_values()
    cur=[x for x in cur if x not in set(gg.index[:max(1,int(len(cur)*.2))])]
    if len(cur) in range(10,32): pass
rows.append(run(cur,f'RFE ({len(cur)})')); print('RFE set',cur)
df=pd.DataFrame(rows)[['tag','n','thr','oof','accuracy','precision','recall','F2']]
pd.set_option('display.width',200); print(df.round(4).to_string(index=False)); df.to_csv(ROOT/'hasil/seleksi_fitur.csv',index=False)
g.to_csv(ROOT/'hasil/seleksi_fitur_gain_latih.csv',header=['gain'])
pd.Series(cur,name='fitur_rfe').to_csv(ROOT/'hasil/seleksi_fitur_rfe.csv',index=False)
from sklearn.metrics import accuracy_score,precision_score,recall_score,fbeta_score,confusion_matrix
pu=pd.read_csv(ROOT/'hasil/prediksi_periode_uji.csv'); out=[]
for sc,gg in pu.groupby('scenario'):
    for nama,pr in [('ambang_OOF',gg.prediksi),('ambang_0,5',(gg.score>=.5).astype(int))]:
        tn,fp,fn,tp=confusion_matrix(gg.aktual,pr).ravel()
        out.append(dict(scenario=sc,ambang=nama,accuracy=accuracy_score(gg.aktual,pr),precision=precision_score(gg.aktual,pr,zero_division=0),recall=recall_score(gg.aktual,pr),F2=fbeta_score(gg.aktual,pr,beta=2),TP=tp,FN=fn,FP=fp,TN=tn))
pd.DataFrame(out).to_csv(ROOT/'hasil/ambang_bawaan_vs_oof.csv',index=False)
