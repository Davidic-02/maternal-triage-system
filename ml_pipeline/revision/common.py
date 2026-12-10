import os, sys
import os, sys, io, contextlib, warnings, json, time
warnings.filterwarnings("ignore")
ML = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ML); sys.path.insert(0, ML)
import numpy as np, pandas as pd
from src.data_loader import *
from src.preprocessing import (relabel_futh_mid, normalise_risk_labels, remove_duplicates,
    harmonize_features, encode_binary, encode_risk_label, impute_missing)
from src.feature_engineering import compute_bmi, compute_pulse_pressure, compute_clinical_features
from src.balancing import apply_smote
from src.train import build_stacking_ensemble
from sklearn.metrics import roc_curve, roc_auc_score, accuracy_score
from sklearn.model_selection import train_test_split

FEATURES = ["Age","SystolicBP","DiastolicBP","BloodSugar","BodyTemp","BMI","HeartRate","Weight","Height",
 "PreviousComplications","PreexistingDiabetes","GestationalDiabetes","PulsePressure","ShockIndex","MAP",
 "HypertensionFlag","TachycardiaFlag","DiabetesRisk","AgeRiskFlag"]
q = contextlib.redirect_stdout(io.StringIO())

def build_clean(mode="binary", corrected=False):
    B="data/raw"
    dfs=[load_futh_dataset(f"{B}/futh_dataset.csv"), load_mendeley_dataset(f"{B}/mendeley_dataset.csv"),
         load_kaggle_dataset(f"{B}/kaggle_dataset.csv"),
         load_hospital_dataset(f"{B}/First_Mercy_Hospital_155_Records.csv","first_mercy"),
         load_hospital_dataset(f"{B}/Tim_Unity_Hospital_105_Records.csv","tim_unity")]
    df=combine_datasets(*dfs)
    df["RiskLevel"]=df["RiskLevel"].astype(str).str.strip().str.lower()
    for c in ["SystolicBP","DiastolicBP","BloodSugar","HeartRate"]: df[c]=pd.to_numeric(df[c],errors="coerce")
    with contextlib.redirect_stdout(io.StringIO()):
        df=relabel_futh_mid(df); df=normalise_risk_labels(df)
        if mode=="binary": df=df[df.RiskLevel!="mid"].reset_index(drop=True)
        df=remove_duplicates(df)
    src=df.source.values
    df=harmonize_features(df)
    df=encode_binary(df,["PreviousComplications","PreexistingDiabetes","GestationalDiabetes"])
    df=encode_risk_label(df); keep=df.RiskLevel.notna().values
    df=df[keep].reset_index(drop=True); src=src[keep]
    df["source"]=src
    df=df.drop(columns=[c for c in ["MentalHealthStatus"] if c in df.columns])
    if corrected:
        # implausible values -> missing; BMI computed from weight/height BEFORE imputation
        for c,lo,hi in [("Age",12,55),("HeartRate",40,180),("Height",1.3,2.1),("Weight",30,200),
                        ("BodyTemp",93,108),("SystolicBP",60,250),("DiastolicBP",30,160),("BMI",12,60)]:
            df.loc[(df[c]<lo)|(df[c]>hi),c]=np.nan
        bad=df.DiastolicBP>=df.SystolicBP
        df.loc[bad,["SystolicBP","DiastolicBP"]]=np.nan
        m=df.BMI.isna()&df.Weight.notna()&df.Height.notna()
        df.loc[m,"BMI"]=df.loc[m,"Weight"]/df.loc[m,"Height"]**2
    return df

def split_default(df):
    X=df.drop(columns=["RiskLevel"]); y=df.RiskLevel
    return train_test_split(X,y,test_size=0.30,random_state=42,stratify=y)

def featurize(Xtr, Xte):
    Xtr=Xtr.drop(columns=["source"],errors="ignore"); Xte=Xte.drop(columns=["source"],errors="ignore")
    Xtr,med=impute_missing(Xtr); Xte,_=impute_missing(Xte,_medians=med)
    fb={'Weight':73.0,'Height':1.66,'BMI':23.0,'BloodSugar':7.0}
    Xtr=Xtr.fillna(fb).fillna(0); Xte=Xte.fillna(fb).fillna(0)
    with contextlib.redirect_stdout(io.StringIO()):
        out=[]
        for X in (Xtr,Xte):
            X=compute_bmi(X); X=compute_pulse_pressure(X); X=compute_clinical_features(X); out.append(X[FEATURES])
    return out[0], out[1]

def norm(Xtr, Xte):
    a=np.asarray(Xtr,float); b=np.asarray(Xte,float)
    mn=a.min(0); mx=a.max(0); sc=np.where(mx>mn,mx-mn,1.0)
    return (a-mn)/sc, (b-mn)/sc

def fit_eval(Xtr, ytr, Xte, smote=True, feats=None, model_fn=build_stacking_ensemble, thr_mode="insample"):
    Ftr,Fte=featurize(Xtr,Xte)
    if feats is not None: Ftr,Fte=Ftr[feats],Fte[feats]
    ytr=np.asarray(ytr)
    if smote: A,ya=apply_smote(Ftr,ytr)
    else: A,ya=Ftr.values,ytr
    An,Bn=norm(A,Fte)
    m=model_fn(); m.fit(An,ya)
    pos=int(max(m.classes_)) if len(m.classes_)==2 else None
    pte=m.predict_proba(Bn)
    res=dict(model=m, p_test=pte, An=An, ya=ya, Bn=Bn)
    if pos is not None:
        yb=(ya==pos).astype(int)
        if thr_mode=="insample":
            ptr=m.predict_proba(An)[:,1]
        else:
            from sklearn.model_selection import cross_val_predict, StratifiedKFold
            ptr=cross_val_predict(model_fn(),An,ya,cv=StratifiedKFold(5,shuffle=True,random_state=42),method="predict_proba")[:,1]
        fpr,tpr,t=roc_curve(yb,ptr); res["thr"]=float(t[np.argmax(tpr-fpr)]); res["p_tr"]=ptr
    return res
