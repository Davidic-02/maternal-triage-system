import os, sys
import os, sys, json, pickle, warnings, io, contextlib
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
warnings.filterwarnings("ignore")
ML = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ML); sys.path.insert(0, ML)
import numpy as np, pandas as pd
from src.data_loader import *
from src.preprocessing import *
B="data/raw"
dfs=[load_futh_dataset(f"{B}/futh_dataset.csv"), load_mendeley_dataset(f"{B}/mendeley_dataset.csv"),
     load_kaggle_dataset(f"{B}/kaggle_dataset.csv"),
     load_hospital_dataset(f"{B}/First_Mercy_Hospital_155_Records.csv","first_mercy"),
     load_hospital_dataset(f"{B}/Tim_Unity_Hospital_105_Records.csv","tim_unity")]
for d in dfs:
    print(d.source.iloc[0], len(d), "raw labels:", d.RiskLevel.astype(str).str.strip().str.lower().value_counts().to_dict())
    print("   cols:", [c for c in d.columns if c!='source'])
df=combine_datasets(*dfs)
df["RiskLevel"]=df["RiskLevel"].astype(str).str.strip().str.lower()
for c in ["SystolicBP","DiastolicBP","BloodSugar","HeartRate"]: df[c]=pd.to_numeric(df[c],errors="coerce")
rows=[]
def snap(stage,d):
    t=pd.crosstab(d.source,d.RiskLevel); t["stage"]=stage; rows.append(t.reset_index())
snap("raw",df)
with contextlib.redirect_stdout(io.StringIO()): df=relabel_futh_mid(df)
snap("after FUTH relabel",df)
df=normalise_risk_labels(df)
df=df[df.RiskLevel!="mid"].reset_index(drop=True); snap("mid removed",df)
with contextlib.redirect_stdout(io.StringIO()): df=remove_duplicates(df)
snap("dedup",df)
src=df.source.copy()
df=harmonize_features(df); df=encode_binary(df,["PreviousComplications","PreexistingDiabetes","GestationalDiabetes"])
df=encode_risk_label(df); df=df.dropna(subset=["RiskLevel"]).reset_index(drop=True)
src=src.reset_index(drop=True)
out=pd.concat(rows).fillna(0)
print(out.to_string())
r=pickle.load(open(OUTDIR+"/repro.pkl","rb"))
tr_src=src.loc[r["X_train"].index]; te_src=src.loc[r["X_test"].index]
print("train by source:\n", pd.crosstab(tr_src, r["y_train"].values))
print("test by source:\n", pd.crosstab(te_src, r["y_test"].values))
# feature availability per source in final set
raw=pd.concat([d.assign(**{}) for d in dfs])
pickle.dump(dict(src=src,tr_src=tr_src,te_src=te_src,flow=out),open(OUTDIR+"/flow.pkl","wb"))
# cross-source exact duplicates on shared vitals
key=["Age","SystolicBP","DiastolicBP","BloodSugar","BodyTemp","HeartRate","RiskLevel"]
d2=combine_datasets(*dfs)
g=d2.groupby(key,dropna=False).source.nunique()
print("vital-sign tuples appearing in >1 source:", (g>1).sum())
