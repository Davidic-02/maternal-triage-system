import os, sys
import os
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import pickle, json, numpy as np
from stats import *
from sklearn.metrics import f1_score
O=os.path.join(os.path.dirname(os.path.abspath(__file__)),"out")+"/"
D=pickle.load(open(O+"deployed.pkl","rb")); A=pickle.load(open(O+"A.pkl","rb")); M=pickle.load(open(O+"main.pkl","rb"))
B=pickle.load(open(O+"B.pkl","rb"))["R"]; C=json.load(open(O+"C.json"))
y=D["y"]; p=D["p"]; st=D["preds"]["Stacking ensemble"]
m=D["model"]; svm=dict(zip([k for k,_ in m.estimators],m.estimators_))["svm"]
rows=[]; 
def pc(t): return f"{t[0]:.3f} ({t[1]:.3f}–{min(t[2],1):.3f})"
def ac(t): return f"{t[0]:.3f} ({t[1]:.3f}–{min(t[2],1.0):.3f})"
def pv(x): return "<0.001" if x<0.001 else f"{x:.2f}"
cands=[("Stacking ensemble (deployed)",st,p),("LightGBM",D["preds"]["LightGBM"],D["probs"]["LightGBM"]),
 ("Random Forest",D["preds"]["Random Forest"],D["probs"]["Random Forest"]),("XGBoost",D["preds"]["XGBoost"],D["probs"]["XGBoost"]),
 ("Support Vector Machine",(svm.predict(M["r"]["Bn"])==1).astype(int),D["probs"]["Support Vector Machine"]),
 ("Logistic regression alone",A["preds"]["Logistic regression alone"],A["probs"]["Logistic regression alone"]),
 ("Rule: BP ≥ 140/90 mmHg",A["preds"]["Rule: BP >= 140/90"],None),
 ("Rule: BP ≥ 140/90 mmHg, glucose ≥ 7.8 mmol/L or HR ≥ 100 bpm",A["preds"]["Rule: BP >= 140/90 or glucose >= 7.8 mmol/L or HR >= 100"],None),
 ("Partial MEOWS trigger (BP, HR, temperature)",A["preds"]["Partial MEOWS trigger (BP, HR, temperature)"],None),
 ("Shock Index ≥ 0.9",A["preds"]["Rule: Shock Index >= 0.9"],A["probs"]["Shock Index alone"])]
T3=[]
for n,pr,pp in cands:
    cm=cm_metrics(y,pr); auc="–" if pp is None else ac(auc_ci(y,pp))
    if n.startswith("Stacking"): test="–"
    else:
        mc=mcnemar(y,st,pr)["p"]; dl=delong(y,p,pp)["p"] if pp is not None else None
        test=f"{pv(mc)}; {pv(dl)}" if dl is not None else f"{pv(mc)}; –"
    T3.append([n,pc(cm["acc"]),pc(cm["sens"]),pc(cm["spec"]),f"{f1_score(y,pr,average='macro'):.3f}",auc,test])
cm=cm_metrics(y,st)
T4=[["True positives / false negatives",f"{cm['tp']} / {cm['fn']}"],["True negatives / false positives",f"{cm['tn']} / {cm['fp']}"],
 ["Sensitivity (high risk)",pc(cm["sens"])],["Specificity",pc(cm["spec"])],["Positive predictive value",pc(cm["ppv"])],
 ["Negative predictive value",pc(cm["npv"])],["False-negative rate",pc(cm["fnr"])]]
for pr in (0.10,0.20,0.30):
    a,b=ppv_npv(cm["sens"][0],cm["spec"][0],pr); T4.append([f"PPV / NPV at {int(pr*100)}% high-risk prevalence",f"{a:.3f} / {b:.3f}"])
cv=C["repeated_cv"]; T5=[]
for k in ["Stacking ensemble","LightGBM","XGBoost","Random Forest","Support Vector Machine","Logistic regression"]:
    v=cv[k]; d="–" if k=="Stacking ensemble" else f"{-v['auc_diff_vs_stack'][0]:+.4f} ({pv(v['auc_diff_vs_stack'][1])})".replace("-","−")
    T5.append([k,f"{v['auc'][0]:.3f} ± {v['auc'][1]:.3f}",f"{v['acc'][0]:.3f} ± {v['acc'][1]:.3f}",f"{v['sens'][0]:.3f} ± {v['sens'][1]:.3f}",d])
ps=B["per_source"]; lo=B["loso"]; T6=[]
mp=[("Hospital A (tertiary)","FUTH (tertiary)","FUTH"),("Hospital B (private)","First Mercy (private)","First Mercy"),("Hospital C (specialist)","Tim Unity (specialist)","Tim Unity"),
    ("All three Nigerian hospitals","All Nigerian hospitals","All three Nigerian hospitals"),("Mendeley","Mendeley","Mendeley"),("Kaggle/UCI","Kaggle/UCI","Kaggle/UCI")]
def sh(t): return "–" if t is None else f"{t[0]:.2f} ({t[1]:.2f}–{min(t[2],1):.2f})"
T6.append(["Within the held-out test set (deployed model)","","","","",""])
for lab,a,b in mp:
    e=ps[a]; T6.append(["   "+lab,f"{e['n']} ({e['n_high']})",sh(e["acc"]),sh(e["sens"]),sh(e["spec"]),sh(e["auc"])])
T6.append(["Leave-one-source-out (pipeline retrained without the source)","","","","",""])
for lab,a,b in mp:
    f=lo[b]; T6.append(["   "+lab,f"{f['n']} ({f['n_high']})",sh(f["acc"]),sh(f["sens"]),sh(f["spec"]),sh(f["auc"])])
T7=[]
order=["Retrained as published (SMOTE, in-sample Youden)","No SMOTE (class weights only)","Youden threshold from out-of-fold training predictions",
 "Corrected data (implausible values removed, BMI computed from weight/height)","Without BMI, Weight, Height and Diabetes-risk",
 "Source-ablated: common vital signs + blood sugar","Source-ablated: vital signs common to all five sources only"]
lab7={"Retrained as published (SMOTE, in-sample Youden)":"Reference: retrained as published",
 "No SMOTE (class weights only)":"No oversampling (class weights only)",
 "Youden threshold from out-of-fold training predictions":"Threshold from out-of-fold training predictions",
 "Corrected data (implausible values removed, BMI computed from weight/height)":"Implausible values set to missing; BMI computed from weight and height",
 "Without BMI, Weight, Height and Diabetes-risk":"Without BMI, weight, height and Diabetes-risk score",
 "Source-ablated: common vital signs + blood sugar":"Vital signs shared by all sources + blood sugar",
 "Source-ablated: vital signs common to all five sources only":"Vital signs shared by all five sources only"}
for k in order:
    e=B["variants"][k]; T7.append([lab7[k],sh(e["acc"]),sh(e["sens"]),sh(e["spec"]),sh(e["auc"]),f"{e['citl']:.2f}".replace("-","−"),f"{e['slope']:.2f}"])
tc=C["three_class"]["results"]; T8=[]
for k in ["Stacking ensemble","LightGBM","XGBoost","Random Forest","Support Vector Machine"]:
    v=tc[k]; T8.append([k,f"{v['acc']:.3f}",f"{v['f1_low']:.3f}",f"{v['f1_mid']:.3f}",f"{v['rec_mid']:.3f}",f"{v['f1_high']:.3f}",f"{v['macro_f1']:.3f}"])
json.dump(dict(T3=T3,T4=T4,T5=T5,T6=T6,T7=T7,T8=T8,tc_counts=C["three_class"]["test_counts"],n3=C["three_class"]["n_total"],
  perm=C["perm_importance"][:6],t95=B["target_sens_0.95"],impl=B["implausible_counts"],srcpred=A["R"]["source_predictability"]),open(O+"tables.json","w"),indent=1,default=str)
for T in (T3,T4,T5,T6,T7,T8):
    for r in T: print(" | ".join(r))
    print()
