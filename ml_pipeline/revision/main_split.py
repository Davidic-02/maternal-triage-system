import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
from common import *
import pickle
t0=time.time()
df=build_clean(); Xtr,Xte,ytr,yte=split_default(df)
r=fit_eval(Xtr,ytr,Xte)
y=(np.asarray(yte)==2).astype(int); p=r["p_test"][:,1]
print("acc",accuracy_score(y,p>=r["thr"]),"auc",roc_auc_score(y,p),"thr",r["thr"],"time",time.time()-t0)
pickle.dump(dict(df=df,Xtr=Xtr,Xte=Xte,ytr=ytr,yte=yte,r=r),open(OUTDIR+"/main.pkl","wb"))
