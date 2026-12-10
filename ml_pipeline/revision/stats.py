import os, sys
import numpy as np
from scipy import stats
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.linear_model import LogisticRegression

def wilson(k,n,z=1.959964):
    if n==0: return (np.nan,np.nan,np.nan)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (p,c-h,c+h)

def cm_metrics(y,pred):
    tp=int(((y==1)&(pred==1)).sum()); fn=int(((y==1)&(pred==0)).sum())
    tn=int(((y==0)&(pred==0)).sum()); fp=int(((y==0)&(pred==1)).sum())
    return dict(tp=tp,fn=fn,tn=tn,fp=fp,
        acc=wilson(tp+tn,len(y)), sens=wilson(tp,tp+fn), spec=wilson(tn,tn+fp),
        ppv=wilson(tp,tp+fp), npv=wilson(tn,tn+fn), fnr=wilson(fn,tp+fn))

def boot_ci(fn, y, *arrs, B=2000, seed=42):
    rng=np.random.default_rng(seed); n=len(y); vals=[]
    for _ in range(B):
        i=rng.integers(0,n,n)
        if y[i].min()==y[i].max(): continue
        vals.append(fn(y[i],*[a[i] for a in arrs]))
    v=np.array(vals); return (fn(y,*arrs), np.percentile(v,2.5), np.percentile(v,97.5))

# DeLong (Sun & Xu fast implementation)
def _midrank(x):
    J=np.argsort(x); Z=x[J]; N=len(x); T=np.zeros(N); i=0
    while i<N:
        j=i
        while j<N and Z[j]==Z[i]: j+=1
        T[i:j]=0.5*(i+j-1)+1; i=j
    T2=np.empty(N); T2[J]=T; return T2
def delong(y, p1, p2):
    pos=y==1; m=pos.sum(); n=(~pos).sum()
    aucs=[]; V10=[]; V01=[]
    for p in (p1,p2):
        x=p[pos]; z=p[~pos]
        tx=_midrank(x); tz=_midrank(z); txz=_midrank(np.concatenate([x,z]))
        auc=(txz[:m].sum()-m*(m+1)/2)/(m*n); aucs.append(auc)
        V10.append((txz[:m]-tx)/n); V01.append(1-(txz[m:]-tz)/m)
    S10=np.cov(np.vstack(V10)); S01=np.cov(np.vstack(V01)); S=S10/m+S01/n
    d=aucs[0]-aucs[1]; var=S[0,0]+S[1,1]-2*S[0,1]
    z=d/np.sqrt(var) if var>0 else 0.0
    se1=np.sqrt(S[0,0])
    return dict(auc1=aucs[0],auc2=aucs[1],diff=d,p=2*stats.norm.sf(abs(z)),
                auc1_ci=(aucs[0]-1.96*se1,aucs[0]+1.96*se1))
def auc_ci(y,p):
    r=delong(y,p,p); return (r["auc1"],)+tuple(r["auc1_ci"])

def mcnemar(y,pa,pb):
    a=(pa==y); b=(pb==y)
    n01=int((a&~b).sum()); n10=int((~a&b).sum())
    p=stats.binomtest(n01,n01+n10,0.5).pvalue if n01+n10>0 else 1.0
    return dict(a_only=n01,b_only=n10,p=p)

def calib(y,p,bins=10):
    edges=np.linspace(0,1,bins+1); ece=0
    for lo,hi in zip(edges[:-1],edges[1:]):
        m=(p>=lo)&((p<hi) if hi<1 else (p<=hi))
        if m.any(): ece+=m.mean()*abs(y[m].mean()-p[m].mean())
    lg=np.log(np.clip(p,1e-6,1-1e-6)/np.clip(1-p,1e-6,1))
    lr=LogisticRegression(C=1e6).fit(lg.reshape(-1,1),y)
    import statsmodels.api as sm
    citl=sm.GLM(y,np.ones((len(y),1)),family=sm.families.Binomial(),offset=lg).fit().params[0]
    return dict(ece=ece,brier=brier_score_loss(y,p),slope=lr.coef_[0][0],
                intercept_joint=lr.intercept_[0],citl=citl,mean_p=p.mean(),prev=y.mean())

def ppv_npv(sens,spec,prev):
    ppv=sens*prev/(sens*prev+(1-spec)*(1-prev)); npv=spec*(1-prev)/(spec*(1-prev)+(1-sens)*prev)
    return ppv,npv

def net_benefit(y,p,ts):
    n=len(y); out=[]
    for t in ts:
        pr=p>=t; tp=((pr)&(y==1)).sum(); fp=((pr)&(y==0)).sum()
        out.append(tp/n-fp/n*t/(1-t))
    return np.array(out)
