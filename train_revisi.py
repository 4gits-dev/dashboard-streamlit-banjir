"""Jalankan dari direktori paket. Seluruh keluaran dihitung ulang, tanpa fallback resampling."""
from pathlib import Path
import json,hashlib,shutil
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (precision_recall_curve,accuracy_score,precision_score,recall_score,f1_score,fbeta_score,balanced_accuracy_score,roc_auc_score,average_precision_score,confusion_matrix,classification_report)
from imblearn.over_sampling import SMOTE
from imblearn.under_sampling import RandomUnderSampler
from xgboost import XGBClassifier
from model_pipeline import *
OUT=ROOT/'hasil'; OUT.mkdir(exist_ok=True)
PARAMS=dict(n_estimators=250,max_depth=4,learning_rate=.05,min_child_weight=2,subsample=.9,colsample_bytree=.9,objective='binary:logistic',eval_metric='logloss',random_state=42,n_jobs=2,tree_method='hist')
LOG=[]

def fit_model(X,y,scenario,run):
    n0=int((y==0).sum());n1=int((y==1).sum()); weight=1.;steps=[]
    if not n0 or not n1: raise ValueError('Latih wajib memiliki dua kelas')
    if scenario=='B':weight=n0/n1
    if scenario in ('C','D'):
        if X.isna().any().any():raise ValueError('Resampling memerlukan fitur lengkap')
        if n1/n0>=.4:raise ValueError('Rasio resampling tidak sesuai distribusi kelas')
        if scenario=='D':
            X,y=RandomUnderSampler(sampling_strategy=.4,random_state=42).fit_resample(X,y);steps.append('RUS 0.4')
        X,y=SMOTE(sampling_strategy=.5,k_neighbors=min(5,n1-1),random_state=42).fit_resample(X,y);steps.append('SMOTE 0.5')
    LOG.append(dict(run=run,scenario=scenario,negative_before=n0,positive_before=n1,negative_after=int((y==0).sum()),positive_after=int((y==1).sum()),weight=weight,steps='; '.join(steps),fallback=False))
    return XGBClassifier(**PARAMS,scale_pos_weight=weight).fit(X,y)

def threshold(y,p):
    pr,re,t=precision_recall_curve(y,p)
    f=np.divide(5*pr[:-1]*re[:-1],4*pr[:-1]+re[:-1],out=np.zeros(len(t)),where=(4*pr[:-1]+re[:-1])!=0)
    best=np.flatnonzero(np.isclose(f,f.max(),atol=1e-12,rtol=0))[-1]
    return float(t[best]),float(f[best])

def metrics(y,p,t):
    pred=(np.asarray(p)>=t).astype(int);tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(accuracy=accuracy_score(y,pred),precision=precision_score(y,pred,zero_division=0),recall=recall_score(y,pred,zero_division=0),F1=f1_score(y,pred,zero_division=0),F2=fbeta_score(y,pred,beta=2,zero_division=0),balanced_accuracy=balanced_accuracy_score(y,pred),ROC_AUC=roc_auc_score(y,p),AP=average_precision_score(y,p),TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp))

def experiment(method='median',scope='county',scenarios='ABCD',save=False):
    raw,y,events=load_data(scope=scope);eligible=raw.index[7:-1]
    split=raw.index[:-1][int(len(raw.index[:-1])*.8)]
    train=eligible[eligible<split-pd.Timedelta(days=1)];test=eligible[eligible>=split]
    oo={s:[] for s in scenarios}; rain_oof=[];folds=[]
    for k,(tr,va) in enumerate(TimeSeriesSplit(n_splits=5,gap=1).split(train),1):
        td,vd=train[tr],train[va];med=fit_medians(raw,td[-1],method)
        F=make_features(raw.loc[:vd[-1]],med,method)
        folds.append(dict(fold=k,train_start=str(td[0].date()),train_end=str(td[-1].date()),valid_start=str(vd[0].date()),valid_end=str(vd[-1].date()),n_train=len(td),n_valid=len(vd),positive_train=int(y.loc[td].sum()),positive_valid=int(y.loc[vd].sum()),**med.to_dict()))
        for s in scenarios:
            m=fit_model(F.loc[td],y.loc[td].astype(int),s,f'{scope}/{method}/fold{k}')
            oo[s].append(pd.DataFrame({'y':y.loc[vd],'score':m.predict_proba(F.loc[vd])[:,1]}))
        rain_oof.append(pd.DataFrame({'y':y.loc[vd],'score':F.loc[vd,[c+'_3hari' for c in BASE]].mean(axis=1)}))
    med=fit_medians(raw,train[-1],method);F=make_features(raw,med,method);rows=[];preds=[]
    for s in scenarios:
        o=pd.concat(oo[s]);t,v=threshold(o.y,o.score)
        m=fit_model(F.loc[train],y.loc[train].astype(int),s,f'{scope}/{method}/main')
        p=m.predict_proba(F.loc[test])[:,1]
        row=dict(scenario=s,method=method,scope=scope,threshold=t,OOF_F2=v,**metrics(y.loc[test],p,t));rows.append(row)
        if save:
            m.save_model(OUT/f'model_{s}.json');o.to_csv(OUT/f'oof_{s}.csv',index_label='tanggal')
            preds.append(pd.DataFrame({'tanggal_observasi':test,'tanggal_target':test+pd.Timedelta(days=1),'aktual':y.loc[test].to_numpy().astype(int),'scenario':s,'score':p,'prediksi':(p>=t).astype(int)}))
    if save:
        res=pd.DataFrame(rows);res.to_csv(OUT/'perbandingan_4_skenario.csv',index=False)
        prediction=pd.concat(preds);prediction.to_csv(OUT/'prediksi_periode_uji.csv',index=False)
        pd.DataFrame(folds).to_csv(OUT/'validasi_temporal.csv',index=False)
        chosen=res.sort_values(['OOF_F2','scenario'],ascending=[False,True]).iloc[0]
        shutil.copy2(OUT/f'model_{chosen.scenario}.json',ROOT/'model_evaluasi.json')
        meta=dict(scenario=chosen.scenario,threshold=float(chosen.threshold),selection='Maksimum F2 OOF; bukan maksimum hasil uji',features=F.columns.tolist(),medians=med.to_dict(),method=method,scope=scope,train_start=str(train[0].date()),train_end=str(train[-1].date()),gap_date=str((split-pd.Timedelta(days=1)).date()),test_start=str(test[0].date()),test_end=str(test[-1].date()),train_n=len(train),test_n=len(test),train_positive=int(y.loc[train].sum()),test_positive=int(y.loc[test].sum()),reports=len(events),event_dates=events.tanggal.nunique(),all_data_refit=False,params=PARAMS,model_sha256=hashlib.sha256((ROOT/'model_evaluasi.json').read_bytes()).hexdigest())
        (ROOT/'metadata_revisi.json').write_text(json.dumps(meta,indent=2))
        m,meta=load_bundle();pd.DataFrame({'fitur':F.columns,'gain':m.feature_importances_}).sort_values('gain',ascending=False).to_csv(OUT/'kepentingan_fitur.csv',index=False)
        cp=prediction[prediction.scenario==chosen.scenario];report=classification_report(cp.aktual,cp.prediksi,output_dict=True,zero_division=0);(OUT/'classification_report.json').write_text(json.dumps(report,indent=2))
        raino=pd.concat(rain_oof);rt,rv=threshold(raino.y,raino.score);rp=F.loc[test,[c+'_3hari' for c in BASE]].mean(axis=1)
        pd.DataFrame([dict(model='Selalu negatif',threshold=.5,**metrics(y.loc[test],np.zeros(len(test)),.5)),dict(model='Ambang hujan 3 hari',threshold=rt,OOF_F2=rv,**metrics(y.loc[test],rp,rt))]).to_csv(OUT/'baseline.csv',index=False)
        rng=np.random.default_rng(42);cis=[];yy=cp.aktual.to_numpy();pp=cp.prediksi.to_numpy();N=len(cp)
        for _ in range(1000):
            ix=((rng.integers(0,N,size=int(np.ceil(N/14)))[:,None]+np.arange(14))%N).ravel()[:N]
            if yy[ix].sum():cis.append([precision_score(yy[ix],pp[ix],zero_division=0),recall_score(yy[ix],pp[ix],zero_division=0),fbeta_score(yy[ix],pp[ix],beta=2,zero_division=0)])
        pd.DataFrame({'metric':['precision','recall','F2'],'low':np.quantile(cis,.025,axis=0),'high':np.quantile(cis,.975,axis=0)}).to_csv(OUT/'interval_bootstrap_blok.csv',index=False)
        dataset=F.loc[eligible].copy();dataset['tanggal_target']=dataset.index+pd.Timedelta(days=1);dataset['target']=y.loc[eligible].astype(int);dataset.to_csv(OUT/'dataset_model_revisi.csv')
        raw.isna().sum().rename('missing').to_csv(OUT/'missing_value.csv')
    return rows

if __name__=='__main__':
    main=experiment(save=True);print(pd.DataFrame(main).to_string(index=False),flush=True)
    sens=[]
    for method in ['ffill7','zero','native']:sens+=experiment(method=method,scenarios='AB')
    sens+=experiment(scope='regional',scenarios='AB')
    pd.DataFrame(sens).to_csv(OUT/'sensitivitas.csv',index=False)
    pd.DataFrame(LOG).to_csv(OUT/'log_resampling.csv',index=False)
    print('Selesai; semua model dilatih hanya pada data latih.',flush=True)
