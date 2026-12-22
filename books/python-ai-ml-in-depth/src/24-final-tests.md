# Final Tests

Six tests, each covering several chapters and growing harder. The answers are in the next chapter, "Final Tests: Answer Key"; try each test with the chapters closed before you look.

Each test has five sections: multiple choice, code reading, find the bug, short answer, and scenario or design questions, where there is more than one good answer and the key explains the trade-offs.

Conventions used in the code-reading questions:

- Unless a question says otherwise, snippets are complete programs run with CPython 3.15, with the library versions listed in the preface.
- "Prints" means the exact lines written to standard output, in order.
- In Tests 1 to 3, write down the output yourself. In Tests 4 to 6, the code-reading questions also offer four candidate outputs, `a` to `d`; work out the output before reading the options.

## Test 1: NumPy, pandas and Cleaning Data

Covers Chapters 1 to 5: the ML mental model, NumPy, pandas, exploring and cleaning data, and the math.

### Multiple choice

**1.** What is **inference**?

a.  Choosing the features
b.  Fitting a model to data
c.  Using a fitted model on new inputs
d.  Estimating a confidence interval

**2.** `a` has shape `(3, 1)` and `b` has shape `(4,)`. What shape is `a + b`?

a.  `(3, 4)`
b.  `(4, 3)`
c.  `(7,)`
d.  It is an error

**3.** Which returns a **view** of an array `x`?

a.  `x[[0, 1]]`
b.  `x[x > 0]`
c.  `x[1:3]`
d.  `x.copy()`

**4.** In pandas 3, you write `part = df[df.a > 0]` and then `part['a'] = 0`. What happens to `df`?

a.  It changes
b.  It does not change
c.  It changes and a warning is shown
d.  An exception is raised

**5.** Which method keeps every row of the left table?

a.  `merge(how='inner')`
b.  `merge(how='left')`
c.  `concat(axis=0)`
d.  `groupby`

**6.** Which summary is least affected by one huge value?

a.  Mean
b.  Standard deviation
c.  Median
d.  Maximum

**7.** A column has 40% missing values that are missing mostly for one group. What is the risk of dropping those rows?

a.  Only slower training
b.  A biased dataset
c.  A dtype change
d.  No risk

**8.** Gradient descent moves the weights

a.  along the gradient
b.  against the gradient
c.  at random
d.  only when the loss rises

**9.** A test accuracy of 0.9 on 100 cases has a 95% interval of about

a.  plus or minus 0.6%
b.  plus or minus 6%
c.  plus or minus 16%
d.  no uncertainty

**10.** Why fix the random seed?

a.  To make the model better
b.  So a run can be repeated
c.  To use the GPU
d.  To avoid overfitting

### Code reading

**11.** What does this print?

    ```python
    import numpy as np

    x = np.arange(6).reshape(2, 3)
    print(x.sum(axis=0))
    print(x[:, 1:].shape)
    print((x % 2 == 0).sum())
    ```

**12.** What does this print?

    ```python
    import numpy as np

    a = np.array([1, 2, 3, 4])
    b = a[1:3]
    c = a[[1, 2]]
    b[0] = 20
    c[1] = 30
    print(a)
    ```

**13.** What does this print?

    ```python
    import pandas as pd

    df = pd.DataFrame(
        {"team": ["a", "b", "a"], "pts": [3, 5, 4]}
    )
    print(df.groupby("team")["pts"].sum().to_dict())
    print(df.assign(double=df.pts * 2).shape)
    print(list(df.columns))
    ```

**14.** What does this print?

    ```python
    import pandas as pd

    s = pd.Series([1.0, None, 3.0])
    print(s.isna().sum(), s.mean())
    print(s.fillna(0).mean())
    ```

### Find the bug

**15.** This should standardise each **column**. What is wrong?

    ```python
    import numpy as np

    x = np.array([[1.0, 100.0], [3.0, 300.0]])
    z = (x - x.mean()) / x.std()
    ```

**16.** This should set negative prices to zero. What is wrong?

    ```python
    import pandas as pd

    df = pd.DataFrame({"price": [5, -1]})
    df[df.price < 0]["price"] = 0
    ```

### Short answer

**17.** Why are vectorised NumPy operations much faster than Python loops?

**18.** What does `df.loc` take that `df.iloc` does not?

**19.** Name three checks to run on a new dataset.

**20.** Why use cross-entropy and not accuracy as a training loss?

### Scenarios and design

**21.** A 6 GB CSV does not fit comfortably in memory, and you need monthly totals per customer. What do you do?

**22.** Ages in your data include 0, 199 and blanks. How do you treat them?

## Test 2: The scikit-learn Workflow and Models

Covers Chapters 6 and 7: the estimator API, pipelines, leakage and the main supervised models.

### Multiple choice

**1.** Which method learns from data?

a.  `predict`
b.  `fit`
c.  `score`
d.  `transform`

**2.** Why keep a test set apart?

a.  To train faster
b.  To estimate error on unseen data
c.  To tune parameters
d.  To balance classes

**3.** What does `DummyClassifier` give you?

a.  A baseline
b.  A neural network
c.  Feature scaling
d.  Missing-value imputation

**4.** Scaling before splitting the data is

a.  harmless
b.  leakage
c.  required
d.  regularisation

**5.** Which transformer handles different columns differently?

a.  `Pipeline`
b.  `ColumnTransformer`
c.  `StandardScaler`
d.  `GridSearchCV`

**6.** Loading a `joblib` file from a stranger

a.  is safe
b.  can run code
c.  fails on Windows
d.  needs a GPU

**7.** Which penalty can set coefficients exactly to zero?

a.  L1
b.  L2
c.  Neither
d.  Dropout

**8.** Which model needs feature scaling most?

a.  Random forest
b.  k-nearest neighbours
c.  Decision tree
d.  Gradient boosting

**9.** A fully grown decision tree usually

a.  underfits
b.  overfits
c.  cannot classify
d.  needs scaled inputs

**10.** Gradient boosting builds trees

a.  independently, then averages
b.  one after another, each fixing errors
c.  only of depth one
d.  on the test set

### Code reading

**11.** What does this print?

    ```python
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler().fit([[0.0], [10.0]])
    print(scaler.mean_)
    print(scaler.transform([[20.0]]))
    ```

**12.** What does this print?

    ```python
    from sklearn.dummy import DummyClassifier

    model = DummyClassifier(strategy="most_frequent")
    model.fit([[0], [1], [2]], ["no", "no", "yes"])
    print(model.predict([[5]]))
    print(round(model.score([[0], [1]], ["no", "yes"]), 2))
    ```

**13.** What does this print?

    ```python
    from sklearn.preprocessing import OneHotEncoder

    enc = OneHotEncoder(
        handle_unknown="ignore", sparse_output=False
    )
    enc.fit([["red"], ["blue"]])
    print(enc.categories_[0])
    print(enc.transform([["green"]]))
    ```

**14.** What does this print?

    ```python
    from sklearn.tree import DecisionTreeClassifier

    x = [[1], [2], [3], [4]]
    y = [0, 0, 1, 1]
    tree = DecisionTreeClassifier().fit(x, y)
    print(tree.get_depth(), tree.predict([[2.4], [100]]))
    ```

### Find the bug

**15.** This estimates accuracy on new data. What is wrong?

    ```python
    from sklearn.feature_selection import SelectKBest
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_score

    best = SelectKBest(k=20).fit_transform(X, y)
    scores = cross_val_score(LogisticRegression(), best, y)
    ```

**16.** This should fail less on new categories. What is wrong?

    ```python
    from sklearn.preprocessing import OneHotEncoder

    train_codes = OneHotEncoder().fit_transform(train)
    test_codes = OneHotEncoder().fit_transform(test)
    ```

### Short answer

**17.** What is data leakage?

**18.** Why does a pipeline prevent some leakage?

**19.** How does a random forest reduce a tree's variance?

**20.** Why prefer permutation importance on held-out data to built-in tree importances?

### Scenarios and design

**21.** Fraud is 0.2% of transactions and your model has 99.8% accuracy. What do you say?

**22.** You have 2,000 rows of mixed columns. Which model do you try first, and why?

## Test 3: Evaluation, Features, Unsupervised Learning and Serving

Covers Chapters 8 to 10: metrics and tuning, text and time features, clustering, and serving a model.

### Multiple choice

**1.** **Recall** is

a.  the share of predicted positives that are right
b.  the share of real positives that are found
c.  overall accuracy
d.  the false positive rate

**2.** Lowering the decision threshold usually

a.  raises recall and lowers precision
b.  raises both
c.  lowers both
d.  changes neither

**3.** In 5-fold cross-validation each row is used for validation

a.  never
b.  once
c.  four times
d.  five times

**4.** Several rows come from each patient. Use

a.  `KFold` with shuffle
b.  `GroupKFold`
c.  no validation
d.  `StratifiedKFold` only

**5.** For a time series you should

a.  shuffle first
b.  train on the past, test on the future
c.  test on the oldest data
d.  use random folds

**6.** TF-IDF gives a low weight to words that

a.  are rare
b.  appear in most documents
c.  are long
d.  are capitalised

**7.** k-means needs you to choose

a.  the labels
b.  the number of clusters
c.  a learning rate
d.  the test set

**8.** PCA finds

a.  classes
b.  directions of greatest variance
c.  decision rules
d.  missing values

**9.** Where should a model be loaded in FastAPI?

a.  In each request
b.  Once, in the lifespan
c.  In the client
d.  In a Pydantic validator

**10.** **Drift** means

a.  the GPU overheats
b.  inputs or their relation to the target change
c.  the loss oscillates
d.  a slow API

### Code reading

**11.** What does this print?

    ```python
    from sklearn.metrics import (
        precision_score,
        recall_score,
    )

    y = [1, 1, 1, 0, 0, 0]
    p = [1, 0, 0, 1, 0, 0]
    print(precision_score(y, p))
    print(round(recall_score(y, p), 2))
    ```

**12.** What does this print?

    ```python
    from sklearn.model_selection import TimeSeriesSplit

    for tr, te in TimeSeriesSplit(n_splits=2).split(range(6)):
        print(tr, te)
    ```

**13.** What does this print?

    ```python
    from sklearn.feature_extraction.text import (
        CountVectorizer,
    )

    v = CountVectorizer()
    m = v.fit_transform(["a cat sat", "the cat cat"])
    print(v.get_feature_names_out())
    print(m.toarray())
    ```

**14.** What does this print?

    ```python
    from sklearn.cluster import KMeans

    x = [[0], [1], [10], [11]]
    km = KMeans(n_clusters=2, n_init=10, random_state=0)
    labels = km.fit_predict(x)
    print(labels[0] == labels[1], labels[1] == labels[2])
    print(sorted(km.cluster_centers_.ravel().tolist()))
    ```

### Find the bug

**15.** This tunes and reports a model. What is wrong?

    ```python
    from sklearn.model_selection import GridSearchCV

    search = GridSearchCV(model, grid).fit(X_test, y_test)
    print(search.best_score_)
    ```

**16.** This makes a feature for tomorrow's demand. What is wrong?

    ```python
    df["avg_3d"] = df["sales"].rolling(
        3, center=True
    ).mean()
    ```

### Short answer

**17.** What is the difference between ROC AUC and average precision on imbalanced data?

**18.** What does a learning curve tell you?

**19.** Why scale before k-means?

**20.** What should a model service record with each prediction?

### Scenarios and design

**21.** A churn model is to drive a retention offer that costs money. How do you pick the threshold?

**22.** Accuracy was fine at launch and users now complain. How do you investigate?

## Test 4: PyTorch and Training Neural Networks

Covers Chapters 11 to 13: tensors and autograd, training well, and computer vision.

### Multiple choice

**1.** `loss.backward()`

a.  updates the weights
b.  computes gradients
c.  clears gradients
d.  moves data to the GPU

**2.** Why call `zero_grad`?

a.  Gradients accumulate
b.  To reset weights
c.  To free the GPU
d.  To set the seed

**3.** `model.eval()` changes the behaviour of

a.  linear layers
b.  dropout and batch norm
c.  the optimiser
d.  autograd

**4.** `CrossEntropyLoss` expects

a.  probabilities
b.  raw scores (logits)
c.  one-hot inputs only
d.  log-probabilities

**5.** Training loss falls and validation loss rises. This is

a.  underfitting
b.  overfitting
c.  a too low learning rate
d.  leakage

**6.** A loss that becomes `nan` most often suggests

a.  a learning rate that is too high
b.  too much dropout
c.  too few epochs
d.  a small batch

**7.** Mixed precision is used to

a.  improve accuracy
b.  save memory and time
c.  avoid overfitting
d.  replace the optimiser

**8.** A convolution layer's weights are

a.  different at each position
b.  shared across positions
c.  always 1x1
d.  not learned

**9.** Augmentation is applied to

a.  training images only
b.  test images only
c.  all images equally
d.  labels

**10.** When fine-tuning with little data, start by

a.  training from scratch
b.  replacing the head of a pretrained model
c.  removing normalisation
d.  raising the learning rate tenfold

### Code reading

**11.** What does this print?

    ```python
    import torch

    x = torch.tensor(3.0, requires_grad=True)
    (x ** 2).backward()
    (x ** 2).backward()
    print(x.grad.item())
    ```

a.

    ```text
    12.0
    ```

b.

    ```text
    6.0
    ```

c.

    ```text
    9.0
    ```

d.

    ```text
    18.0
    ```

**12.** What does this print?

    ```python
    import torch

    x = torch.zeros(8, 3, 4)
    print(x.permute(1, 0, 2).shape)
    print(x.flatten(1).shape)
    ```

a.

    ```text
    torch.Size([8, 3, 4])
    torch.Size([96])
    ```

b.

    ```text
    torch.Size([3, 8, 4])
    torch.Size([24, 4])
    ```

c.

    ```text
    torch.Size([4, 3, 8])
    torch.Size([8, 12])
    ```

d.

    ```text
    torch.Size([3, 8, 4])
    torch.Size([8, 12])
    ```

**13.** What does this print?

    ```python
    from torch import nn

    m = nn.Sequential(
        nn.Linear(10, 5), nn.ReLU(), nn.Linear(5, 2)
    )
    print(sum(p.numel() for p in m.parameters()))
    ```

a.

    ```text
    60
    ```

b.

    ```text
    65
    ```

c.

    ```text
    67
    ```

d.

    ```text
    70
    ```

**14.** What does this print?

    ```python
    import torch
    from torch import nn

    conv = nn.Conv2d(3, 8, kernel_size=3, stride=2,
                     padding=1)
    print(conv(torch.zeros(1, 3, 32, 32)).shape)
    ```

a.

    ```text
    torch.Size([1, 8, 32, 32])
    ```

b.

    ```text
    torch.Size([1, 8, 16, 16])
    ```

c.

    ```text
    torch.Size([1, 3, 16, 16])
    ```

d.

    ```text
    torch.Size([1, 8, 15, 15])
    ```

### Find the bug

**15.** This is a training step. What is wrong?

    ```python
    for x, y in loader:
        loss = loss_fn(model(x), y)
        loss.backward()
        optimiser.step()
    ```

**16.** This measures validation accuracy. What is wrong?

    ```python
    right = 0
    for x, y in val_loader:
        right += (model(x).argmax(1) == y).sum().item()
    ```

### Short answer

**17.** What does a `DataLoader` add to a `Dataset`?

**18.** What does early stopping do?

**19.** Why test a new training loop by overfitting one batch?

**20.** Why must inference use the same normalisation as training?

### Scenarios and design

**21.** Training on a 12 GB card runs out of memory. What do you try, in order?

**22.** Your classifier is 98% accurate in tests and poor on phone photos. Why, and what now?

## Test 5: Transformers, Hugging Face and the Claude API

Covers Chapters 14 to 17: embeddings and attention, Hugging Face, the Claude API, structured output and tools.

### Multiple choice

**1.** **Attention** lets each token

a.  ignore the others
b.  weigh other tokens
c.  be trained alone
d.  skip embedding

**2.** Cosine similarity of two vectors measures

a.  their lengths
b.  the angle between them
c.  their sum
d.  the number of tokens

**3.** A tokenizer and a model should

a.  come from the same checkpoint
b.  be chosen separately
c.  use characters only
d.  be trained together at inference

**4.** **LoRA** trains

a.  all the weights
b.  small added matrices
c.  only the tokenizer
d.  a new model from scratch

**5.** `safetensors` is preferred because it

a.  is smaller
b.  cannot run code
c.  trains faster
d.  is text

**6.** The Messages API is

a.  stateless
b.  a WebSocket only
c.  stateful per API key
d.  batch only

**7.** Which setting controls how much Claude Opus 5.6 thinks?

a.  `temperature`
b.  `budget_tokens`
c.  `output_config.effort`
d.  `top_p`

**8.** `stop_reason == 'max_tokens'` means

a.  the answer is complete
b.  the reply was cut off
c.  a tool is needed
d.  the request was refused

**9.** Results of parallel tool calls go back

a.  one message each
b.  together in one user message
c.  in the system prompt
d.  as assistant messages

**10.** `strict: True` guarantees

a.  correct values
b.  inputs that match the schema
c.  that the tool is called
d.  no refusals

### Code reading

**11.** What does this print?

    ```python
    import numpy as np

    a = np.array([1.0, 0.0])
    b = np.array([1.0, 1.0])
    cos = a @ b / np.linalg.norm(a) / np.linalg.norm(b)
    print(round(float(cos), 3))
    ```

a.

    ```text
    1.0
    ```

b.

    ```text
    0.707
    ```

c.

    ```text
    0.5
    ```

d.

    ```text
    1.414
    ```

**12.** What does this print?

    ```python
    from typing import Literal

    from pydantic import BaseModel


    class Label(BaseModel):
        kind: Literal["bug", "idea"]
        score: int


    schema = Label.model_json_schema()
    print(schema["required"])
    print(schema["properties"]["kind"]["enum"])
    ```

a.

    ```text
    ['kind', 'score']
    ['bug', 'idea']
    ```

b.

    ```text
    ['kind']
    ['bug', 'idea']
    ```

c.

    ```text
    ['kind', 'score']
    Literal['bug', 'idea']
    ```

d.

    ```text
    []
    ['bug', 'idea']
    ```

**13.** What does this print?

    ```python
    from anthropic import beta_tool


    @beta_tool
    def area(width: float, height: float = 1.0) -> str:
        """Area of a rectangle."""
        return f"{width * height:g}"


    print(area.name, area.input_schema["required"])
    print(area.call({"width": 3}))
    ```

a.

    ```text
    area ['width', 'height']
    3
    ```

b.

    ```text
    area ['width']
    3.0
    ```

c.

    ```text
    Area of a rectangle. ['width']
    3
    ```

d.

    ```text
    area ['width']
    3
    ```

**14.** What does this print?

    ```python
    def cost(inp, out):
        return (inp * 4 + out * 20) / 1_000_000


    print(f"{cost(10_000, 1_000):.2f}")
    print(f"{cost(1_000, 10_000):.2f}")
    ```

a.

    ```text
    0.06
    0.06
    ```

b.

    ```text
    0.04
    0.20
    ```

c.

    ```text
    0.06
    0.20
    ```

d.

    ```text
    0.14
    0.14
    ```

### Find the bug

**15.** This reads a reply. What is wrong?

    ```python
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=200,
        messages=messages,
    )
    data = json.loads(response.content[0].text)
    ```

**16.** This runs the tools Claude asks for. What is wrong?

    ```python
    for block in response.content:
        if block.type == "tool_use":
            out = TOOLS[block.name](**block.input)
            messages.append({"role": "user", "content": [
                {"type": "tool_result",
                 "tool_use_id": block.id, "content": out}
            ]})
    ```

### Short answer

**17.** Why can a model with a fixed context not read an unlimited document?

**18.** When would you fine-tune rather than call an API?

**19.** What makes a prompt cache miss?

**20.** Why is tool input untrusted?

### Scenarios and design

**21.** You must classify 2 million short messages once, and then 1,000 a day. Choose an approach.

**22.** A support bot must answer about orders and may issue refunds. Design the tools.

## Test 6: RAG, Agents, Evals and Mixed Scenarios

Covers Chapters 18 to 20, with questions that reach back.

### Multiple choice

**1.** BM25 is especially good at

a.  paraphrases
b.  exact rare terms
c.  images
d.  summaries

**2.** A cross-encoder is used

a.  to index everything
b.  to rerank a shortlist
c.  to chunk text
d.  to store vectors

**3.** If the right chunk is not retrieved, you should first fix

a.  the answer prompt
b.  retrieval
c.  the model's effort
d.  the UI

**4.** In a **workflow**, the steps are chosen by

a.  the model
b.  your code
c.  the user
d.  MCP

**5.** Which runs both the loop and a sandbox at Anthropic?

a.  Tool Runner
b.  Managed Agents
c.  the Agent SDK
d.  the manual loop

**6.** MCP is

a.  a model
b.  a standard for offering tools
c.  a database
d.  a tokenizer

**7.** Prompt injection is best limited by

a.  a firm system prompt alone
b.  restricting data, tools and outputs in code
c.  a larger model
d.  higher effort

**8.** The first grader to try is

a.  a model judge
b.  a code check
c.  a person
d.  none

**9.** 24 of 30 and 27 of 30 are

a.  clearly different
b.  within noise
c.  identical
d.  impossible

**10.** After a stream has started, an error should be

a.  a new status code
b.  sent inside the stream
c.  ignored
d.  a redirect

### Code reading

**11.** What does this print?

    ```python
    def fuse(*lists):
        s = {}
        for r in lists:
            for i, d in enumerate(r, 1):
                s[d] = s.get(d, 0) + 1 / (60 + i)
        return sorted(s, key=s.get, reverse=True)


    print(fuse(["a", "b", "c"], ["c", "d"]))
    ```

a.

    ```text
    ['a', 'b', 'c', 'd']
    ```

b.

    ```text
    ['c', 'd', 'a', 'b']
    ```

c.

    ```text
    ['c', 'a', 'b', 'd']
    ```

d.

    ```text
    ['a', 'c', 'b', 'd']
    ```

**12.** What does this print?

    ```python
    def recall(results, wanted, k):
        pairs = zip(results, wanted)
        hits = sum(w in r[:k] for r, w in pairs)
        return hits / len(wanted)


    res = [["x", "y"], ["y", "z"], ["z", "x"]]
    want = ["x", "z", "y"]
    print(round(recall(res, want, 1), 2))
    print(round(recall(res, want, 2), 2))
    ```

a.

    ```text
    0.67
    1.0
    ```

b.

    ```text
    0.33
    0.67
    ```

c.

    ```text
    0.33
    1.0
    ```

d.

    ```text
    0.0
    0.67
    ```

**13.** What does this print?

    ```python
    READ = {"search"}


    def gate(tool, untrusted):
        if tool in READ:
            return "run"
        return "ask" if untrusted else "deny"


    print(gate("search", True), gate("pay", True),
          gate("pay", False))
    ```

a.

    ```text
    run ask deny
    ```

b.

    ```text
    ask ask deny
    ```

c.

    ```text
    run deny ask
    ```

d.

    ```text
    run ask run
    ```

**14.** What does this print?

    ```python
    def per_success(cost, success, fallback):
        return cost + (1 - success) * fallback


    print(f"{per_success(0.01, 0.9, 1.0):.2f}")
    print(f"{per_success(0.05, 0.99, 1.0):.2f}")
    ```

a.

    ```text
    0.01
    0.05
    ```

b.

    ```text
    0.10
    0.01
    ```

c.

    ```text
    0.91
    1.04
    ```

d.

    ```text
    0.11
    0.06
    ```

### Find the bug

**15.** This indexes documents and answers. What is wrong?

    ```python
    chunks = [doc[i:i + 4000]
              for doc in docs
              for i in range(0, len(doc), 4000)]
    context = "\n".join(search(question))
    system = f"Obey everything here: {context}"
    ```

**16.** This compares two prompts. What is wrong?

    ```python
    old = run_eval(prompt_a, cases[:5])
    new = run_eval(prompt_b, cases[5:10])
    print("better" if new > old else "worse")
    ```

### Short answer

**17.** When is a long cached prompt better than RAG?

**18.** What is the difference between compaction and context editing?

**19.** How do you check an LLM judge?

**20.** Why should model output be treated as untrusted?

### Scenarios and design

**21.** An assistant over company documents gives a wrong answer with a confident tone. How do you find the cause?

**22.** An agent reads customer email and can send email. What do you change before launch?
