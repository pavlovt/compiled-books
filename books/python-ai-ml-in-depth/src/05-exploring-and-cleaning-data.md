# Exploring and Cleaning Data

A model learns whatever is in the data, including the mistakes: the price typed in cents, the age of 999 that meant "unknown", the same customer entered twice. No algorithm later in the book can repair what it cannot see. This chapter is the routine to run on every new dataset before modelling it: look, plot, clean, check.

## The questions to ask first

Before any code, write down the answers to these:

- What is one row? An order, a customer, a customer per month?
- Which column is the thing to be predicted, and when does it become known?
- Which columns would be known at the moment of prediction?
- Where did each column come from, and who typed it?

The second and third matter most. A column that is filled in **after** the outcome, such as `cancellation_reason` in a churn table, will make a model look perfect and be useless. This is **leakage**, and it is found by thinking about the data, not by code.

## A dataset to explore

seaborn downloads a small set of example datasets and caches them. We use the **penguins** data: measurements of 344 penguins of three species. Save this as `penguins.py`:

<!-- file: penguins.py -->
```python
import seaborn as sns

penguins = sns.load_dataset("penguins")
```

```python
from penguins import penguins as df

print(df.shape)
print(df.head(3).T)
print(df.dtypes)
```

```text
(344, 7)
                           0          1          2
species               Adelie     Adelie     Adelie
island             Torgersen  Torgersen  Torgersen
bill_length_mm          39.1       39.5       40.3
bill_depth_mm           18.7       17.4       18.0
flipper_length_mm      181.0      186.0      195.0
body_mass_g           3750.0     3800.0     3250.0
sex                     Male     Female     Female
species                  str
island                   str
bill_length_mm       float64
bill_depth_mm        float64
flipper_length_mm    float64
body_mass_g          float64
sex                      str
dtype: object
```

Printing `head().T`, the transpose, is a trick for wide tables: each column becomes a line.

### Summaries

```python
from penguins import penguins as df

cols = ["count", "mean", "std", "min", "max"]
print(df.describe().round(1).T[cols])
print(df.describe(include="str").T)
print(df.isna().sum())
print(df.duplicated().sum())
```

```text
                   count    mean    std     min     max
bill_length_mm     342.0    43.9    5.5    32.1    59.6
bill_depth_mm      342.0    17.2    2.0    13.1    21.5
flipper_length_mm  342.0   200.9   14.1   172.0   231.0
body_mass_g        342.0  4201.8  802.0  2700.0  6300.0
        count unique     top freq
species   344      3  Adelie  152
island    344      3  Biscoe  168
sex       333      2    Male  168
species               0
island                0
bill_length_mm        2
bill_depth_mm         2
flipper_length_mm     2
body_mass_g           2
sex                  11
dtype: int64
0
```

Read `describe` critically. Are the minimum and maximum possible? Is the mean close to the median (the `50%` row)? A large gap suggests a skewed column or a few extreme values. Here the numbers are plausible, a few measurements are missing, and `sex` is missing more often than the rest.

### Groups and correlations

```python
from penguins import penguins as df

print(df["species"].value_counts(normalize=True).round(2))
print(
    df.groupby("species")[["bill_length_mm", "body_mass_g"]]
    .mean()
    .round(1)
)
```

```text
species
Adelie       0.44
Gentoo       0.36
Chinstrap    0.20
Name: proportion, dtype: float64
           bill_length_mm  body_mass_g
species                               
Adelie               38.8       3700.7
Chinstrap            48.8       3733.1
Gentoo               47.5       5076.0
```

A **correlation** between two numeric columns is a number from -1 to 1 that measures how close they are to a straight-line relationship:

```python
from penguins import penguins as df

corr = df.corr(numeric_only=True)
print(corr["body_mass_g"].round(2))
```

```text
bill_length_mm       0.60
bill_depth_mm       -0.47
flipper_length_mm    0.87
body_mass_g          1.00
Name: body_mass_g, dtype: float64
```

Heavier penguins have longer flippers. Bill depth appears to go **down** as mass goes up, which is strange until you split by species:

```python
from penguins import penguins as df

for name, group in df.groupby("species"):
    r = group["bill_depth_mm"].corr(group["body_mass_g"])
    print(f"{name:10} {r:.2f}")
```

```text
Adelie     0.58
Chinstrap  0.60
Gentoo     0.72
```

Within every species the relationship is positive. The overall figure is negative because one species is both heavy and shallow-billed. This reversal is called **Simpson's paradox**, and it is why you look at groups, and plot, before believing a single number. Also remember that correlation only measures straight-line association, and says nothing about cause.

## Plotting with matplotlib

**matplotlib** is the base plotting library. Learn its two objects: a **Figure**, the whole image, and one or more **Axes**, each a single plot with its own title, labels and data.

```python
import matplotlib

matplotlib.use("Agg")  # draw to files, no window

import matplotlib.pyplot as plt

from penguins import penguins as df

fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.5))

left.hist(df["body_mass_g"].dropna(), bins=20)
left.set_title("Body mass")
left.set_xlabel("grams")
left.set_ylabel("penguins")

right.scatter(
    df["flipper_length_mm"], df["body_mass_g"], s=10
)
right.set_title("Mass by flipper length")
right.set_xlabel("flipper length (mm)")

fig.tight_layout()
fig.savefig("overview.png", dpi=120)
plt.close(fig)
print("saved overview.png")
```

```text
saved overview.png
```

In a script, select the `Agg` backend and save to a file. In JupyterLab, leave out those two lines and the figure appears under the cell. Close figures you create in a loop, or they stay in memory.

matplotlib also has a shorter "pyplot" style (`plt.hist(...)`, `plt.title(...)`) that draws on whatever figure is current. It is fine for a quick look. Use the explicit `fig, ax` style in code you keep.

> **Coming from JS/TS.** Chart libraries in the browser usually take a configuration object. matplotlib is imperative: you create the axes and call methods on it, a little like drawing on a canvas context.

### Which plot

| Question | Plot |
|---|---|
| How is one number distributed? | histogram, box plot |
| How do two numbers relate? | scatter |
| How does a number change over time? | line |
| How do categories compare? | bar |
| Which pairs are related? | heatmap of correlations, pair plot |

A **histogram** depends on the number of bins, so try two or three. A **box plot** shows the median, the middle half of the data and the points far outside it.

## seaborn for statistical plots

**seaborn** sits on matplotlib and understands DataFrames: you name columns, and it handles grouping, colours and legends.

```python
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

from penguins import penguins as df

fig, axes = plt.subplots(2, 2, figsize=(10, 7))

sns.histplot(
    df, x="body_mass_g", hue="species", ax=axes[0, 0]
)
sns.scatterplot(
    df,
    x="body_mass_g",
    y="bill_depth_mm",
    hue="species",
    ax=axes[0, 1],
)
sns.boxplot(
    df, x="species", y="flipper_length_mm", ax=axes[1, 0]
)
sns.heatmap(
    df.corr(numeric_only=True),
    annot=True,
    vmin=-1,
    vmax=1,
    cmap="vlag",
    ax=axes[1, 1],
)
fig.tight_layout()
fig.savefig("species.png", dpi=120)
plt.close(fig)
print(len(axes.flat), "plots saved")
```

```text
4 plots saved
```

`hue` colours by a category. The top right plot is where the paradox of the previous section becomes obvious: three clusters, each sloping upwards, arranged so that the whole cloud slopes down.

`sns.pairplot(df, hue="species")` draws every numeric column against every other. It is the fastest first look at a table with a handful of columns, and unreadable with fifty.

### Plots that mislead

- A bar chart's value axis should start at zero, or small differences look large.
- A scatter plot with many thousands of points becomes a blot. Set `alpha=0.1`, sample, or use a 2D histogram.
- A mean hides the spread. Show the distribution when you can.

## Missing values

First find **why** values are missing, because the reason decides the treatment:

- **at random**: a sensor dropped a reading;
- **for a reason you can see**: older records have no email;
- **because of the value itself**: people with high incomes skip the income question.

The last is the dangerous one, because whatever you fill in is biased, and the gap itself carries information.

The options are:

| Treatment | When |
|---|---|
| drop the rows | few gaps, apparently random |
| drop the column | mostly empty and not important |
| fill with median or most frequent | a simple, reasonable default |
| fill by group | the group explains much of the value |
| add an "is missing" column | the gap may mean something |

```python
from penguins import penguins as df

print(len(df), len(df.dropna()))

filled = df.assign(
    mass_missing=df["body_mass_g"].isna(),
    body_mass_g=df["body_mass_g"].fillna(
        df.groupby("species")["body_mass_g"]
        .transform("median")
    ),
    sex=df["sex"].fillna("Unknown"),
)
print(filled.isna().sum().sum())
print(filled["mass_missing"].sum())
print(filled["sex"].value_counts())
```

```text
344 333
6
2
sex
Male       168
Female     165
Unknown     11
Name: count, dtype: int64
```

One warning for later: a median computed over the whole table includes the test rows. When you are preparing data for a model, the filling must be **fitted on the training set only**, which scikit-learn's `SimpleImputer` inside a pipeline does (Chapter 6). The code above is for analysis.

## Messy values

Real exports look like this. Save this as `messy.py`:

<!-- file: messy.py -->
```python
import pandas as pd

raw = pd.DataFrame({
    "id": ["1", "2", "3", "3", "4"],
    "city": [" sofia", "Sofia ", "SOFIA", "SOFIA", "Varna"],
    "price": ["$1,200", "950", "n/a", "n/a", "$15"],
    "joined": ["2026-01-05", "2026-02-30",
               "2026-03-01", "2026-03-01", ""],
    "age": [34, 999, 51, 51, -1],
})
```

### Types

Convert every column to what it really is, and count what failed:

```python
import pandas as pd

from messy import raw

price = pd.to_numeric(
    raw["price"].str.replace(r"[$,]", "", regex=True),
    errors="coerce",
)
joined = pd.to_datetime(
    raw["joined"], format="%Y-%m-%d", errors="coerce"
)
print(price.tolist())
print(joined.dt.strftime("%Y-%m-%d").tolist())
print(price.isna().sum(), joined.isna().sum())
```

```text
[1200.0, 950.0, nan, nan, 15.0]
['2026-01-05', nan, '2026-03-01', '2026-03-01', nan]
2 2
```

`errors="coerce"` turns what cannot be parsed into a missing value. That is convenient and dangerous: always count the failures and look at the original strings. Here `2026-02-30` is a date that does not exist.

### Inconsistent categories

Normalise the text, then look at the distinct values:

```python
from messy import raw

city = raw["city"].str.strip().str.title()
print(raw["city"].nunique(), city.nunique())
print(city.value_counts().to_dict())
```

```text
4 2
{'Sofia': 4, 'Varna': 1}
```

For variants that normalising cannot catch, such as `Sofija` and `Sofia`, keep an explicit mapping in code and apply it with `replace`. A mapping in a file is reviewable; a hand-edited CSV is not.

### Sentinels and impossible values

`999` and `-1` are **sentinels**, codes that mean "unknown". Left in, they drag means and confuse models.

```python
from messy import raw

age = raw["age"].where(raw["age"].between(0, 120))
print(raw["age"].mean().round(1))
print(age.mean().round(1), age.isna().sum())
```

```text
226.8
45.3 2
```

### Duplicates

```python
from messy import raw

print(raw.duplicated().sum())
print(raw.duplicated(subset="id").sum())
print(raw.drop_duplicates(subset="id", keep="last").shape)
```

```text
1
1
(4, 5)
```

Decide what makes a row unique, usually a key rather than every column. Duplicates that straddle the train and test sets let a model score well by memory.

## Outliers

An **outlier** is a value far from the rest. It may be an error or the most interesting row you have. A common rule flags values more than 1.5 times the **interquartile range** (the width of the middle half) beyond the quartiles:

```python
import numpy as np
import pandas as pd

x = pd.Series([12, 14, 15, 15, 16, 17, 18, 19, 120])
q1, q3 = x.quantile([0.25, 0.75])
iqr = q3 - q1
low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
print(q1, q3, low, high)
print(x[(x < low) | (x > high)].tolist())
print(round(x.mean(), 1), x.median())
```

```text
15.0 18.0 10.5 22.5
[120]
27.3 16.0
```

One value nearly doubles the mean and hardly moves the median. What to do:

1. **Check it.** Is it a unit error, a typo, a test account?
2. If it is wrong, fix it or mark it missing.
3. If it is real, keep it, and consider a transformation such as the logarithm, or a model that is not sensitive to extremes, such as a tree.

Deleting real extremes to improve a score gives a model that fails exactly when something unusual happens.

### Skewed columns

Money, counts and durations are often **right-skewed**: many small values and a long tail. A log transform spreads them out:

```python
import numpy as np
import pandas as pd

x = pd.Series([1, 2, 3, 4, 100, 1000])
print(round(x.skew(), 2))
print(round(np.log1p(x).skew(), 2))
```

```text
2.4
1.25
```

`log1p` is `log(1 + x)`, which works at zero.

## Putting it in a function

A cleaning step that lives only in a notebook gets lost. Write it as a function from raw to clean, with no changes to its input. Save this as `cleaning.py` (separate from Chapter 1's example):

<!-- file: cleaning.py -->
```python
import pandas as pd

def clean(raw: pd.DataFrame) -> pd.DataFrame:
    return (
        raw
        .assign(
            id=lambda d: d["id"].str.strip().astype(
                "int64"
            ),
            city=lambda d: d["city"].str.strip().str.title(),
            price=lambda d: pd.to_numeric(
                d["price"].str.replace(
                    r"[$,]", "", regex=True
                ),
                errors="coerce",
            ),
            joined=lambda d: pd.to_datetime(
                d["joined"],
                format="%Y-%m-%d",
                errors="coerce",
            ),
            age=lambda d: d["age"].where(
                d["age"].between(0, 120)
            ),
        )
        .drop_duplicates(subset="id", keep="last")
        .reset_index(drop=True)
    )
```

```python
from cleaning import clean
from messy import raw

df = clean(raw)
print(df)
print(len(raw), "->", len(df))
```

```text
   id   city   price     joined   age
0   1  Sofia  1200.0 2026-01-05  34.0
1   2  Sofia   950.0        NaT   NaN
2   3  Sofia     NaN 2026-03-01  51.0
3   4  Varna    15.0        NaT   NaN
5 -> 4
```

## Validating data

Cleaning fixes the problems you know about. **Validation** states what must be true, and stops the program when it is not. It catches the day the upstream system changes its format.

### Row by row with Pydantic

Pydantic (Book 1) suits records arriving one at a time, such as API requests:

```python
from pydantic import BaseModel, Field, ValidationError

class Order(BaseModel):
    id: int
    city: str = Field(min_length=1)
    price: float = Field(gt=0)

rows = [
    {"id": 1, "city": "Sofia", "price": 12.5},
    {"id": 2, "city": "", "price": -3},
]
for row in rows:
    try:
        print(Order.model_validate(row))
    except ValidationError as e:
        print([err["loc"][0] for err in e.errors()])
```

```text
id=1 city='Sofia' price=12.5
['city', 'price']
```

### Whole columns by hand

For a table of a million rows, check columns, not rows. A few lines do it. Libraries such as `pandera` offer a richer version of the same idea.

```python
import pandas as pd

def check(df: pd.DataFrame) -> list[str]:
    problems = []
    if df["id"].duplicated().any():
        problems.append("duplicate ids")
    if df["price"].isna().any() or df["price"].le(0).any():
        problems.append("price not positive")
    if df["city"].isna().mean() > 0.01:
        problems.append("too many missing cities")
    return problems

df = pd.DataFrame({
    "id": [1, 1], "price": [5.0, -1.0],
    "city": ["Sofia", None],
})
print(check(df))
```

```text
['duplicate ids', 'price not positive',
 'too many missing cities']
```

Run checks where data enters your pipeline, and again on the data a deployed model receives. A sudden change in the share of missing values or the range of a column is often the first sign of trouble (Chapter 10).

## Saving the result and the figures

Keep the raw file untouched, write the cleaned data to Parquet, and keep the code that turns one into the other:

```text
project/
  data/raw/orders.csv        never edited
  data/clean/orders.parquet  generated
  src/cleaning.py            raw -> clean
  tests/test_cleaning.py
```

Do not commit data to git, and be careful with personal data: clearing notebook outputs (Chapter 1) matters here. For figures, save PNG for documents and SVG when the image must scale:

```python
import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt

fig, ax = plt.subplots()
ax.plot([1, 2, 3], [2, 4, 3])
Path("figures").mkdir(exist_ok=True)
for suffix in ("png", "svg"):
    fig.savefig(
        f"figures/trend.{suffix}", bbox_inches="tight"
    )
plt.close(fig)
print(sorted(p.name for p in Path("figures").iterdir()))
```

```text
['trend.png', 'trend.svg']
```

## Sharp edges

**Cleaning with knowledge of the test set.** Medians, scaling factors and category lists learned from all the data leak. Fit them on training rows.

**Silent coercion.** `errors="coerce"` can turn a whole column into missing values after a format change. Count them.

**Editing the raw file.** A fix made by hand in a spreadsheet cannot be repeated or reviewed.

**Trusting one summary number.** Means hide outliers, correlations hide curves and groups.

**Time.** If rows have dates, look at each column over time. A column that changed meaning halfway through is common.

## Mental model checklist

- Know what one row is and what is known at prediction time.
- Look at shape, types, missing values, duplicates, ranges.
- Plot before believing numbers; split by group.
- Decide why data is missing before filling it.
- Convert types explicitly and count the failures.
- Keep raw data read-only and cleaning in tested code.
- Validate what must be true, every time data arrives.

## Key takeaways

- Leakage from columns recorded after the outcome is found by reasoning about the data.
- `describe`, `isna`, `value_counts` and `duplicated` are the first pass.
- matplotlib has figures and axes; seaborn adds statistical plots from DataFrames.
- Correlations can reverse between the whole and its groups.
- Sentinels such as 999 must become missing values.
- Outliers are checked, not deleted by rule.
- Cleaning is a pure function; validation is a gate.

## Review Questions

1. Why must you know when each column is filled in?
2. What is leakage? Give an example with a churn dataset.
3. What does printing `df.head().T` help with?
4. In `describe`, what does a large gap between mean and median suggest?
5. What does `df.isna().sum()` return?
6. What range can a correlation have, and what does it not tell you?
7. What is Simpson's paradox, and how did it appear in the penguins data?
8. What is the difference between a matplotlib Figure and an Axes?
9. Why call `matplotlib.use("Agg")` in a script?
10. Which plot would you use for the distribution of one number, and for the relation of two?
11. What does `hue` do in seaborn?
12. Name two ways a chart can mislead.
13. What are the three reasons a value can be missing, and which is the worst?
14. Why add a column that says a value was missing?
15. Why must imputation for a model be fitted on training rows only?
16. What does `errors="coerce"` do, and what should you always do after using it?
17. What is a sentinel value? Why is it harmful?
18. How do `duplicated()` and `duplicated(subset="id")` differ?
19. Why are duplicates across train and test a problem?
20. State the 1.5 × IQR rule.
21. What should you do before removing an outlier?
22. Why use `log1p` rather than `log`?
23. Why write cleaning as a function that returns a new DataFrame?
24. What is the difference between cleaning and validation?
25. When is Pydantic a good fit, and when are column checks better?
26. Why should the raw data file never be edited?
