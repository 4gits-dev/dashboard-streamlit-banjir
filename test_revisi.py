import json
import numpy as np
import pandas as pd
from model_pipeline import *
from streamlit.testing.v1 import AppTest
m,meta=load_bundle();raw,y,ev=load_data();F=make_features(raw,pd.Series(meta['medians']))
p=pd.read_csv(ROOT/'hasil/prediksi_periode_uji.csv',parse_dates=['tanggal_observasi']);p=p[p.scenario==meta['scenario']]
score=m.predict_proba(F.loc[p.tanggal_observasi,meta['features']])[:,1]
diff=float(np.max(np.abs(score-p.score.to_numpy())));assert diff<1e-6
assert len(meta['features'])==38 and 'tahun' not in meta['features']
assert pd.Timestamp(meta['train_end'])+pd.Timedelta(days=1)<pd.Timestamp(meta['test_start'])
assert not meta['all_data_refit']
day=pd.Timestamp('2024-09-10');future=raw.copy();future.loc[future.index>day]=9999
pd.testing.assert_series_equal(make_features(future,pd.Series(meta['medians'])).loc[day],F.loc[day])
pd.testing.assert_series_equal(make_features(raw.loc[day-pd.Timedelta(days=7):day],pd.Series(meta['medians'])).loc[day],F.loc[day])
assert ev.kabupaten.str.casefold().eq('kabupaten bandung').all()
assert np.array_equal(y.loc[p.tanggal_observasi].to_numpy().astype(int),p.aktual.to_numpy())
log=pd.read_csv(ROOT/'hasil/log_resampling.csv');assert not log.fallback.any()
assert (log[log.scenario.eq('C')].positive_after>log[log.scenario.eq('C')].positive_before).all()
assert (log[log.scenario.eq('D')].negative_after<log[log.scenario.eq('D')].negative_before).all()
tested=[]
for mode in ['Pengujian','Simulasi']:
    at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=60).run();at.sidebar.radio[0].set_value(mode).run()
    if mode=='Simulasi':at.button[0].click().run()
    assert not at.exception,[x.message for x in at.exception]
    assert list(at.sidebar.radio[0].options)==['Pengujian','Simulasi']
    assert {'Skor model','Probabilitas model'}.issubset({v.label for v in at.metric})
    assert any('STATUS ' in v.value for v in list(at.info)+list(at.error))
    assert not at.json
    if mode=='Pengujian':
        next(v for v in at.radio if v.label=='Kejadian yang ditampilkan').set_value('Semua tanggal').run()
        assert not at.exception
        next(v for v in at.radio if v.label=='Kejadian yang ditampilkan').set_value('Rentang tanggal').run()
        assert not at.exception
    tested.append(mode)
result=dict(status='lulus',predictions_checked=len(p),max_score_difference=diff,feature_count=38,future_invariance=True,history_simulation_features_match=True,scope='Kabupaten Bandung',resampling_without_fallback=True,app_modes_tested=tested,limitation='AppTest dan pemeriksaan numerik; bukan uji pengguna atau validasi operasional')
(ROOT/'hasil/pemeriksaan_integrasi.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
