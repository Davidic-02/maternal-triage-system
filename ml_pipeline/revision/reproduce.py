import os, sys
import os, sys, json, pickle, warnings
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
warnings.filterwarnings("ignore")
ML = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ML); sys.path.insert(0, ML)
import numpy as np, pandas as pd
from src.feature_engineering import run_feature_engineering
from src.balancing import apply_smote
from src.train import normalize_features, train_model
from sklearn.metrics import roc_curve, accuracy_score, roc_auc_score
os.makedirs("/tmp/mdl", exist_ok=True)
X_train, X_test, y_train, y_test = run_feature_engineering()
print(X_train.columns.tolist(), X_train.shape, X_test.shape)
X_res, y_res = apply_smote(X_train, y_train)
print("after smote", pd.Series(y_res).value_counts().to_dict())
Xtr_n, Xte_n = normalize_features(X_res, X_test, params_path="/tmp/mdl/scaler.json")
model = train_model(Xtr_n, y_res)
pos = int(max(model.classes_))
p_tr = model.predict_proba(Xtr_n)[:,1]
fpr,tpr,thr = roc_curve((y_res==pos).astype(int), p_tr)
t = float(thr[np.argmax(tpr-fpr)])
p = model.predict_proba(Xte_n)[:,1]
y = (np.asarray(y_test)==pos).astype(int)
pred = (p>=t).astype(int)
print("thr", t, "acc", accuracy_score(y,pred), "auc", roc_auc_score(y,p))
pickle.dump(dict(model=model, X_train=X_train, X_test=X_test, y_train=y_train, y_test=y_test,
    X_res=X_res, y_res=y_res, Xtr_n=Xtr_n, Xte_n=Xte_n, thr=t), open(OUTDIR+"/repro.pkl","wb"))
