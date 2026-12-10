import os, sys
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import os
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUTDIR, exist_ok=True)
from common import *
import pickle, shap, time
from sklearn.cluster import KMeans
M=pickle.load(open(OUTDIR+"/main.pkl","rb")); D=pickle.load(open(OUTDIR+"/deployed.pkl","rb"))
m=D["model"]; An=M["r"]["An"]; Bn=M["r"]["Bn"]; y=D["y"]
bg=KMeans(16,random_state=42,n_init=10).fit(An).cluster_centers_
f=lambda X: m.predict_proba(X)[:,1]
t=time.time()
ex=shap.PermutationExplainer(f, bg)
sv=ex(Bn, max_evals=2*len(FEATURES)+1+200, batch_size=500, silent=True).values
print(sv.shape, time.time()-t)
pickle.dump(dict(sv=sv),open(OUTDIR+"/shap.pkl","wb"))
