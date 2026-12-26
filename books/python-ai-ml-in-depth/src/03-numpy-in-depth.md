# NumPy in Depth

Every library in this book is built on one idea: keep numbers in a large, typed block of memory, and apply operations to the whole block at once from compiled code. NumPy is where that idea is easiest to see. pandas columns are NumPy-like arrays, scikit-learn takes NumPy arrays in and returns them, and a PyTorch tensor behaves almost exactly like one. Time spent here pays back in every later chapter.

## The array

The central type is `ndarray`, the n-dimensional array:

```python
import numpy as np

a = np.array([[1, 2, 3], [4, 5, 6]])
print(a)
print("shape:", a.shape)
print("ndim:", a.ndim)
print("size:", a.size)
print("dtype:", a.dtype)
```

```text
[[1 2 3]
 [4 5 6]]
shape: (2, 3)
ndim: 2
size: 6
dtype: int64
```

`shape` is a tuple with the length of each **axis**. Here axis 0 has length 2 (the rows) and axis 1 has length 3 (the columns). A one-dimensional array of four numbers has shape `(4,)`, a tuple with one item. A batch of 32 colour images of 224 by 224 pixels has shape `(32, 3, 224, 224)`. Reading shapes fluently is the most useful skill in numerical code.

> **Coming from JS/TS.** A JS array of arrays is a tree of separate objects, and each row can have its own length. An `ndarray` is one contiguous block plus a description of how to index it. It cannot be ragged, it holds one type, and it has no `push`. The nearest thing you know is a `TypedArray`, with dimensions added.

### dtype

All elements share one **data type**, the `dtype`. It fixes how many bytes each element takes and what operations mean:

| dtype | Bytes | Typical use |
|---|---|---|
| `bool` | 1 | masks |
| `uint8` | 1 | image pixels, 0 to 255 |
| `int64` | 8 | counts, indices (the default integer) |
| `float32` | 4 | neural networks, large data |
| `float64` | 8 | the default float |

NumPy picks a dtype from the values, or you say which:

```python
import numpy as np

print(np.array([1, 2]).dtype)
print(np.array([1, 2.5]).dtype)
print(np.array([1, 2], dtype=np.float32).dtype)

x = np.array([1.9, -1.9, 2.5])
print(x.astype(np.int64))
```

```text
int64
float64
float32
[ 1 -1  2]
```

`astype` returns a new array. Converting a float to an integer cuts towards zero; it does not round.

Fixed-size integers **overflow silently**, unlike Python's `int`, which grows as needed:

```python
import numpy as np

pixels = np.array([200, 100], dtype=np.uint8)
print(pixels + pixels)
print(pixels.astype(np.int64) + pixels)
```

```text
[144 200]
[400 200]
```

`200 + 200` is 400, which does not fit in eight bits, so it wraps round to 144. This is the classic bug in image code. Convert to a wider type before arithmetic.

### Missing values

Floating-point arrays can hold `nan`, "not a number", which NumPy uses for missing data. It has two surprising properties: it is not equal to anything, including itself, and it spreads through arithmetic.

```python
import numpy as np

x = np.array([1.0, np.nan, 3.0])
print(x == np.nan)
print(np.isnan(x))
print(x.sum(), np.nansum(x), np.nanmean(x))
```

```text
[False False False]
[False  True False]
nan 4.0 2.0
```

Integer arrays have no `nan`. An integer column with a gap in it becomes a float column, or needs one of pandas' nullable types (Chapter 3).

### Making arrays

You rarely type the values. These constructors cover most needs:

```python
import numpy as np

print(np.zeros((2, 3)))
print(np.ones(4, dtype=np.int64))
print(np.full((2, 2), 7))
print(np.arange(0, 10, 3))
print(np.linspace(0, 1, 5))
print(np.eye(3))
```

```text
[[0. 0. 0.]
 [0. 0. 0.]]
[1 1 1 1]
[[7 7]
 [7 7]]
[0 3 6 9]
[0.   0.25 0.5  0.75 1.  ]
[[1. 0. 0.]
 [0. 1. 0.]
 [0. 0. 1.]]
```

`arange` is like Python's `range`: it takes a step and leaves out the stop value. `linspace` takes a **count** and includes both ends. Use `linspace` for floats, where a step can produce one element more or less than you expect.

## Shape and strides

Behind an array is a flat buffer. Two pieces of information turn it into a grid: the shape, and the **strides**, the number of bytes to move along each axis to reach the next element.

```python
import numpy as np

a = np.arange(12, dtype=np.int64)
b = a.reshape(3, 4)
print(b)
print(b.strides)
print(b.T.shape, b.T.strides)
print(np.shares_memory(a, b.T))
```

```text
[[ 0  1  2  3]
 [ 4  5  6  7]
 [ 8  9 10 11]]
(32, 8)
(4, 3) (8, 32)
True
```

Each `int64` is 8 bytes. To move down one row of `b` you skip four elements, 32 bytes; to move right, 8 bytes. The **transpose** `b.T` swaps the strides and the shape, and copies nothing. `reshape` also usually only rewrites this description, which is why it is free even for a huge array.

### reshape, ravel and new axes

`reshape` must keep the number of elements. One dimension may be `-1`, meaning "work it out":

```python
import numpy as np

a = np.arange(12)
print(a.reshape(2, -1).shape)
print(a.reshape(-1, 1).shape)
print(a.reshape(2, 2, 3).shape)
print(a[np.newaxis, :].shape)
print(a[:, None].shape)
```

```text
(2, 6)
(12, 1)
(2, 2, 3)
(1, 12)
(12, 1)
```

`reshape(-1, 1)` turns a vector into a one-column table, which scikit-learn asks for when there is a single feature. `np.newaxis`, another name for `None`, inserts an axis of length 1. `ravel()` flattens back to one dimension.

### Joining arrays

`concatenate` joins along an existing axis. `stack` creates a new one:

```python
import numpy as np

a = np.array([1, 2, 3])
b = np.array([4, 5, 6])

print(np.concatenate([a, b]))
print(np.stack([a, b]).shape)
print(np.stack([a, b], axis=1))
```

```text
[1 2 3 4 5 6]
(2, 3)
[[1 4]
 [2 5]
 [3 6]]
```

Every join allocates a new array. Appending in a loop copies the data again on each step, so collect the pieces in a Python list and join once at the end.

## Vectorisation

An operator on an array applies to every element:

```python
import numpy as np

price = np.array([10.0, 20.0, 30.0])
qty = np.array([3, 1, 2])

print(price * qty)
print(price * 1.2)
print(price > 15)
print(np.sqrt(price).round(3))
print((price * qty).sum())
```

```text
[30. 20. 60.]
[12. 24. 36.]
[False  True  True]
[3.162 4.472 5.477]
110.0
```

This is **vectorisation**. The loop still happens, but inside compiled code that works on the raw buffer, without creating a Python object per element. Functions such as `np.sqrt`, `np.exp` and `np.log` that work element by element are called **universal functions**, or ufuncs.

### How much faster

<!-- approx -->
```python
import timeit

import numpy as np

n = 1_000_000
data = list(range(n))
array = np.arange(n)

loop = timeit.timeit(
    lambda: sum(x * x for x in data), number=5
) / 5
vector = timeit.timeit(
    lambda: (array * array).sum(), number=5
) / 5

print(f"loop   {loop * 1000:.1f} ms")
print(f"numpy  {vector * 1000:.1f} ms")
print(f"ratio  {loop / vector:.0f}x")
```

On the book's machine this prints roughly:

```text
loop   47.5 ms
numpy  1.9 ms
ratio  25x
```

Your figures will differ, but the ratio is normally in the tens, sometimes far more. The rule that follows is simple: **if you are writing a `for` loop over the elements of an array, look for the array operation that replaces it.**

> **Coming from JS/TS.** `array.map(x => x * 2)` calls your function once per element. In NumPy you do not pass a function; you write `array * 2`. `np.vectorize` exists and looks like `map`, but it is a Python loop underneath and gains no speed.

### Conditions without loops

`np.where` is a vectorised `if`/`else`, and `clip` limits values to a range:

```python
import numpy as np

t = np.array([-5, 12, 25, 41])

print(np.where(t < 0, 0, t))
print(np.where(t > 30, "hot", "ok"))
print(t.clip(0, 30))
print(np.select(
    [t < 0, t < 20, t < 30],
    ["freezing", "cool", "warm"],
    default="hot",
))
```

```text
[ 0 12 25 41]
['ok' 'ok' 'ok' 'hot']
[ 0 12 25 30]
['freezing' 'cool' 'warm' 'hot']
```

`np.select` checks the conditions in order and takes the first that is true, like a chain of `else if`. Both `where` and `select` **evaluate every branch for every element** before choosing, so they cannot protect you from, say, a division by zero in one branch.

## Broadcasting

`price * 1.2` combined an array of three numbers with a single one. **Broadcasting** is the general rule that makes this work for arrays of different shapes. NumPy compares the two shapes **from the right**, one axis at a time:

1. If one array has fewer axes, its shape is padded with 1s on the left.
2. Two lengths are compatible if they are equal, or if one of them is 1.
3. An axis of length 1 is stretched, without copying, to match the other.
4. Any other difference is an error.

Work through a table of 3 rows and 4 columns, and add a vector of 4:

```text
a     (3, 4)
b        (4,)   padded to (1, 4)
result (3, 4)   b is repeated down the rows
```

```python
import numpy as np

a = np.arange(12).reshape(3, 4)
b = np.array([100, 200, 300, 400])
print(a + b)
```

```text
[[100 201 302 403]
 [104 205 306 407]
 [108 209 310 411]]
```

A vector of 3 does not work, because the comparison starts at the right, where 4 and 3 differ:

```python
import numpy as np

a = np.arange(12).reshape(3, 4)
row = np.array([1, 2, 3])

try:
    a + row
except ValueError as e:
    print(str(e).split(" with ")[0])

print(a + row[:, None])
```

```text
operands could not be broadcast together
[[ 1  2  3  4]
 [ 6  7  8  9]
 [11 12 13 14]]
```

Giving the vector the shape `(3, 1)` makes it a column, which is then repeated across.

### Centring and scaling a table

The pattern you will write most is "for each column, subtract its mean and divide by its standard deviation". This is what `StandardScaler` did in Chapter 1:

```python
import numpy as np

X = np.array([[150.0, 50.0],
              [160.0, 60.0],
              [170.0, 70.0]])

mean = X.mean(axis=0)
std = X.std(axis=0)
Z = (X - mean) / std

print(mean, std.round(3))
print(Z.round(3))
```

```text
[160.  60.] [8.165 8.165]
[[-1.225 -1.225]
 [ 0.     0.   ]
 [ 1.225  1.225]]
```

`mean` has shape `(2,)`, so it lines up with the columns of the `(3, 2)` table.

### Outer combinations

Broadcasting a column against a row gives every pair:

```python
import numpy as np

x = np.array([1, 2, 3])
y = np.array([10, 20])
print(x[:, None] * y)
```

```text
[[10 20]
 [20 40]
 [30 60]]
```

The same trick computes all pairwise distances between points:

```python
import numpy as np

p = np.array([[0.0, 0.0], [3.0, 4.0], [6.0, 8.0]])
diff = p[:, None, :] - p[None, :, :]
print(diff.shape)
print(np.sqrt((diff ** 2).sum(axis=2)))
```

```text
(3, 3, 2)
[[ 0.  5. 10.]
 [ 5.  0.  5.]
 [10.  5.  0.]]
```

It is neat, and it also allocates `n × n × 2` numbers. With 100,000 points that is 160 GB. Broadcasting saves copying the inputs, not the size of the result.

## Indexing

### Basic indexing and slices

Give one index or slice per axis, separated by commas:

```python
import numpy as np

a = np.arange(12).reshape(3, 4)
print(a[1, 2])
print(a[1])
print(a[:, 0])
print(a[0:2, 1:3])
print(a[-1, ::2])
```

```text
6
[4 5 6 7]
[0 4 8]
[[1 2]
 [5 6]]
[ 8 10]
```

An integer removes an axis; a slice keeps it. So `a[:, 0]` has shape `(3,)`, and `a[:, 0:1]` has shape `(3, 1)`.

### Views and copies

Basic indexing returns a **view**: a new description of the same memory. Writing through it changes the original.

```python
import numpy as np

a = np.arange(6)
view = a[1:4]
view[0] = 100
print(a)

safe = a[1:4].copy()
safe[0] = -1
print(a)
```

```text
[  0 100   2   3   4   5]
[  0 100   2   3   4   5]
```

> **Coming from JS/TS.** `array.slice()` returns a copy. A NumPy slice does not. The match in JavaScript is `TypedArray.prototype.subarray`, which also shares the buffer. Call `.copy()` when you need independence.

### Boolean masks

An array of booleans selects the elements where it is true:

```python
import numpy as np

t = np.array([12, -3, 25, -8, 30])
mask = t < 0
print(mask)
print(t[mask])
print(t[~mask])
print(t[(t > 0) & (t < 26)])
print(mask.sum(), mask.any(), mask.all())

t[mask] = 0
print(t)
```

```text
[False  True False  True False]
[-3 -8]
[12 25 30]
[12 25]
2 True False
[12  0 25  0 30]
```

Combine masks with `&`, `|` and `~`, not with `and`, `or` and `not`, which ask for a single truth value and raise an error for arrays. Put each comparison in brackets, because `&` binds more tightly than `<`. Since `True` counts as 1, `mask.sum()` counts matches and `mask.mean()` is the fraction that match.

### Fancy indexing

An array of integers picks elements in the order given, with repeats allowed:

```python
import numpy as np

names = np.array(["ann", "bob", "cy"])
print(names[[2, 0, 2]])

a = np.arange(12).reshape(3, 4)
print(a[[0, 2]])
print(a[[0, 2], [1, 3]])

picked = a[[0, 2]]
picked[0, 0] = 99
print(a[0, 0])
```

```text
['cy' 'ann' 'cy']
[[ 0  1  2  3]
 [ 8  9 10 11]]
[ 1 11]
0
```

Two integer arrays are **paired**: `a[[0, 2], [1, 3]]` is the elements `(0, 1)` and `(2, 3)`, not a 2 by 2 block. For the block use `a[np.ix_([0, 2], [1, 3])]`.

Masks and integer arrays always give a **copy**. The exception that confuses people is assignment: `a[mask] = 0` writes into `a`, because nothing is being taken out first.

## Reductions and ordering

A **reduction** combines many values into one. Without `axis` it uses the whole array. With `axis=k` it collapses axis `k`, and the result keeps the others.

```python
import numpy as np

a = np.array([[3, 8, 1],
              [9, 2, 7]])

print(a.sum(), a.max())
print(a.sum(axis=0))
print(a.sum(axis=1))
print(a.mean(axis=1, keepdims=True))
```

```text
30 9
[12 10  8]
[12 18]
[[4.]
 [6.]]
```

Read `axis=0` as "go down the rows", giving one result per column. `keepdims=True` leaves an axis of length 1 in place, so the result still broadcasts against the original, for example to turn each row into shares of its total: `a / a.sum(axis=1, keepdims=True)`.

### Positions and sorting

`argmax` and `argmin` return **where** the value is. `argsort` returns the indices that would sort the array:

```python
import numpy as np

names = np.array(["ann", "bob", "cy", "dee"])
score = np.array([72, 95, 58, 95])

print(score.argmax(), names[score.argmax()])
order = np.argsort(score, stable=True)
print(order)
print(names[order])
print(names[np.argsort(-score, stable=True)][:2])
```

```text
1 bob
[2 0 1 3]
['cy' 'ann' 'bob' 'dee']
['bob' 'dee']
```

`argsort` is how you sort several arrays by one of them. `argmax` reports the first of equal values. The default sort does not promise to keep the order of equal items, so ask for `stable=True` when that matters. Sorting the negated scores gives descending order.

`np.sort(a)` returns a sorted copy and `a.sort()` sorts in place, returning `None`.

> **Coming from JS/TS.** `array.sort()` with no comparator sorts numbers as strings. NumPy sorts by value, and there is no comparator at all: you build the key as an array and `argsort` it.

### Counting distinct values

```python
import numpy as np

x = np.array(["b", "a", "b", "c", "b", "a"])
values, counts = np.unique(x, return_counts=True)
print(values)
print(counts)
print(np.bincount([0, 2, 2, 3]))
print(np.cumsum([1, 2, 3, 4]))
```

```text
['a' 'b' 'c']
[2 3 1]
[1 0 2 1]
[ 1  3  6 10]
```

## einsum

`einsum` describes a computation by naming the axes. Each input gets one letter per axis, and the letters after `->` are the axes of the result. An index that is missing from the output is summed over.

```python
import numpy as np

a = np.arange(6).reshape(2, 3)
b = np.arange(12).reshape(3, 4)

print(np.einsum("ij->ji", a).shape)   # transpose
print(np.einsum("ij->j", a))          # column sums
print(np.einsum("ij,jk->ik", a, b).shape)  # matmul
print(np.einsum("ij,ij->i", a, a))    # row dot rows
```

```text
(3, 2)
[3 5 7]
(2, 4)
[ 5 50]
```

For two-dimensional work, `@`, `.T` and `sum(axis=...)` are clearer. `einsum` earns its place with three or more axes: Chapter 14 writes attention with batched matrix multiplication (`Q @ K.transpose(-2, -1)`), and `einsum("bqd,bkd->bqk", Q, K)` expresses the same operation in one line—for each item in the batch, the dot product of every query with every key. (Similarly, `ravel()` returns a flattened view when possible, whereas `flatten()` always returns a copy.)

## Random numbers

Create a generator with a seed and pass it to whatever needs randomness:

```python
import numpy as np

rng = np.random.default_rng(seed=7)

print(rng.integers(1, 7, size=5))     # dice
print(rng.random(3).round(3))         # [0, 1)
print(rng.normal(170, 10, 4).round(1))
print(rng.choice(["a", "b", "c"], size=4))
print(rng.permutation(5))
```

```text
[6 4 5 6 4]
[0.225 0.3   0.874]
[170.6 183.4 165.1 163.8]
['c' 'c' 'a' 'b']
[3 1 4 0 2]
```

`integers` leaves out the upper bound. `choice` samples with replacement unless you pass `replace=False`. `permutation` returns a shuffled copy, and indexing with it shuffles several arrays the same way:

```python
import numpy as np

rng = np.random.default_rng(0)
X = np.arange(8).reshape(4, 2)
y = np.arange(4)

idx = rng.permutation(len(y))
print((X[idx][:, 0] == y[idx] * 2).all())
```

```text
True
```

Old code calls `np.random.seed` and `np.random.rand`, which share one hidden global generator. A generator object you pass around is easier to test and cannot be disturbed by a library.

## Linear algebra

`*` multiplies element by element. **Matrix multiplication** is `@`:

```python
import numpy as np

A = np.array([[1, 2], [3, 4]])
B = np.array([[10, 0], [0, 10]])

print(A * B)
print(A @ B)
print(A @ np.array([1, 1]))
print(np.array([1, 2, 3]) @ np.array([4, 5, 6]))
```

```text
[[10  0]
 [ 0 40]]
[[10 20]
 [30 40]]
[3 7]
32
```

For shapes `(n, k) @ (k, m)` the result is `(n, m)`: the inner lengths must match. A table of samples `X` with shape `(n, k)` times a weight vector `w` of shape `(k,)` gives `n` predictions at once. That line, `X @ w + b`, is a whole linear model.

```python
import numpy as np

X = np.array([[1.0, 2.0], [2.0, 0.0], [3.0, 1.0]])
w = np.array([2.0, -1.0])
b = 0.5
print(X @ w + b)
```

```text
[0.5 4.5 5.5]
```

### Solving and norms

`np.linalg.solve` solves `A x = y`. Use it instead of computing an inverse, which is slower and less accurate. A **norm** is the length of a vector.

```python
import numpy as np

# 2 coffees + 1 cake = 11, 1 coffee + 3 cakes = 18
A = np.array([[2.0, 1.0], [1.0, 3.0]])
y = np.array([11.0, 18.0])
x = np.linalg.solve(A, y)
print(x)
print(np.allclose(A @ x, y))
print(np.linalg.norm([3.0, 4.0]))
```

```text
[3. 5.]
True
5.0
```

Compare floating-point arrays with `np.allclose`, not `==`. When there are more equations than unknowns, as when fitting a line to many points, `np.linalg.lstsq` finds the values with the smallest squared error.

### Cosine similarity

The dot product of two vectors scaled to length 1 is their **cosine similarity**: 1 for the same direction, 0 for unrelated, -1 for opposite. It is how Chapter 18 finds the documents closest to a question.

```python
import numpy as np

docs = np.array([[1.0, 0.0], [1.0, 1.0], [0.0, 2.0]])
query = np.array([2.0, 0.0])

def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

sims = unit(docs) @ unit(query)
print(sims.round(3))
print(np.argsort(-sims))
```

```text
[1.    0.707 0.   ]
[0 1 2]
```

(On a zero vector, the norm is `0` and `unit` produces `nan`; guard with `np.maximum(norm, 1e-12)` in production code.)

## Saving arrays

```python
import numpy as np

a = np.arange(5)
b = np.eye(2)
np.savez_compressed("arrays.npz", a=a, b=b)

with np.load("arrays.npz") as data:
    print(data.files)
    print(data["a"])
```

```text
['a', 'b']
[0 1 2 3 4]
```

`.npy` holds one array and `.npz` holds several by name. Both keep dtype and shape exactly. `np.load` refuses object arrays unless you pass `allow_pickle=True`, which you should not do with a file you did not make.

## Sharp edges

**Silent integer overflow.** `uint8` and `int32` wrap without warning. Check the dtype of data that came from images or files.

**Views you did not expect.** A function that modifies a slice of its argument modifies the caller's array. Copy at the boundary if you intend to change values.

**The shape `(n,)` against `(n, 1)`.** Subtracting a column from a vector broadcasts to an `n × n` table, with no error:

```python
import numpy as np

pred = np.array([1.0, 2.0, 3.0])
true = np.array([[1.0], [2.0], [3.0]])
print((pred - true).shape)
print(np.mean((pred - true) ** 2))
print(np.mean((pred - true.ravel()) ** 2))
```

```text
(3, 3)
1.3333333333333333
0.0
```

The predictions are perfect, and the first error calculation says otherwise. This bug appears in real training loops. When a number looks wrong, print the shapes.

**Object arrays.** Mixing types, such as `np.array([1, "a", None], dtype=object)`, gives an array of Python references with none of the speed.

## Mental model checklist

- An array is one typed buffer plus a shape and strides.
- Operators work element by element; `@` is matrix multiplication.
- Broadcasting aligns shapes from the right and stretches axes of length 1.
- Slices are views; masks and integer arrays give copies.
- `axis=k` is the axis that disappears.
- A loop over elements usually has an array replacement.
- When results look odd, check `shape` and `dtype` first.

## Key takeaways

- `dtype` fixes the size and meaning of every element; integers overflow and `nan` spreads.
- `reshape` and `.T` usually only change the description of the data.
- Vectorised code is shorter and far faster than a Python loop.
- Broadcasting removes most explicit repetition, and can silently build a large or wrongly shaped result.
- Boolean masks filter and assign; `argsort` sorts one array by another.
- Use `np.random.default_rng(seed)` for repeatable randomness.
- `X @ w + b` is a linear model; cosine similarity is a dot product of unit vectors.

## Review Questions

1. What are the `shape`, `ndim` and `size` of `np.zeros((2, 5, 3))`?
2. Give two differences between an `ndarray` and a JavaScript array of arrays.
3. What does `np.array([1, 2.5]).dtype` give, and why?
4. What does `np.array([250], dtype=np.uint8) + np.uint8(10)` print?
5. What does `np.array([1.7, -1.7]).astype(int)` give?
6. Why is `x == np.nan` useless, and what do you use instead?
7. How do `arange` and `linspace` differ?
8. What are the strides of a `(3, 4)` array of `int64`, and of its transpose?
9. What does `-1` mean in `a.reshape(2, -1)`?
10. What is the difference between `concatenate` and `stack`?
11. Why should you not call `np.concatenate` inside a loop to grow an array?
12. State the broadcasting rule for two shapes.
13. What is the result shape of `(8, 1, 6) + (7, 1)`?
14. Can shapes `(3, 4)` and `(3,)` be added? How would you add the vector to each column?
15. What does `X.mean(axis=0)` compute for a table of samples and features?
16. Which of `a[1:3]`, `a[[1, 2]]` and `a[a > 0]` returns a view?
17. After `b = a[:2]; b[0] = 9`, what is `a[0]`, and how would you avoid that?
18. Why does `a[(a > 0) and (a < 5)]` fail?
19. What does `a[[0, 1], [1, 0]]` select from a 2 by 2 array?
20. For `a` of shape `(3, 4)`, what shapes are `a.sum(axis=1)` and `a.sum(axis=1, keepdims=True)`?
21. How do you get the names in order of descending score?
22. What does `np.where(x > 0, x, 0)` do, and does it evaluate both branches?
23. What does the einsum `"ij,jk->ik"` compute?
24. Why pass a generator around instead of using `np.random.seed`?
25. How do `A * B` and `A @ B` differ?
26. What shape is `X @ w` for `X` of shape `(100, 5)` and `w` of shape `(5,)`?
27. Why use `solve` rather than an inverse, and `allclose` rather than `==`?
28. What is cosine similarity, and what value do two vectors in the same direction have?
29. `pred` has shape `(n,)` and `true` has shape `(n, 1)`. What goes wrong in `pred - true`?
30. Why is loading a `.npy` file with `allow_pickle=True` from a stranger risky?
