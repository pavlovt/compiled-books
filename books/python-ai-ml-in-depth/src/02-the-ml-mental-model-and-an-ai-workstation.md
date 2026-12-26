# The ML Mental Model and an AI Workstation

This chapter does two jobs. It replaces the vague picture of "AI" with a precise one that a programmer can reason about, and it sets up the machine you will use for the rest of the book: one uv project, a CUDA build of PyTorch, JupyterLab, and the habits that make a result repeatable. It ends with a complete model, loaded, trained and measured, in about thirty lines.

## Learning a function from examples

A program is a function you write. You read the requirements, decide the rules, and type them in:

```python
def is_large_order(total, items):
    return total > 500 or items > 20

print(is_large_order(620, 3))
print(is_large_order(80, 4))
```

```text
True
False
```

That works when you know the rules. Now try to write `is_spam(email)`, or `price_of(house)`, or `what_digit(pixels)`. You can tell a spam message from a real one, but you cannot write down how, and any rules you do write break on the next campaign.

**Machine learning** turns the problem round. Instead of writing the function, you collect examples of inputs with their correct outputs, choose a family of functions with adjustable numbers in them, and let an algorithm find the numbers that make the function agree with the examples. The vocabulary for this is small, and you will use it on every page:

| Term | Meaning | Programmer's picture |
|---|---|---|
| sample | one example | one row, one record |
| features | the inputs for a sample | the arguments |
| label or target | the correct output | the expected return value |
| model | the function being fitted | the function body |
| parameters | the numbers inside the model | constants you did not type |
| hyperparameters | settings chosen before fitting | configuration |
| loss | how wrong the model is, as a number | a failing-test counter |
| training | finding the parameters | generating the function |
| inference | calling the fitted model | calling the function |

Here is the whole idea at its smallest. The data are delivery distances and delivery times, and the model is a straight line, `time = w * distance + b`, with two parameters:

```python
import numpy as np

distance = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
minutes = np.array([12.0, 14.0, 17.0, 18.0, 21.0])

# training: find the w and b with the smallest error
w, b = np.polyfit(distance, minutes, deg=1)
print(f"w = {w:.2f}, b = {b:.2f}")

# inference: use them on an input not in the data
print(f"{w * 7 + b:.1f} minutes")
```

```text
w = 2.20, b = 9.80
25.2 minutes
```

Nobody wrote "2.2 minutes per kilometre plus 9.8 minutes to get out of the door". The numbers came from the data. Everything else in Parts I to III is this same move with more inputs, more flexible functions and more care about whether the answer can be trusted.

### Training and inference are different programs

**Training** reads many samples, often many times, and changes the parameters. It is slow and expensive, and it happens occasionally. **Inference** reads one input (or a batch), leaves the parameters alone and returns a prediction. It is fast and cheap, and it happens on every request.

Between them sits a file: the saved parameters, called a **model** or **checkpoint**. A production web service usually only does inference. It loads the file once at start-up and calls it from a request handler, much as it would use a compiled WASM module that somebody else built.

### The most important rule: measure on unseen data

A model that has seen the answers can score well by remembering them. What you care about is how it does on inputs it has never seen, so you always keep some samples back:

- the **training set** is what the model learns from;
- the **test set** is touched once, at the end, to estimate real performance.

A large gap between the two scores is called **overfitting**: the model has learned the noise in its examples as if it were a rule. A model that does badly on both is **underfitting**: it is too simple, or the features do not carry the answer. Chapter 6 adds a third set, for making choices along the way.

### Overfitting you can see

Give a model enough adjustable numbers and it will pass through every training point, noise included. Here the true rule is a straight line, and each measurement is off by a little. Fit it with two parameters, and again with eight:

```python
import numpy as np

rng = np.random.default_rng(seed=1)

def measure(x):
    return 2 * x + 1 + rng.normal(0, 1, size=len(x))

x_train = np.linspace(0, 7, 8)
x_test = x_train[:-1] + 0.5  # points in between
y_train, y_test = measure(x_train), measure(x_test)

def mse(model, x, y):
    return np.mean((model(x) - y) ** 2)

for degree in (1, 7):
    model = np.polynomial.Polynomial.fit(
        x_train, y_train, degree
    )
    print(
        f"degree {degree}: "
        f"train {mse(model, x_train, y_train):.2f}, "
        f"test {mse(model, x_test, y_test):.2f}"
    )
```

```text
degree 1: train 0.49, test 0.20
degree 7: train 0.00, test 2.30
```

The number is the **mean squared error**, so smaller is better. The curve of degree 7 has eight parameters for eight points and reproduces them exactly, with a training error of zero. Between the points it swings to get there, and the test error shows it. The straight line never matches the training data exactly, and does better on new data.

More data is the other cure: with 800 points instead of 8, eight parameters are no longer enough to memorise anything.

> **Coming from JS/TS.** A unit test that passes tells you the code is right for that input. A test-set score is not like that: it is a statistical estimate, with uncertainty, of how often the model is right on inputs like these. There is no green or red, only "good enough for this use".

### Where classical ML, deep learning and LLMs fit

Three kinds of system are all called AI today, and they suit different problems.

**Classical machine learning** (linear models, decision trees, gradient boosting) works from features that are already meaningful: age, price, number of logins last week. It is the right first choice for tables of data. It trains in seconds to minutes on a CPU, and you can usually explain what it learned. This is Part II.

**Deep learning** uses neural networks with many layers that learn their own features from raw input: pixels, audio samples, characters. It wins on images, sound and text, and it needs more data and usually a GPU. This is Part III.

**Large language models** are very large neural networks that somebody else has already trained on an enormous amount of text. You do not train them; you send them instructions and context through an API, and you build software around the replies. This is Part IV, with Claude.

A rough way to choose:

| The input is | and you have | Try first |
|---|---|---|
| a table of numbers and categories | labelled rows | gradient boosting |
| images or audio | labelled examples | a pretrained network, fine-tuned |
| free text, open-ended task | no training data | an LLM API |
| free text, fixed labels, high volume | thousands of labels | TF-IDF or a small fine-tuned model |
| anything with exact, known rules | a specification | ordinary code |

The last row is not a joke. If you can write the rules, write them: the result is faster, cheaper, testable and never surprising.

The three also combine. A support system might use ordinary code to look up the order, a small classifier to route the ticket, and an LLM to draft the reply.

## A uv project for ML

Book 1 used uv for everything, and this book does too. ML adds two complications. The packages are large (PyTorch with CUDA is a download of gigabytes), and PyTorch builds for a GPU are published on PyTorch's own package index, not on PyPI.

Create the project:

```bash
uv init ai-book --python 3.15
cd ai-book
```

### Dependency groups

You will not need every library for every part, so keep them in **dependency groups**, the standard `[dependency-groups]` table in `pyproject.toml`:

```bash
uv add --group data numpy pandas pyarrow polars scipy
uv add --group data matplotlib seaborn pydantic
uv add --group ml scikit-learn xgboost lightgbm skops
uv add --group ml "fastapi[standard]" httpx
uv add --group llm anthropic mcp claude-agent-sdk
uv add --group notebooks jupyterlab ipykernel
```

A plain `uv sync` installs the project's main dependencies and the `dev` group only. You ask for others by name, or all of them:

```bash
uv sync --group data --group ml
uv sync --all-groups
```

### PyTorch from the CUDA index

The `torch` package on PyPI is not the one you want on every platform: on Windows it is a CPU-only build. PyTorch publishes one index per CUDA version, and you tell uv which packages come from it. Add this to `pyproject.toml`:

```toml
[dependency-groups]
dl = ["torch", "torchvision"]

[tool.uv.sources]
torch = [{ index = "pytorch-cu132" }]
torchvision = [{ index = "pytorch-cu132" }]

[[tool.uv.index]]
name = "pytorch-cu132"
url = "https://download.pytorch.org/whl/cu132"
explicit = true
```

Add the `dl` line to the `[dependency-groups]` table you already have; a TOML table may only appear once. Then run `uv sync --group dl`.

To avoid typing the flags every day, list your defaults in `pyproject.toml` *after* all groups (including `dl` and `dev`) are defined—leaving `"dev"` out would silently stop `uv sync` from installing `pytest`:

```toml
[tool.uv]
default-groups = [
    "dev", "data", "ml", "dl", "llm", "notebooks",
]
```

A service that only does inference can then install just what it needs with `uv sync --no-default-groups --group ml`.

Three parts matter:

- `[[tool.uv.index]]` declares a second package index and gives it a name.
- `explicit = true` means it is used **only** for packages that ask for it by name. Without this, uv would search it for other packages too.
- `[tool.uv.sources]` says which packages ask for it.

The `cu132` in the URL is CUDA 13.2. It does not have to equal the CUDA version your driver reports: a driver runs programs built for its own CUDA version or an older one. You do not need to install the CUDA toolkit, because the wheels carry the libraries they need. You only need a recent NVIDIA driver.

The Hugging Face libraries come from PyPI as usual:

```bash
uv add --group dl transformers datasets accelerate
uv add --group dl sentence-transformers
```

### Checking the GPU

First ask the driver what is in the machine:

```bash
nvidia-smi
```

Then ask PyTorch whether it can use it:

<!-- approx -->
```python
import torch

print(torch.__version__)
print(torch.cuda.is_available())
if torch.cuda.is_available():
    print(torch.cuda.get_device_name(0))
    free, total = torch.cuda.mem_get_info()
    print(f"{total / 2**30:.0f} GiB of GPU memory")
```

On the machine used for this book, with an NVIDIA RTX 3060:

```text
2.16.0+cu132
True
NVIDIA GeForce RTX 3060
12 GiB of GPU memory
```

The `+cu132` suffix is the quickest check that you got the right wheel. A version ending in `+cpu`, or with no suffix on Windows, means the source setting did not take effect.

### No GPU?

Parts I, II and IV do not need one. In Part III every example has a smaller setting that runs on a CPU. Write code that picks the device once and uses it everywhere:

<!-- approx -->
```python
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
x = torch.ones(3, device=device)
print(x.device)
print((x * 2).sum().item())
```

On a Mac with Apple silicon, leave out the index settings (the PyPI wheel is the right one) and use the `mps` device, which `torch.backends.mps.is_available()` reports.

## JupyterLab and when to use it

A **notebook** is a document made of cells. Each cell is code or Markdown, the code runs in a long-lived Python process called the **kernel**, and the output, including plots and tables, appears under the cell. Loading a large dataset once and then trying twenty things on it is exactly what data work needs.

Start it from the project so that the kernel sees your packages:

```bash
uv run jupyter lab
```

The default kernel is then the project's `.venv`. If you want the project to appear by name in a Jupyter or editor installation outside it, register a kernel:

```bash
uv run python -m ipykernel install --user --name ai-book
```

### Hidden state is the trap

The kernel remembers everything that has run, in the order you ran it, not the order on the page. You can delete a cell and its variables live on. You can run cell 7, then edit cell 3, and the notebook shows a result that no top-to-bottom run would produce.

```python
# cell 1
rate = 0.2

# cell 2
price = 100
price = price * (1 + rate)

# run cell 2 again and price is compounded again
price = price * (1 + rate)
print(round(price, 2))
```

```text
144.0
```

Two habits prevent most of the damage. Before believing a result, use **Restart Kernel and Run All Cells**. And avoid cells that modify a variable in terms of itself; give the new value a new name.

### Notebooks explore, modules keep

Use a notebook to look at data, try ideas and draw plots. Once a piece of code is something you rely on, move it into a `.py` module, give it a test, and import it back:

<!-- norun -->
```python
%load_ext autoreload
%autoreload 2

from ai_book.cleaning import clean_orders
```

The two `%` lines are **IPython magics**, not Python. With them the kernel reloads an edited module before running a cell, so you can keep the logic in your editor and the exploration in the notebook.

### A module with a test

Here is what that move looks like. Suppose a notebook has worked out how to clean a column of prices that arrived as text. The cells become a function, `cleaning.py`:

<!-- file: cleaning.py -->
```python
def parse_price(text: str) -> float | None:
    """'$1,250.50' -> 1250.5; blank or 'n/a' -> None."""
    cleaned = text.strip().lstrip("$").replace(",", "")
    if cleaned.lower() in ("", "n/a"):
        return None
    return float(cleaned)
```

and what you checked by eye in the output becomes `test_cleaning.py`:

<!-- norun -->
```python
import pytest

from cleaning import parse_price

@pytest.mark.parametrize(
    ("text", "expected"),
    [("$1,250.50", 1250.5), (" 80 ", 80.0),
     ("", None), ("N/A", None)],
)
def test_parse_price(text, expected):
    assert parse_price(text) == expected

def test_rejects_words():
    with pytest.raises(ValueError):
        parse_price("cheap")
```

Run it with `uv run pytest` after `uv add --dev pytest`. Data code needs tests more than most, because a wrong value rarely raises an error. It flows into the model, and the only symptom is a score that is a little worse, or suspiciously better, than it should be.

A notebook file is JSON that contains outputs, so it produces noisy diffs and can carry data into your repository. Clear the outputs before committing:

```bash
uv run jupyter nbconvert --clear-output --inplace nb.ipynb
```

Every listing in this book is also an ordinary script. Run one with `uv run python listing.py`.

## Reproducibility

"It was 94% yesterday" is a common sentence in ML. Training uses random numbers in many places: how the data is split, the order samples are seen, how a network's weights start. A **seed** fixes the sequence.

### Seeds

NumPy's modern interface is a generator object that you create and pass around:

```python
import numpy as np

a = np.random.default_rng(seed=42)
b = np.random.default_rng(seed=42)
print(a.integers(0, 100, size=5))
print(b.integers(0, 100, size=5))
```

```text
[ 8 77 65 43 43]
[ 8 77 65 43 43]
```

Two generators with the same seed give the same stream. Libraries take seeds in their own ways, so you set each one:

```python
import random

import numpy as np
import torch

def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)  # the legacy global state
    torch.manual_seed(seed)  # CPU and all GPUs

seed_everything(0)
first = torch.rand(3)
seed_everything(0)
print(torch.equal(first, torch.rand(3)))
```

```text
True
```

In scikit-learn the argument is called `random_state`, and you pass it to each splitter or model that uses randomness.

A seed gives you the same result on the same machine with the same versions. It does not promise the same result everywhere. GPU kernels may add floating-point numbers in a different order from run to run, and floating-point addition depends on order:

```python
print((0.1 + 0.2) + 0.3)
print(0.1 + (0.2 + 0.3))
```

```text
0.6000000000000001
0.6
```

So compare trained results with a tolerance, not with `==`, and report them as approximate.

### Pinned versions

`uv.lock` records the exact version and hash of every package, including which index `torch` came from. Commit it. On another machine, `uv sync --locked` installs exactly that set, and fails if `pyproject.toml` and the lock file have drifted apart.

### Recording the hardware and versions

Save the context next to every result you care about. A few lines are enough:

<!-- approx -->
```python
import json
import platform
from importlib.metadata import version

import torch

info = {
    "python": platform.python_version(),
    "packages": {
        name: version(name)
        for name in ("numpy", "scikit-learn", "torch")
    },
    "gpu": torch.cuda.get_device_name(0)
    if torch.cuda.is_available()
    else None,
}
print(json.dumps(info, indent=2))
```

`importlib.metadata.version` takes the **distribution** name, `scikit-learn`, not the import name `sklearn`.

Data needs recording too. Which file, how many rows, and a hash of it if it can change:

```python
import hashlib

data = b"distance,minutes\n1,12\n2,14\n"
print(hashlib.sha256(data).hexdigest()[:12])
```

```text
8b54e9da4d2a
```

## A first end-to-end example

Time to do the whole loop on real data. scikit-learn ships with a few small datasets. This one has 569 tumour samples, each described by 30 measurements and labelled malignant or benign. The five steps are load, split, baseline, fit and measure. Save this as `first_model.py`:

<!-- file: first_model.py -->
```python
from sklearn.datasets import load_breast_cancer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. load: X is (samples, features), y is one label each
X, y = load_breast_cancer(return_X_y=True)
print("data:", X.shape, y.shape)

# 2. split: keep a quarter back for the final measurement
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, stratify=y, random_state=0
)
print("train:", len(X_train), "test:", len(X_test))

# 3. baseline: always predict the most common class
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(X_train, y_train)
print(f"baseline: {baseline.score(X_test, y_test):.3f}")

# 4. fit: scale the features, then logistic regression
model = make_pipeline(
    StandardScaler(), LogisticRegression()
)
model.fit(X_train, y_train)

# 5. measure, on both sets
print(f"train: {model.score(X_train, y_train):.3f}")
print(f"test:  {model.score(X_test, y_test):.3f}")
```

```text
data: (569, 30) (569,)
train: 426 test: 143
baseline: 0.629
train: 0.991
test:  0.958
```

Read it as a programmer.

**`X` and `y`.** By convention `X` is a two-dimensional array, one row per sample and one column per feature, and `y` is a one-dimensional array of labels. The capital letter marks a matrix.

**The split.** `train_test_split` shuffles and cuts. `stratify=y` keeps the same proportion of each class in both parts, and `random_state=0` makes the shuffle repeatable.

**The baseline.** `DummyClassifier` ignores the features and always answers with the commonest label. It scores well above zero because more of the samples are benign. Any model has to beat this to be doing anything at all. Without it, "63% accurate" might sound respectable.

**The pipeline.** The features have very different scales: areas in the thousands, smoothness values below one. `StandardScaler` rescales each column to mean 0 and standard deviation 1. Putting it in a pipeline means it learns those means and deviations from the training data only, then applies the same ones to the test data.

**`fit`, `predict`, `score`.** Every scikit-learn estimator has this shape. `score` for a classifier is **accuracy**, the fraction of samples labelled correctly.

### Using the fitted model

Inference is a method call. `predict` returns labels, and `predict_proba` returns a probability for each class:

```python
from first_model import X_test, model, y_test

one = X_test[:1]  # still two-dimensional: (1, 30)
print(one.shape)
print(model.predict(one), y_test[:1])
print(model.predict_proba(one).round(3))
```

Note the slice. `X_test[0]` would be a one-dimensional array of 30 numbers, and `predict` rejects it, because it expects a table even when the table has one row.

Importing `first_model` runs that file, so the training prints its lines again first. A real project saves the fitted pipeline to disk instead, which Chapter 6 covers. (Also note that a global `seed_everything` helper does not affect explicit `np.random.default_rng(...)` generators, which carry their own seeds.)

### What the number does not tell you

Accuracy treats every mistake alike. Here the two mistakes are very different: telling a patient with a malignant tumour that it is benign is far worse than the reverse. Chapter 8 introduces precision, recall and thresholds, and how to choose a metric from what a mistake costs.

The test set is also small. With 143 samples, one extra mistake moves accuracy by about 0.7 of a percentage point, so do not rank two models that differ by that much.

## Sharp edges

**Fitting the scaler on all the data.** If you scale `X` before splitting, information about the test set leaks into training, and the score flatters the model. Split first; let the pipeline do the rest.

**Tuning on the test set.** Each time you change something because the test score moved, you are fitting your own decisions to the test set. After enough rounds it no longer measures unseen data.

**The CPU wheel.** The most common setup failure is `torch.cuda.is_available()` returning `False` on a machine with a good GPU. Check the version suffix before reinstalling drivers.

**Activating the wrong environment.** A notebook that cannot import a package you just added is almost always running another kernel. `import sys; print(sys.executable)` in a cell tells you which.

**Untrusted model files.** Many model formats are Python pickles underneath, and loading a pickle can run arbitrary code. Treat a model file from a stranger like an executable from a stranger. Chapters 6 and 15 cover the safer formats.

## Mental model checklist

- A model is a function whose constants were found from examples.
- Training changes parameters; inference only reads them.
- A score means something only on data the model has not seen.
- Always compare with a baseline.
- Tables: classical ML. Pixels, audio, text: neural networks. Open-ended language tasks: an LLM API. Known rules: ordinary code.
- One uv project, groups for each part, `torch` from the CUDA index.
- A notebook result counts after Restart and Run All.
- Seeds give repeatability on one setup, not identity across machines.

## Key takeaways

- Machine learning fits a function to labelled examples instead of having you write its rules.
- Keep a test set aside and look at it once; a large gap between training and test scores means overfitting.
- `[dependency-groups]` separates the data, ML, deep learning and LLM stacks.
- GPU builds of PyTorch come from an explicit index set in `[tool.uv.sources]`; check for the `+cu132` suffix.
- JupyterLab is for exploring; code you rely on belongs in tested modules.
- Set seeds, commit `uv.lock`, and record versions and hardware with every result.
- The scikit-learn loop is load, split, baseline, fit, measure.

## Review Questions

1. In one or two sentences, how does building `is_spam` with machine learning differ from writing it by hand?
2. What are the features and the label in a model that predicts a house price from its size and location?
3. What is the difference between a parameter and a hyperparameter?
4. Which of training and inference changes the parameters, and which would a web request handler normally run?
5. Why is the score on the training data a poor estimate of real performance?
6. A model scores 0.99 on training data and 0.71 on test data. What is this called, and what does it mean?
7. A model scores 0.55 on both. What is that called, and name two possible causes.
8. You have 50,000 rows of customer data with a `churned` column. Which kind of model do you try first?
9. You must pull the dates out of free-form emails and have no labelled data. What do you try first?
10. Give a case where the right answer is not machine learning at all.
11. What is a dependency group, and which group does a plain `uv sync` install besides the main dependencies?
12. What does `explicit = true` on a uv index prevent?
13. Your driver reports CUDA 13.4 and the index is `cu132`. Is that a problem? Why?
14. `torch.__version__` ends in `+cpu` on a machine with an RTX card. What is the likely cause?
15. Why is `device = "cuda" if torch.cuda.is_available() else "cpu"` worth writing once at the top of a program?
16. What does the kernel of a notebook remember that the page does not show?
17. What do `%load_ext autoreload` and `%autoreload 2` do?
18. Why clear notebook outputs before committing?
19. Two generators are made with `np.random.default_rng(seed=42)`. What can you say about their outputs?
20. Why can a training run with fixed seeds still give slightly different results on a GPU?
21. What does `uv sync --locked` do if `pyproject.toml` no longer matches `uv.lock`?
22. Why does `version("sklearn")` fail when `import sklearn` works?
23. What shapes do `X` and `y` have for a dataset of 569 samples with 30 features?
24. What do `stratify=y` and `random_state=0` do in `train_test_split`?
25. What does a `DummyClassifier` with `strategy="most_frequent"` predict, and why bother?
26. What does `StandardScaler` do to a column, and from which data should it learn its numbers?
27. Why is `model.predict(X_test[0])` an error, and how do you fix it?
28. What is data leakage? Give the example from this chapter.
29. Why is accuracy alone a weak measure for the tumour model?
30. Why should you not load a model file from an unknown source?
