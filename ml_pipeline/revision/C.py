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
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.metrics import f1_score
from sklearn.inspection import permutation_importance
R={}
M=pickle.load(open(OUTDIR+"/main.pkl","rb")); D=pickle.load(open(OUTDIR+"/deployed.pkl","rb"))
df=M["df"]; y=D["y"]; p=D["p"]
m=D["model"]; svm=dict(zip([k for k,_ in m.estimators],m.estimators_))["svm"]
sp=(svm.predict(M["r"]["Bn"])==1).astype(int); cm=cm_metrics(y,sp)
R["svm_predict"]=dict(acc=cm["acc"][0],f1=f1_score(y,sp,average="macro"))
print("SVM predict",R["svm_predict"])
# repeated CV 5x5 on full modelling set
X=df.drop(columns=["RiskLevel"]); Y=df.RiskLevel.values
mk={"Stacking ensemble":build_stacking_ensemble,
 "Random Forest":lambda: RandomForestClassifier(n_estimators=200,random_state=42,class_weight="balanced"),
 "XGBoost":lambda: XGBClassifier(eval_metric="logloss",random_state=42),
 "Support Vector Machine":lambda: SVC(probability=True,kernel="rbf",random_state=42,class_weight="balanced"),
 "LightGBM":lambda: LGBMClassifier(n_estimators=200,random_state=42,class_weight="balanced",verbose=-1),
 "Logistic regression":lambda: LogisticRegression(max_iter=5000,class_weight="balanced")}
res={k:dict(auc=[],acc=[],sens=[]) for k in mk}
rk=RepeatedStratifiedKFold(n_splits=5,n_repeats=5,random_state=42)
for i,(a,b) in enumerate(rk.split(X,Y)):
    Ftr,Fte=featurize(X.iloc[a],X.iloc[b]); A,ya=apply_smote(Ftr,Y[a]); An,Bn=norm(A,Fte)
    yb=(Y[b]==2).astype(int)
    for k,f in mk.items():
        mm=f(); yy=(ya==2).astype(int) if k=="XGBoost" else ya
        mm.fit(An,yy); pp=mm.predict_proba(Bn)[:,1]
        res[k]["auc"].append(roc_auc_score(yb,pp)); res[k]["acc"].append(((pp>=0.5)==yb).mean()); res[k]["sens"].append(((pp>=0.5)&(yb==1)).sum()/yb.sum())
from scipy import stats as st
cv={}
for k,v in res.items():
    cv[k]={m2:(float(np.mean(x)),float(np.std(x))) for m2,x in v.items()}
    if k!="Stacking ensemble":
        d=np.array(res["Stacking ensemble"]["auc"])-np.array(v["auc"]); da=np.array(res["Stacking ensemble"]["acc"])-np.array(v["acc"])
        # Nadeau-Bengio corrected resampled t-test
        n_tr,n_te=len(Y)*0.8,len(Y)*0.2; J=len(d)
        def nb(dd):
            var=np.var(dd,ddof=1)*(1/J+n_te/n_tr); t=dd.mean()/np.sqrt(var); return float(2*st.t.sf(abs(t),J-1))
        cv[k]["auc_diff_vs_stack"]=(float(d.mean()),nb(d)); cv[k]["acc_diff_vs_stack"]=(float(da.mean()),nb(da))
    print(k,cv[k])
R["repeated_cv"]=cv
# DCA
ts=np.arange(0.02,0.61,0.01)
nb_stack=net_benefit(y,p,ts); nb_all=np.array([y.mean()-(1-y.mean())*t/(1-t) for t in ts])
A=pickle.load(open(OUTDIR+"/A.pkl","rb"))
nb_lr=net_benefit(y,A["probs"]["Logistic regression alone"],ts)
rule=A["preds"]["Rule: BP >= 140/90 or glucose >= 7.8 mmol/L or HR >= 100"]
nb_rule=np.array([((rule==1)&(y==1)).mean()-((rule==1)&(y==0)).mean()*t/(1-t) for t in ts])
R["dca"]=dict(ts=ts.tolist(),stack=nb_stack.tolist(),all=nb_all.tolist(),lr=nb_lr.tolist(),rule=nb_rule.tolist())
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10})
fig,ax=plt.subplots(figsize=(6.2,4.2))
ax.plot(ts,nb_stack,color="#1f5f8b",lw=2.2,label="Stacking ensemble")
ax.plot(ts,nb_lr,color="#8c8c8c",lw=1.6,ls="-.",label="Logistic regression alone")
ax.plot(ts,nb_rule,color="#c0392b",lw=1.6,ls=":",label="Rule: BP ≥140/90, glucose ≥7.8 mmol/L or HR ≥100")
ax.plot(ts,nb_all,color="black",lw=1,ls="--",label="Refer all")
ax.axhline(0,color="black",lw=0.8,label="Refer none")
ax.set_xlim(0.02,0.6); ax.set_ylim(-0.05,0.47)
ax.set_xlabel("Threshold probability for referral"); ax.set_ylabel("Net benefit")
ax.legend(fontsize=8,frameon=False,loc="upper right"); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(OUTDIR+"/fig_dca.png",dpi=300)
# permutation importance (deployed, test set, AUC)
pi=permutation_importance(m,M["r"]["Bn"],np.asarray(M["yte"]),scoring="roc_auc",n_repeats=30,random_state=42)
R["perm_importance"]=sorted([(FEATURES[i],float(pi.importances_mean[i]),float(pi.importances_std[i])) for i in range(len(FEATURES))],key=lambda x:-x[1])
print(R["perm_importance"][:8])
# three-class rerun
df3=build_clean(mode="multiclass"); X3=df3.drop(columns=["RiskLevel"]); Y3=df3.RiskLevel
a,b,ya3,yb3=train_test_split(X3,Y3,test_size=0.3,random_state=42,stratify=Y3)
r3=fit_eval(a,ya3,b); mod=r3["model"]; yb3=np.asarray(yb3)
tc={}
from sklearn.metrics import classification_report
def rep(pred):
    cr=classification_report(yb3,pred,labels=[0,1,2],output_dict=True,zero_division=0)
    return dict(acc=cr["accuracy"],f1_low=cr["0"]["f1-score"],f1_mid=cr["1"]["f1-score"],f1_high=cr["2"]["f1-score"],
                rec_mid=cr["1"]["recall"],macro_f1=cr["macro avg"]["f1-score"])
tc["Stacking ensemble"]=rep(mod.predict(r3["Bn"]))
inv=dict(zip(range(3),mod.classes_))
for (k,_),est in zip(mod.estimators,mod.estimators_):
    pr=np.array([inv[int(v)] for v in est.predict(r3["Bn"])]); tc[{"rf":"Random Forest","xgb":"XGBoost","svm":"Support Vector Machine","lgbm":"LightGBM"}[k]]=rep(pr)
R["three_class"]=dict(results=tc,test_counts=pd.Series(yb3).value_counts().to_dict(),n_total=len(df3),
    mid_by_source=pd.crosstab(df3.source,df3.RiskLevel).to_dict())
for k,v in tc.items(): print(k,{kk:round(vv,3) for kk,vv in v.items()})
print(R["three_class"]["test_counts"],R["three_class"]["n_total"])
json.dump(R,open(OUTDIR+"/C.json","w"),indent=1,default=float)
