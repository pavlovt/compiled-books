# pandas in Depth

A NumPy array is a grid of numbers of one type. Real data is a table: columns with names, a different type in each, gaps, and rows that mean something, such as an order or a day. **pandas** is the library for that. This chapter covers pandas 3, which changed two things that older tutorials get wrong: text has its own dtype, and a selection never modifies the original behind your back.

## Series and DataFrame

A **DataFrame** is a table. Each column is a **Series**: a one-dimensional array with a name and an **index** of row labels.

```python
import pandas as pd

orders = pd.DataFrame({
    "customer": ["ann", "bob", "ann", "cy"],
    "item": ["tea", "coffee", "coffee", "tea"],
    "qty": [2, 1, 3, 5],
    "price": [3.0, 4.5, 4.5, 3.0],
})
print(orders)
print(orders.shape)
print(orders.dtypes)
```

```text
  customer    item  qty  price
0      ann     tea    2    3.0
1      bob  coffee    1    4.5
2      ann  coffee    3    4.5
3       cy     tea    5    3.0
(4, 4)
customer        str
item            str
qty           int64
price       float64
dtype: object
```

The numbers down the left are the index, not a column. The `dtypes` show one type per column, which is the main difference from a two-dimensional NumPy array.

### Columns are Series

```python
import pandas as pd

orders = pd.DataFrame({"qty": [2, 1], "price": [3.0, 4.5]})
qty = orders["qty"]
print(type(qty).__name__)
print(qty.name, qty.dtype)
print(qty.to_numpy())
print((qty * orders["price"]).sum())
```

```text
Series
qty int64
[2 1]
10.5
```

Arithmetic on Series is vectorised, as in NumPy, and `to_numpy()` gets the array when a library needs one. `orders.qty` also works as a shortcut, but it fails for names with spaces and can collide with a method such as `count`, so this book uses the brackets.

> **Coming from JS/TS.** A DataFrame is not an array of objects. It is closer to an object of typed arrays: data is stored by column. Looping over rows is possible and almost always the wrong approach.

### The index

The index labels rows, and pandas **aligns on it** during arithmetic:

```python
import pandas as pd

jan = pd.Series({"ann": 10, "bob": 20})
feb = pd.Series({"bob": 5, "cy": 7})
print(jan + feb)
print(jan.add(feb, fill_value=0))
```

```text
ann     NaN
bob    25.0
cy      NaN
dtype: float64
ann    10.0
bob    25.0
cy      7.0
dtype: float64
```

Values are matched by label, not by position, and a label missing on one side gives `NaN`, which also turns the integers into floats. This is very useful for data keyed by date or id, and surprising if you expected position. `reset_index()` turns the index back into a column, and `set_index(name)` does the reverse.

## Looking at a table

The first thing to do with any data is look. This example reads CSV from a string so that it runs anywhere; `pd.read_csv("file.csv")` takes a path or a URL in the same way. Save this as `sales.py`:

<!-- file: sales.py -->
```python
from io import StringIO

import pandas as pd

CSV = """date,city,product,units,price
2026-01-03,Sofia,tea,12,3.0
2026-01-05,Plovdiv,coffee,7,4.5
2026-01-09,Sofia,coffee,,4.5
2026-02-02,Varna,tea,4,3.0
2026-02-11,Sofia,tea,9,3.2
2026-02-20,Plovdiv,tea,15,3.2
2026-03-01,Varna,coffee,11,4.8
2026-03-15,Sofia,coffee,6,4.8
"""

sales = pd.read_csv(StringIO(CSV), parse_dates=["date"])
```

```python
from sales import sales

print(sales.head(3))
sales.info(memory_usage=False)
```

```text
        date     city product  units  price
0 2026-01-03    Sofia     tea   12.0    3.0
1 2026-01-05  Plovdiv  coffee    7.0    4.5
2 2026-01-09    Sofia  coffee    NaN    4.5
<class 'pandas.DataFrame'>
RangeIndex: 8 entries, 0 to 7
Data columns (total 5 columns):
 #   Column   Non-Null Count  Dtype         
---  ------   --------------  -----         
 0   date     8 non-null      datetime64[us]
 1   city     8 non-null      str           
 2   product  8 non-null      str           
 3   units    7 non-null      float64       
 4   price    8 non-null      float64       
dtypes: datetime64[us](1), float64(2), str(2)
```

`head` shows the first rows and `info` shows the columns, how many values are present in each, and their types. Already there are two findings: `units` has a gap, and because of it pandas read the column as `float64`.

```python
from sales import sales

print(sales.describe().round(2))
print(sales["city"].value_counts())
print(sales["city"].unique())
```

```text
                      date  units  price
count                    8   7.00   8.00
mean   2026-02-03 15:00:00   9.14   3.88
min    2026-01-03 00:00:00   4.00   3.00
25%    2026-01-08 00:00:00   6.50   3.15
50%    2026-02-06 12:00:00   9.00   3.85
75%    2026-02-22 06:00:00  11.50   4.58
max    2026-03-15 00:00:00  15.00   4.80
std                    NaN   3.80   0.84
city
Sofia      4
Plovdiv    2
Varna      2
Name: count, dtype: int64
<ArrowStringArray>
['Sofia', 'Plovdiv', 'Varna']
Length: 3, dtype: str
```

### The str dtype

In pandas 3, text columns have the dtype `str`. It is backed by Arrow when `pyarrow` is installed, which stores strings compactly and makes string operations fast. Older code expects `object` here, so a test such as `df.dtypes == object` no longer finds text columns. String methods live under `.str`:

```python
import pandas as pd

s = pd.Series(["  Sofia ", "PLOVDIV", None])
print(s.dtype)
print(s.str.strip().str.title())
print(s.str.contains("o", case=False))
```

```text
str
0      Sofia
1    Plovdiv
2        NaN
dtype: str
0     True
1     True
2    False
dtype: bool
```

A missing entry stays missing through `.str.strip()`, and `contains` answers `False` for it.

### Categories

A column with a few values repeated many times can be a **category**: each distinct string is stored once and the column holds small integer codes.

```python
import pandas as pd

s = pd.Series(["tea", "coffee", "tea"] * 100_000)
c = s.astype("category")
print(c.cat.categories.tolist())
print(c.cat.codes.head(3).tolist())
print(s.memory_usage() > 5 * c.memory_usage())
```

```text
['coffee', 'tea']
[1, 0, 1]
True
```

## Selecting and filtering

Three forms cover almost everything.

```python
from sales import sales

print(sales[["city", "units"]].head(2))
print(sales[sales["units"] > 10])
```

```text
      city  units
0    Sofia   12.0
1  Plovdiv    7.0
        date     city product  units  price
0 2026-01-03    Sofia     tea   12.0    3.0
5 2026-02-20  Plovdiv     tea   15.0    3.2
6 2026-03-01    Varna  coffee   11.0    4.8
```

A list of names picks columns, and a boolean Series picks rows, exactly like a NumPy mask. Combine conditions with `&`, `|` and `~`, each comparison in brackets.

### loc and iloc

`loc` selects by **label**, `iloc` by **position**. Both take rows, then columns:

```python
import pandas as pd

df = pd.DataFrame(
    {"qty": [2, 1, 5]}, index=["ann", "bob", "cy"]
)
print(df.loc["bob", "qty"])
print(df.iloc[0, 0])
print(df.loc["ann":"bob"])
print(df.iloc[0:1])
```

```text
1
2
     qty
ann    2
bob    1
     qty
ann    2
```

Note the difference in slices: a `loc` slice **includes** the end label, and an `iloc` slice excludes the end position, like a normal Python slice.

### query and isin

```python
from sales import sales

cheap = sales.query("price < 4 and city == 'Sofia'")
print(cheap[["city", "price"]])
print(sales["city"].isin(["Varna", "Plovdiv"]).sum())
print(sales.nlargest(2, "units")[["city", "units"]])
```

```text
    city  price
0  Sofia    3.0
4  Sofia    3.2
4
      city  units
5  Plovdiv   15.0
0    Sofia   12.0
```

`query` takes the condition as a string, which reads well for long filters. Inside it, `@name` refers to a Python variable.

## Changing data

### Adding columns

```python
from sales import sales

out = sales.assign(
    revenue=lambda d: d["units"] * d["price"],
    month=lambda d: d["date"].dt.month_name(),
)
print(out[["month", "units", "revenue"]].head(3))
print("revenue" in sales.columns)
```

```text
     month  units  revenue
0  January   12.0     36.0
1  January    7.0     31.5
2  January    NaN      NaN
False
```

`assign` returns a new DataFrame. A `lambda` receives the table as it is at that step, so later columns and later steps can use earlier ones. Dates have their own accessor, `.dt`.

pandas 3 also has `pd.col`, which names a column without a lambda:

```python
import pandas as pd

df = pd.DataFrame({"units": [2, 3], "price": [3.0, 4.0]})
print(df.assign(revenue=pd.col("units") * pd.col("price")))
```

```text
   units  price  revenue
0      2    3.0      6.0
1      3    4.0     12.0
```

### Method chaining

Put the whole expression in brackets and write one step per line:

```python
from sales import sales

top = (
    sales
    .dropna(subset=["units"])
    .assign(revenue=lambda d: d["units"] * d["price"])
    .sort_values("revenue", ascending=False)
    .head(3)
    .reset_index(drop=True)
)
print(top[["city", "product", "revenue"]])
```

```text
      city product  revenue
0    Varna  coffee     52.8
1  Plovdiv     tea     48.0
2    Sofia     tea     36.0
```

Read it from the top, like a shell pipeline or a chain of array methods. No step changes `sales`.

### Copy-on-write

In pandas 3, any selection from a DataFrame **behaves as a copy**. Changing it never changes the source. pandas delays the real copy until you write, so this costs little.

```python
import pandas as pd

df = pd.DataFrame({"a": [1, 2, 3]})
col = df["a"]
col.iloc[0] = 99
print(df["a"].tolist())
print(col.tolist())
```

```text
[1, 2, 3]
[99, 2, 3]
```

To change the original, assign to it **in one step** with `loc`:

```python
import pandas as pd

df = pd.DataFrame({"a": [1, 2, 3], "b": [0, 0, 0]})
df.loc[df["a"] > 1, "b"] = 5
print(df)
```

```text
   a  b
0  1  0
1  2  5
2  3  5
```

The form `df[df["a"] > 1]["b"] = 5` is **chained assignment**. It first makes a temporary selection and then writes into the temporary, so `df` does not change, and pandas warns with `ChainedAssignmentError`. Old code full of `.copy()` calls and worries about `SettingWithCopyWarning` can be simplified: both belong to the past.

> **Coming from JS/TS.** Think of every derived DataFrame as an immutable update, like `{...state, b: 5}`, with the difference that `loc` assignment on the original is the sanctioned way to mutate it.

### apply is the slow path

`apply` calls a Python function for each value or row. Use it only when there is no vectorised form:

```python
from sales import sales

slow = sales.apply(
    lambda row: row["price"] * 2, axis=1
)
fast = sales["price"] * 2
print(slow.equals(fast))
```

```text
True
```

For conditions, `case_when`, `np.where` and `clip` are vectorised:

```python
from sales import sales

units = sales["units"]
size = units.case_when([
    (units >= 10, "large"),
    (units >= 6, "medium"),
])
print(size.tolist())
```

```text
['large', 'medium', nan, 4.0, 'medium', 'large',
 'large', 'medium']
```

A value that matches no condition keeps its original value—here mixing float `4.0` with strings turns the Series into `dtype: object`—so finish with a catch-all condition when you want every row labelled with a consistent string dtype.

## Grouping and aggregating

`groupby` is split, apply, combine: split the rows by a key, compute something for each group, and join the results.

```python
from sales import sales

print(sales.groupby("city")["units"].sum())
```

```text
city
Plovdiv    22.0
Sofia      27.0
Varna      15.0
Name: units, dtype: float64
```

Missing values are skipped by `sum` and `mean`. For several results at once, use **named aggregation**: each keyword becomes a column, built from a `(column, function)` pair.

```python
from sales import sales

summary = (
    sales
    .assign(revenue=lambda d: d["units"] * d["price"])
    .groupby(["city", "product"], as_index=False)
    .agg(
        orders=("date", "size"),
        units=("units", "sum"),
        revenue=("revenue", "sum"),
    )
)
print(summary)
```

```text
      city product  orders  units  revenue
0  Plovdiv  coffee       1    7.0     31.5
1  Plovdiv     tea       1   15.0     48.0
2    Sofia  coffee       2    6.0     28.8
3    Sofia     tea       2   21.0     64.8
4    Varna  coffee       1   11.0     52.8
5    Varna     tea       1    4.0     12.0
```

`size` counts rows, while `count` counts values that are present. `as_index=False` keeps the keys as ordinary columns.

### transform

`agg` returns one row per group. `transform` returns one value **per original row**, which is what you need to compare each row with its group:

```python
from sales import sales

mean_units = sales.groupby("city")["units"].transform("mean")
out = sales.assign(vs_city=sales["units"] - mean_units)
print(out[["city", "units", "vs_city"]].round(2).head(5))
```

```text
      city  units  vs_city
0    Sofia   12.0      3.0
1  Plovdiv    7.0     -4.0
2    Sofia    NaN      NaN
3    Varna    4.0     -3.5
4    Sofia    9.0      0.0
```

### Pivot tables

A **pivot table** spreads one key down the rows and another across the columns:

```python
from sales import sales

table = sales.pivot_table(
    index="city",
    columns="product",
    values="units",
    aggfunc="sum",
    fill_value=0,
)
print(table)
print(table.reset_index().melt(
    id_vars="city", value_name="units"
).head(3))
```

```text
product  coffee   tea
city                 
Plovdiv     7.0  15.0
Sofia       6.0  21.0
Varna      11.0   4.0
      city product  units
0  Plovdiv  coffee    7.0
1    Sofia  coffee    6.0
2    Varna  coffee   11.0
```

`melt` goes the other way, from a wide table to a long one with one observation per row. Plotting and modelling libraries usually want the long form.

## Combining tables

`merge` is a SQL join:

```python
import pandas as pd

orders = pd.DataFrame(
    {"id": [1, 2, 3], "customer": ["a", "b", "z"]}
)
people = pd.DataFrame(
    {"customer": ["a", "b", "c"],
     "country": ["BG", "RO", "GR"]}
)
print(orders.merge(people, on="customer", how="inner"))
print(orders.merge(people, on="customer", how="left"))
print(
    orders.merge(
        people, on="customer", how="outer", indicator=True
    )["_merge"].value_counts()
)
```

```text
   id customer country
0   1        a      BG
1   2        b      RO
   id customer country
0   1        a      BG
1   2        b      RO
2   3        z     NaN
_merge
both          2
left_only     1
right_only    1
Name: count, dtype: int64
```

`how` is `inner` (the default), `left`, `right`, `outer` or `cross`. Two checks prevent most join bugs. Compare the row count before and after, and state the relationship you expect with `validate`:

```python
import pandas as pd

orders = pd.DataFrame({"customer": ["a", "a"]})
people = pd.DataFrame(
    {"customer": ["a", "a"], "country": ["BG", "BG"]}
)
print(len(orders.merge(people, on="customer")))
try:
    orders.merge(
        people, on="customer", validate="many_to_one"
    )
except pd.errors.MergeError as e:
    print("MergeError:", str(e).split(";")[0])
```

```text
4
MergeError: Merge keys are not unique in right dataset
```

A duplicated key on the right doubled the orders without any error. `validate="many_to_one"` turns that into one.

`concat` stacks tables that have the same columns, one under the other:

```python
import pandas as pd

a = pd.DataFrame({"x": [1]})
b = pd.DataFrame({"x": [2], "y": [3]})
print(pd.concat([a, b], ignore_index=True))
```

```text
   x    y
0  1  NaN
1  2  3.0
```

As with NumPy, collect pieces in a list and concatenate once.

## Time series

Parse dates when you load them. With a datetime **index**, pandas can select by period, resample and compute rolling windows.

```python
import pandas as pd

idx = pd.date_range("2026-01-01", periods=60, freq="D")
visits = pd.Series(range(60), index=idx)

print(visits.loc["2026-02-01":"2026-02-03"])
print(visits.resample("MS").sum())
print(visits.resample("W").mean().head(3))
```

```text
2026-02-01    31
2026-02-02    32
2026-02-03    33
Freq: D, dtype: int64
2026-01-01     465
2026-02-01    1246
2026-03-01      59
Freq: MS, dtype: int64
2026-01-04     1.5
2026-01-11     7.0
2026-01-18    14.0
Freq: W-SUN, dtype: float64
```

`resample` is a `groupby` on time. `"MS"` groups by month and labels each group with its first day; `"ME"` labels with the last. `"W"` is weeks ending on Sunday.

### Shifting and rolling

```python
import pandas as pd

s = pd.Series(
    [10, 13, 9, 15, 20],
    index=pd.date_range("2026-03-01", periods=5),
)
print(pd.DataFrame({
    "value": s,
    "previous": s.shift(1),
    "change": s.diff(),
    "avg3": s.rolling(3).mean().round(2),
}))
```

```text
            value  previous  change   avg3
2026-03-01     10       NaN     NaN    NaN
2026-03-02     13      10.0     3.0    NaN
2026-03-03      9      13.0    -4.0  10.67
2026-03-04     15       9.0     6.0  12.33
2026-03-05     20      15.0     5.0  14.67
```

`shift(1)` moves values one row later, so each row sees the day before. A rolling window of 3 has no value until three rows exist. Chapter 9 builds forecasting features out of exactly these, and warns about the one mistake to avoid: a window that includes the value you are trying to predict.

### Time zones

A naive timestamp has no zone. `tz_localize` states which zone it is in, and `tz_convert` changes zone:

```python
import pandas as pd

t = pd.Series(pd.to_datetime(["2026-03-29 00:30"]))
utc = t.dt.tz_localize("UTC")
print(utc.dt.tz_convert("Europe/Sofia").iloc[0])
```

```text
2026-03-29 02:30:00+02:00
```

## Reading and writing

```python
from sales import sales

sales.to_csv("sales.csv", index=False)
sales.to_parquet("sales.parquet", index=False)

import pandas as pd

from_csv = pd.read_csv("sales.csv")
from_parquet = pd.read_parquet("sales.parquet")
print(from_csv["date"].dtype)
print(from_parquet["date"].dtype)
print(from_parquet.equals(sales))
```

```text
str
datetime64[us]
True
```

**CSV** is text: it loses types, so dates come back as strings unless you ask for `parse_dates`. **Parquet** is a binary columnar format that stores types, compresses well and can read a few columns without reading the rest (`columns=[...]`). Prefer it for anything your own programs read back.

Pass `index=False` unless the index carries information, or the CSV gains a nameless first column.

### SQL

pandas reads from and writes to databases:

```python
import sqlite3

import pandas as pd

from sales import sales

with sqlite3.connect(":memory:") as db:
    sales.to_sql("sales", db, index=False)
    query = """
        SELECT city, SUM(units) AS units
        FROM sales
        WHERE price < ?
        GROUP BY city ORDER BY city
    """
    print(pd.read_sql_query(query, db, params=(4,)))
```

```text
      city  units
0  Plovdiv   15.0
1    Sofia   21.0
2    Varna    4.0
```

Always pass values as `params`, never with string formatting. For PostgreSQL, pass a SQLAlchemy engine in place of the SQLite connection (Book 1, Part III). Let the database filter and aggregate large tables; load only what you need.

### Large files

For a CSV that does not fit in memory, ask for chunks and aggregate as you go:

```python
import pandas as pd

from sales import sales

sales.to_csv("big.csv", index=False)
total = 0.0
for chunk in pd.read_csv("big.csv", chunksize=3):
    total += chunk["units"].sum()
print(total)
```

```text
64.0
```

`usecols` and `dtype` in `read_csv` also cut memory a great deal.

## The same pipeline in Polars

**Polars** is a newer DataFrame library written in Rust. It has no index, uses expressions instead of lambdas, runs on several cores, and can plan a whole query before running it.

```python
from io import StringIO

import polars as pl

from sales import CSV

lazy = (
    pl.read_csv(StringIO(CSV), try_parse_dates=True)
    .lazy()
    .drop_nulls("units")
    .with_columns(revenue=pl.col("units") * pl.col("price"))
    .group_by("city")
    .agg(pl.col("revenue").sum().round(1))
    .sort("city")
)
print(lazy.collect())
```

```text
shape: (3, 2)
┌─────────┬─────────┐
│ city    ┆ revenue │
│ ---     ┆ ---     │
│ str     ┆ f64     │
╞═════════╪═════════╡
│ Plovdiv ┆ 79.5    │
│ Sofia   ┆ 93.6    │
│ Varna   ┆ 64.8    │
└─────────┴─────────┘
```

The **lazy** version builds a plan and runs it on `collect()`. With `pl.scan_csv` or `pl.scan_parquet`, Polars reads only the columns and rows the plan needs.

| | pandas | Polars |
|---|---|---|
| index | yes | no |
| execution | eager, mostly one core | eager or lazy, many cores |
| expressions | lambdas and `pd.col` | `pl.col` everywhere |
| ecosystem | accepted almost everywhere | growing |

Use pandas by default, because the ML libraries and most examples expect it. Reach for Polars when pandas is too slow or too large for memory. Conversion is one call: `pl.from_pandas(df)` and `frame.to_pandas()`.

## Sharp edges

**Alignment surprises.** Adding two Series with different indexes gives `NaN` where labels do not match. After filtering, `reset_index(drop=True)` if you mean to work by position.

**Integers that become floats.** One missing value turns an integer column into `float64`. The nullable dtype `Int64`, with a capital I, keeps integers:

```python
import pandas as pd

print(pd.Series([1, None, 3]).dtype)
print(pd.Series([1, None, 3], dtype="Int64"))
```

```text
float64
0       1
1    <NA>
2       3
dtype: Int64
```

**Grouping drops missing keys.** Rows whose key is missing vanish from a `groupby` unless you pass `dropna=False`.

**Joins that multiply rows.** A duplicate key on the "one" side silently repeats rows and inflates every later sum. Use `validate`.

**Ambiguous dates.** `01/02/2026` is January or February depending on who wrote it. Give `format="%d/%m/%Y"` to `pd.to_datetime` and do not let it guess.

## Mental model checklist

- A DataFrame is a set of named, typed columns sharing an index.
- Arithmetic aligns on labels, not positions.
- `loc` is by label and includes the end; `iloc` is by position.
- Selections are copies; change data with a single `loc` assignment.
- Build new tables with chains of `assign`, filtering and `groupby`.
- `agg` gives one row per group, `transform` one per original row.
- Check row counts around every join.

## Key takeaways

- Look first: `head`, `info`, `describe`, `value_counts`.
- pandas 3 stores text as `str` and follows copy-on-write.
- Vectorised column operations replace loops and `apply`.
- Named aggregation, `transform` and `pivot_table` cover most summaries.
- `merge` is a join; `validate` guards it.
- A datetime index gives period slicing, `resample`, `shift` and `rolling`.
- Parquet keeps types; CSV does not.
- Polars is the option for larger or heavier work.

## Review Questions

1. What is the difference between a Series and a DataFrame?
2. What happens when you add two Series whose indexes only partly overlap?
3. Why is `df["count"]` safer than `df.count`?
4. A column of whole numbers has one gap. What dtype do you get by default, and how do you keep integers?
5. What dtype do text columns have in pandas 3?
6. When is a `category` dtype worth it?
7. How do you select the rows where `units` is over 10 and the city is Sofia?
8. How do slices differ between `loc` and `iloc`?
9. What does `assign` do to the original DataFrame?
10. Why pass a `lambda` to `assign` in a chain?
11. What is copy-on-write, and what does `col = df["a"]; col.iloc[0] = 9` do to `df`?
12. Why does `df[df["a"] > 1]["b"] = 5` not work, and what is the correct line?
13. Why is `apply` with `axis=1` usually a poor choice?
14. What happens in `case_when` to a row that matches no condition?
15. What is the difference between `size` and `count` in an aggregation?
16. When do you need `transform` rather than `agg`?
17. What do `pivot_table` and `melt` do?
18. Name the join types of `merge`, and the default.
19. A merge returned more rows than the left table had. Why, and how do you catch it?
20. What does `resample("MS").sum()` compute?
21. What do `shift(1)` and `rolling(3).mean()` give in the first rows?
22. How do `tz_localize` and `tz_convert` differ?
23. Give two advantages of Parquet over CSV.
24. Why pass `params` to `read_sql_query`?
25. How can you total a column of a CSV larger than memory?
26. What does lazy execution in Polars buy you?
27. What does `groupby` do with rows whose key is missing?
28. Why specify `format` when parsing dates?
