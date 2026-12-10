# Revision analyses (JMRD submission 5381)

Scripts behind the new results in the revised MatriaCare manuscript: confidence
intervals and paired tests, baselines (logistic regression, rules, partial MEOWS),
per-source and leave-one-source-out results, sensitivity analyses, repeated
cross-validation, decision curves, the three-class rerun and Figures 1, 2, 4, 6 and 9.

Run from this folder (`ml_pipeline/revision/`), in this order:

1. `reproduce.py`  – reruns the published pipeline (94.98% accuracy)
2. `main_split.py` – saves the train/test split used by the later scripts
3. `flow.py`       – record counts by source and class (Figure 1, Table 2)
4. `analysis.py`   – baselines, per-source results, source predictability
5. `deployed.py`   – CIs, McNemar and DeLong tests on `models/stacking_model_binary.pkl`
6. `B.py`          – leave-one-source-out, no-SMOTE, out-of-fold threshold, corrected data, ablations
7. `C.py`          – repeated 5x5 CV, decision curves, permutation importance, three-class rerun
8. `shapfig.py`, `figs.py`, `tables.py` – SHAP values, figures and table values

`common.py` and `stats.py` are shared helpers. Outputs go to `revision/out/`.

Tested with Python 3.13, scikit-learn 1.6.1, XGBoost 2.1.4, LightGBM 4.5.0,
imbalanced-learn 0.12.4, SHAP 0.49.1 and statsmodels.
