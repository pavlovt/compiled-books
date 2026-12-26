# Training Neural Networks Well

The training loop of Chapter 11 works on a toy. Real training needs data feeding that keeps the GPU busy, an optimizer and a schedule that converge, something to stop overfitting, and a way to find out what is wrong when the loss refuses to fall. This chapter builds up one good loop, piece by piece.

## Datasets and DataLoaders

A **`Dataset`** answers two questions: how many samples are there, and what is sample `i`? Save this as `toy.py`:

<!-- file: toy.py -->
```python
import torch
from torch.utils.data import Dataset

class Squares(Dataset):
    def __init__(self, n):
        self.x = torch.linspace(-1, 1, n).unsqueeze(1)

    def __len__(self):
        return len(self.x)

    def __getitem__(self, i):
        return self.x[i], self.x[i] ** 2
```

A **`DataLoader`** asks the dataset for samples, groups them into batches and can shuffle them:

```python
import torch
from torch.utils.data import DataLoader

from toy import Squares

data = Squares(10)
torch.manual_seed(0)
loader = DataLoader(data, batch_size=4, shuffle=True)
print(len(data), len(loader))
for x, y in loader:
    print(x.shape, y.shape)
```

```text
10 3
torch.Size([4, 1]) torch.Size([4, 1])
torch.Size([4, 1]) torch.Size([4, 1])
torch.Size([2, 1]) torch.Size([2, 1])
```

The last batch is smaller; `drop_last=True` discards it. For data that already sits in tensors, `TensorDataset(X, y)` does the work of the class above.

### Splitting

```python
import torch
from torch.utils.data import random_split

from toy import Squares

gen = torch.Generator().manual_seed(0)
train, val = random_split(Squares(100), [80, 20], gen)
print(len(train), len(val))
```

```text
80 20
```

### Workers on Windows

If loading a sample is slow (decoding images, reading files), worker processes load batches in the background:

```python
import torch
from torch.utils.data import DataLoader

from toy import Squares

def main():
    loader = DataLoader(
        Squares(8),
        batch_size=4,
        num_workers=2,
        persistent_workers=True,
        pin_memory=torch.cuda.is_available(),
    )
    print(sum(len(x) for x, _ in loader))

if __name__ == "__main__":
    main()
```

```text
8
```

On Windows (and macOS) each worker is a **new process that imports your script**. Without the `if __name__ == "__main__":` guard the workers would start the training again, endlessly, and you get an error about `freeze_support`. Dataset classes must be importable, so define them in a module, not inside a function.

`persistent_workers` keeps them alive between epochs, which matters on Windows where starting them is slow. `pin_memory` speeds up the copy to the GPU, used with `.to(device, non_blocking=True)`. For small data already in memory, `num_workers=0` is fastest.

> **Coming from JS/TS.** The nearest thing to these workers is Node's `worker_threads`, where the worker file also runs from the top. There the guard is `isMainThread`; here it is `if __name__ == "__main__":`.

## Optimizers

An optimizer decides how to turn gradients into updates.

- **SGD** takes a plain step. With **momentum** it keeps a running average of past gradients, which smooths zig-zags and speeds progress. Well-tuned, it often generalises very well.
- **Adam** also adapts the step size for every parameter, so it works well with little tuning.
- **AdamW** is Adam with weight decay applied correctly. It is the default choice today.

```python
import torch
from torch import nn

def train(make_opt):
    torch.manual_seed(0)
    x = torch.linspace(-3, 3, 200).unsqueeze(1)
    y = torch.sin(x)
    model = nn.Sequential(
        nn.Linear(1, 32), nn.Tanh(), nn.Linear(32, 1)
    )
    opt = make_opt(model.parameters())
    for _ in range(300):
        loss = nn.functional.mse_loss(model(x), y)
        opt.zero_grad()
        loss.backward()
        opt.step()
    return loss.item()

for name, make in [
    ("sgd", lambda p: torch.optim.SGD(p, lr=0.01)),
    ("momentum", lambda p: torch.optim.SGD(
        p, lr=0.01, momentum=0.9)),
    ("adamw", lambda p: torch.optim.AdamW(p, lr=0.01)),
]:
    print(f"{name:9} {train(make):.4f}")
```

```text
sgd       0.0626
momentum  0.0048
adamw     0.0028
```

The network learns a sine curve. With the same budget of 300 steps, momentum helps SGD a great deal, and AdamW gets furthest.

### Learning-rate schedules

A rate that is good at the start is often too large at the end. A **schedule** changes it during training. Two common ones are a **cosine decay** and **one-cycle**, which rises and then falls:

```python
import torch
from torch import nn

model = nn.Linear(1, 1)
opt = torch.optim.AdamW(model.parameters(), lr=0.1)
sched = torch.optim.lr_scheduler.CosineAnnealingLR(
    opt, T_max=10
)
for epoch in range(10):
    if epoch % 2 == 0:
        print(epoch, round(sched.get_last_lr()[0], 4))
    opt.step()
    sched.step()
```

```text
0 0.1
2 0.0905
4 0.0655
6 0.0345
8 0.0095
```

Call `scheduler.step()` after `optimizer.step()`. Whether that is once per epoch or once per batch depends on how you set `T_max`. A short **warm-up**, starting small and rising, is standard when fine-tuning large models.

## Regularisation

Networks have so many parameters that they can memorise the training set. These tools push back.

| Technique | What it does |
|---|---|
| more data, augmentation | the best cure |
| dropout | randomly zeroes activations in training |
| weight decay | keeps weights small (in AdamW) |
| early stopping | stops when validation stops improving |
| smaller model | less capacity to memorise |

### Dropout and batch norm

```python
import torch
from torch import nn

torch.manual_seed(0)
drop = nn.Dropout(0.5)
x = torch.ones(8)
drop.train()
print(drop(x))
drop.eval()
print(drop(x))
```

```text
tensor([0., 0., 2., 0., 0., 0., 2., 2.])
tensor([1., 1., 1., 1., 1., 1., 1., 1.])
```

In training, about half the values become 0 and the rest are doubled, so the expected sum is unchanged. In evaluation mode, dropout does nothing. **Batch normalisation** and **layer normalisation** rescale activations to stabilise and speed up training; batch norm also behaves differently in `eval` mode, because it uses statistics gathered during training.

### Early stopping

Track the loss on the validation set, keep the best model, and stop when it has not improved for some epochs (**patience**):

```python
class EarlyStopping:
    def __init__(self, patience=3):
        self.patience = patience
        self.best = float("inf")
        self.bad_epochs = 0

    def step(self, loss):
        """Return True when training should stop."""
        if loss < self.best - 1e-4:
            self.best = loss
            self.bad_epochs = 0
        else:
            self.bad_epochs += 1
        return self.bad_epochs >= self.patience

stopper = EarlyStopping(patience=2)
for epoch, loss in enumerate([1.0, 0.7, 0.6, 0.61, 0.62]):
    if stopper.step(loss):
        print("stop at epoch", epoch, "best", stopper.best)
        break
```

```text
stop at epoch 4 best 0.6
```

## Weight initialisation and scaling

PyTorch layers initialise themselves sensibly. What you must still do is **scale the inputs**: subtract the mean and divide by the standard deviation, computed on the training set. Unscaled inputs are a common cause of training that barely moves.

## Mixed precision

Modern GPUs compute in 16-bit much faster than in 32-bit and use less memory. **`torch.autocast`** runs chosen operations in lower precision automatically.

```python
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
a = torch.randn(4, 4, device=device)
with torch.autocast(device, dtype=torch.bfloat16):
    c = a @ a
print(a.dtype, c.dtype)
```

```text
torch.float32 torch.bfloat16
```

`bfloat16` has the same range as `float32` with fewer digits, and needs no extra care. `float16` has a smaller range, so gradients can underflow, and then you need a **gradient scaler**, `torch.amp.GradScaler`. Keep the forward pass and loss inside `autocast` and call `backward` outside it.

## Gradient clipping and checkpoints

An occasional huge gradient can wreck a model. **Clipping** caps the total size of the gradient before the update:

```python
import torch
from torch import nn

model = nn.Linear(3, 1)
for p in model.parameters():
    p.grad = torch.ones_like(p) * 100
norm = nn.utils.clip_grad_norm_(model.parameters(), 1.0)
print(round(norm.item(), 1))
print(round(model.weight.grad.norm().item(), 3))
```

```text
200.0
0.866
```

A **checkpoint** saves everything needed to resume: model, optimizer, scheduler and epoch.

```python
import torch
from torch import nn

model = nn.Linear(2, 1)
opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
sched = torch.optim.lr_scheduler.StepLR(opt, step_size=5)

torch.save(
    {
        "epoch": 3,
        "model": model.state_dict(),
        "optimizer": opt.state_dict(),
        "scheduler": sched.state_dict(),
    },
    "checkpoint.pt",
)
ckpt = torch.load("checkpoint.pt", weights_only=True)
model.load_state_dict(ckpt["model"])
opt.load_state_dict(ckpt["optimizer"])
sched.load_state_dict(ckpt["scheduler"])
print("resuming after epoch", ckpt["epoch"])
```

```text
resuming after epoch 3
```

Without the optimizer state, momentum and step sizes restart and the loss jumps.

## A complete loop

Everything together, on the digits data, with a validation set, AdamW, a one-cycle schedule, clipping, early stopping and the best model restored. This runs in seconds on either device. Save this as `train_digits.py`:

<!-- file: train_digits.py -->
```python
import copy

import torch
from sklearn.datasets import load_digits
from torch import nn
from torch.utils.data import (
    DataLoader, TensorDataset, random_split
)

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"

X, y = load_digits(return_X_y=True)
X = torch.tensor(X / 16, dtype=torch.float32)
y = torch.tensor(y, dtype=torch.long)
gen = torch.Generator().manual_seed(0)
train_set, val_set, test_set = random_split(
    TensorDataset(X, y), [1200, 300, 297], gen
)

def loader(ds, shuffle=False):
    return DataLoader(ds, batch_size=64, shuffle=shuffle)

model = nn.Sequential(
    nn.Linear(64, 128), nn.ReLU(), nn.Dropout(0.2),
    nn.Linear(128, 10),
).to(device)
loss_fn = nn.CrossEntropyLoss()
epochs = 30
opt = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=0.01
)
steps = epochs * len(loader(train_set))
sched = torch.optim.lr_scheduler.OneCycleLR(
    opt, max_lr=0.01, total_steps=steps
)

def evaluate(ds):
    model.eval()
    total, correct = 0.0, 0
    with torch.inference_mode():
        for xb, yb in loader(ds):
            xb, yb = xb.to(device), yb.to(device)
            logits = model(xb)
            total += loss_fn(logits, yb).item() * len(yb)
            correct += (logits.argmax(1) == yb).sum().item()
    return total / len(ds), correct / len(ds)

best, best_state, bad = float("inf"), None, 0
for epoch in range(epochs):
    model.train()
    for xb, yb in loader(train_set, shuffle=True):
        xb, yb = xb.to(device), yb.to(device)
        loss = loss_fn(model(xb), yb)
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
    val_loss, val_acc = evaluate(val_set)
    if val_loss < best - 1e-4:
        best, bad = val_loss, 0
        best_state = {
            k: v.detach().cpu().clone()
            for k, v in model.state_dict().items()
        }
    else:
        bad += 1
    if bad >= 8:
        break

if best_state is not None:
    model.load_state_dict(best_state)
test_loss, test_acc = evaluate(test_set)
print(f"epochs run: {epoch + 1}")
print(f"test accuracy: {test_acc:.2f}")
```

<!-- approx -->
```python
import train_digits  # noqa: F401  (prints its result)
```

On the book's machine this prints:

```text
epochs run: 29
test accuracy: 0.97
```

Notice that `deepcopy` is needed: `state_dict` returns references to the live weights, which keep changing.

## Debugging training

When the loss does not fall, work through this list in order.

1. **Look at a batch.** Print shapes, ranges and a few labels. Most bugs are here.
2. **Check the initial loss.** For cross-entropy over 10 classes it should be near `ln(10)`, about 2.3.
3. **Overfit one batch.** Train on a single batch for many steps. A correct model and loop drive the loss near zero. If not, there is a bug.
4. **Then** check the learning rate: try ten times smaller and larger.
5. Watch gradient norms: all zeros, or enormous, point to the problem.

```python
import math

import torch
from torch import nn

torch.manual_seed(0)
x = torch.randn(32, 20)
y = torch.randint(0, 10, (32,))
model = nn.Sequential(
    nn.Linear(20, 64), nn.ReLU(), nn.Linear(64, 10)
)
loss_fn = nn.CrossEntropyLoss()
opt = torch.optim.AdamW(model.parameters(), lr=0.01)

print(round(loss_fn(model(x), y).item(), 1),
      round(math.log(10), 1))
for _ in range(200):
    loss = loss_fn(model(x), y)
    opt.zero_grad()
    loss.backward()
    opt.step()
print(loss.item() < 0.01)
```

```text
2.4 2.3
True
```

Even random labels can be memorised, which proves the loop can learn.

A **`nan` loss** usually means a learning rate too high, a `log` of zero, or bad input data. `torch.autograd.set_detect_anomaly(True)` finds the operation that produced it, at a large cost in speed.

## torch.compile

`torch.compile(model)` turns the model into optimised kernels, which can make training much faster, at the price of a slow first call:

<!-- norun -->
```python
model = torch.compile(model)
```

It needs a supported compiler toolchain on the machine, and gains are largest for large models and fixed shapes. Changing batch shapes causes recompilation. Get the code right first and then measure whether it helps. When saving, save the original module's `state_dict` (`model._orig_mod.state_dict()`).

When the batch you want does not fit in GPU memory, use **gradient accumulation**: call `backward()` on several small batches, each loss divided by their number, and only then `opt.step()` and `opt.zero_grad()`. The gradients add up to those of one large batch.

## Tabular data: a caution

A neural network can be used on tables, but on most of them gradient boosting (Chapter 7) is as accurate, trains faster and needs less care. Reach for networks when the data are images, text or audio, or when you need to combine such data with columns.

## Sharp edges

**Not shuffling** training data, especially if sorted by label.

**Evaluating in training mode**, so dropout and batch norm distort the score.

**Choosing the epoch by test loss**, which makes the test set part of training.

**Scheduler stepped in the wrong place**, silently giving a different rate.

**Forgetting the main guard** with workers.

## Mental model checklist

- `Dataset` returns one sample; `DataLoader` builds batches.
- AdamW with a schedule is a sound default.
- Watch validation loss; keep the best; stop early.
- `bfloat16` autocast saves time and memory.
- Debug by overfitting one batch.
- Save model and optimizer to resume.

## Key takeaways

- Feed the GPU: batching, workers, pinned memory.
- Dropout, weight decay and early stopping fight memorisation.
- Scale inputs from training statistics.
- Clip gradients and checkpoint long runs.
- A systematic checklist beats random changes.

## Review Questions

1. What two methods must a `Dataset` implement?
2. With 10 samples and `batch_size=4`, how many batches are there?
3. Why is the `__main__` guard needed with workers on Windows?
4. What does `persistent_workers` avoid?
5. What does momentum do?
6. How does AdamW differ from Adam?
7. Why decrease the learning rate during training?
8. In which order should `optimizer.step` and `scheduler.step` be called?
9. What does dropout do in training, and in evaluation?
10. Why are the surviving values doubled with `p=0.5`?
11. What is patience in early stopping?
12. Why does the best state need `deepcopy`?
13. Why is `bfloat16` easier than `float16`?
14. What does gradient clipping do?
15. What must a checkpoint contain to resume training?
16. What initial cross-entropy do you expect for 4 classes?
17. What does overfitting a single batch test?
18. Name two causes of a `nan` loss.
19. What is the cost of `torch.compile`?
20. Why should the test set not choose the number of epochs?
21. When is a neural network not the right tool for tabular data?
22. What does `pin_memory` speed up?
