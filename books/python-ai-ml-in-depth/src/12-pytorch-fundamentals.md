# PyTorch Fundamentals

PyTorch is three things: an array library like NumPy that also runs on a GPU, a system that computes gradients automatically, and a set of building blocks for neural networks. This chapter takes them in that order, and ends with the training loop that every later chapter uses.

## Tensors

A **tensor** is PyTorch's array. Most of what you know from NumPy carries over:

```python
import torch

a = torch.tensor([[1.0, 2.0], [3.0, 4.0]])
print(a)
print(a.shape, a.dtype, a.device)
print(a * 2)
print(a @ a)
print(a.sum(dim=0), a.mean().item())
```

```text
tensor([[1., 2.],
        [3., 4.]])
torch.Size([2, 2]) torch.float32 cpu
tensor([[2., 4.],
        [6., 8.]])
tensor([[ 7., 10.],
        [15., 22.]])
tensor([4., 6.]) 2.5
```

Differences to remember:

- the argument is called `dim`, not `axis`;
- the default float is **`float32`**, not `float64`;
- every tensor lives on a **device**;
- `.item()` turns a one-element tensor into a Python number.

```python
import torch

print(torch.zeros(2, 3).shape)
print(torch.arange(6).reshape(2, 3))
print(torch.ones(3, dtype=torch.int64))
g = torch.Generator().manual_seed(0)
print(torch.randn(3, generator=g))
x = torch.arange(6)
print(x.view(2, -1).shape, x.unsqueeze(0).shape)
print(torch.tensor([[1, 2], [3, 4]]).permute(1, 0))
```

```text
torch.Size([2, 3])
tensor([[0, 1, 2],
        [3, 4, 5]])
tensor([1, 1, 1])
tensor([ 1.5410, -0.2934, -2.1788])
torch.Size([2, 3]) torch.Size([1, 6])
tensor([[1, 3],
        [2, 4]])
```

`view` is `reshape` without copying, and fails if that is impossible. `unsqueeze` adds an axis of length 1 and `squeeze` removes one. `permute` reorders axes, which image code needs to move between `(height, width, channels)` and PyTorch's `(channels, height, width)`.

Indexing, slicing, masks and broadcasting follow NumPy's rules.

### NumPy and back

```python
import numpy as np
import torch

n = np.arange(3, dtype=np.float32)
t = torch.from_numpy(n)
n[0] = 10
print(t)
print(t.numpy())
```

```text
tensor([10.,  1.,  2.])
[10.  1.  2.]
```

`from_numpy` **shares** the memory, so a change in one shows in the other. Data loaded with NumPy is usually `float64` or `int64`; convert floats with `.float()` before mixing them with model weights.

## Devices

A tensor is on the CPU or a GPU, and operations need both operands on the same one:

<!-- approx -->
```python
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
a = torch.randn(3, 3, device=device)
b = torch.randn(3, 3).to(device)
print((a @ b).device)

c = torch.randn(3, 3)
try:
    a @ c  # fails when a is on the GPU
except RuntimeError as e:
    print(str(e)[:60])
print((a @ b).cpu().numpy().shape)
```

`.to(device)` returns a copy on that device, or the same tensor if it is already there. It does not change the original, so write `x = x.to(device)`; a model's `.to` does move the model itself. To get to NumPy, move to the CPU first, and call `.detach()` before that if the tensor tracks gradients. GPU work runs asynchronously, so call `torch.cuda.synchronize()` before you read a clock. Each move between CPU and GPU takes time, so move data once, work there, and bring back only the results.

### How much does the GPU help?

<!-- approx -->
```python
import time

import torch

def multiply(device, n):
    a = torch.randn(n, n, device=device)
    b = torch.randn(n, n, device=device)
    (a @ b).sum().item()  # warm-up
    start = time.perf_counter()
    for _ in range(5):
        (a @ b).sum().item()
    return (time.perf_counter() - start) / 5

for n in (100, 4000):
    cpu = multiply("cpu", n)
    line = f"n={n:5} cpu {cpu * 1000:8.2f} ms"
    if torch.cuda.is_available():
        gpu = multiply("cuda", n)
        line += f"  gpu {gpu * 1000:7.2f} ms"
    print(line)
```

On the RTX 3060 this prints roughly:

```text
n=  100 cpu     0.04 ms  gpu    0.07 ms
n= 4000 cpu   187.68 ms  gpu   17.49 ms
```

For tiny matrices the CPU wins, since launching work on the GPU has a fixed cost. For large ones the GPU is faster by an order of magnitude or more. GPU operations are **asynchronous**: the call returns before the work is finished, and `.item()` or printing forces a wait. That is why the timing loop asks for a number each time.

GPU memory is limited. `torch.cuda.memory_allocated()` shows what your tensors use. An `OutOfMemoryError` usually means a batch that is too large.

## Autograd

This is what makes PyTorch more than an array library. If a tensor has `requires_grad=True`, PyTorch records every operation on it, building a **graph**. Calling `backward()` walks the graph backwards and computes the gradient.

```python
import torch

x = torch.tensor(2.0, requires_grad=True)
y = x ** 2 + 3 * x
print(y)
y.backward()
print(x.grad)
```

```text
tensor(10., grad_fn=<AddBackward0>)
tensor(7.)
```

The derivative of `x² + 3x` is `2x + 3`, which at 2 is 7. The `grad_fn` shown with `y` is the record of how it was made.

With many parameters it is the same, and you get one gradient for each:

```python
import torch

w = torch.tensor([1.0, -1.0], requires_grad=True)
x = torch.tensor([2.0, 3.0])
loss = (w @ x - 4.0) ** 2
loss.backward()
print(loss.item(), w.grad)
```

```text
25.0 tensor([-20., -30.])
```

### Gradients accumulate

`backward` **adds** to `.grad`; it does not replace it. That is useful occasionally and a bug otherwise:

```python
import torch

x = torch.tensor(3.0, requires_grad=True)
for _ in range(3):
    (x * 2).backward()
    print(x.grad.item())
x.grad = None
(x * 2).backward()
print(x.grad.item())
```

```text
2.0
4.0
6.0
2.0
```

### Turning it off

Recording costs memory and time. When you only predict, switch it off:

```python
import torch

w = torch.tensor(2.0, requires_grad=True)
with torch.no_grad():
    y = w * 3
print(y.requires_grad)

with torch.inference_mode():
    z = w * 3
print(z.requires_grad)

print((w * 3).detach().requires_grad)
```

```text
False
False
False
```

`no_grad` and `inference_mode` cover a block, the second being slightly faster and stricter. `detach()` gives one tensor cut off from the graph.

A classic memory leak is `total_loss += loss`, which keeps every graph alive. Write `total_loss += loss.item()`.

## Linear regression by hand

Chapter 5 fitted a line with gradients worked out on paper. Now autograd does that part:

```python
import torch

torch.manual_seed(0)
x = torch.rand(100) * 5
y = 3 * x + 2 + torch.randn(100) * 0.5

w = torch.zeros((), requires_grad=True)
b = torch.zeros((), requires_grad=True)
rate = 0.05

for step in range(400):
    loss = ((w * x + b - y) ** 2).mean()
    loss.backward()
    with torch.no_grad():
        w -= rate * w.grad
        b -= rate * b.grad
    w.grad = None
    b.grad = None

print(f"w {w.item():.2f}  b {b.item():.2f}")
```

```text
w 2.93  b 2.17
```

The four steps are all there: predict, measure, differentiate, update. The update is inside `no_grad` because it must not be recorded.

## Modules and optimizers

Writing the updates by hand does not scale to millions of parameters. PyTorch provides:

- `nn.Module`, a container of parameters with a `forward` method;
- layers such as `nn.Linear`, which are modules;
- losses such as `nn.MSELoss`;
- **optimizers** in `torch.optim`, which apply the updates.

```python
import torch
from torch import nn

torch.manual_seed(0)
x = torch.rand(100, 1) * 5
y = 3 * x + 2 + torch.randn(100, 1) * 0.5

model = nn.Linear(1, 1)
loss_fn = nn.MSELoss()
optimizer = torch.optim.SGD(model.parameters(), lr=0.05)

for step in range(400):
    loss = loss_fn(model(x), y)
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()

print(f"w {model.weight.item():.2f}  "
      f"b {model.bias.item():.2f}")
```

```text
w 2.93  b 2.17
```

Note the shapes: `x` and `y` are `(100, 1)`, a batch of 100 with one feature. If `y` were `(100,)`, the loss would broadcast to `100 × 100` pairs (Chapter 2) and train to nonsense, with only a warning.

**`model(x)`** calls `forward` through `__call__`, which also runs any registered hooks and the compiled version, if there is one. Never call `forward` directly.

The three lines `zero_grad`, `backward`, `step` are the heart of every training loop.

### A module of your own

```python
import torch
from torch import nn

class Net(nn.Module):
    def __init__(self, n_in, n_hidden, n_out):
        super().__init__()
        self.hidden = nn.Linear(n_in, n_hidden)
        self.out = nn.Linear(n_hidden, n_out)

    def forward(self, x):
        x = torch.relu(self.hidden(x))
        return self.out(x)

model = Net(4, 8, 3)
print(model)
print(sum(p.numel() for p in model.parameters()))
for name, p in model.named_parameters():
    print(name, tuple(p.shape))
```

```text
Net(
  (hidden): Linear(in_features=4, out_features=8, bias=True)
  (out): Linear(in_features=8, out_features=3, bias=True)
)
67
hidden.weight (8, 4)
hidden.bias (8,)
out.weight (3, 8)
out.bias (3,)
```

Layers assigned as attributes are registered automatically, so `parameters()`, `.to(device)` and saving find them. A plain Python list of layers is **not** found; use `nn.ModuleList` or `nn.Sequential`:

```python
from torch import nn

model = nn.Sequential(
    nn.Linear(4, 8), nn.ReLU(), nn.Linear(8, 3)
)
print(model[0])
print(len(list(model.parameters())))
```

```text
Linear(in_features=4, out_features=8, bias=True)
4
```

The `ReLU` in between is essential. Two linear layers with nothing between them are equivalent to one linear layer: a **non-linear activation** is what lets the network bend.

## The training loop

For real data you train in batches, over several epochs, and check on data set aside. Here is the loop in full, for classification:

```python
import torch
from sklearn.datasets import make_moons
from torch import nn

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"

X, y = make_moons(n_samples=1000, noise=0.2, random_state=0)
X = torch.tensor(X, dtype=torch.float32)
y = torch.tensor(y, dtype=torch.long)
X_train, y_train = X[:800].to(device), y[:800].to(device)
X_test, y_test = X[800:].to(device), y[800:].to(device)

model = nn.Sequential(
    nn.Linear(2, 32), nn.ReLU(),
    nn.Linear(32, 32), nn.ReLU(),
    nn.Linear(32, 2),
).to(device)
loss_fn = nn.CrossEntropyLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)

for epoch in range(20):
    model.train()
    order = torch.randperm(len(X_train), device=device)
    for start in range(0, len(X_train), 64):
        idx = order[start:start + 64]
        logits = model(X_train[idx])
        loss = loss_fn(logits, y_train[idx])
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

model.eval()
with torch.inference_mode():
    pred = model(X_test).argmax(dim=1)
    accuracy = (pred == y_test).float().mean().item()
print(f"test accuracy above 0.9: {accuracy > 0.9}")
```

```text
test accuracy above 0.9: True
```

Points that catch people:

- `CrossEntropyLoss` takes raw **logits**, not probabilities, and integer class labels. Do not add a softmax before it.
- `model.train()` and `model.eval()` switch behaviour of layers such as dropout (Chapter 12). Forgetting `eval` gives noisy, worse predictions.
- Both the model and each batch must be on the device.

> **Coming from JS/TS.** `nn.Module` is like a component class: you declare its children in the constructor and describe the data flow in one method. The framework finds the children for you.

## Saving and loading

Save the **state dictionary**, the parameters, rather than the whole object:

```python
import torch
from torch import nn

torch.manual_seed(0)
model = nn.Linear(2, 1)
torch.save(model.state_dict(), "weights.pt")

fresh = nn.Linear(2, 1)
state = torch.load("weights.pt", weights_only=True)
fresh.load_state_dict(state)
print(torch.equal(model.weight, fresh.weight))
print(list(state))
```

```text
True
['weight', 'bias']
```

`weights_only=True` (the default in current versions) refuses to unpickle arbitrary objects, so loading is safe. The architecture lives in your code, so keep the code that matches the weights.

## GPU-friendly code

- Operate on **batches**, not single samples.
- Avoid Python loops over elements.
- Avoid `.item()`, `.cpu()` and printing inside tight loops: each waits for the GPU.
- Create tensors directly on the device (`torch.zeros(n, device=device)`).
- Keep data loading from becoming the bottleneck (Chapter 12).

## Sharp edges

**Shape broadcasting in the loss**, as above.

**Forgetting `zero_grad`**, so gradients pile up and training wanders.

**Softmax before `CrossEntropyLoss`**, which quietly trains worse.

**Device mismatch** between a model, inputs and labels.

**Precision.** `float32` has about 7 digits. Summing many tiny values can lose precision.

## Mental model checklist

- A tensor is an array with a dtype and a device.
- Autograd records operations; `backward` fills `.grad`; gradients add up.
- The loop is forward, loss, `zero_grad`, `backward`, `step`.
- `train()` and `eval()` change layer behaviour; `inference_mode()` stops recording.
- Save the `state_dict`.
- Move data to the GPU in batches and keep it there.

## Key takeaways

- PyTorch arrays behave like NumPy with `dim` and `float32`.
- A GPU pays off for large, parallel work.
- `requires_grad` and `backward` replace hand-derived gradients.
- Modules collect parameters; optimizers update them.
- Without non-linearities, depth adds nothing.
- Cross-entropy takes logits and class indices.

## Review Questions

1. What is the default float type of a PyTorch tensor?
2. What does `.item()` do?
3. How do `view` and `reshape` differ?
4. What does `from_numpy` share?
5. Why does adding a CPU tensor to a GPU tensor fail?
6. Why can the CPU be faster than the GPU for small work?
7. Why does a GPU timing loop need `.item()`?
8. What does `requires_grad=True` cause PyTorch to do?
9. For `y = x**2 + 3*x` at `x = 2`, what is `x.grad`?
10. What happens to `.grad` when `backward` is called twice?
11. When do you use `torch.inference_mode`?
12. Why write `total += loss.item()`?
13. Why is the update inside `torch.no_grad()`?
14. What does `optimizer.step()` do?
15. Why use `model(x)` rather than `model.forward(x)`?
16. What goes wrong if a list of layers is a plain attribute?
17. Why are activations needed between linear layers?
18. What does `CrossEntropyLoss` expect as input and target?
19. What does `model.eval()` change?
20. Why save `state_dict()` instead of the model object?
21. What does `weights_only=True` protect against?
22. How many parameters has `nn.Linear(4, 8)`?
23. Why is calling `.item()` in every step slow?
24. What happens if `y` has shape `(100,)` and the prediction `(100, 1)`?
