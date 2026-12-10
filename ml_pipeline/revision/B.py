import os, sys
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
from common import *
from stats import *
import pickle, json
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sklearn.model_selection import StratifiedKFold, RepeatedStratifiedKFold
from sklearn.metrics import f1_score
R={}
M=pickle.load(open(OUTDIR+"/main.pkl","rb")); D=pickle.load(open(OUTDIR+"/deployed.pkl","rb"))
df,Xtr,Xte,ytr,yte=M["df"],M["Xtr"],M["Xte"],M["ytr"],M["yte"]
y=D["y"]; p=D["p"]; thr=D["thr"]; src_te=Xte.source.values
# SVM with .predict
m=D["model"]; svm=dict(zip([k for k,_ in m.estimators],m.estimators_))["svm"]
sp=svm.predict(M["r"]["Bn"]); sp=(sp==2).astype(int); cm=cm_metrics(y,sp)
R["svm_predict"]=dict(acc=cm["acc"],sens=cm["sens"],spec=cm["spec"],f1=f1_score(y,sp,average="macro"))
# per source deployed
ps={}
groups={"FUTH (tertiary)":["futh"],"First Mercy (private)":["first_mercy"],"Tim Unity (specialist)":["tim_unity"],
        "All Nigerian hospitals":["futh","first_mercy","tim_unity"],"Mendeley":["mendeley"],"Kaggle/UCI":["kaggle"]}
for g,ss in groups.items():
    mm=np.isin(src_te,ss); yy=y[mm]; e=cm_metrics(yy,(p[mm]>=thr).astype(int)); e["n"]=int(mm.sum()); e["n_high"]=int(yy.sum())
    e["auc"]=auc_ci(yy,p[mm]) if 0<yy.sum()<len(yy) else None; ps[g]=e
R["per_source"]=ps
def summ(yb,pp,t):
    cm=cm_metrics(yb,(pp>=t).astype(int)); c=calib(yb,pp) if len(np.unique(yb))==2 else {}
    return dict(n=len(yb),n_high=int(yb.sum()),acc=cm["acc"],sens=cm["sens"],spec=cm["spec"],
                auc=auc_ci(yb,pp) if 0<yb.sum()<len(yb) else None,thr=t,citl=c.get("citl"),slope=c.get("slope"),ece=c.get("ece"))
# LOSO
loso={}
allX=df.drop(columns=["RiskLevel"]); ally=df.RiskLevel.values
for g,ss in [("FUTH",["futh"]),("First Mercy",["first_mercy"]),("Tim Unity",["tim_unity"]),("Mendeley",["mendeley"]),("Kaggle/UCI",["kaggle"]),("All three Nigerian hospitals",["futh","first_mercy","tim_unity"])]:
    te=np.isin(allX.source.values,ss)
    rr=fit_eval(allX[~te],ally[~te],allX[te])
    yb=(ally[te]==2).astype(int); loso[g]=summ(yb,rr["p_test"][:,1],rr["thr"])
    print("LOSO",g,loso[g]["acc"][0],loso[g]["auc"])
R["loso"]=loso
# variants on default split
var={}
yb=(np.asarray(yte)==2).astype(int)
def run(name,**kw):
    rr=fit_eval(Xtr,ytr,Xte,**kw); var[name]=summ(yb,rr["p_test"][:,1],rr["thr"]); var[name]["p"]=rr["p_test"][:,1]
    print(name,var[name]["acc"][0],var[name]["auc"][0],var[name]["sens"][0],"citl",var[name]["citl"])
    return rr
run("Retrained as published (SMOTE, in-sample Youden)")
run("No SMOTE (class weights only)",smote=False)
rr=run("Youden threshold from out-of-fold training predictions",thr_mode="oof")
# target-sensitivity threshold from OOF train preds
from sklearn.metrics import roc_curve
pos=2; yb_tr=(rr["ya"]==pos).astype(int); fpr,tpr,t=roc_curve(yb_tr,rr["p_tr"])
t95=float(t[np.argmax(tpr>=0.95)]); pt=rr["p_test"][:,1]; cm95=cm_metrics(yb,(pt>=t95).astype(int))
R["target_sens_0.95"]=dict(thr=t95,sens=cm95["sens"],spec=cm95["spec"],acc=cm95["acc"],fn=cm95["fn"],fp=cm95["fp"])
common=["Age","SystolicBP","DiastolicBP","BodyTemp","HeartRate","PulsePressure","ShockIndex","MAP","HypertensionFlag","TachycardiaFlag","AgeRiskFlag"]
run("Source-ablated: vital signs common to all five sources only",feats=common)
run("Source-ablated: common vital signs + blood sugar",feats=common+["BloodSugar"])
run("Without BMI, Weight, Height and Diabetes-risk",feats=[f for f in FEATURES if f not in ("BMI","Weight","Height","DiabetesRisk")])
# corrected data
dfc=build_clean(corrected=True); Xtrc,Xtec,ytrc,ytec=split_default(dfc)
rc=fit_eval(Xtrc,ytrc,Xtec); ybc=(np.asarray(ytec)==2).astype(int)
var["Corrected data (implausible values removed, BMI computed from weight/height)"]=summ(ybc,rc["p_test"][:,1],rc["thr"])
print("corrected",var["Corrected data (implausible values removed, BMI computed from weight/height)"]["acc"],var["Corrected data (implausible values removed, BMI computed from weight/height)"]["auc"])
raw=build_clean()
lims=[("Age",12,55),("HeartRate",40,180),("Height",1.3,2.1),("Weight",30,200),("BodyTemp",93,108),("BMI",12,60)]
R["implausible_counts"]={c:int(((raw[c]<lo)|(raw[c]>hi)).sum()) for c,lo,hi in lims}
R["implausible_counts"]["Diastolic >= systolic"]=int((raw.DiastolicBP>=raw.SystolicBP).sum())
R["implausible_counts"]["Age > 50"]=int((raw.Age>50).sum())
R["variants"]={k:{kk:vv for kk,vv in v.items() if kk!="p"} for k,v in var.items()}
pickle.dump(dict(R=R,var=var),open(OUTDIR+"/B.pkl","wb"))
print(json.dumps(R["implausible_counts"]), R["target_sens_0.95"], R["svm_predict"])
