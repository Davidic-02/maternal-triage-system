import os, sys
import os
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import pickle, json, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from sklearn.metrics import roc_curve, precision_recall_curve, auc, confusion_matrix
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.spines.top":False,"axes.spines.right":False,
  "axes.edgecolor":"#555","axes.labelcolor":"#222","xtick.color":"#444","ytick.color":"#444"})
C=["#257de0","#f47230","#00b894","#f2a600","#ee7fac"]; INK="#222"; MUTED="#666"
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"out")+"/"
FEATURES=["Age","SystolicBP","DiastolicBP","BloodSugar","BodyTemp","BMI","HeartRate","Weight","Height",
 "PreviousComplications","PreexistingDiabetes","GestationalDiabetes","PulsePressure","ShockIndex","MAP",
 "HypertensionFlag","TachycardiaFlag","DiabetesRisk","AgeRiskFlag"]
D=pickle.load(open(OUT+"deployed.pkl","rb")); y=D["y"]
# ---------- Fig 1: data flow ----------
def box(ax,x,y0,w,h,txt,fc="#eef4fc",ec="#257de0",fs=8.2,bold=False):
    ax.add_patch(FancyBboxPatch((x,y0),w,h,boxstyle="round,pad=0.01,rounding_size=0.015",fc=fc,ec=ec,lw=1))
    ax.text(x+w/2,y0+h/2,txt,ha="center",va="center",fontsize=fs,color=INK,fontweight="bold" if bold else "normal",linespacing=1.35)
def arrow(ax,x1,y1,x2,y2): ax.annotate("",xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle="-|>",color=MUTED,lw=1))
fig,ax=plt.subplots(figsize=(7.2,6.4)); ax.set_xlim(-0.01,1.01); ax.set_ylim(0,1); ax.axis("off")
srcs=[("Hospital A\n(tertiary)\nn = 188\n159 H / 29 L","#fdf1ea","#f47230"),("Hospital B\n(private)\nn = 155\n62 H / 54 M / 39 L","#fdf1ea","#f47230"),
      ("Hospital C\n(specialist)\nn = 105\n40 H / 35 M / 30 L","#fdf1ea","#f47230"),("Mendeley\nn = 2,205\n699 H / 1,477 L\n29 unlabeled","#eef4fc","#257de0"),
      ("Kaggle/UCI\nn = 1,269\n343 H / 408 M / 518 L","#eef4fc","#257de0")]
w=0.183
for i,(t,fc,ec) in enumerate(srcs):
    x=0.006+i*0.2025; box(ax,x,0.82,w,0.16,t,fc,ec,fs=7.0); arrow(ax,x+w/2,0.82,x+w/2,0.765)
box(ax,0.15,0.68,0.70,0.08,"Pooled raw records: n = 3,922",bold=True)
box(ax,0.62,0.555,0.37,0.085,"Excluded: 29 unlabeled (Mendeley)\n28 Hospital A records relabeled mid risk",fc="#f5f5f5",ec="#999",fs=7.6)
arrow(ax,0.5,0.68,0.5,0.62); box(ax,0.15,0.545,0.44,0.075,"Labeled records: n = 3,893",fs=8)
box(ax,0.62,0.43,0.37,0.085,"Excluded: 525 mid-risk records\n(408 Kaggle/UCI, 54 Hospital B,\n35 Hospital C, 28 Hospital A)",fc="#f5f5f5",ec="#999",fs=7.6)
arrow(ax,0.37,0.545,0.37,0.495); box(ax,0.15,0.42,0.44,0.075,"Low/high records: n = 3,368",fs=8)
box(ax,0.62,0.305,0.37,0.085,"Excluded: 1,577 exact duplicates\n(1,007 Mendeley, 515 Kaggle/UCI,\n55 Hospital A)",fc="#f5f5f5",ec="#999",fs=7.6)
arrow(ax,0.37,0.42,0.37,0.37)
box(ax,0.15,0.275,0.44,0.095,"Modeling set: n = 1,791\n(1,016 low, 775 high; 276 from\nNigerian hospitals)",bold=False,fs=8)
arrow(ax,0.28,0.275,0.2,0.215); arrow(ax,0.46,0.275,0.6,0.215)
box(ax,0.02,0.08,0.40,0.135,"Training set: n = 1,253\n(711 low, 542 high)\nMedians, Min–Max limits and\nBorderlineSMOTE fitted here only",fs=7.8)
box(ax,0.50,0.08,0.48,0.135,"Held-out test set: n = 538\n(305 low, 233 high)\nNigerian hospitals 84, Mendeley 336,\nKaggle/UCI 118",fs=7.8)
ax.text(0.01,0.02,"H, high risk; M, mid risk; L, low risk. Stratified 70:30 random split (seed 42).",fontsize=7,color=MUTED)
fig.savefig(OUT+"fig1_flow.png",dpi=300,bbox_inches="tight"); plt.close(fig)
# ---------- Fig 2: architecture ----------
fig,ax=plt.subplots(figsize=(7.2,3.6)); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis("off")
box(ax,0.0,0.55,0.15,0.3,"Pooled\nmodeling set\n(n = 1,791)",fs=7.6)
box(ax,0.19,0.55,0.15,0.3,"Stratified\n70:30 split",fs=7.6); arrow(ax,0.15,0.7,0.19,0.7)
box(ax,0.38,0.62,0.17,0.25,"Training data only:\nmedian imputation,\nfeature engineering,\nBorderlineSMOTE,\nMin–Max scaling",fs=7)
arrow(ax,0.34,0.75,0.38,0.75)
for i,n in enumerate(["Random Forest","XGBoost","SVM (RBF)","LightGBM"]):
    box(ax,0.6,0.80-i*0.13,0.15,0.1,n,fs=7.4)
    arrow(ax,0.55,0.745,0.6,0.85-i*0.13); arrow(ax,0.75,0.85-i*0.13,0.79,0.6)
ax.text(0.675,0.93,"Level-1 base learners\n(5-fold out-of-fold predictions)",ha="center",fontsize=7,color=MUTED)
box(ax,0.79,0.43,0.2,0.3,"Level-2 meta-learner:\nsoft vote of XGBoost\nand logistic regression\n(inputs: out-of-fold\nprobabilities + 19\nscaled features)",fs=6.9,fc="#fdf1ea",ec="#f47230")
box(ax,0.79,0.08,0.2,0.2,"Decision threshold\n(Youden, training\ndata) → low / high",fs=7.2); arrow(ax,0.89,0.43,0.89,0.28)
box(ax,0.19,0.08,0.15,0.3,"Held-out\ntest set\n(n = 538)",fs=7.6); arrow(ax,0.265,0.55,0.265,0.38)
box(ax,0.43,0.08,0.3,0.2,"ONNX export → Flutter app:\non-device prediction, SHAP\nexplanation, suggested action",fs=7.2,fc="#eafaf5",ec="#00b894")
arrow(ax,0.79,0.18,0.73,0.18); arrow(ax,0.34,0.23,0.43,0.2)
fig.savefig(OUT+"fig2_arch.png",dpi=300,bbox_inches="tight"); plt.close(fig)
# ---------- Fig 4: SHAP by class ----------
sv=pickle.load(open(OUT+"shap.pkl","rb"))["sv"]; a=np.abs(sv)
lo=a[y==0].mean(0); hi=a[y==1].mean(0); order=np.argsort(lo+hi)[::-1][:12][::-1]
fig,ax=plt.subplots(figsize=(6.2,4.6)); yy=np.arange(len(order)); h=0.38
ax.barh(yy+h/2+0.01,hi[order],height=h,color=C[1],label="Truly high risk (n = 233)")
ax.barh(yy-h/2-0.01,lo[order],height=h,color=C[0],label="Truly low risk (n = 305)")
ax.set_yticks(yy); ax.set_yticklabels([FEATURES[i] for i in order]); ax.set_xlabel("Mean |SHAP value| (probability of high risk)")
ax.legend(frameon=False,loc="lower right",fontsize=8); ax.grid(axis="x",alpha=0.25)
fig.tight_layout(); fig.savefig(OUT+"fig4_shap.png",dpi=300); plt.close(fig)
json.dump({FEATURES[i]:[float(lo[i]),float(hi[i]),float(a[:,i].mean())] for i in range(19)},open(OUT+"shap_summary.json","w"),indent=1)
# ---------- Fig 6: all models ----------
names=["Stacking ensemble","LightGBM","Random Forest","XGBoost","Support Vector Machine"]
styles=["-","--","-.",":",(0,(5,1,1,1))]
fig=plt.figure(figsize=(7.2,10.2)); gs=fig.add_gridspec(4,6,height_ratios=[1.35,0.12,1.25,1.25],hspace=0.55,wspace=1.6)
a1=fig.add_subplot(gs[0,:3]); a2=fig.add_subplot(gs[0,3:]); a1b=fig.add_subplot(gs[1,:]); a1b.axis("off")
import joblib
M=pickle.load(open(OUT+"main.pkl","rb")); m=D["model"]; Bn=M["r"]["Bn"]
svm=dict(zip([k for k,_ in m.estimators],m.estimators_))["svm"]
predlab={k:D["preds"][k] for k in D["preds"]}; predlab["Support Vector Machine"]=(svm.predict(Bn)==1).astype(int)
for i,n in enumerate(names):
    pr=D["probs"][n]; f,t,_=roc_curve(y,pr); a1.plot(f,t,color=C[i],ls=styles[i],lw=1.6,label=f"{n} (AUC {auc(f,t):.3f})")
    pp,rr,_=precision_recall_curve(y,pr); a2.plot(rr,pp,color=C[i],ls=styles[i],lw=1.6)
a1.plot([0,1],[0,1],color="#bbb",lw=0.8); a1.set_xlabel("False positive rate"); a1.set_ylabel("True positive rate (sensitivity)"); a1.set_title("(a) ROC curves",fontsize=9,loc="left")
a2.set_xlabel("Recall (sensitivity)"); a2.set_ylabel("Precision (PPV)"); a2.set_ylim(0.4,1.02); a2.set_title("(b) Precision–recall curves",fontsize=9,loc="left")
h,l=a1.get_legend_handles_labels(); a1b.legend(h,l,loc="center",frameon=False,fontsize=7,ncol=3)
slots=[gs[2,0:2],gs[2,2:4],gs[2,4:6],gs[3,1:3],gs[3,3:5]]
cm_axes=[]
for i,n in enumerate(names):
    ax=fig.add_subplot(slots[i]); cm=confusion_matrix(y,predlab[n]); cm_axes.append(ax)
    ax.imshow(cm,cmap="Blues",vmin=0,vmax=320)
    for (r,c),v in np.ndenumerate(cm): ax.text(c,r,str(v),ha="center",va="center",fontsize=14,fontweight="bold",color="white" if v>160 else INK)
    ax.set_xticks([0,1]); ax.set_yticks([0,1]); ax.set_xticklabels(["Low","High"],fontsize=9); ax.set_yticklabels(["Low","High"],fontsize=9)
    ax.set_title(n.replace("Support Vector Machine","SVM").replace("Stacking ensemble","Stacking ensemble"),fontsize=10)
    ax.set_ylabel("Actual",fontsize=9); ax.set_xlabel("Predicted",fontsize=9)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.tick_params(length=0)
pos=cm_axes[0].get_position(); fig.text(0.07,pos.y1+0.03,"(c) Confusion matrices (n = 538)",fontsize=10)
fig.savefig(OUT+"fig6_models.png",dpi=300,bbox_inches="tight"); plt.close(fig)
# ---------- DCA ----------
R=json.load(open(OUT+"C.json"))["dca"]; ts=np.array(R["ts"])
fig,ax=plt.subplots(figsize=(6.2,4.6))
ax.plot(ts,R["stack"],color=C[0],lw=2,label="Stacking ensemble")
ax.plot(ts,R["lr"],color=C[2],lw=1.6,ls="-.",label="Logistic regression alone")
ax.plot(ts,R["rule"],color=C[1],lw=1.6,ls=":",label="Rule: BP ≥140/90, glucose ≥7.8 mmol/L or HR ≥100")
ax.plot(ts,R["all"],color="#444",lw=1,ls="--",label="Refer all"); ax.axhline(0,color="#444",lw=0.8,label="Refer none")
ax.set_xlim(0.02,0.6); ax.set_ylim(-0.05,0.47); ax.set_xlabel("Threshold probability for referral"); ax.set_ylabel("Net benefit")
ax.legend(frameon=False,fontsize=7.5,loc="upper center",bbox_to_anchor=(0.5,-0.16),ncol=2); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(OUT+"fig_dca.png",dpi=300); plt.close(fig)
print("ok")
