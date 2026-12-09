"""Fitur bersama pelatihan dan inferensi; hanya menggunakan informasi sampai hari t."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from xgboost import XGBClassifier
STATIONS=['bojongsoang','dayeuhkolot','sapan']
BASE=[f'hujan_{s}_mm' for s in STATIONS]
ROOT=Path(__file__).resolve().parent

def load_data(root=ROOT,scope='county'):
    r=pd.read_csv(root/'raw_curah_hujan_3_pos_2012_2025.csv')
    r['tanggal']=pd.to_datetime(dict(year=r.tahun,month=r.bulan_ke,day=r.tanggal_hari))
    assert r.tanggal.equals(pd.to_datetime(r.tanggal_full,format='%m/%d/%Y'))
    r['stasiun']=r.stasiun.str.strip().str.lower().replace({'bojong soang':'bojongsoang'})
    r=r[r.tanggal.between('2017-01-01','2025-12-31')&r.stasiun.isin(STATIONS)]
    assert not (r.curah_hujan_mm.dropna()<0).any()
    grid=pd.date_range('2017-01-01','2025-12-31',name='tanggal')
    raw=r.groupby(['tanggal','stasiun']).curah_hujan_mm.mean().unstack().reindex(index=grid,columns=STATIONS)
    raw.columns=BASE
    f=pd.read_csv(root/'rekap_banjir_bersih_2017_2026.csv')
    f['tanggal']=pd.to_datetime(f.tanggal_banjir,format='%m/%d/%Y')
    f=f[f.tanggal.between(grid.min(),grid.max())]
    if scope=='county': f=f[f.kabupaten.str.strip().str.casefold().eq('kabupaten bandung')]
    count=f.groupby('tanggal').size().reindex(grid,fill_value=0)
    target=(count>0).astype(int).shift(-1)
    return raw,target,f

def fit_medians(raw,end,method='median'):
    x=raw.loc[:end]
    if method=='ffill7': x=x.ffill(limit=7)
    med=x.median()
    if med.isna().any(): raise ValueError('Median latih tidak tersedia untuk seluruh pos.')
    return med

def make_features(raw,medians,method='median'):
    x=raw.copy(); available=x.notna().sum(axis=1)
    missing=x.isna().astype(int)
    if method=='ffill7': x=x.ffill(limit=7).fillna(medians)
    elif method=='median': x=x.fillna(medians)
    elif method=='zero': x=x.fillna(0)
    elif method!='native': raise ValueError(method)
    F=x.copy(); F['jumlah_pos_tersedia']=available
    for col in BASE:
        for lag in range(1,8):F[f'{col}_h-{lag}']=x[col].shift(lag)
        for w in [3,5,7]:F[f'{col}_{w}hari']=x[col].rolling(w,min_periods=w).sum()
    F['curah_hujan_rata2_mm']=x.mean(axis=1)
    F['bulan']=F.index.month
    F['bulan_sin']=np.sin(2*np.pi*F.bulan/12)
    F['bulan_cos']=np.cos(2*np.pi*F.bulan/12)
    if method=='native':
        for col in BASE:F[col+'_missing']=missing[col]
    return F

def load_bundle(root=ROOT):
    meta=json.loads((root/'metadata_revisi.json').read_text())
    path=root/'model_evaluasi.json'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['model_sha256'],'Model dan metadata tidak cocok'
    model=XGBClassifier(); model.load_model(path)
    assert model.get_booster().feature_names==meta['features'],'Urutan fitur tidak cocok'
    return model,meta
