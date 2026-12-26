# Evaluating and Tuning Models

Training a model is one line. Knowing whether it is any good is the job. This chapter is about choosing what to measure, measuring it in a way you can trust, and only then improving it. Most disappointing ML projects do not fail at `fit`; they fail because the number everyone watched was the wrong number.

## Accuracy is not enough

Take a fraud problem where 1 case in 50 is fraud. A model that always says "not fraud" is right 98% of the time and catches nothing. Save this as `fraud.py`:

<!-- file: fraud.py -->
```python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=20_000, n_features=10, n_informative=5,
    weights=[0.98], flip_y=0.0, class_sep=0.8,
    random_state=0,
)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, random_state=0
)
model = LogisticRegression(max_iter=1000).fit(
    X_train, y_train
)
```

```python
from sklearn.dummy import DummyClassifier

from fraud import X_test, X_train, model, y_test, y_train

dummy = DummyClassifier().fit(X_train, y_train)
print(y_test.sum(), len(y_test))
print(round(dummy.score(X_test, y_test), 3))
print(round(model.score(X_test, y_test), 3))
```

```text
100 5000
0.98
0.99
```

The two accuracies look almost the same. To see the difference, count the kinds of mistake.

## The confusion matrix

For a two-class problem there are four outcomes. The **positive** class is the one you are looking for.

| | predicted negative | predicted positive |
|---|---|---|
| **really negative** | true negative (TN) | false positive (FP) |
| **really positive** | false negative (FN) | true positive (TP) |

```python
from sklearn.metrics import confusion_matrix

from fraud import X_test, model, y_test

pred = model.predict(X_test)
cm = confusion_matrix(y_test, pred)
print(cm)
```

```text
[[4898    2]
 [  49   51]]
```

The rows are the truth and the columns the prediction. The model finds only a fraction of the frauds: the bottom row shows how many it misses.

## Precision, recall and F1

- **Precision** = TP / (TP + FP): of the cases flagged, how many were right?
- **Recall** = TP / (TP + FN): of the real positives, how many were found?
- **F1** is their harmonic mean, high only when both are.

```python
tp, fp, fn = 8, 2, 12
precision = tp / (tp + fp)
recall = tp / (tp + fn)
f1 = 2 * precision * recall / (precision + recall)
print(precision, recall, round(f1, 3))
```

```text
0.8 0.4 0.533
```

```python
from sklearn.metrics import classification_report

from fraud import X_test, model, y_test

print(classification_report(
    y_test, model.predict(X_test), digits=3
))
```

```text
              precision    recall  f1-score   support

           0      0.990     1.000     0.995      4900
           1      0.962     0.510     0.667       100

    accuracy                          0.990      5000
   macro avg      0.976     0.755     0.831      5000
weighted avg      0.990     0.990     0.988      5000
```

The `support` column is the number of real cases. The row for class 1 is the one that matters here. The **macro average** treats both classes as equally important; the **weighted average** is dominated by the common one.

> **Coming from JS/TS.** Think of a linter. Precision is how often a warning is a real problem; recall is how many real problems get a warning. A rule that warns on everything has perfect recall and is useless.

## Thresholds

`predict` calls something positive when the probability is at least 0.5. That number is a default, not a law. Lower it to catch more, at the price of more false alarms:

```python
from sklearn.metrics import precision_score, recall_score

from fraud import X_test, model, y_test

proba = model.predict_proba(X_test)[:, 1]
for threshold in (0.5, 0.2, 0.05, 0.01):
    pred = proba >= threshold
    print(
        f"{threshold:5}  flagged {pred.sum():4}  "
        f"precision {precision_score(y_test, pred):.2f}  "
        f"recall {recall_score(y_test, pred):.2f}"
    )
```

```text
  0.5  flagged   53  precision 0.96  recall 0.51
  0.2  flagged  107  precision 0.67  recall 0.72
 0.05  flagged  309  precision 0.28  recall 0.85
 0.01  flagged 1058  precision 0.09  recall 0.92
```

One model, many behaviours. (Above we inspect `X_test` only to illustrate the precision/recall trade-off—in real projects, always **choose the threshold on validation data, not the test set**, as shown next, from what the mistakes cost.)

### From costs to a threshold

Say a review of a flagged case costs 2 and a missed fraud costs 100. Total the cost for each threshold and take the cheapest:

```python
import numpy as np
from sklearn.model_selection import train_test_split

from fraud import X_train, y_train
from sklearn.linear_model import LogisticRegression

X_fit, X_val, y_fit, y_val = train_test_split(
    X_train, y_train, stratify=y_train, random_state=1
)
model = LogisticRegression(max_iter=1000).fit(X_fit, y_fit)
proba = model.predict_proba(X_val)[:, 1]

def cost(t):
    pred = proba >= t
    missed = ((y_val == 1) & ~pred).sum()
    return 2 * pred.sum() + 100 * missed

grid = np.linspace(0.005, 0.5, 100)
best = min(grid, key=cost)
print(round(float(best), 3), cost(best), cost(0.5))
```

```text
0.025 2170 4474
```

The theory from Chapter 5 gives the same answer in one line: flag when `p * 100 > 2`, that is above 0.02 (when *every* flagged case costs 2 to review; if only *false* positives cost 2 and misses cost 100, the threshold is `2 / (2 + 100) = 1/51`, about `0.0196`). That holds if the probabilities are **calibrated**—check with `brier_score_loss(y_val, proba)` and adjust with `CalibratedClassifierCV(model, method="sigmoid")` when needed. For related rows (such as multiple orders from the same customer), use `GroupKFold` so the same group never appears in both train and validation folds. scikit-learn can tune the threshold for you with `TunedThresholdClassifierCV`:

```python
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import make_scorer, recall_score
from sklearn.model_selection import (
    TunedThresholdClassifierCV
)

from fraud import X_test, X_train, y_test, y_train

def savings(y_true, y_pred):
    missed = ((y_true == 1) & (y_pred == 0)).sum()
    return -(2 * y_pred.sum() + 100 * missed)

tuned = TunedThresholdClassifierCV(
    LogisticRegression(max_iter=1000),
    scoring=make_scorer(savings),
).fit(X_train, y_train)
print(round(float(tuned.best_threshold_), 3))
print(round(recall_score(y_test, tuned.predict(X_test)), 2))
```

```text
0.03
0.88
```

## Curves

A **ROC curve** plots the true positive rate (recall) against the false positive rate as the threshold moves. The **area under it, ROC AUC**, is the probability that a random positive is scored above a random negative. 0.5 is guessing, 1 is perfect. It does not depend on any threshold.

The **precision-recall curve** plots precision against recall, and its area is the **average precision**. When positives are rare it is the more honest of the two, because it looks only at how good the flagged set is.

```python
from sklearn.metrics import (
    average_precision_score, roc_auc_score
)

from fraud import X_test, model, y_test

proba = model.predict_proba(X_test)[:, 1]
print(round(roc_auc_score(y_test, proba), 3))
print(round(average_precision_score(y_test, proba), 3))
print(round(y_test.mean(), 3))
```

```text
0.943
0.766
0.02
```

A high ROC AUC can go with a modest average precision. The last number is the baseline for average precision: what random guessing gets. Both take **probabilities or scores**, never hard labels.

## Imbalanced classes

Options when one class is rare, roughly in order of preference:

1. Keep the data and **move the threshold**.
2. Weight the classes: `class_weight="balanced"` makes mistakes on the rare class cost more during training.
3. Resample: oversample the rare class or undersample the common one, **only inside the training folds**.
4. Collect more examples of the rare class.

```python
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score

from fraud import X_test, X_train, y_test, y_train

for weight in (None, "balanced"):
    m = LogisticRegression(
        max_iter=1000, class_weight=weight
    ).fit(X_train, y_train)
    pred = m.predict(X_test)
    print(
        f"{str(weight):9} "
        f"precision {precision_score(y_test, pred):.2f} "
        f"recall {recall_score(y_test, pred):.2f}"
    )
```

```text
None      precision 0.96 recall 0.51
balanced  precision 0.14 recall 0.92
```

Weighting shifts the trade-off; it does not create information. It also distorts the probabilities, which matters if you use them.

## Calibration

A model is **calibrated** if, among cases given a probability of 0.3, about 30% are positive. Ranking can be excellent while the probabilities are wrong. Check by grouping predictions into bins:

```python
from sklearn.calibration import calibration_curve
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=20_000, random_state=0, flip_y=0.1
)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)
forest = RandomForestClassifier(
    n_estimators=100, random_state=0, n_jobs=-1
).fit(X_train, y_train)
proba = forest.predict_proba(X_test)[:, 1]
truth, predicted = calibration_curve(y_test, proba, n_bins=5)
for p, t in zip(predicted, truth):
    print(f"said {p:.2f}  was {t:.2f}")
```

```text
said 0.09  was 0.10
said 0.30  was 0.26
said 0.50  was 0.44
said 0.72  was 0.76
said 0.92  was 0.94
```

`CalibratedClassifierCV` wraps a model and learns a correction using cross-validation (`method="sigmoid"` or `"isotonic"`). The **Brier score**, the mean squared error of the probabilities, measures the result; lower is better.

## Regression metrics

| Metric | Meaning | Note |
|---|---|---|
| MAE | average size of the error | in the target's units |
| RMSE | root of mean squared error | punishes large misses |
| R² | share of variation explained | unitless |
| MAPE | average percentage error | breaks near zero |

```python
import numpy as np
from sklearn.metrics import (
    mean_absolute_error, r2_score, root_mean_squared_error
)

y = np.array([100.0, 200.0, 300.0, 400.0])
pred = np.array([110.0, 190.0, 310.0, 300.0])
print(mean_absolute_error(y, pred))
print(round(root_mean_squared_error(y, pred), 2))
print(round(r2_score(y, pred), 3))
```

```text
32.5
50.74
0.794
```

One miss of 100 raises RMSE far above MAE. Also plot the **residuals**, the errors, against the predictions: a pattern means the model is missing something.

## Cross-validation

A single split gives one noisy number. **k-fold cross-validation** cuts the training data into `k` parts, trains `k` times, each time testing on the part left out, and reports all the scores.

```python
from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_breast_cancer(return_X_y=True)
model = make_pipeline(
    StandardScaler(), LogisticRegression()
)
scores = cross_val_score(model, X, y, cv=5)
print(scores.round(3))
print(f"{scores.mean():.3f} +/- {scores.std():.3f}")
```

```text
[0.982 0.982 0.974 0.974 0.991]
0.981 +/- 0.007
```

The spread is as important as the mean. For classifiers, `cv=5` keeps class proportions (stratified). `cross_validate` returns several metrics at once, and training scores too:

```python
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import cross_validate
from sklearn.tree import DecisionTreeClassifier

X, y = load_breast_cancer(return_X_y=True)
r = cross_validate(
    DecisionTreeClassifier(random_state=0), X, y, cv=5,
    scoring=["accuracy", "roc_auc"],
    return_train_score=True,
)
for key in ("train_accuracy", "test_accuracy",
            "test_roc_auc"):
    print(f"{key:15} {r[key].mean():.3f}")
```

```text
train_accuracy  1.000
test_accuracy   0.917
test_roc_auc    0.916
```

A training score of 1.000 next to a much lower test score is the signature of overfitting.

### Groups and time

Use `GroupKFold` when rows come in groups, and `TimeSeriesSplit` for time, which always trains on the past and tests on what follows:

```python
import numpy as np
from sklearn.model_selection import TimeSeriesSplit

X = np.arange(12)
for train, test in TimeSeriesSplit(n_splits=3).split(X):
    print(train.tolist(), test.tolist())
```

```text
[0, 1, 2] [3, 4, 5]
[0, 1, 2, 3, 4, 5] [6, 7, 8]
[0, 1, 2, 3, 4, 5, 6, 7, 8] [9, 10, 11]
```

## Tuning hyperparameters

Try settings and score each with cross-validation.

```python
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import (
    GridSearchCV, train_test_split
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

X, y = load_breast_cancer(return_X_y=True)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, random_state=0
)
search = GridSearchCV(
    make_pipeline(StandardScaler(), SVC()),
    {"svc__C": [0.1, 1, 10, 100],
     "svc__gamma": [0.001, 0.01, 0.1]},
    cv=5,
    n_jobs=-1,
)
search.fit(X_train, y_train)
print(search.best_params_)
print(round(search.best_score_, 3))
print(round(search.score(X_test, y_test), 3))
```

```text
{'svc__C': 100, 'svc__gamma': 0.001}
0.988
0.958
```

`svc__C` means "the parameter `C` of the step named `svc`". After the search, the best settings are refitted on all the training data, and `search` acts as that model. `cv_results_` holds every attempt.

A grid grows multiplicatively: three parameters with five values each, times five folds, is 625 fits. **Random search** samples a fixed number of combinations, and usually finds a good one far sooner, because only a few parameters matter much:

```python
from scipy.stats import loguniform, randint
from sklearn.datasets import load_breast_cancer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import (
    RandomizedSearchCV, train_test_split
)

X, y = load_breast_cancer(return_X_y=True)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, random_state=0
)
search = RandomizedSearchCV(
    HistGradientBoostingClassifier(random_state=0),
    {
        "learning_rate": loguniform(0.01, 0.3),
        "max_leaf_nodes": randint(4, 64),
        "min_samples_leaf": randint(5, 50),
    },
    n_iter=15, cv=5, random_state=0, n_jobs=-1,
)
search.fit(X_train, y_train)
print(round(search.best_score_, 3))
print(sorted(search.best_params_))
```

```text
0.967
['learning_rate', 'max_leaf_nodes', 'min_samples_leaf']
```

(Exact CV score varies slightly with the train split; always score `search.best_estimator_` on `X_test, y_test` once at the end.)

**Successive halving** (`HalvingRandomSearchCV`; import `from sklearn.experimental import enable_halving_search_cv` first) gives every candidate a little data, keeps the best third and repeats with more. It saves time on large problems.

The best cross-validation score of a search is **optimistic**, since it is the maximum of many tries. The untouched test set gives the honest figure.

## Learning curves

Is it worth collecting more data? Train on growing amounts and compare:

```python
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import learning_curve

X, y = load_digits(return_X_y=True)
sizes, train, test = learning_curve(
    LogisticRegression(max_iter=5000), X / 16, y,
    train_sizes=[0.1, 0.3, 1.0], cv=5,
    shuffle=True, random_state=0,
)
for n, tr, te in zip(sizes, train, test):
    print(f"n={n:5} train {tr.mean():.3f} "
          f"test {te.mean():.3f}")
```

```text
n=  143 train 0.994 test 0.878
n=  431 train 0.992 test 0.916
n= 1437 train 0.987 test 0.929
```

- A large gap that shrinks with more data: **overfitting**. More data, or a simpler model, helps.
- Both scores low and close: **underfitting**. More data will not help; use better features or a more flexible model.

## Comparing models fairly

- Use the **same folds** for every model (same `cv` object with a fixed seed), and compare fold by fold.
- Look at the spread. A difference smaller than the variation between folds is noise.
- Tune each model with similar effort.
- Choose the metric **before** you look, from what the business pays for mistakes.
- Also weigh latency, memory, explainability and how hard it is to maintain. A model 0.2% better that costs ten times as much is usually the wrong choice.

## Sharp edges

**Scoring labels instead of probabilities** in `roc_auc_score` gives a lower, meaningless number.

**Oversampling before splitting** puts copies of a row in both train and test.

**Tuning against the test set**, one manual change at a time, wears it out.

**The wrong positive class.** `precision_score` assumes label 1 is positive. Set `pos_label` if not.

## Mental model checklist

- Accuracy hides rare-class failures.
- Precision is about flagged cases; recall about real ones.
- The threshold is a business choice.
- ROC AUC ranks; average precision is better for rare positives.
- Cross-validate and report the spread.
- Search on training data; report on the test set once.

## Key takeaways

- Start from the confusion matrix.
- Turn costs into a threshold, or tune it with `TunedThresholdClassifierCV`.
- Check calibration before trusting probabilities.
- Use group or time splits where rows are related.
- Random search beats a large grid; the best search score is optimistic.
- Learning curves say whether data or model is the limit.

## Review Questions

1. Why can 98% accuracy be worthless?
2. Which cell of the confusion matrix is a missed fraud?
3. Define precision and recall.
4. With TP 8, FP 2 and FN 12, what are precision and recall?
5. Why is F1 a harmonic mean rather than an average?
6. What is the difference between macro and weighted averages?
7. What happens to precision and recall when the threshold is lowered?
8. On which data should the threshold be chosen?
9. A false alarm costs 2 and a miss 100. Above what probability would you flag?
10. What does a ROC AUC of 0.5 mean?
11. Why prefer average precision for rare positives?
12. What is the average precision of random guessing?
13. What does `class_weight="balanced"` do, and what does it distort?
14. What does it mean to be calibrated?
15. What does the Brier score measure?
16. Why does RMSE exceed MAE when one error is large?
17. How does k-fold cross-validation work?
18. What does a perfect training score with a lower test score indicate?
19. How does `TimeSeriesSplit` differ from k-fold?
20. In `svc__C`, what do the two underscores mean?
21. Why is random search often more efficient than a grid?
22. Why is the best score from a search optimistic?
23. A learning curve shows both scores low and close. What helps?
24. Why choose the metric before looking at results?
