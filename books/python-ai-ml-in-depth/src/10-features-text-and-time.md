# Features, Text and Time

Models are only as good as what they are given. Turning raw data into informative inputs, **feature engineering**, usually improves a result more than switching algorithms. This chapter covers numbers and categories, then two kinds of data that need special care: text and time.

## What makes a good feature

A good feature is known at prediction time, relates to the target, and is computed the same way in training and in production. It often encodes knowledge the model cannot discover easily: a ratio, a difference between dates, a count over the last week.

A payment should be checked when the amount paid differs from the amount billed by more than 100, in either direction:

```python
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score

rng = np.random.default_rng(0)
billed = rng.uniform(500, 1000, 2000)
paid = billed + rng.uniform(-200, 200, 2000)
check = (np.abs(paid - billed) > 100).astype(int)

raw = np.column_stack([billed, paid])
gap = np.abs(paid - billed).reshape(-1, 1)

for name, X in (("raw", raw), ("gap", gap)):
    s = cross_val_score(
        LogisticRegression(max_iter=1000), X, check
    )
    print(name, round(s.mean(), 3))
```

```text
raw 0.552
gap 0.999
```

Half the cases need checking, so the raw columns do no better than a coin: no single straight line separates "close together" from "far apart in either direction". With the gap as a feature the problem is trivial. A tree could learn it from the raw columns too, but only with a staircase of many splits.

### Common transformations

| Raw data | Feature |
|---|---|
| timestamp | hour, weekday, month, is weekend, days since |
| two amounts | ratio, difference, share of total |
| location | distance to a centre, region |
| skewed number | logarithm |
| history | counts, sums and averages over windows |

```python
import pandas as pd

df = pd.DataFrame({
    "created": pd.to_datetime(
        ["2026-12-19 23:10", "2026-12-21 09:00"]
    ),
    "first_seen": pd.to_datetime(
        ["2026-01-01", "2026-12-20"]
    ),
})
print(df.assign(
    hour=df["created"].dt.hour,
    weekday=df["created"].dt.day_name(),
    weekend=df["created"].dt.dayofweek >= 5,
    age_days=(df["created"] - df["first_seen"]).dt.days,
).iloc[:, 2:])
```

```text
   hour   weekday  weekend  age_days
0    23  Saturday     True       352
1     9    Monday    False         1
```

### Cyclical values

Hour 23 and hour 0 are neighbours, but the numbers 23 and 0 are far apart. Map the value onto a circle with sine and cosine:

```python
import numpy as np

for hour in (0, 6, 23):
    a = 2 * np.pi * hour / 24
    print(hour, round(float(np.sin(a)), 3),
          round(float(np.cos(a)), 3))
```

```text
0 0.0 1.0
6 1.0 0.0
23 -0.259 0.966
```

Hour 23 and hour 0 now have nearly the same pair of numbers. Trees can split on the raw hour, but linear models and networks benefit.

### Binning and interactions

Splitting a number into ranges lets a linear model treat each range separately. **Interactions** are products of features: "price matters more for large orders". Both are built in:

```python
import numpy as np
from sklearn.preprocessing import (
    KBinsDiscretizer, PolynomialFeatures
)

ages = np.array([[18.0], [30.0], [45.0], [70.0]])
bins = KBinsDiscretizer(
    n_bins=3, encode="ordinal", strategy="uniform",
)
print(bins.fit_transform(ages).ravel())

inter = PolynomialFeatures(
    degree=2, interaction_only=True, include_bias=False
)
print(inter.fit_transform([[2.0, 3.0, 5.0]]))
```

```text
[0. 0. 1. 2.]
[[ 2.  3.  5.  6. 10. 15.]]
```

## Categories with many values

A postcode or a product id may have thousands of values, and one-hot encoding would add thousands of columns. **Target encoding** replaces each category with the average target of its rows.

It is also a textbook way to leak. If a row's own target is part of its category's average, the feature contains the answer. With rare categories the model looks brilliant and learns nothing:

```python
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import TargetEncoder

rng = np.random.default_rng(0)
ids = rng.integers(0, 1500, 3000).astype(str)
y = rng.integers(0, 2, 3000)

df = pd.DataFrame({"id": ids, "y": y})
leaky = df.groupby("id")["y"].transform("mean")

X = leaky.to_frame()
tr, te, y_tr, y_te = train_test_split(X, y, random_state=0)
m = LogisticRegression().fit(tr, y_tr)
print("leaky", round(m.score(te, y_te), 3))

ids_tr, ids_te, y_tr, y_te = train_test_split(
    df[["id"]], y, random_state=0
)
enc = TargetEncoder(random_state=0)
tr = enc.fit_transform(ids_tr, y_tr)
te = enc.transform(ids_te)
m = LogisticRegression().fit(tr, y_tr)
print("safe ", round(m.score(te, y_te), 3))
```

```text
leaky 0.76
safe  0.519
```

The labels are random, so the honest answer is 0.5. The leaky version computed averages over **all** rows, including test rows. scikit-learn's `TargetEncoder` uses **cross-fitting** in `fit_transform`: each training row is encoded from other rows. Always place `TargetEncoder` inside a `ColumnTransformer` / `Pipeline` and call `fit_transform` on the training data, not `fit` then `transform`.

## Your own transformers

A custom step belongs in the pipeline, so that it runs identically in training and in production. A function can be wrapped:

```python
import numpy as np
from sklearn.preprocessing import FunctionTransformer

log = FunctionTransformer(
    np.log1p, feature_names_out="one-to-one"
)
print(log.fit_transform(np.array([[0.0], [9.0]])))
```

```text
[[0.        ]
 [2.30258509]]
```

When the step must **learn** something, write a class. Inherit from `TransformerMixin` and `BaseEstimator`; `__init__` only stores settings, `fit` learns and returns `self`, and `transform` applies:

```python
import numpy as np
from sklearn.base import (
    BaseEstimator, OneToOneFeatureMixin, TransformerMixin
)
from sklearn.utils.validation import (
    check_is_fitted, validate_data
)

class Clipper(
    OneToOneFeatureMixin, TransformerMixin, BaseEstimator
):
    """Limit each column to percentiles seen in fit."""

    def __init__(self, low=1.0, high=99.0):
        self.low = low
        self.high = high

    def fit(self, X, y=None):
        X = validate_data(self, X)
        self.lower_ = np.percentile(X, self.low, axis=0)
        self.upper_ = np.percentile(X, self.high, axis=0)
        return self

    def transform(self, X):
        check_is_fitted(self)
        X = validate_data(self, X, reset=False)
        return np.clip(X, self.lower_, self.upper_)

train = np.arange(101, dtype=float).reshape(-1, 1)
clip = Clipper(low=5, high=95).fit(train)
print(clip.transform([[-50.0], [50.0], [500.0]]).ravel())
```

```text
[ 5. 50. 95.]
```

Because it follows the rules, `Clipper` works in pipelines and grid searches (`clipper__low`).

## Text as features

Models need numbers, so text must be counted. The **bag of words** model records how often each word occurs and ignores order.

```python
from sklearn.feature_extraction.text import CountVectorizer

docs = [
    "the cat sat",
    "the dog sat on the cat",
]
vec = CountVectorizer()
X = vec.fit_transform(docs)
print(vec.get_feature_names_out())
print(X.toarray())
print(type(X).__name__, X.shape, X.nnz)
```

```text
['cat' 'dog' 'on' 'sat' 'the']
[[1 0 0 1 1]
 [1 1 1 1 2]]
csr_matrix (2, 5) 8
```

The result is a **sparse matrix**: only non-zero values are stored, which matters when the vocabulary has a hundred thousand words and each document uses a few hundred.

### TF-IDF

Common words such as "the" appear everywhere and say little. **TF-IDF** multiplies the count of a word in a document by how **rare** the word is across documents, then normalises each row:

```python
from sklearn.feature_extraction.text import TfidfVectorizer

docs = ["the cat sat", "the dog ran", "the cat ran"]
vec = TfidfVectorizer()
X = vec.fit_transform(docs)
for word, weight in zip(
    vec.get_feature_names_out(), X.toarray()[0].round(2)
):
    if weight:
        print(word, weight)
```

```text
cat 0.55
sat 0.72
the 0.43
```

In the first document, "sat" (in one document) outweighs "cat" (in two), and "the" (in all) comes last.

### A classifier for newsgroup posts

The 20 newsgroups data set is downloaded on first use. Four topics make a small, real classification problem. Save this as `news.py`:

<!-- file: news.py -->
```python
from sklearn.datasets import fetch_20newsgroups
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

topics = ["rec.autos", "sci.space",
          "comp.graphics", "talk.politics.guns"]
strip = ("headers", "footers", "quotes")
train = fetch_20newsgroups(
    subset="train", categories=topics, remove=strip
)
test = fetch_20newsgroups(
    subset="test", categories=topics, remove=strip
)
model = make_pipeline(
    TfidfVectorizer(
        min_df=2, stop_words="english", ngram_range=(1, 2)
    ),
    LogisticRegression(C=5.0, max_iter=1000),
)
model.fit(train.data, train.target)
```

```python
from news import model, test, train

print(len(train.data), len(test.data))
print(round(model.score(test.data, test.target), 3))
print(model[0].transform(["rocket to the moon"]).shape[1])
text = ["The engine makes a noise when I brake."]
print(train.target_names[model.predict(text)[0]])
```

```text
2317 1543
0.865
27171
rec.autos
```

`remove=strip` deletes headers, signatures and quoted text. Leaving them in would give a higher score for the wrong reason: the model would learn who posts where. `min_df=2` drops words seen once, `stop_words` removes very common ones, and `ngram_range=(1, 2)` also counts pairs of words, so that "not good" differs from "good".

### What the model learned

A linear model on words can be read directly:

```python
import numpy as np

from news import model, train

names = model[0].get_feature_names_out()
for topic, weights in zip(
    train.target_names, model[1].coef_
):
    top = np.argsort(weights)[::-1][:5]
    print(f"{topic:20}", " ".join(names[top]))
```

```text
comp.graphics        graphics image file 3d files
rec.autos            car cars engine oil ford
sci.space            space orbit moon nasa launch
talk.politics.guns   gun guns weapons fbi law
```

TF-IDF with a linear model is fast, small, interpretable and hard to beat when the classes are defined by their vocabulary. It knows nothing about meaning: "car" and "automobile" are unrelated columns. Embeddings (Chapter 14) fix that.

## Time series

A **time series** is data ordered in time, such as daily sales. Two rules change everything: the future must never inform the past, and nearby values are related, so random splits are invalid. Save this as `sales_series.py`:

<!-- file: sales_series.py -->
```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(0)
days = pd.date_range("2024-01-01", "2026-12-20")
t = np.arange(len(days))
weekly = np.where(days.dayofweek >= 5, 30, 0)
yearly = 20 * np.sin(2 * np.pi * t / 365.25)
sales = pd.Series(
    100 + 0.05 * t + weekly + yearly
    + rng.normal(0, 8, len(days)),
    index=days,
)
```

This invented series has a trend, a weekly pattern, a yearly **season** and noise, the parts most sales data have.

### Baselines

The baselines of forecasting are simple and strong: tomorrow equals today (**naive**), or equals the same day last week (**seasonal naive**).

```python
from sales_series import sales

test = sales["2026-09-01":]

def mae(pred):
    return round(float((pred[test.index] - test).abs()
                       .mean()), 2)

print("naive   ", mae(sales.shift(1)))
print("weekly  ", mae(sales.shift(7)))
print("7d mean ", mae(sales.shift(1).rolling(7).mean()))
```

```text
naive    15.34
weekly   9.31
7d mean  13.23
```

If a model cannot beat the seasonal naive forecast, it has no value.

### Lag features

A forecast becomes ordinary regression once the past is written into columns. Save this as `features.py` (for a linear model, prefer one-hot or sin/cos encoding for `weekday` and `month` instead of raw integers):

<!-- file: features.py -->
```python
import pandas as pd

from sales_series import sales

def make_features(s: pd.Series) -> pd.DataFrame:
    past = s.shift(1)  # yesterday and earlier
    return pd.DataFrame({
        "lag1": s.shift(1),
        "lag7": s.shift(7),
        "lag14": s.shift(14),
        "mean7": past.rolling(7).mean(),
        "mean28": past.rolling(28).mean(),
        "weekday": s.index.dayofweek,
        "month": s.index.month,
    }, index=s.index)

X = make_features(sales).dropna()
y = sales[X.index]
```

```python
from features import X, y

print(X.head(2).round(1).T)
print(len(X))
```

```text
         2024-01-29  2024-01-30
lag1          132.9       107.0
lag7          119.1       103.2
lag14          95.5       100.0
mean7         118.2       116.5
mean28        112.8       113.0
weekday         0.0         1.0
month           1.0         1.0
1057
```

Every rolling feature is computed from `past`, the shifted series. Writing `s.rolling(7).mean()` would include **today's** value, the thing being predicted, and give a superb score that means nothing. This is the most common bug in forecasting code.

### Training and testing forward in time

```python
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import TimeSeriesSplit

from features import X, y

for model in (
    LinearRegression(),
    HistGradientBoostingRegressor(random_state=0),
):
    errors = []
    splits = TimeSeriesSplit(n_splits=4, test_size=90)
    for train, test in splits.split(X):
        model.fit(X.iloc[train], y.iloc[train])
        pred = model.predict(X.iloc[test])
        errors.append(
            mean_absolute_error(y.iloc[test], pred)
        )
    print(f"{type(model).__name__:30}",
          round(sum(errors) / len(errors), 2))
```

```text
LinearRegression               7.15
HistGradientBoostingRegressor  7.45
```

Both beat the baselines, and the simple linear model does well here: the series was built from additive effects. The noise has a standard deviation of 8, so an average error near 6.4 is the best possible.

**Trees do not extrapolate.** A rising trend soon exceeds anything seen in training, and boosted trees then predict too low. Predict the change from last week, or remove the trend first, when that matters.

### Forecasting further ahead

These features predict **one day** ahead, because `lag1` is needed. To forecast 30 days ahead, either feed predictions back in, so that errors accumulate, or train with features at least 30 days old. State the horizon before building features, and only use what will be known then.

## Selecting features

More features are not always better: noise invites overfitting and costs time. Remove columns that are constant or duplicated, check permutation importance (Chapter 7), and let L1 regularisation drop the useless ones. Do any automatic selection **inside** the pipeline.

## Sharp edges

**A feature that will not exist in production**, such as a field filled in later.

**Training/serving skew:** the service computes the feature differently from the notebook. Share one function.

> **Coming from JS/TS.** Feature engineering is where sharing pure transformation functions pays off just like sharing validation schemas (Zod/Pydantic) between a TypeScript frontend and backend: compute features once inside the pipeline so training and serving cannot drift apart.

**Rolling windows that include the present.**

**Target encoding by hand.** Use cross-fitting.

**Fitting the vectoriser on all the text**, which leaks the test vocabulary and statistics.

## Mental model checklist

- A good feature exists at prediction time and is computed once, in one place.
- Ratios, differences, dates and histories carry knowledge.
- Encode cycles as sine and cosine where it matters.
- Target encoding needs cross-fitting.
- Text: TF-IDF plus a linear model is the baseline.
- Time: shift before rolling, split forward, beat the naive forecast.

## Key takeaways

- Better features often beat a better algorithm.
- Put custom steps into the pipeline with `BaseEstimator` and `TransformerMixin`.
- Bag of words ignores order and meaning, and still works well.
- Lag and rolling features turn forecasting into regression.
- Leakage hides in encodings, vectorisers and windows.

## Review Questions

1. Why can a ratio make a problem easier for a linear model?
2. Name three features you can derive from a timestamp.
3. Why encode the hour with sine and cosine?
4. What does binning let a linear model do?
5. What is an interaction feature?
6. Why is one-hot encoding poor for postcodes?
7. What is target encoding?
8. How can target encoding leak, and how does `TargetEncoder` avoid it?
9. What should `__init__` of a custom transformer do?
10. What must `fit` return, and why?
11. What does a bag of words throw away?
12. Why is the document matrix sparse?
13. What does the IDF part of TF-IDF do?
14. Why remove headers from the newsgroup posts?
15. What does `ngram_range=(1, 2)` add?
16. Why can TF-IDF not tell that "car" and "automobile" are alike?
17. Why is a random split wrong for time series?
18. What is the seasonal naive forecast?
19. Why compute rolling features on `s.shift(1)`?
20. What goes wrong when boosted trees meet a rising trend?
21. What changes when you must forecast 30 days ahead?
22. What is training/serving skew?
23. Where should automatic feature selection happen?
24. What does `min_df=2` do?
