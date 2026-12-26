# Supervised Learning Models

**Supervised** learning means learning from examples with known answers. **Classification** predicts a category and **regression** a number. This chapter walks through the model families you will meet, what each one assumes, and when to choose it. The code is nearly identical for all of them, so the knowledge that matters is how they behave.

## A common test bed

Two-dimensional data lets us see what a model can and cannot express. `make_moons` gives two interleaved half circles, which no straight line separates. Save this as `moons.py`:

<!-- file: moons.py -->
```python
from sklearn.datasets import make_moons
from sklearn.model_selection import train_test_split

X, y = make_moons(n_samples=600, noise=0.25, random_state=0)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)

def report(model):
    model.fit(X_train, y_train)
    print(f"train {model.score(X_train, y_train):.3f}  "
          f"test {model.score(X_test, y_test):.3f}")
```

> **Coming from JS/TS.** Think of scikit-learn model families as interchangeable implementations of one strategy interface (`fit` / `predict` / `score`). One naming quirk: **logistic regression** is a *classifier*, not a regressor—for 3+ classes (**multiclass**), `predict_proba` returns shape `(n_samples, n_classes)`, one probability per class.

## Linear models

A linear model computes a weighted sum of the features plus an intercept.

### Linear regression

```python
import numpy as np
from sklearn.linear_model import LinearRegression

rng = np.random.default_rng(0)
X = rng.uniform(0, 10, size=(200, 2))
y = (3 * X[:, 0] - 2 * X[:, 1] + 5
     + rng.normal(0, 1, 200))

model = LinearRegression().fit(X, y)
print(model.coef_.round(2), round(model.intercept_, 2))
```

```text
[ 3.03 -1.94] 4.52
```

It comes close to the true weights, 3 and -2, and intercept, 5. Each **coefficient** says how much the prediction changes when that feature grows by one unit, **with the others held fixed**.

It assumes the relationship is a straight line. When it is not, add transformed features, such as `x²` or `log(x)`, and the model stays linear in its weights:

```python
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures

x = np.linspace(-3, 3, 50).reshape(-1, 1)
y = x.ravel() ** 2

line = LinearRegression().fit(x, y)
curve = make_pipeline(
    PolynomialFeatures(degree=2), LinearRegression()
).fit(x, y)
print(round(line.score(x, y), 3))
print(round(curve.score(x, y), 3))
```

```text
0.0
1.0
```

### Logistic regression

Despite the name, this is a **classifier**. It computes a weighted sum and squashes it into a probability with the **sigmoid** function:

```python
import numpy as np

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

for z in (-4, -1, 0, 1, 4):
    print(z, round(float(sigmoid(z)), 3))
```

```text
-4 0.018
-1 0.269
0 0.5
1 0.731
4 0.982
```

The **decision boundary**, where the probability is 0.5, is a straight line (in more dimensions, a flat plane). On the moons it cannot follow the curve:

```python
from sklearn.linear_model import LogisticRegression

from moons import report

report(LogisticRegression())
```

```text
train 0.882  test 0.853
```

It is fast, hard to overfit, gives sensible probabilities and can be explained. It is the right first model for a classification problem, and often the last.

### Regularisation

With many features, or correlated ones, the weights can grow large to fit noise. **Regularisation** adds a penalty on their size.

- **L2** (`Ridge`, and the default in logistic regression) shrinks all weights towards zero.
- **L1** (`Lasso`) pushes some weights exactly to zero, which selects features.
- **Elastic net** mixes both.

```python
import numpy as np
from sklearn.linear_model import (
    Lasso, LinearRegression, Ridge
)

rng = np.random.default_rng(0)
X = rng.normal(size=(40, 10))
y = 2 * X[:, 0] - X[:, 1] + rng.normal(0, 1, 40)

for model in (
    LinearRegression(), Ridge(alpha=5.0), Lasso(alpha=0.2)
):
    model.fit(X, y)
    print(f"{type(model).__name__:16}",
          model.coef_[:4].round(2),
          (model.coef_ == 0).sum())
```

```text
LinearRegression [ 2.43 -1.09 -0.25 -0.05] 0
Ridge            [ 2.03 -0.97 -0.2  -0.17] 0
Lasso            [ 2.15 -0.89 -0.   -0.  ] 7
```

Only the first two features matter. The plain regression gives weight to the noise features as well; ridge shrinks them; lasso removes most of them. `alpha` sets the strength. In `LogisticRegression` the setting is `C`, the **inverse**: smaller `C` means stronger regularisation. Scale the features first, or the penalty treats them unequally.

## Nearest neighbours

**k-nearest neighbours** stores the training data. To predict, it finds the `k` closest samples and takes a vote, or an average.

```python
from sklearn.neighbors import KNeighborsClassifier

from moons import report

for k in (1, 15, 300):
    print(f"k={k:3}", end="  ")
    report(KNeighborsClassifier(n_neighbors=k))
```

```text
k=  1  train 1.000  test 0.893
k= 15  train 0.962  test 0.893
k=300  train 0.773  test 0.740
```

With `k=1` every training point is its own nearest neighbour, so training accuracy is perfect and the boundary follows the noise. A very large `k` smooths everything away. Here `k=15` does as well on new data as `k=1`, with a much smoother boundary, and `k=300` is clearly worse. This is the trade-off of **overfitting against underfitting** (high **variance** vs high **bias**), controlled by one number.

k-NN needs scaled features (`make_moons` happens to give both axes a similar scale, which is why the bare call above works), is slow to predict on large data and degrades with many features, because in high dimensions everything is far from everything. It returns in Chapter 18 as vector search.

## Support vector machines

A **support vector machine** looks for the boundary with the widest margin between the classes. With a **kernel**, usually the radial basis function (`rbf`), it draws curved boundaries:

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from moons import report

report(make_pipeline(StandardScaler(), SVC(kernel="rbf")))
report(
    make_pipeline(StandardScaler(), SVC(kernel="linear"))
)
```

```text
train 0.942  test 0.873
train 0.882  test 0.853
```

SVMs work well on small and medium data sets. Training time grows quickly with the number of samples, and probabilities are not given directly.

## Decision trees

A **decision tree** asks a series of yes/no questions about single features and ends in a leaf that gives the answer.

```python
from sklearn.datasets import load_iris
from sklearn.tree import DecisionTreeClassifier, export_text

iris = load_iris()
tree = DecisionTreeClassifier(max_depth=2, random_state=0)
tree.fit(iris.data, iris.target)
print(export_text(tree, feature_names=iris.feature_names))
```

```text
|--- petal width (cm) <= 0.80
|   |--- class: 0
|--- petal width (cm) >  0.80
|   |--- petal width (cm) <= 1.75
|   |   |--- class: 1
|   |--- petal width (cm) >  1.75
|   |   |--- class: 2
```

The algorithm picks, at each node, the question that best separates the classes, and repeats. Trees need no scaling, handle non-linear effects and combinations of features, and a small one can be read by anyone.

Their weakness is that a deep tree memorises:

```python
from sklearn.tree import DecisionTreeClassifier

from moons import report

for depth in (1, 4, None):
    print(f"depth {depth}:", end=" ")
    report(DecisionTreeClassifier(
        max_depth=depth, random_state=0
    ))
```

```text
depth 1: train 0.822  test 0.800
depth 4: train 0.931  test 0.860
depth None: train 1.000  test 0.860
```

With no limit it scores perfectly on training data and no better on new data: the extra depth only memorised noise. A single tree is also **unstable**: change a few rows and the questions change.

## Random forests

A **random forest** fixes both problems by training many trees, each on a random resample of the rows and considering a random subset of features at each split, then averaging their votes. The errors of different trees partly cancel. This is **bagging**.

```python
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=2000, n_features=20, n_informative=8,
    flip_y=0.05, random_state=0,
)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)
for n in (1, 10, 200):
    forest = RandomForestClassifier(
        n_estimators=n, random_state=0, n_jobs=-1
    ).fit(X_train, y_train)
    print(f"{n:3} trees: "
          f"test {forest.score(X_test, y_test):.3f}")
```

```text
  1 trees: test 0.770
 10 trees: test 0.860
200 trees: test 0.902
```

Forests work well with little tuning. More trees never make them overfit more; they only cost time. `n_jobs=-1` uses all CPU cores.

## Gradient boosting

**Boosting** also combines many trees, but builds them **in sequence**. Each new small tree is fitted to the errors left by those before it, and adds a small correction.

```text
prediction = tree1 + rate * tree2 + rate * tree3 + ...
```

It is, on most tabular problems, the most accurate of the classical methods. The price is that it can overfit, so the number of trees and the **learning rate** must be chosen together: a smaller rate needs more trees.

```python
from sklearn.ensemble import HistGradientBoostingClassifier

from moons import report

for iters in (5, 50, 500):
    print(f"{iters:3} rounds:", end=" ")
    report(HistGradientBoostingClassifier(
        max_iter=iters, learning_rate=0.1,
        early_stopping=False, random_state=0,
    ))
```

```text
  5 rounds: train 0.971  test 0.893
 50 rounds: train 0.982  test 0.900
500 rounds: train 1.000  test 0.887
```

After a point, more rounds raise the training score while the test score stalls or falls. **Early stopping** watches a held-back part of the training data and stops when it no longer improves:

```python
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier

X, y = make_classification(
    n_samples=20_000, n_features=20, random_state=0
)
model = HistGradientBoostingClassifier(
    max_iter=2000,
    early_stopping=True,
    validation_fraction=0.1,
    n_iter_no_change=10,
    random_state=0,
).fit(X, y)
print(model.n_iter_ < 2000, model.n_iter_)
```

```text
True 58
```

### HistGradientBoosting, XGBoost, LightGBM

Three good implementations share the same idea. All of them group feature values into bins (histograms), which makes them fast, handle missing values natively, and accept categorical features.

| | `HistGradientBoosting` | XGBoost | LightGBM |
|---|---|---|---|
| comes with | scikit-learn | `xgboost` | `lightgbm` |
| tree growth | best leaf first | level by level by default | best leaf first |
| GPU | no | yes | yes, with a special build |
| main size setting | `max_leaf_nodes` | `max_depth` | `num_leaves` |

All three work with the scikit-learn API:

<!-- approx -->
```python
import time

from lightgbm import LGBMClassifier
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

X, y = make_classification(
    n_samples=100_000, n_features=30,
    n_informative=15, random_state=0,
)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)
for model in (
    HistGradientBoostingClassifier(random_state=0),
    XGBClassifier(random_state=0),
    LGBMClassifier(random_state=0, verbose=-1),
):
    start = time.perf_counter()
    model.fit(X_train, y_train)
    seconds = time.perf_counter() - start
    print(f"{type(model).__name__:30} "
          f"{model.score(X_test, y_test):.3f} "
          f"{seconds:5.1f} s")
```

Their accuracy is usually close (on an RTX 3060 / desktop CPU, all three finish in roughly a second to a few seconds with accuracy around 0.90–0.96). Start with the one built in; switch when you need a feature or speed that another offers. Differences from better features are far larger than differences between libraries.

### Missing values and categories

Boosted trees accept `nan` directly and learn which side of each split the gaps should go to. Categorical columns can be passed as pandas `category` dtype (XGBoost requires `enable_categorical=True` for pandas categoricals, whereas `HistGradientBoosting` uses `categorical_features="from_dtype"` and LightGBM detects them automatically):

```python
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

X = pd.DataFrame({
    "size": [50.0, None, 70.0, 80.0] * 25,
    "area": pd.Categorical(
        ["centre", "suburb"] * 50
    ),
})
y = [200, 150, 260, 210] * 25
model = HistGradientBoostingRegressor(
    categorical_features="from_dtype", random_state=0
).fit(X, y)
print(model.predict(X.head(4)).round(0))  # API shape demo
```

```text
[200. 150. 260. 210.]
```

## Understanding a model

### Coefficients

A linear model's weights can be read once features are standardised, so that they share a unit:

```python
from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

data = load_breast_cancer()
model = make_pipeline(
    StandardScaler(), LogisticRegression()
).fit(data.data, data.target)

weights = model[-1].coef_[0]
order = abs(weights).argsort()[::-1]
for i in order[:4]:
    print(f"{data.feature_names[i]:22} {weights[i]:+.2f}")
```

```text
worst texture          -1.32
radius error           -1.29
worst radius           -1.03
area error             -1.00
```

Target 1 here means benign, so a negative weight means that larger values point to malignant. With correlated features the weight is shared among them in arbitrary ways, so read these as hints.

### Importances

Trees and forests offer `feature_importances_`, which is computed on training data and favours features with many distinct values. **Permutation importance** is better: shuffle one column of the **test** set and see how much the score drops.

```python
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(0)
n = 1000
useful = rng.normal(size=n)
noise_id = rng.uniform(size=n)
X = np.column_stack([useful, noise_id])
y = (useful + rng.normal(0, 1, n) > 0).astype(int)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)
forest = RandomForestClassifier(random_state=0).fit(
    X_train, y_train
)
print("built-in:", forest.feature_importances_.round(2))
result = permutation_importance(
    forest, X_test, y_test, n_repeats=20, random_state=0
)
print("permutation:", result.importances_mean.round(2))
```

```text
built-in: [0.65 0.35]
permutation: [0.21 0.01]
```

The second column is pure noise. The built-in measure still credits it, because trees find many places to split a continuous number. Permutation importance on unseen data shows it is worthless.

Importance says what the **model** uses, not what causes the outcome. If umbrellas predict rain, taking them away will not bring sunshine.

## Choosing

| Situation | Start with |
|---|---|
| need to explain it | logistic or linear regression, small tree |
| general tabular data | gradient boosting |
| little data, many features | regularised linear model |
| small data, curved boundary | SVM or k-NN |
| little time to tune | random forest |

Then compare them properly (Chapter 8) on your own data. No model wins everywhere.

## Sharp edges

**Unscaled features** ruin k-NN, SVM and regularised linear models, without any error.

**Extrapolation.** Trees cannot predict outside the range they saw: a forest trained on prices up to 500,000 never predicts 600,000. Linear models extrapolate, sometimes wildly.

**Trusting importances.** Correlated features split the credit, and built-in tree importances are biased.

**Default settings** for boosting on small data overfit easily.

## Mental model checklist

- Linear: a weighted sum, straight boundaries, readable.
- k-NN: similar inputs, similar answers.
- Tree: a cascade of thresholds.
- Forest: many independent trees averaged, reducing noise.
- Boosting: many small trees, each fixing the last errors.
- Every family has a knob for complexity.
- Importance is about the model, not the world.

## Key takeaways

- Start with a linear model, then try gradient boosting.
- L2 shrinks weights, L1 removes them; `C` is the inverse of the strength.
- Deep trees memorise; forests average the noise away.
- Boosting is accurate and needs early stopping.
- Use permutation importance on held-out data.

## Review Questions

1. How do classification and regression differ?
2. What does a coefficient of a linear regression mean?
3. How can a linear model fit a curve?
4. What does the sigmoid function do, and what is its value at 0?
5. What shape is the decision boundary of logistic regression?
6. What is the difference between L1 and L2 regularisation?
7. In `LogisticRegression`, what does a small `C` mean?
8. What happens in k-NN with `k=1`? With `k` equal to the training size?
9. Why does k-NN suffer with many features?
10. What does a kernel add to an SVM?
11. Why do trees not need feature scaling?
12. Why does an unlimited tree overfit?
13. What two sources of randomness does a random forest use?
14. Can more trees make a forest overfit more?
15. How does boosting differ from bagging?
16. Why are learning rate and number of rounds tuned together?
17. What is early stopping?
18. How do histogram-based boosting libraries handle missing values?
19. Why standardise before reading coefficients?
20. What is wrong with built-in tree importances?
21. How does permutation importance work?
22. Can a random forest predict a value larger than any in training?
23. Which model would you choose if a regulator requires an explanation?
24. Why does importance not imply cause?
