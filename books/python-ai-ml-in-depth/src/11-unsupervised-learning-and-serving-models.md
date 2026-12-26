# Unsupervised Learning and Serving Models

The first half of this chapter deals with data that has **no labels**: finding groups, compressing many columns into a few, and spotting the unusual. The second half is about what happens after any model is trained: putting it behind an API and watching that it keeps working.

## Clustering

**Clustering** groups similar samples. No answer key exists, so the result is a proposal that a person must judge.

### k-means

k-means looks for `k` centres. It repeats two steps: assign every point to the nearest centre, then move each centre to the mean of its points. Save this as `blobs.py`:

<!-- file: blobs.py -->
```python
from sklearn.datasets import make_blobs

X, truth = make_blobs(
    n_samples=600, centers=4, cluster_std=1.0,
    random_state=42,
)
```

```python
import numpy as np
from sklearn.cluster import KMeans

from blobs import X

model = KMeans(n_clusters=4, n_init=10, random_state=0)
labels = model.fit_predict(X)
print(np.bincount(labels))
print(model.cluster_centers_.round(1))
print(round(model.inertia_))
```

```text
[150 149 151 150]
[[-6.9 -6.8]
 [-2.5  9. ]
 [-8.6  7.3]
 [ 4.7  1.9]]
1160
```

`n_init=10` runs the whole algorithm from ten starting positions and keeps the best, because one start can get stuck. The cluster **numbers** are arbitrary: a rerun may call the same group 2 instead of 0. `inertia_` is the total squared distance from points to their centres.

k-means assumes round clusters of similar size, needs `k` in advance, and depends entirely on distance, so **scale the features** first.

### Choosing k

Inertia always falls as `k` grows, so look for the **elbow** where the gain slows, or use the **silhouette score**, which rewards tight clusters that are far apart (up to 1):

```python
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from blobs import X

for k in (2, 3, 4, 5, 6):
    km = KMeans(n_clusters=k, n_init=10, random_state=0)
    labels = km.fit_predict(X)
    print(k, f"{km.inertia_:7.0f}",
          round(float(silhouette_score(X, labels)), 3))
```

```text
2   18638 0.591
3    4179 0.757
4    1160 0.788
5    1046 0.691
6     938 0.559
```

On real data the scores rarely point this clearly to one value. The best `k` is often the one whose groups someone can name and act on.

### DBSCAN

**DBSCAN** grows clusters from dense areas. It needs no `k`, finds any shape, and labels isolated points `-1`, meaning noise. It needs two settings: `eps`, the neighbourhood radius, and `min_samples`.

```python
import numpy as np
from sklearn.cluster import DBSCAN, KMeans
from sklearn.datasets import make_moons
from sklearn.metrics import adjusted_rand_score

X, truth = make_moons(
    n_samples=300, noise=0.05, random_state=0
)
for model in (
    KMeans(n_clusters=2, n_init=10, random_state=0),
    DBSCAN(eps=0.2, min_samples=5),
):
    labels = model.fit_predict(X)
    score = adjusted_rand_score(truth, labels)
    print(f"{type(model).__name__:7} {score:.2f}",
          len(set(labels.tolist()) - {-1}))
```

```text
KMeans  0.24 2
DBSCAN  1.00 2
```

The **adjusted Rand index** compares a clustering with known groups: 1 is a perfect match and about 0 is chance. It is only usable in experiments like this, where the truth is known. DBSCAN follows the two curves; k-means cuts them with a straight line. Its weakness is clusters of very different densities, and `HDBSCAN` handles that better.

## Dimensionality reduction

Data with many columns is hard to see and often redundant. **Dimensionality reduction** finds a few new columns that keep most of the information.

### PCA

**Principal component analysis** finds the directions of greatest variation, in order. Each component is a weighted mix of the original columns.

```python
from sklearn.datasets import load_digits
from sklearn.decomposition import PCA

X, y = load_digits(return_X_y=True)
pca = PCA().fit(X)
total = pca.explained_variance_ratio_.cumsum()
print(X.shape[1])
for n in (2, 10, 20, 40):
    print(n, round(float(total[n - 1]), 3))
```

```text
64
2 0.285
10 0.738
20 0.894
40 0.988
```

Each digit image has 64 pixels, yet a few dozen components hold nearly all the variation. `PCA(n_components=0.95)` keeps as many as are needed for 95%.

PCA is used to speed up and denoise a model, inside the pipeline:

```python
from sklearn.datasets import load_digits
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_digits(return_X_y=True)
for steps in (
    [StandardScaler()],
    [StandardScaler(), PCA(n_components=20)],
):
    model = make_pipeline(
        *steps, LogisticRegression(max_iter=5000)
    )
    print(round(cross_val_score(model, X, y).mean(), 3))
```

```text
0.92
0.899
```

A third of the columns cost little accuracy. PCA sees only variance, so it can discard a small direction that happens to matter, and its components are harder to explain than the original columns. Standardise first unless all columns share a unit.

### t-SNE and UMAP, for pictures

PCA is linear. **t-SNE** and **UMAP** place points in two dimensions so that neighbours stay neighbours, which shows structure far better:

```python
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from sklearn.datasets import load_digits
from sklearn.manifold import TSNE

X, y = load_digits(return_X_y=True)
points = TSNE(n_components=2, random_state=0).fit_transform(
    X[:800]
)
print(points.shape)
fig, ax = plt.subplots()
sc = ax.scatter(
    *points.T, c=y[:800], cmap="tab10", s=6
)
fig.colorbar(sc, ax=ax)
fig.savefig("tsne.png", dpi=120)
plt.close(fig)
```

```text
(800, 2)
```

Read such plots with care. The **distances between clusters and their sizes mean little**, and different settings give different pictures. Use them to look, not to measure, and never as features for new data: t-SNE cannot place points it was not fitted on. UMAP (the `umap-learn` package) is faster and can.

## Anomaly detection

**Anomaly detection** finds points unlike the rest when you have few or no examples of the bad kind. **Isolation Forest** splits data at random; unusual points are isolated after very few splits.

```python
import numpy as np
from sklearn.ensemble import IsolationForest

rng = np.random.default_rng(0)
normal = rng.normal(0, 1, size=(500, 2))
odd = np.array([[6.0, 6.0], [-7.0, 0.0], [0.0, 8.0]])
X = np.vstack([normal, odd])

model = IsolationForest(
    contamination=0.01, random_state=0
).fit(X)
pred = model.predict(X)
scores = model.decision_function(X)
print((pred == -1).sum())
print(pred[-3:])
print(np.argsort(scores)[:3].tolist())
```

```text
6
[-1 -1 -1]
[500, 502, 501]
```

`-1` marks an anomaly. `contamination` is your guess at the share of anomalies and only moves the threshold; the **scores** carry the ranking, and a person reviews the worst ones. Once real examples are confirmed, a supervised model usually does better.

## Serving a model with FastAPI

Book 1, Part III, covers FastAPI in depth. A model adds three concerns: load it **once**, validate the input strictly, and do not block the server.

First train and save. Save this as `train_model.py`:

<!-- file: train_model.py -->
```python
import joblib
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

data = load_iris()
model = make_pipeline(
    StandardScaler(), LogisticRegression()
)
model.fit(data.data, data.target)
joblib.dump(
    {"model": model,
     "labels": data.target_names.tolist(),
     "version": "2026-12-01"},
    "iris.joblib",
)
```

The file holds the model **and** what is needed to interpret it. Then the service—save this as `service.py`:

<!-- file: service.py -->
```python
from contextlib import asynccontextmanager
from typing import Annotated

import joblib
import numpy as np
from fastapi import Body, FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field

class Flower(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sepal_length: float = Field(gt=0, lt=30)
    sepal_width: float = Field(gt=0, lt=30)
    petal_length: float = Field(gt=0, lt=30)
    petal_width: float = Field(gt=0, lt=30)

class Prediction(BaseModel):
    label: str
    probability: float
    model_version: str

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.bundle = joblib.load("iris.joblib")
    yield

app = FastAPI(lifespan=lifespan)

@app.post("/predict")
def predict(
    items: Annotated[
        list[Flower], Body(min_length=1, max_length=1000)
    ],
    request: Request,
) -> list[Prediction]:
    bundle = request.app.state.bundle
    X = np.array([
        [
            i.sepal_length, i.sepal_width,
            i.petal_length, i.petal_width,
        ]
        for i in items
    ])
    probs = bundle["model"].predict_proba(X)
    return [
        Prediction(
            label=bundle["labels"][int(row.argmax())],
            probability=round(float(row.max()), 3),
            model_version=bundle["version"],
        )
        for row in probs
    ]
```

Test it without starting a server:

```python
import train_model  # noqa: F401  (writes iris.joblib)
from fastapi.testclient import TestClient

from service import app

flower = {
    "sepal_length": 5.1, "sepal_width": 3.5,
    "petal_length": 1.4, "petal_width": 0.2,
}
with TestClient(app) as client:
    r = client.post("/predict", json=[flower, flower])
    print(r.status_code, r.json()[0])
    bad = client.post(
        "/predict", json=[{**flower, "petal_width": -1}]
    )
    print(bad.status_code, bad.json()["detail"][0]["loc"])
```

```text
200 {'label': 'setosa', 'probability': 0.985,
     'model_version': '2026-12-01'}
422 ['body', 0, 'petal_width']
```

Run it for real with `uv run fastapi run service.py`. Several details matter:

- The model is loaded in **lifespan**, not per request.
- The route is a plain `def`. Prediction is CPU work, and FastAPI runs such routes in a thread pool, so the event loop keeps serving. An `async def` route that calls `predict` would block everyone.
- The endpoint takes a **list**: one call on 100 rows is far cheaper than 100 calls on one. Limit the list length in production.
- `extra="forbid"` rejects misspelled fields instead of ignoring them.
- Responses carry the **model version**, so a bad prediction can be traced.

Column order is a contract. Here the field order of `Flower` matches the training columns; with a DataFrame and named columns that is checked for you.

### Running several copies

Each server worker process loads its own model, so memory is multiplied by the number of workers. Use a few workers for a small model, and watch memory for a large one (also set `OMP_NUM_THREADS=1` and avoid `n_jobs=-1` inside multi-worker FastAPI so OpenMP/joblib threads do not oversubscribe CPU cores). In a container, put the model file in the image or download it at start-up by version, never "the latest" without recording which. For categorical drift alongside numeric checks (`ks_2samp`), track unseen-category rates and population stability index (PSI) or chi-square statistics.

> **Coming from JS/TS.** Calling a Python model from a Node service is usually done this way, over HTTP. Formats such as ONNX let a model run inside other runtimes, when one network hop is too much.

## Monitoring

A model can fail while every health check is green. The world changes and the model does not. **Drift** takes three forms:

| Kind | What changes | How you notice |
|---|---|---|
| data drift | the inputs | input statistics move |
| concept drift | the relationship between inputs and target | accuracy falls |
| pipeline bugs | the features themselves | sudden gaps, new categories |

Log every input, prediction and model version (mind personal data). True labels often arrive late, so watch the inputs meanwhile. A simple check compares a recent window with the training data, using the **Kolmogorov-Smirnov test**, which measures how different two distributions are:

```python
import numpy as np
from scipy.stats import ks_2samp

rng = np.random.default_rng(0)
train = rng.normal(100, 15, 5000)
same = rng.normal(100, 15, 1000)
moved = rng.normal(108, 15, 1000)

for name, live in (("same", same), ("moved", moved)):
    result = ks_2samp(train, live)
    print(f"{name:6} distance {result.statistic:.3f} "
          f"p<0.01: {result.pvalue < 0.01}")
```

```text
same   distance 0.031 p<0.01: False
moved  distance 0.232 p<0.01: True
```

With large samples even trivial differences are "significant", so alert on the **size** of the distance too. Also track the share of missing values, unknown categories and the distribution of predictions.

### Retraining

Retrain on a schedule or when monitoring says so. A retrained model is a new release: evaluate it on a fixed test set **and** on recent data, compare it with the current one, keep the old version ready to roll back, and release gradually if the stakes are high. Beware of **feedback loops**: a fraud model that blocks payments never learns whether they were fraud.

## Sharp edges

**Unscaled features** in k-means and PCA let one column dominate.

**Reading meaning into cluster numbers** or t-SNE distances.

**Loading the model inside the request handler**, which makes every call slow.

**`async def` around blocking work.**

**Version mismatch:** the server must run the same scikit-learn version that saved the file.

**No logging**, so nobody can say what the model was told when it went wrong.

## Mental model checklist

- Clusters are proposals; judge them by use.
- k-means: round groups, chosen `k`. DBSCAN: any shape, noise points.
- PCA keeps variance; t-SNE and UMAP are for looking.
- Anomaly scores rank; thresholds are a choice.
- Load once, validate, batch, version.
- Monitor inputs now and accuracy when labels arrive.

## Key takeaways

- Unsupervised results need human judgement; there is no accuracy to report.
- Silhouette and inertia help pick `k` but do not decide it.
- PCA compresses; keep it inside the pipeline.
- Isolation Forest finds rare oddities without labels.
- A model service is an ordinary API with a loaded artefact and a version.
- Drift is normal; plan monitoring and retraining before release.

## Review Questions

1. What two steps does k-means repeat?
2. Why use `n_init` greater than 1?
3. Why must features be scaled for k-means?
4. Why can inertia not be used alone to choose `k`?
5. What does the silhouette score reward?
6. What does the label `-1` mean in DBSCAN?
7. Which of k-means and DBSCAN separates two crescents, and why?
8. What does the first principal component capture?
9. What does `PCA(n_components=0.95)` do?
10. Why might PCA throw away something useful?
11. Why should you not read cluster distances in a t-SNE plot?
12. How does Isolation Forest recognise an anomaly?
13. What does `contamination` change?
14. Why load the model in `lifespan`?
15. Why is a plain `def` route right for prediction?
16. Why accept a list of items?
17. What does `extra="forbid"` prevent?
18. Why return the model version?
19. How does memory grow with server workers?
20. What is the difference between data drift and concept drift?
21. Why watch inputs if accuracy is what matters?
22. Why can a KS test be "significant" for an unimportant change?
23. What should be done before releasing a retrained model?
24. Give an example of a feedback loop.
