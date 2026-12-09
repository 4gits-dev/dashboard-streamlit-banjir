"""Bundle deployment hasil audit sensitivitas; eksperimen A–D tetap tersimpan."""
import hashlib,json
from xgboost import XGBClassifier
from model_pipeline import ROOT

def load_deployment_bundle(root=ROOT):
    meta=json.loads((root/'metadata_deployment.json').read_text())
    path=root/'model_deployment.json'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['model_sha256']:
        raise ValueError('Model deployment dan metadata tidak cocok.')
    model=XGBClassifier();model.load_model(path)
    if model.get_booster().feature_names!=meta['features']:
        raise ValueError('Urutan fitur deployment tidak cocok.')
    return model,meta
