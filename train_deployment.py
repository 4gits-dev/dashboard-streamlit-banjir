"""Eksperimen perbaikan deployment; A–D asli tetap utuh.
Aturan sebelum pelatihan: hilangkan jumlah_pos_tersedia, kendala naik pada
fitur hujan, regularisasi lebih kuat, pilih kandidat dan ambang dari F1 OOF.
Periode uji hanya untuk pelaporan retrospektif, bukan pemilihan.
"""
import json,hashlib
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import precision_recall_curve
from xgboost import XGBClassifier
from model_pipeline import ROOT,BASE,load_data,fit_medians,make_features,load_bundle
from train_revisi import metrics
OUT=ROOT/'hasil/perbaikan_deployment';OUT.mkdir(parents=True,exist_ok=True)
PARAMS=dict(n_estimators=200,max_depth=2,learning_rate=.04,min_child_weight=10,
            gamma=.1,reg_alpha=1.,reg_lambda=20.,subsample=.9,colsample_bytree=1.,
            objective='binary:logistic',eval_metric='logloss',random_state=42,n_jobs=2,tree_method='hist')
CANDIDATES={'R1': 'tanpa pembobotan', 'R2': 'bobot akar rasio kelas'}

def pick_threshold(y,p):
    pr,re,t=precision_recall_curve(y,p)
    f=np.divide(2*pr[:-1]*re[:-1],pr[:-1]+re[:-1],out=np.zeros(len(t)),where=pr[:-1]+re[:-1]>0)
    best=np.flatnonzero(np.isclose(f,f.max(),atol=1e-12,rtol=0))[-1]
    return float(t[best])

def fit(X,y,candidate):
    weight=1. if candidate=='R1' else float(np.sqrt((y==0).sum()/(y==1).sum()))
    constraints=tuple(1 if c.startswith('hujan_') or c=='curah_hujan_rata2_mm' else 0 for c in X.columns)
    return XGBClassifier(**PARAMS,scale_pos_weight=weight,monotone_constraints=constraints).fit(X,y)

def run():
    _,old=load_bundle();raw,y,_=load_data();med=fit_medians(raw,old['train_end'])
    features=[c for c in old['features'] if c!='jumlah_pos_tersedia']
    train=raw.loc[old['train_start']:old['train_end']].index
    test=raw.loc[old['test_start']:old['test_end']].index
    saved={c:[] for c in CANDIDATES};folds=[]
    for fold,(tr,va) in enumerate(TimeSeriesSplit(n_splits=5,gap=1).split(train),1):
        td,vd=train[tr],train[va]
        fm=fit_medians(raw,td[-1]);F=make_features(raw.loc[:vd[-1]],fm)[features]
        folds.append(dict(fold=fold,train_end=str(td[-1].date()),valid_start=str(vd[0].date()),valid_end=str(vd[-1].date())))
        for c in CANDIDATES:
            model=fit(F.loc[td],y.loc[td].astype(int),c)
            saved[c].append(pd.DataFrame({'y':y.loc[vd],'score':model.predict_proba(F.loc[vd])[:,1]}))
    rows=[]
    for c in CANDIDATES:
        oof=pd.concat(saved[c]);t=pick_threshold(oof.y,oof.score)
        rows.append(dict(candidate=c,threshold=t,**metrics(oof.y,oof.score,t)))
        oof.to_csv(OUT/f'oof_{c}.csv',index_label='tanggal')
    validation=pd.DataFrame(rows)
    chosen=validation.sort_values(['F1','FP','candidate'],ascending=[False,True,True]).iloc[0]
    # Freeze selection before evaluating the former test period.
    (OUT/'selection.json').write_text(json.dumps(dict(candidate=chosen.candidate,threshold=float(chosen.threshold),criterion='Maksimum F1 OOF; ikatan dipecahkan dengan FP lebih kecil',params=PARAMS),indent=2))
    F=make_features(raw,med)[features]
    final=fit(F.loc[train],y.loc[train].astype(int),chosen.candidate)
    final.save_model(ROOT/'model_deployment.json')
    p=final.predict_proba(F.loc[test])[:,1];t=float(chosen.threshold)
    pred=pd.DataFrame({'tanggal_observasi':test,'tanggal_target':test+pd.Timedelta(days=1),'aktual':y.loc[test].astype(int).values,'score':p,'prediksi':(p>=t).astype(int)})
    pred.to_csv(OUT/'prediksi_periode_uji.csv',index=False)
    validation.to_csv(OUT/'validasi_kandidat.csv',index=False)
    pd.DataFrame(folds).to_csv(OUT/'lipatan_temporal.csv',index=False)
    result=metrics(y.loc[test],p,t)
    (OUT/'evaluasi_retrospektif.json').write_text(json.dumps(result,indent=2))
    meta={**old,'scenario':str(chosen.candidate),'threshold':t,'features':features,'medians':med.to_dict(),'params':PARAMS,
          'selection':'Maksimum F1 OOF pada perbaikan deployment; A–D tidak diganti',
          'model_sha256':hashlib.sha256((ROOT/'model_deployment.json').read_bytes()).hexdigest(),
          'feature_count':len(features),'monotonic_rainfall':True,'excluded_feature':'jumlah_pos_tersedia',
          'calibrated':False,'evaluation_note':'Audit retrospektif pada periode uji yang telah dilihat; perlu validasi periode baru'}
    (ROOT/'metadata_deployment.json').write_text(json.dumps(meta,indent=2))
    print(validation.to_string(index=False),flush=True)
    print(json.dumps({'chosen':chosen.candidate,'threshold':t,'evaluation':result},indent=2),flush=True)

if __name__=='__main__':run()
