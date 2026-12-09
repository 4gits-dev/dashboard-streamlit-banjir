"""Uji perbaikan input, model, dan integrasi tampilan."""
import json
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest
from model_pipeline import ROOT,BASE,load_data,make_features
from deployment_model import load_deployment_bundle
from simulation_inputs import weekly_frame,WEATHER_PROFILE
m,meta=load_deployment_bundle();raw,y,_=load_data();med=pd.Series(meta['medians'])
assert len(meta['features'])==37 and 'jumlah_pos_tersedia' not in meta['features']
assert meta['monotonic_rainfall']
expected=pd.read_csv(ROOT/'hasil/perbaikan_deployment/prediksi_periode_uji.csv',parse_dates=['tanggal_observasi'])
F=make_features(raw,med)
pred=m.predict_proba(F.loc[expected.tanggal_observasi,meta['features']])[:,1]
assert np.max(np.abs(pred-expected.score))<1e-6
# Zero means zero across all eight days; raw observations do not override user inputs.
day=pd.Timestamp('2026-11-02');zero=weekly_frame(day,[0]*7,raw,h7=0.)
assert (zero==0).all().all()
f=make_features(zero,med)
assert (f.loc[day,[c for c in meta['features'] if c.startswith('hujan_')]]==0).all()
assert (weekly_frame(day,[0]*7,raw*999,h7=0.)==zero).all().all()
# Hold date and all other values constant: increases in each day/station cannot lower score.
rng=np.random.default_rng(42);comparisons=0
for month in range(1,13):
 d=pd.Timestamp(2026,month,2)
 profiles=[]
 for label,values in WEATHER_PROFILE.items():
  row=make_features(weekly_frame(d,values,h7=0.),med).loc[[d],meta['features']]
  value=float(m.predict_proba(row)[0,1]);profiles.append(value)
  if label in ['Cerah / Berawan','Gerimis / Hujan Ringan']:assert value<meta['threshold']
 assert np.all(np.diff(profiles)>=-1e-7)
 base=weekly_frame(d,[10]*7,h7=10.)
 p0=float(m.predict_proba(make_features(base,med).loc[[d],meta['features']])[0,1])
 for i in range(8):
  for c in BASE:
   changed=base.copy();changed.iloc[i,changed.columns.get_loc(c)]+=20
   p1=float(m.predict_proba(make_features(changed,med).loc[[d],meta['features']])[0,1])
   assert p1>=p0-1e-7;comparisons+=1
at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=60).run()
at.sidebar.radio[0].set_value('Simulasi').run()
at.sidebar.date_input[0].set_value(day.date()).run()
at.sidebar.radio[1].set_value('Kategori Cuaca + 6 Hari Sebelumnya').run()
for category,values in WEATHER_PROFILE.items():
 at.sidebar.selectbox[0].set_value(category).run()
 at.sidebar.button[0].click().run()
 assert not at.exception,[e.message for e in at.exception]
 row=make_features(weekly_frame(day,values,h7=0.),med).loc[[day],meta['features']]
 p=float(m.predict_proba(row)[0,1])
 assert next(v.value for v in at.metric if v.label=='Skor model')==f'{p:.4f}'
 args=json.loads(at.get('component_instance')[0].proto.json_args)
 assert ('"markerColor": "red"' if p>=meta['threshold'] else '"markerColor": "lightblue"') in args['script']
 at.run();assert any(v.label=='Skor model' for v in at.metric)
at.sidebar.radio[1].set_value('Input Manual 7 Hari').run()
for widget in at.sidebar.number_input:widget.set_value(0.)
at.run();at.sidebar.button[0].click().run()
assert not at.exception
assert any('STATUS BELUM TERINDIKASI BANJIR' in v.value for v in at.info)
p0=float(m.predict_proba(f.loc[[day],meta['features']])[0,1])
assert next(v.value for v in at.metric if v.label=='Skor model')==f'{p0:.4f}'
result=dict(status='lulus',feature_count=37,predictions_checked=len(expected),max_score_difference=float(np.max(np.abs(pred-expected.score))),
 zero_input_exact=True,monotonic_comparisons=comparisons,weather_profiles_checked=60,manual_and_weather_ui=True,red_blue_map=True,
 limitation='Uji perangkat lunak dan evaluasi retrospektif; belum validasi operasional atau periode independen baru')
(ROOT/'hasil/perbaikan_deployment/pemeriksaan_integrasi.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
