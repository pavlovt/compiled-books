# The scikit-learn Workflow

scikit-learn is the standard library for classical machine learning. Its great virtue is that everything has the same shape: a scaler, a random forest and a whole chain of preprocessing steps are used through the same few methods. Learn the workflow once and every model in Part II fits into it. This chapter is about that workflow, and about the one mistake it is designed to prevent, leakage.

## The estimator API

Every object in the library is an **estimator**: you create it with settings, then call `fit` with data.

| Method | Who has it | Does |
|---|---|---|
| `fit(X, y)` | all | learn from data |
| `predict(X)` | models | return labels or numbers |
| `predict_proba(X)` | most classifiers | return class probabilities |
| `transform(X)` | transformers | return changed features |
| `fit_transform(X)` | transformers | fit, then transform |
| `score(X, y)` | models | accuracy or R² |

A **transformer** prepares features; a **predictor** produces answers.

```python
import numpy as np
from sklearn.preprocessing import StandardScaler

X_train = np.array([[1.0], [2.0], [3.0]])
X_new = np.array([[4.0]])

scaler = StandardScaler()
scaler.fit(X_train)
print(scaler.mean_, scaler.scale_.round(3))
print(scaler.transform(X_new).round(3))
```

```text
[2.] [0.816]
[[2.449]]
```

Two conventions are worth knowing. The arguments you give to the constructor are **hyperparameters**, stored unchanged and readable with `get_params()`. Everything learned by `fit` ends with an underscore: `mean_`, `coef_`, `classes_`.

```python
from sklearn.linear_model import LogisticRegression

model = LogisticRegression(C=0.5)
print(model.get_params()["C"])
print(hasattr(model, "coef_"))
model.fit([[0], [1], [2], [3]], [0, 0, 1, 1])
print(hasattr(model, "coef_"), model.classes_)
print(model.predict([[0.2], [2.8]]))
```

```text
0.5
False
True [0 1]
[0 1]
```

`X` is always two-dimensional, `(samples, features)`, even with one feature. `y` is one-dimensional. A DataFrame works as `X`, and the model then remembers the column names in `feature_names_in_` and complains if you later pass different ones.

> **Coming from JS/TS.** Think of `fit` as a constructor that needs data. An unfitted estimator is a configured but empty object, and calling `predict` on it raises `NotFittedError`.

## Splitting the data

You need data for three jobs, and each row may do only one:

| Set | Used for | How often |
|---|---|---|
| training | fitting parameters | constantly |
| validation | choosing models and settings | many times |
| test | the final estimate | once |

If you choose between ten models using the test set, the winner's test score is optimistic: it won partly by luck on those rows.

```python
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split

X, y = load_breast_cancer(return_X_y=True, as_frame=True)

X_rest, X_test, y_rest, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=0
)
X_train, X_val, y_train, y_val = train_test_split(
    X_rest, y_rest, test_size=0.25,
    stratify=y_rest, random_state=0,
)
print(len(X_train), len(X_val), len(X_test))
print(round(y_train.mean(), 3), round(y_test.mean(), 3))
```

```text
341 114 114
0.628 0.632
```

`0.25` of the remaining 80% is 20% of the total, giving a 60/20/20 split. `stratify` keeps the share of each class the same. With little data, **cross-validation** (Chapter 8) replaces the fixed validation set.

### Splits that must not be random

A random split assumes rows are independent. Two common cases are not:

- **Groups.** Several rows per patient or customer. If one patient is in both sets, the model recognises the patient. Split by group, with `GroupShuffleSplit`.
- **Time.** To predict the future, train on the past and test on the later period. `train_test_split(..., shuffle=False)` does this for data already in date order.

```python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

X = np.arange(8).reshape(-1, 1)
patient = np.array([1, 1, 2, 2, 3, 3, 4, 4])

splitter = GroupShuffleSplit(
    n_splits=1, test_size=0.5, random_state=0
)
train, test = next(splitter.split(X, groups=patient))
print(np.unique(patient[train]).tolist())
print(np.unique(patient[test]).tolist())
```

```text
[1, 2]
[3, 4]
```

## Baselines

Before any real model, find out what no model achieves. `DummyClassifier` and `DummyRegressor` ignore the features:

```python
from sklearn.datasets import load_wine
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_wine(return_X_y=True)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, random_state=0
)

for model in (
    DummyClassifier(),
    LogisticRegression(max_iter=10_000),
    make_pipeline(StandardScaler(), LogisticRegression()),
):
    model.fit(X_train, y_train)
    name = type(model).__name__
    print(f"{name:20} {model.score(X_test, y_test):.3f}")
```

```text
DummyClassifier      0.400
LogisticRegression   0.956
Pipeline             1.000
```

The baseline says what "no skill" looks like. The second line shows that an unscaled logistic regression does reasonably once allowed enough iterations, and the third that scaling does better with the default settings. A good baseline is not only a dummy: the current rule in production, or a single obvious feature, is often the number that matters.

## Preprocessing

Models need numbers, without gaps, usually on comparable scales.

### Numbers

| Transformer | Result |
|---|---|
| `StandardScaler` | mean 0, standard deviation 1 |
| `MinMaxScaler` | range 0 to 1 |
| `RobustScaler` | uses median and quartiles, resists outliers |
| `SimpleImputer` | fills missing values |

Linear models, k-nearest neighbours, support vector machines and neural networks care about scale. Trees do not, because they only compare a feature with a threshold.

```python
import numpy as np
from sklearn.impute import SimpleImputer

X = np.array([[1.0, 10.0], [np.nan, 20.0], [5.0, np.nan]])
imputer = SimpleImputer(
    strategy="median", add_indicator=True
)
print(imputer.fit_transform(X))
print(imputer.statistics_)
```

```text
[[ 1. 10.  0.  0.]
 [ 3. 20.  1.  0.]
 [ 5. 15.  0.  1.]]
[ 3. 15.]
```

`add_indicator=True` appends columns that mark which values were missing.

### Categories

Text categories become numbers. **One-hot encoding** makes one 0/1 column per category:

```python
import pandas as pd
from sklearn.preprocessing import (
    OneHotEncoder, OrdinalEncoder
)

train = pd.DataFrame({"city": ["Sofia", "Varna", "Sofia"]})
new = pd.DataFrame({"city": ["Varna", "Ruse"]})

onehot = OneHotEncoder(
    handle_unknown="ignore", sparse_output=False
).fit(train)
print(onehot.get_feature_names_out())
print(onehot.transform(new))

ordinal = OrdinalEncoder(
    handle_unknown="use_encoded_value", unknown_value=-1
).fit(train)
print(ordinal.transform(new).ravel())
```

```text
['city_Sofia' 'city_Varna']
[[0. 1.]
 [0. 0.]]
[ 1. -1.]
```

`handle_unknown` matters: production data will contain a category you did not train on, and without it that is an error. One-hot suits linear models. **Ordinal** encoding, one integer per category, suits trees, or categories with a real order (`low`, `medium`, `high`, passed through the `categories` argument). For a linear model it would invent an order that is not there.

## Pipelines

A **pipeline** chains transformers and ends in a model. Calling `fit` fits each step on the output of the previous one; `predict` transforms and then predicts.

A real table has both kinds of column, so `ColumnTransformer` routes each group to its own preprocessing (tip: `make_column_selector(dtype_include=...)` selects columns by dtype automatically, and `.set_output(transform="pandas")` preserves column names through a pipeline). Save this as `titanic.py`:

<!-- file: titanic.py -->
```python
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import (
    OneHotEncoder, StandardScaler
)

data = sns.load_dataset("titanic")
numeric = ["age", "fare", "sibsp", "parch"]
categorical = ["sex", "embarked", "pclass"]

X = data[numeric + categorical]
y = data["survived"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, random_state=0
)

prepare = ColumnTransformer([
    ("num", make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
    ), numeric),
    ("cat", make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore"),
    ), categorical),
])

model = Pipeline([
    ("prepare", prepare),
    ("classify", LogisticRegression(max_iter=1000)),
])
model.fit(X_train, y_train)
```

```python
from titanic import X_test, X_train, model, y_test

print(len(X_train), len(X_test))
print(round(model.score(X_test, y_test), 3))
names = model["prepare"].get_feature_names_out()
print(len(names))
print(*names[:5], sep="\n")
```

```text
668 223
0.789
12
num__age
num__fare
num__sibsp
num__parch
cat__sex_female
```

The data are the passengers of the Titanic, with missing ages and ports. Note that the raw DataFrame goes in, gaps and text included. Steps are addressed by name, as in `model["prepare"]`.

Columns not listed in the transformer are dropped. `remainder="passthrough"` keeps them.

### Predicting for one new record

Because the preprocessing is part of the model, new data needs no separate code:

```python
import pandas as pd

from titanic import model

passenger = pd.DataFrame([{
    "age": None, "fare": 7.25, "sibsp": 0, "parch": 0,
    "sex": "male", "embarked": "S", "pclass": 3,
}])
print(model.predict(passenger))
print(model.predict_proba(passenger).round(3))
```

```text
[0]
[[0.912 0.088]]
```

A missing age is filled with the training median, exactly as during training. This is the difference between a notebook result and something you can deploy.

## Data leakage

**Leakage** is information in training that will not be there in real use. It gives excellent scores and a model that fails. The sneaky form is preprocessing fitted on all the data. Here the labels are pure noise, so nothing can be predicted, and an honest score is chance, 0.5, give or take the luck of only 100 samples:

```python
import numpy as np
from sklearn.feature_selection import SelectKBest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline

rng = np.random.default_rng(0)
X = rng.normal(size=(100, 2000))
y = rng.integers(0, 2, size=100)

X_picked = SelectKBest(k=20).fit_transform(X, y)
wrong = cross_val_score(
    LogisticRegression(), X_picked, y, cv=5
)
right = cross_val_score(
    make_pipeline(SelectKBest(k=20), LogisticRegression()),
    X, y, cv=5,
)
print(f"wrong {wrong.mean():.2f}")
print(f"right {right.mean():.2f}")
```

```text
wrong 0.78
right 0.59
```

The first version chose the 20 features most related to `y` using **every** row, then measured on some of those same rows. It reports a skill that does not exist. The pipeline repeats the selection inside each training fold.

The rule is absolute: **anything that learns from data goes inside the pipeline**, including imputation, scaling, encoding, feature selection and oversampling.

The other forms of leakage are found by thinking:

- a feature recorded after the outcome;
- an id or timestamp that encodes the label (patients of the sickest ward have high ids);
- duplicate or near-duplicate rows on both sides;
- future information in time-series features.

A score that is surprisingly good is a bug until shown otherwise.

## Regression

Predicting a number uses the same code with a different model and metrics. California housing is downloaded on first use:

```python
from sklearn.datasets import fetch_california_housing
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

X, y = fetch_california_housing(
    return_X_y=True, as_frame=True
)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, random_state=0
)
for model in (
    DummyRegressor(),
    LinearRegression(),
    HistGradientBoostingRegressor(random_state=0),
):
    model.fit(X_train, y_train)
    mae = mean_absolute_error(y_test, model.predict(X_test))
    print(f"{type(model).__name__:30} "
          f"R2 {model.score(X_test, y_test):5.2f} "
          f"MAE {mae:.3f}")
```

```text
DummyRegressor                 R2 -0.00 MAE 0.914
LinearRegression               R2  0.59 MAE 0.537
HistGradientBoostingRegressor  R2  0.83 MAE 0.313
```

For a regressor, `score` is **R²**: the share of the variation explained. 0 means no better than always predicting the mean, 1 is perfect, and it can be negative. The **mean absolute error** is in the units of the target, here hundreds of thousands of dollars, which is easier to explain to anyone.

## Saving a model

A fitted pipeline is a Python object. To use it in another process, save it.

```python
import joblib

from titanic import X_test, model

joblib.dump(model, "titanic.joblib")
loaded = joblib.load("titanic.joblib")
same = loaded.predict(X_test) == model.predict(X_test)
print(same.all())
```

```text
True
```

Two warnings. `joblib` and `pickle` files **execute code when loaded**, so never load one from an untrusted source. And they depend on the library version: a model saved with one scikit-learn version may fail, or behave differently, in another. Save the versions next to the model.

**skops** is a safer format that refuses to construct types you have not approved:

```python
import skops.io as sio

from titanic import X_test, model

sio.dump(model, "titanic.skops")
unknown = sio.get_untrusted_types(file="titanic.skops")
print(unknown)
loaded = sio.load("titanic.skops", trusted=["numpy.dtype"])
print(loaded.predict(X_test)[:5])
```

```text
['numpy.dtype']
[0 0 0 0 0]
```

Always inspect `unknown` first and pass an **explicit allow-list** of types you actually expect, as shown above; passing `trusted=unknown` blindly defeats the safety check.

## Sharp edges

**`fit_transform` on test data.** It refits on the test set. Use `transform`.

**`max_iter` warnings.** A `ConvergenceWarning` usually means the features need scaling.

**Randomness.** Without `random_state`, splits and many models change on every run.

**Column order.** With arrays instead of DataFrames, swapped columns give silent nonsense. Keep names.

**High scores.** Check for leakage before celebrating.

## Mental model checklist

- `fit` learns; `predict` and `transform` apply.
- Learned attributes end in `_`.
- Train fits, validation chooses, test reports once.
- Split by group or time when rows are related.
- Start with a dummy baseline.
- Everything that learns from data lives in the pipeline.
- Save the whole pipeline with its versions.

## Key takeaways

- One API covers transformers and models.
- `ColumnTransformer` gives numbers and categories their own treatment.
- A pipeline makes preprocessing part of the model, both in validation and in production.
- Leakage inflates scores; pipelines prevent the preprocessing kind, thought prevents the rest.
- R² and mean absolute error describe regression.
- Pickle-based files run code; prefer skops for sharing.

## Review Questions

1. What do `fit`, `transform` and `predict` do?
2. What does a trailing underscore on an attribute mean?
3. What happens if you call `predict` before `fit`?
4. What shape must `X` have with a single feature?
5. What is each of the three data sets used for?
6. Why does choosing among many models on the test set make its score optimistic?
7. In a 20% test split followed by a 25% validation split, what share is training?
8. When must you split by group? By time?
9. What does `DummyClassifier` predict?
10. Which models care about feature scale, and which do not?
11. What does `add_indicator=True` do?
12. Why set `handle_unknown` on an encoder?
13. When is ordinal encoding wrong?
14. What does a `ColumnTransformer` do with columns that are not listed?
15. How does a pipeline treat new data with a missing value?
16. In the noise example, why did the wrong version score well above 0.5?
17. Name two forms of leakage that a pipeline cannot prevent.
18. What does an R² of 0 mean? Can R² be negative?
19. Why is mean absolute error easy to explain?
20. Why is loading a `joblib` file a security matter?
21. What should be saved next to a model file?
22. What does `skops` do differently?
23. What is wrong with `scaler.fit_transform(X_test)`?
24. What does `stratify` do?
25. What does `get_feature_names_out` return after a column transformer?
26. What should you suspect when a score is much better than expected?
