#!/usr/bin/env python3
"""Train a first failure-risk classifier with chronological train/validation/test splits."""
from __future__ import annotations
import csv
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"/"ai4i2020"/"ai4i2020.csv"
MODEL_OUT=Path(__file__).resolve().parent/"models"/"ai4i_random_forest.joblib"
RESULTS_OUT=Path(__file__).resolve().parent/"results"/"baseline_metrics.json"
TARGET="Machine failure"
ID_COLUMNS={"UDI","Product ID"}
TARGET_COLUMNS={TARGET,"TWF","HDF","PWF","OSF","RNF"}


def load_rows(path:Path):
    with path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        rows=list(reader)
    if not rows:
        raise ValueError(f"No records found in {path}")
    fields=list(rows[0])
    if TARGET not in fields:
        raise ValueError(f"Missing target column {TARGET!r}; found {fields}")
    feature_fields=[c for c in fields if c not in ID_COLUMNS|TARGET_COLUMNS]
    # UCI's UDI is ordered sequentially; preserve it only to sort then split by time order.
    rows.sort(key=lambda r:int(r["UDI"]))
    x=[]; y=[]
    for r in rows:
        record={}
        for c in feature_fields:
            record[c]=r[c] if c=="Type" else float(r[c])
        x.append([record[c] for c in feature_fields]); y.append(int(r[TARGET]))
    return feature_fields,x,np.asarray(y,dtype=int)


def metrics(y,probs,threshold):
    pred=(probs>=threshold).astype(int)
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return {
        "rows":int(len(y)),"failures":int(y.sum()),"non_failures":int(len(y)-y.sum()),
        "threshold":float(threshold),"true_positives":int(tp),"false_positives":int(fp),
        "false_negatives":int(fn),"true_negatives":int(tn),
        "precision":float(precision_score(y,pred,zero_division=0)),
        "recall":float(recall_score(y,pred,zero_division=0)),
        "f1":float(f1_score(y,pred,zero_division=0)),
        "pr_auc":float(average_precision_score(y,probs)),
        "roc_auc":float(roc_auc_score(y,probs)) if len(np.unique(y))>1 else None,
    }


def main():
    feature_fields,x,y=load_rows(DATA)
    n=len(y); n_train=int(n*0.6); n_val=int(n*0.2)
    ix_train=np.arange(0,n_train); ix_val=np.arange(n_train,n_train+n_val); ix_test=np.arange(n_train+n_val,n)
    X_train=[x[i] for i in ix_train]; X_val=[x[i] for i in ix_val]; X_test=[x[i] for i in ix_test]
    y_train,y_val,y_test=y[ix_train],y[ix_val],y[ix_test]
    categorical=[feature_fields.index("Type")] if "Type" in feature_fields else []
    numeric=[i for i,c in enumerate(feature_fields) if c != "Type"]
    preprocess=ColumnTransformer([
        ("numeric",SimpleImputer(strategy="median"),numeric),
        ("categorical",Pipeline([("impute",SimpleImputer(strategy="most_frequent")),("onehot",OneHotEncoder(handle_unknown="ignore"))]),categorical),
    ])
    model=Pipeline([
        ("preprocess",preprocess),
        ("classifier",RandomForestClassifier(n_estimators=400,max_depth=8,min_samples_leaf=3,
            class_weight="balanced_subsample",random_state=42,n_jobs=-1)),
    ])
    model.fit(X_train,y_train)
    val_probs=model.predict_proba(X_val)[:,1]
    candidates=np.unique(np.r_[0.001,val_probs,0.999])
    val_f1=[f1_score(y_val,(val_probs>=t).astype(int),zero_division=0) for t in candidates]
    best=max(val_f1)
    threshold=float(max(t for t,score in zip(candidates,val_f1) if score==best))
    test_probs=model.predict_proba(X_test)[:,1]
    result={
        "dataset":"AI4I 2020 Predictive Maintenance Dataset (synthetic; UCI id 601)",
        "source":"https://doi.org/10.24432/C5HS5C",
        "license":"CC BY 4.0",
        "split":"Chronological by UDI: first 60% train, next 20% validation, final 20% test",
        "features":feature_fields,
        "excluded_columns":sorted(ID_COLUMNS|TARGET_COLUMNS),
        "model":"RandomForestClassifier(n_estimators=400,max_depth=8,min_samples_leaf=3,class_weight=balanced_subsample,random_state=42)",
        "threshold_selection":"Maximize F1 on validation set; tie-break toward higher threshold",
        "failure_prevalence":{"train":float(y_train.mean()),"validation":float(y_val.mean()),"test":float(y_test.mean())},
        "validation":metrics(y_val,val_probs,threshold),
        "test":metrics(y_test,test_probs,threshold),
        "warning":"Synthetic benchmark results are not evidence of real machine reliability. This model predicts a failure label for individual rows, not time-to-failure or a calibrated real-world maintenance probability.",
    }
    MODEL_OUT.parent.mkdir(parents=True,exist_ok=True); RESULTS_OUT.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,MODEL_OUT)
    RESULTS_OUT.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    print(f"\nModel saved to {MODEL_OUT.relative_to(ROOT)}")
    print(f"Metrics saved to {RESULTS_OUT.relative_to(ROOT)}")

if __name__=="__main__": main()
