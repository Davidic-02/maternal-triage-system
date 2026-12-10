import os, sys
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
from common import *
from stats import *
import pickle, joblib
M=pickle.load(open(OUTDIR+"/main.pkl","rb")); r=M["r"]
m=joblib.load("models/stacking_model_binary.pkl")
y=(np.asarray(M["yte"])==2).astype(int)
p=m.predict_proba(r["Bn"])[:,1]; thr=0.8052579157719557
print("deployed acc",accuracy_score(y,p>=thr),"auc",roc_auc_score(y,p))
names={"rf":"Random Forest","xgb":"XGBoost","svm":"Support Vector Machine","lgbm":"LightGBM"}
probs={"Stacking ensemble":p}; preds={"Stacking ensemble":(p>=thr).astype(int)}
for (k,_),est in zip(m.estimators,m.estimators_):
    pp=est.predict_proba(r["Bn"])[:,1]; probs[names[k]]=pp; preds[names[k]]=(pp>=0.5).astype(int)
from sklearn.metrics import f1_score
for k in preds:
    cm=cm_metrics(y,preds[k]); a=auc_ci(y,probs[k])
    print(f"{k:24s} acc {cm['acc'][0]:.4f} [{cm['acc'][1]:.3f},{cm['acc'][2]:.3f}] sens {cm['sens'][0]:.4f} spec {cm['spec'][0]:.4f} F1 {f1_score(y,preds[k],average='macro'):.4f} AUC {a[0]:.4f} [{a[1]:.3f},{a[2]:.3f}] cm tp{cm['tp']} fn{cm['fn']} tn{cm['tn']} fp{cm['fp']}")
for k in preds:
    if k=="Stacking ensemble": continue
    mc=mcnemar(y,preds["Stacking ensemble"],preds[k]); dl=delong(y,p,probs[k])
    print(k, "McNemar stack-only-correct",mc["a_only"],"other-only",mc["b_only"],"p=%.3f"%mc["p"],"| AUC diff %.4f DeLong p=%.3f"%(dl["diff"],dl["p"]))
# paired bootstrap of accuracy difference vs LGBM
rng=np.random.default_rng(42); d=[]
for _ in range(2000):
    i=rng.integers(0,len(y),len(y)); d.append((preds["Stacking ensemble"][i]==y[i]).mean()-(preds["LightGBM"][i]==y[i]).mean())
print("acc diff stack-lgbm 95%CI",np.percentile(d,[2.5,97.5]))
print(calib(y,p))
cm=cm_metrics(y,preds["Stacking ensemble"]); print({k:v for k,v in cm.items()})
se,sp=cm["sens"][0],cm["spec"][0]
for pr in (0.05,0.1,0.2,0.3): print(pr, ppv_npv(se,sp,pr))
pickle.dump(dict(p=p,probs=probs,preds=preds,y=y,thr=thr,model=m),open(OUTDIR+"/deployed.pkl","wb"))
