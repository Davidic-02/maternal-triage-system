import os, sys
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
from common import *
from stats import *
import pickle
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
R={}
M=pickle.load(open(OUTDIR+"/main.pkl","rb"))
df,Xtr,Xte,ytr,yte,r=M["df"],M["Xtr"],M["Xte"],M["ytr"],M["yte"],M["r"]
y=(np.asarray(yte)==2).astype(int); p=r["p_test"][:,1]; thr=r["thr"]
Ftr,Fte=featurize(Xtr,Xte)   # raw (unnormalised) features for rules
src_te=Xte.source.values
# ---------- A: main model + base learners + baselines ----------
preds={}; probs={}
preds["Stacking ensemble (Youden threshold)"]=(p>=thr).astype(int); probs["Stacking ensemble (Youden threshold)"]=p
preds["Stacking ensemble (0.5)"]=(p>=0.5).astype(int); probs["Stacking ensemble (0.5)"]=p
names={"rf":"Random Forest","xgb":"XGBoost","svm":"Support Vector Machine","lgbm":"LightGBM"}
for (k,_),est in zip(r["model"].estimators,r["model"].estimators_):
    pp=est.predict_proba(r["Bn"])[:,1]; probs[names[k]]=pp; preds[names[k]]=(pp>=0.5).astype(int)
lr=LogisticRegression(max_iter=5000,class_weight="balanced").fit(r["An"],r["ya"])
pp=lr.predict_proba(r["Bn"])[:,1]; probs["Logistic regression alone"]=pp; preds["Logistic regression alone"]=(pp>=0.5).astype(int)
F=Fte
htn=((F.SystolicBP>=140)|(F.DiastolicBP>=90)).astype(int).values
preds["Rule: BP >= 140/90"]=htn
rule2=(((F.SystolicBP>=140)|(F.DiastolicBP>=90))|(F.BloodSugar>=7.8)|(F.HeartRate>=100)).astype(int).values
preds["Rule: BP >= 140/90 or glucose >= 7.8 mmol/L or HR >= 100"]=rule2
tC=(F.BodyTemp-32)*5/9
red=((F.SystolicBP<90)|(F.SystolicBP>160)|(F.DiastolicBP>100)|(F.HeartRate<40)|(F.HeartRate>120)|(tC<35)|(tC>38)).astype(int)
yel=(((F.SystolicBP>=150)&(F.SystolicBP<=160)).astype(int)+((F.DiastolicBP>=90)&(F.DiastolicBP<=100)).astype(int)
     +(((F.HeartRate>=100)&(F.HeartRate<=120))|((F.HeartRate>=40)&(F.HeartRate<50))).astype(int)+((tC>=35)&(tC<36)).astype(int))
meows=((red>=1)|(yel>=2)).astype(int).values
preds["Partial MEOWS trigger (BP, HR, temperature)"]=meows
probs["Shock Index alone"]=F.ShockIndex.values
si=(F.ShockIndex>=0.9).astype(int).values; preds["Rule: Shock Index >= 0.9"]=si
tab={}
for k,pr in preds.items():
    cm=cm_metrics(y,pr); e=dict(cm)
    if k in probs: e["auc"]=auc_ci(y,probs[k])
    e["f1_macro"]=boot_ci(lambda a,b: __import__("sklearn.metrics",fromlist=["f1_score"]).f1_score(a,b,average="macro"),y,pr,B=1000)
    tab[k]=e
k0="Stacking ensemble (Youden threshold)"
comp={}
for k in preds:
    if k==k0: continue
    c=dict(mcnemar(y,preds[k0],preds[k]))
    if k in probs and k!="Stacking ensemble (0.5)": c["delong"]=delong(y,p,probs[k])
    comp[k]=c
R["test_table"]=tab; R["comparisons"]=comp; R["threshold"]=thr
# ---------- C: PPV/NPV at PHC prevalences ----------
se=tab[k0]["sens"][0]; sp=tab[k0]["spec"][0]
R["ppv_npv_prev"]={str(pr):ppv_npv(se,sp,pr) for pr in (0.05,0.10,0.20,0.30,0.433)}
# ---------- calibration ----------
R["calib_main"]=calib(y,p)
# ---------- D: per-source ----------
ps={}
for s in ["futh","first_mercy","tim_unity","mendeley","kaggle","LOCAL (all three Nigerian hospitals)"]:
    m=np.isin(src_te,["futh","first_mercy","tim_unity"]) if s.startswith("LOCAL") else src_te==s
    yy=y[m]; e=cm_metrics(yy,(p[m]>=thr).astype(int)); e["n"]=int(m.sum()); e["n_high"]=int(yy.sum())
    e["auc"]=auc_ci(yy,p[m]) if 0<yy.sum()<len(yy) else None
    ps[s]=e
R["per_source"]=ps
# ---------- F: source predictability ----------
from sklearn.model_selection import cross_val_score, StratifiedKFold
Fall,_=featurize(df.drop(columns=["RiskLevel"]),df.drop(columns=["RiskLevel"]).iloc[:5])
srcall=df.source.values
acc=cross_val_score(RandomForestClassifier(200,random_state=42),Fall.values,srcall,cv=StratifiedKFold(5,shuffle=True,random_state=42))
R["source_predictability"]=dict(cv_acc=float(acc.mean()),majority=float(pd.Series(srcall).value_counts(normalize=True).max()))
pickle.dump(dict(R=R,preds=preds,probs=probs,y=y),open(OUTDIR+"/A.pkl","wb"))
import json
def conv(o):
    if isinstance(o,(np.floating,)): return float(o)
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,np.ndarray): return o.tolist()
    return str(o)
json.dump(R,open(OUTDIR+"/A.json","w"),indent=1,default=conv)
for k,e in tab.items():
    print(f"{k[:55]:55s} acc {e['acc'][0]:.4f} ({e['acc'][1]:.3f}-{e['acc'][2]:.3f}) sens {e['sens'][0]:.3f} spec {e['spec'][0]:.3f} auc {e.get('auc',[np.nan])[0]:.4f} F1 {e['f1_macro'][0]:.4f}")
for k,c in comp.items(): print(k[:45], "McNemar", c["a_only"],c["b_only"],round(c["p"],4), "DeLong p", round(c["delong"]["p"],4) if "delong" in c else "")
print(json.dumps(R["ppv_npv_prev"]),"\n",R["calib_main"])
for s,e in ps.items(): print(s, e["n"], e["n_high"], "acc %.3f sens %.3f spec %.3f"%(e["acc"][0],e["sens"][0],e["spec"][0]), "auc", None if e["auc"] is None else round(e["auc"][0],3))
print(R["source_predictability"])
