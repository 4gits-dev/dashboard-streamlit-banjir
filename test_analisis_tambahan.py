import pandas as pd
from model_pipeline import ROOT
a=pd.read_csv(ROOT/'hasil/ambang_bawaan_vs_oof.csv').set_index(['scenario','ambang'])
exp={('A','ambang_OOF'):30.43,('B','ambang_OOF'):32.35,('C','ambang_OOF'):34.82,('D','ambang_OOF'):37.50,
     ('A','ambang_0,5'):0.0,('B','ambang_0,5'):14.93,('C','ambang_0,5'):11.11,('D','ambang_0,5'):33.49}
for k,v in exp.items(): assert abs(a.loc[k,'F2']*100-v)<0.01,(k,a.loc[k,'F2'])
assert (a.loc[[('D','ambang_OOF')],['TP','FN','FP','TN']].iloc[0].tolist()==[18,12,102,526])
s=pd.read_csv(ROOT/'hasil/seleksi_fitur.csv').set_index('tag')
assert s.loc['semua 38','n']==38 and abs(s.loc['semua 38','F2']*100-37.50)<0.01
assert abs(s.loc['top-30 gain','oof']-0.2978)<5e-4 and abs(s.loc['top-30 gain','F2']*100-39.09)<0.01
assert s.oof.idxmax()=='top-30 gain'
print('analisis tambahan sesuai naskah')
