# Just Enough Math

You can use every library in this book without deriving anything. You cannot debug a model, or judge a result, without a few ideas: what a dot product measures, what a gradient is, why a test score is an estimate, and what a loss function rewards. This chapter gives those four, each as code first. Skip what you know.

## Vectors and matrices

A **vector** is a one-dimensional array of numbers. Think of it as a point, or as an arrow from the origin. A sample with 30 features is a vector in 30 dimensions; you cannot draw it, but every operation below still works.

```python
import numpy as np

a = np.array([3.0, 4.0])
b = np.array([1.0, 0.0])

print(a + b)
print(2 * a)
print(np.linalg.norm(a))
print(np.linalg.norm(a - b).round(3))
```

```text
[4. 4.]
[6. 8.]
5.0
4.472
```

The **norm** of a vector is its length, `sqrt(3² + 4²)`. The norm of a difference is the **distance** between two points, which is how k-nearest neighbours and k-means decide what is "close".

### The dot product

The **dot product** multiplies matching entries and adds them up:

```python
import numpy as np

weights = np.array([0.5, 2.0, -1.0])
features = np.array([10.0, 3.0, 4.0])
print(weights @ features)
print(sum(w * x for w, x in zip(weights, features)))
```

```text
7.0
7.0
```

Read it in two ways. As **a weighted sum**: each feature contributes in proportion to its weight, and a negative weight counts against. That is a linear model. As **a measure of agreement**: it is large when the two vectors point the same way, zero when they are at right angles and negative when they oppose.

```python
import numpy as np

def cos(a, b):
    return a @ b / (np.linalg.norm(a) * np.linalg.norm(b))

x = np.array([1.0, 0.0])
for other in ([2.0, 0.0], [0.0, 3.0], [-1.0, 0.0], [1, 1]):
    print(other, round(float(cos(x, np.array(other))), 3))
```

```text
[2.0, 0.0] 1.0
[0.0, 3.0] 0.0
[-1.0, 0.0] -1.0
[1, 1] 0.707
```

Dividing by both lengths removes size and leaves only direction. That is cosine similarity (Chapter 2).

### Matrices as many dot products

A matrix times a vector is one dot product for each row. A matrix times a matrix is one for each row and column pair:

```python
import numpy as np

W = np.array([[1.0, 0.0],   # weights of output 0
              [1.0, 1.0]])  # weights of output 1
x = np.array([2.0, 5.0])
print(W @ x)

batch = np.array([[2.0, 5.0], [1.0, 1.0], [0.0, 3.0]])
print(batch @ W.T)
print((batch @ W.T).shape)
```

```text
[2. 7.]
[[2. 7.]
 [1. 2.]
 [0. 3.]]
(3, 2)
```

The last line is a whole **layer** of a neural network: a batch of 3 samples with 2 features in, 2 numbers out for each. Shapes `(3, 2) @ (2, 2)` give `(3, 2)`. Chapter 11 builds on exactly this.

A matrix can also be seen as a transformation of space: it stretches, rotates and shears points. You will not need more than that picture in this book.

## Derivatives and gradients

A model has parameters, and a **loss** says how wrong it is with given values. Training means finding the values with a small loss. For that we need to know which way to move each parameter.

The **derivative** of a function at a point is its slope there: how much the output changes for a small change in input. You can estimate it numerically:

```python
def f(x):
    return (x - 3) ** 2

def slope(f, x, h=1e-6):
    return (f(x + h) - f(x - h)) / (2 * h)

for x in (0.0, 3.0, 5.0):
    print(x, round(slope(f, x), 3))
```

```text
0.0 -6.0
3.0 0.0
5.0 4.0
```

The exact derivative of `(x - 3)²` is `2(x - 3)`: negative left of 3, zero at the bottom, positive to the right. The sign says which way is uphill, and the size says how steep.

With several parameters, there is one slope for each, holding the others fixed (a **partial derivative**). Together they form the **gradient**, a vector that points in the direction of steepest increase.

## Gradient descent

To reduce the loss, step **against** the gradient, and repeat:

```text
parameter = parameter - learning_rate * gradient
```

```python
x = 0.0
rate = 0.1
for step in range(1, 26):
    grad = 2 * (x - 3)
    x = x - rate * grad
    if step % 5 == 0:
        print(step, round(x, 4))
```

```text
5 2.017
10 2.6779
15 2.8944
20 2.9654
25 2.9887
```

`x` approaches 3, quickly at first and then slowly, because the slope shrinks near the bottom. The **learning rate** is the step size, and it is the hyperparameter that matters most:

```python
def run(rate, steps=25):
    x = 0.0
    for _ in range(steps):
        x -= rate * 2 * (x - 3)
    return round(x, 3)

for rate in (0.001, 0.1, 0.9, 1.05):
    print(rate, run(rate))
```

```text
0.001 0.146
0.1 2.989
0.9 3.011
1.05 35.504
```

Too small, and it barely moves. Larger values converge, even while overshooting from side to side. Past a limit, every step overshoots further than the last and the value **diverges**. A loss that grows or becomes `nan` in training is very often a learning rate that is too high.

### Fitting a line from scratch

Here is training, with nothing hidden. The model is `w * x + b`, the loss is the **mean squared error**, and the two partial derivatives come from the **chain rule**—if `L` depends on `e = w * x + b - y` and `e` depends on `w`, then `dL/dw = (dL/de) * (de/dw) = 2 * e * x` (and `de/db = 1`, giving `2 * e`):

```python
import numpy as np

rng = np.random.default_rng(0)
x = rng.uniform(0, 5, 100)
y = 3.0 * x + 2.0 + rng.normal(0, 0.5, 100)

w, b = 0.0, 0.0
rate = 0.05
for step in range(1, 401):
    error = (w * x + b) - y
    loss = np.mean(error ** 2)
    grad_w = 2 * np.mean(error * x)
    grad_b = 2 * np.mean(error)
    w -= rate * grad_w
    b -= rate * grad_b
    if step in (1, 10, 100, 400):
        print(f"{step:4} loss {loss:8.3f}  "
              f"w {w:.3f}  b {b:.3f}")
```

```text
   1 loss  124.456  w 3.478  b 1.018
  10 loss    0.411  w 3.229  b 1.148
 100 loss    0.238  w 3.021  b 1.878
 400 loss    0.235  w 2.987  b 1.996
```

It recovers values close to 3 and 2, the numbers that generated the data. The loss stops near 0.25, not at 0, because that is the variance of the noise (`0.5²`). No model can predict noise.

The four steps inside the loop, predict, measure, compute gradients, update, are the training loop of every neural network. PyTorch computes the gradients for you (Chapter 11) so that you do not have to derive them.

### Stochastic gradient descent

Computing the gradient over all the data is wasteful when there are millions of samples. **Stochastic gradient descent** (SGD) uses a random **batch** for each step. The direction is noisier and much cheaper. One pass through all the data is an **epoch**.

```python
import numpy as np

rng = np.random.default_rng(0)
x = rng.uniform(0, 5, 1000)
y = 3.0 * x + 2.0 + rng.normal(0, 0.5, 1000)

w, b = 0.0, 0.0
for epoch in range(20):
    order = rng.permutation(len(x))
    for start in range(0, len(x), 50):
        idx = order[start:start + 50]
        error = w * x[idx] + b - y[idx]
        w -= 0.02 * 2 * np.mean(error * x[idx])
        b -= 0.02 * 2 * np.mean(error)
print(f"w {w:.2f}  b {b:.2f}")
```

```text
w 3.02  b 1.97
```

### Scale your features

Gradient descent struggles when features have very different sizes. A feature in the thousands needs a tiny step, and one near 1 needs a large step, but there is only one learning rate. Scaling each column to mean 0 and standard deviation 1 fixes this, which is one reason `StandardScaler` appears everywhere.

## Probability

A **probability** is a number from 0 to 1. A classifier that outputs `0.9` for "spam" is claiming that, among messages it scores like this, about nine in ten are spam. Whether that claim is true is called **calibration** (Chapter 8).

A **distribution** describes how likely each value is. The **normal** (bell) distribution is the most common: roughly 68% of values fall within 1 standard deviation of the mean, 95% within 2, and 99.7% within 3—which is why `±2` standard errors approximates a 95% confidence interval. (For a convex loss like MSE on a linear model, gradient descent has one global minimum; neural networks are non-convex and settle into good local minima or flat regions instead.) You can learn a great deal about any distribution by **sampling** from it:

```python
import numpy as np

rng = np.random.default_rng(0)
dice = rng.integers(1, 7, size=(100_000, 2))
total = dice.sum(axis=1)

print(round(float(total.mean()), 2))
print(round(float((total == 7).mean()), 3))
print(round(float((total >= 10).mean()), 3))
```

```text
7.0
0.168
0.166
```

The exact answers are 7, 6/36 and 6/36, and the simulation lands close to them. **Simulation** is a good way to check any probability you are unsure of.

The **expected value** is the average over all outcomes, weighted by probability. It is the tool for decisions: if a false alarm costs 1 and a missed fraud costs 50, compare the expected costs of acting and not acting.

```python
def expected_cost(p_fraud, block):
    if block:
        return (1 - p_fraud) * 1.0
    return p_fraud * 50.0

for p in (0.01, 0.02, 0.05):
    choose_block = (
        expected_cost(p, True) < expected_cost(p, False)
    )
    print(p, "block" if choose_block else "allow")
```

```text
0.01 allow
0.02 block
0.05 block
```

The right threshold here is about 2%, not 50%. Chapter 8 returns to this.

### Conditional probability and Bayes' rule

`P(A | B)` is the probability of A **given** B. It is not the same as `P(B | A)`, and mixing them up is one of the commonest errors in reasoning about classifiers. **Bayes' rule** converts one into the other:

```text
P(A | B) = P(B | A) * P(A) / P(B)
```

A test for a condition that 1% of people have catches 95% of cases and wrongly flags 5% of healthy people. You test positive. How likely is it that you have the condition?

```python
prior = 0.01
sensitivity = 0.95
false_positive = 0.05

p_positive = (sensitivity * prior
              + false_positive * (1 - prior))
posterior = sensitivity * prior / p_positive
print(f"{posterior:.1%}")

people = 10_000
sick = people * prior
true_pos = sick * sensitivity
false_pos = (people - sick) * false_positive
print(round(true_pos), round(false_pos))
```

```text
16.1%
95 495
```

About 16%. In 10,000 people, 95 sick ones test positive and so do 495 healthy ones. When the thing you look for is rare, most alarms are false, even with a good detector. Every fraud, fault and disease classifier lives with this.

## Statistics for ML

### Mean, variance, standard deviation

```python
import numpy as np

x = np.array([2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0])
print(x.mean())
print(x.var(), x.std())
print(x.std(ddof=1).round(3))
```

```text
5.0
4.0 2.0
2.138
```

The **variance** is the mean squared distance from the mean, and the **standard deviation** is its square root, in the units of the data. NumPy divides by `n` by default. `ddof=1` divides by `n - 1`, the usual estimate when the data are a sample from something larger. pandas uses `ddof=1` by default, so the two libraries give slightly different numbers.

### A test score is an estimate

Suppose a model is right with probability 0.8 on new data. Measure it on a test set of 100 and you will not get exactly 0.80:

```python
import numpy as np

rng = np.random.default_rng(0)
for n in (100, 1000, 10_000):
    scores = rng.binomial(n, 0.8, size=10_000) / n
    low, high = np.percentile(scores, [2.5, 97.5])
    print(f"n={n:6}  {low:.3f} to {high:.3f}")
```

```text
n=   100  0.720 to 0.880
n=  1000  0.775 to 0.825
n= 10000  0.792 to 0.808
```

With 100 test samples, the same model can easily score 0.72 or 0.88. The **standard error** of a proportion `p` measured on `n` samples is about `sqrt(p(1 - p) / n)`, and roughly 95% of measurements fall within two of them:

```python
p, n = 0.8, 100
se = (p * (1 - p) / n) ** 0.5
print(round(se, 3))
print(round(p - 2 * se, 2), round(p + 2 * se, 2))
```

```text
0.04
0.72 0.88
```

To halve the uncertainty you need four times the data.

### The bootstrap

For a metric with no simple formula, resample the test set with replacement many times and compute the metric on each resample. The spread of the results is a **confidence interval**:

```python
import numpy as np

rng = np.random.default_rng(0)
correct = np.array([1] * 85 + [0] * 15)

samples = [
    rng.choice(correct, size=len(correct)).mean()
    for _ in range(5000)
]
low, high = np.percentile(samples, [2.5, 97.5])
print(f"{correct.mean():.2f} [{low:.2f}, {high:.2f}]")
```

```text
0.85 [0.78, 0.92]
```

Report a score with its interval. "Model B is better" means little if its interval mostly covers model A's score. Comparing two models on the **same** test samples, pair by pair, is more sensitive than comparing two separate intervals.

> **Coming from JS/TS.** It is the same reasoning as an A/B test: a difference has to be bigger than the noise to count.

## Loss functions

The **loss** is what training minimises. It decides what the model considers a bad mistake.

### Squared and absolute error

For predicting numbers:

```python
import numpy as np

y = np.array([10.0, 12.0, 11.0, 13.0, 60.0])
for guess in (12.0, 21.2):
    err = y - guess
    print(guess,
          round(float(np.mean(err ** 2)), 1),
          round(float(np.mean(np.abs(err))), 1))
```

```text
12.0 462.0 10.4
21.2 377.4 15.5
```

**Mean squared error** punishes large errors much more, and the constant that minimises it is the **mean** (21.2 here), dragged up by the 60. **Mean absolute error** is minimised by the **median** (12), which ignores how extreme the 60 is. Choose by which mistake you care about.

### Cross-entropy

For classification the model outputs probabilities, and the loss is the **cross-entropy**, also called log loss: minus the logarithm of the probability given to the **correct** answer. For binary labels `y` in `{0, 1}` and predicted probabilities `p`, across a dataset the average is `-mean(y * log(p) + (1 - y) * log(1 - p))`.

```python
import numpy as np

for p in (0.99, 0.8, 0.5, 0.1, 0.01):
    print(p, round(float(-np.log(p)), 3))
```

```text
0.99 0.01
0.8 0.223
0.5 0.693
0.1 2.303
0.01 4.605
```

Being confidently wrong costs far more than being unsure. This loss is smooth and pushes the model to give honest probabilities, which counting correct answers cannot do: accuracy does not change until a prediction crosses the threshold, so it has no useful gradient.

### Softmax

A network with several classes outputs one raw score, a **logit**, per class. **Softmax** turns logits into probabilities that are positive and add to 1:

```python
import numpy as np

def softmax(z):
    e = np.exp(z - z.max())
    return e / e.sum()

logits = np.array([2.0, 1.0, 0.1])
p = softmax(logits)
print(p.round(3), p.sum())
print(softmax(logits + 100).round(3))
print(softmax(logits * 3).round(3))
```

```text
[0.659 0.242 0.099] 1.0
[0.659 0.242 0.099]
[0.95  0.047 0.003]
```

Adding a constant changes nothing, and subtracting the maximum first avoids overflow. Multiplying the logits makes the distribution sharper; dividing them makes it flatter. You will meet that knob in text generation as temperature (Chapter 14).

## Sharp edges

**Confusing `P(A|B)` with `P(B|A)`.** "95% of frauds are flagged" is not "95% of flags are fraud".

**Reading too many digits.** `0.8734` from 200 test samples has an uncertainty of about 0.05.

**Comparing many models on one test set.** Try fifty and the best will look good partly by luck.

**Averages of skewed data.** The mean income or latency describes nobody. Report percentiles too.

**Exploding updates.** A `nan` loss usually means a learning rate too high, or a `log` of zero.

## Mental model checklist

- A dot product is a weighted sum and a measure of agreement.
- A layer is a matrix multiplication.
- The gradient points uphill; training steps the other way.
- The learning rate sets the step; features should share a scale.
- A score on `n` samples carries uncertainty of about `sqrt(p(1-p)/n)`.
- Rare events make most alarms false.
- The loss defines what "wrong" means.

## Key takeaways

- Norms measure length and distance; cosine similarity measures direction.
- Gradient descent is predict, measure, differentiate, update.
- SGD uses batches; an epoch is one pass over the data.
- Decisions should weigh probabilities by the cost of each mistake.
- Bayes' rule shows why rare conditions produce many false positives.
- Intervals, by formula or bootstrap, say how much a score can be trusted.
- Squared error follows the mean, absolute error the median, cross-entropy rewards honest probabilities.

## Review Questions

1. What is the norm of the vector `[3, 4]`?
2. Write the dot product of `[1, 2, 3]` and `[4, 5, 6]`.
3. What does a negative weight in a linear model mean?
4. What is the cosine similarity of two vectors at right angles?
5. What shape is the result of `(32, 10) @ (10, 4)`?
6. What does the derivative of a function at a point tell you?
7. What is a gradient?
8. Write the update step of gradient descent.
9. What happens when the learning rate is too high?
10. In the line-fitting example, why does the loss not reach zero?
11. What are the four steps of a training loop?
12. What is the difference between a batch and an epoch?
13. Why does scaling features help gradient descent?
14. What does it mean for probabilities to be calibrated?
15. A false block costs 1 and a missed fraud costs 50. At what probability of fraud should you block?
16. Why is `P(positive | sick)` different from `P(sick | positive)`?
17. In the screening example, why are most positives false?
18. What does `ddof=1` change, and which library uses it by default?
19. Estimate the standard error of an accuracy of 0.9 on 900 samples.
20. How much more test data halves the uncertainty?
21. Describe the bootstrap in two sentences.
22. Which constant prediction minimises mean squared error, and which mean absolute error?
23. What is the cross-entropy when the correct class gets probability 1? And near 0?
24. Why is accuracy unusable as a training loss?
25. What does softmax produce, and what happens if all logits are increased by 5?
