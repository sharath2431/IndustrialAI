# Predictive Maintenance: AI4I 2020 Baseline

A first machine-failure classification model, built before adding any sensor-entry form.

## Dataset

Use the AI4I 2020 Predictive Maintenance Dataset from the [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset), DOI [10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C). UCI describes it as a synthetic, time-series dataset with 10,000 records. It is licensed CC BY 4.0; cite the dataset and credit UCI when sharing results.

The local CSV lives at `../data/ai4i2020/ai4i2020.csv` and is excluded from Git with the root `data/` ignore rule.

## Baseline design

- Target: `Machine failure`.
- Inputs: product type, air/process temperature, rotational speed, torque and tool wear.
- Excluded: UDI and Product ID (identifiers), and TWF/HDF/PWF/OSF/RNF (failure-mode labels that reveal the target).
- Split: preserve UCI's UDI order; first 60% train, next 20% validation, final 20% test. This is a simple chronological holdout.
- Model: imputation and one-hot encoding in a scikit-learn pipeline, followed by a class-weighted Random Forest.
- Operating threshold: selected by maximum validation F1, with ties resolved toward a higher threshold. The test set is evaluated only after threshold selection.
- Report: precision, recall, F1, PR-AUC, ROC-AUC, and confusion counts, with class prevalence shown.

AI4I failures are rare and the dataset is synthetic. A risk score is an experiment on this dataset, not a maintenance recommendation or a real-world probability. The model predicts row-level failure labels; it does not estimate remaining useful life or time until failure. Do not build a sensor form until the baseline and its limitations are understood.

## First chronological holdout result

The initial class-weighted Random Forest run used the first 60% of UDI-ordered records for training, the next 20% for validation and the final 20% for testing. The cutoff (0.429) was selected by validation F1 and then frozen.

| Test metric | Result |
|---|---:|
| Failure prevalence | 39 / 2,000 (1.95%) |
| Precision | 0.540 |
| Recall | 0.692 (27 found, 12 missed) |
| F1 | 0.607 |
| PR-AUC | 0.692 |
| ROC-AUC | 0.955 |
| False alarms | 23 / 1,961 non-failure rows |

Because failures are rare, PR-AUC, precision, recall and false-alarm counts are more informative than accuracy alone. The dataset is synthetic and the score is not a calibrated real-machine probability. This result is an educational benchmark, not a maintenance policy.

## Train and use the baseline

From the main project directory, rerun training and evaluation with:

```bash
.venv/bin/python predictive_maintenance/train_baseline.py
```

This writes the trained model to `predictive_maintenance/models/` and metrics to `predictive_maintenance/results/`. The trained model is ignored by Git; the metric JSON can be committed with the project.

To enter one sensor reading interactively and score it:

```bash
.venv/bin/python predictive_maintenance/predict_record.py
```

Or provide all fields in one command:

```bash
.venv/bin/python predictive_maintenance/predict_record.py --type M --air-temperature 298.1 --process-temperature 308.6 --rotational-speed 1551 --torque 42.8 --tool-wear 120
```

The result uses the validation-selected threshold and says whether to flag the row for human review. The score is a model output on synthetic benchmark data, not a calibrated probability for a real machine. This is a command-line prototype; a React sensor form belongs with the later application integration.

Dataset citation: Matzka, S. (2020), “Explainable Artificial Intelligence for Predictive Maintenance Applications,” International Conference on Artificial Intelligence for Industries; UCI dataset DOI 10.24432/C5HS5C.
