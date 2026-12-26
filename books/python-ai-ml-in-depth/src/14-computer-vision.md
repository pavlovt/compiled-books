# Computer Vision

An image is an array of numbers, and a network that treats it as a plain list of numbers throws away the one thing that matters: which pixels are next to which. **Convolutions** keep that. This chapter explains them on tiny tensors, trains a small network from scratch, and then does what you would do in practice: take a network that someone else trained on a million images and adapt it.

## Images as tensors

PyTorch stores an image as `(channels, height, width)`, and a batch as `(batch, channels, height, width)`. A grey image has one channel; colour has three.

```python
import torch

img = torch.arange(3 * 4 * 5).reshape(3, 4, 5)
print(img.shape)
print(img.permute(1, 2, 0).shape)
batch = torch.stack([img, img])
print(batch.shape)
```

```text
torch.Size([3, 4, 5])
torch.Size([4, 5, 3])
torch.Size([2, 3, 4, 5])
```

Image libraries usually give `(height, width, channels)` with `uint8` values from 0 to 255. torchvision's transforms convert to floats from 0 to 1 and reorder the axes.

## Convolutions

A **convolution** slides a small grid of weights, the **kernel** or filter, over the image. At each position it multiplies the pixels under it by the weights and adds them up. A filter that responds to a change from left to right finds vertical edges:

```python
import torch
from torch.nn import functional as F

img = torch.tensor([[0., 0., 1., 1.]] * 3)
kernel = torch.tensor([[-1., 0., 1.]] * 3)

out = F.conv2d(img[None, None], kernel[None, None])
print(out.shape)
print(out)
```

```text
torch.Size([1, 1, 1, 2])
tensor([[[[3., 3.]]]])
```

The output is large where the window straddles the edge. A network **learns** the numbers in its filters. The early layers come to detect edges and colours, later layers textures and parts, and the last layers whole objects.

Two properties make this efficient. The **same** weights are used at every position, so a filter has few parameters and finds its pattern anywhere. And each output depends only on a small neighbourhood.

### Channels, padding and stride

A layer has many filters; each produces one output channel. `padding` adds a border so that the size is preserved, and `stride` moves the window in larger steps:

```python
import torch
from torch import nn

x = torch.randn(8, 3, 32, 32)
for layer in (
    nn.Conv2d(3, 16, kernel_size=3),
    nn.Conv2d(3, 16, kernel_size=3, padding=1),
    nn.Conv2d(3, 16, kernel_size=3, padding=1, stride=2),
    nn.MaxPool2d(2),
):
    print(tuple(layer(x).shape))
```

```text
(8, 16, 30, 30)
(8, 16, 32, 32)
(8, 16, 16, 16)
(8, 3, 16, 16)
```

The output size along each side is `(size + 2*padding - kernel) // stride + 1`. **Pooling** shrinks the picture by taking the largest (or average) value in each window, which keeps the strongest response and makes the result less sensitive to small shifts.

```python
from torch import nn

conv = nn.Conv2d(3, 16, kernel_size=3, padding=1)
print(sum(p.numel() for p in conv.parameters()))
```

```text
448
```

That is 16 filters of `3 × 3 × 3` weights plus 16 biases, whatever the size of the image. A fully connected layer from a 32×32 colour image to 16 outputs would need about 49,000.

## A small CNN

**FashionMNIST** holds 70,000 grey 28×28 pictures of clothing in ten classes. torchvision downloads it on first use. Save this as `fashion.py`:

<!-- file: fashion.py -->
```python
import torch
from torch import nn
from torchvision import datasets
from torchvision.transforms import v2

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"

tf = v2.Compose([
    v2.ToImage(),
    v2.ToDtype(torch.float32, scale=True),
])
train_set = datasets.FashionMNIST(
    "data", train=True, download=True, transform=tf
)
test_set = datasets.FashionMNIST(
    "data", train=False, download=True, transform=tf
)

model = nn.Sequential(
    nn.Conv2d(1, 32, 3, padding=1), nn.ReLU(),
    nn.MaxPool2d(2),                 # 14 x 14
    nn.Conv2d(32, 64, 3, padding=1), nn.ReLU(),
    nn.MaxPool2d(2),                 # 7 x 7
    nn.Flatten(),
    nn.Linear(64 * 7 * 7, 128), nn.ReLU(),
    nn.Dropout(0.3),
    nn.Linear(128, 10),
).to(device)
```

Then the training and evaluation, `train_fashion.py`:

<!-- file: train_fashion.py -->
```python
import torch
from torch import nn
from torch.utils.data import DataLoader, Subset

from fashion import device, model, test_set, train_set

if device == "cpu":  # smaller run without a GPU
    train_set = Subset(train_set, range(10_000))

train_dl = DataLoader(
    train_set, batch_size=128, shuffle=True
)
test_dl = DataLoader(test_set, batch_size=512)
opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
loss_fn = nn.CrossEntropyLoss()

def accuracy():
    model.eval()
    correct = total = 0
    with torch.inference_mode():
        for x, y in test_dl:
            pred = model(x.to(device)).argmax(1).cpu()
            correct += (pred == y).sum().item()
            total += len(y)
    return correct / total

for epoch in range(4):
    model.train()
    for x, y in train_dl:
        x, y = x.to(device), y.to(device)
        loss = loss_fn(model(x), y)
        opt.zero_grad()
        loss.backward()
        opt.step()
    print(f"epoch {epoch + 1}: test {accuracy():.3f}")

torch.save(model.state_dict(), "fashion.pt")
```

<!-- approx -->
```python
import time

start = time.perf_counter()
import train_fashion  # noqa: F401

print(f"{time.perf_counter() - start:.0f} seconds")
```

On the RTX 3060, roughly:

```text
epoch 1: test 0.868
epoch 2: test 0.886
epoch 3: test 0.901
epoch 4: test 0.907
32 seconds
```

About 90% is typical for a network of this size after a few epochs.

A note on method: the loop above watches the **test** set after each epoch because it is short and nothing is being tuned from it. When you choose anything, hold out a validation set.

## Data augmentation

A network generalises better when it sees variations of each image: flipped, shifted, cropped, recoloured. **Augmentation** applies random changes to training images only. torchvision's `v2` transforms compose:

```python
import torch
from torchvision.transforms import v2

torch.manual_seed(0)
augment = v2.Compose([
    v2.RandomHorizontalFlip(p=0.5),
    v2.RandomCrop(32, padding=4),
    v2.ColorJitter(brightness=0.2, contrast=0.2),
])
img = torch.rand(3, 32, 32)
out = augment(img)
print(out.shape, torch.equal(out, img))
```

```text
torch.Size([3, 32, 32]) False
```

Choose changes that keep the label true. A mirrored shoe is a shoe; a mirrored "6" is not a 6, and a rotated road sign may mean something else. The validation and test transforms must be **deterministic**.

## Transfer learning

Training a large network from nothing needs a huge amount of data. **Transfer learning** starts from a network already trained on ImageNet's 1.2 million images. Its early filters, edges, textures, shapes, are useful for almost any picture, so only the last layers need to learn your task.

There are two ways:

1. **Feature extraction:** freeze the pretrained weights and train only a new final layer. Fast and hard to overfit.
2. **Fine-tuning:** then unfreeze and continue with a small learning rate, so the features adapt.

The model must receive images prepared exactly as during its training. torchvision ships that recipe with the weights:

```python
from torchvision.models import ResNet18_Weights

weights = ResNet18_Weights.DEFAULT
tf = weights.transforms()
print(tf.crop_size, tf.resize_size)
print(tf.mean)
```

```text
[224] [256]
[0.485, 0.456, 0.406]
```

The model is a **ResNet**. Its blocks compute `x + f(x)` instead of `f(x)`, and this **skip connection** lets gradients flow back through many layers.

We classify **CIFAR-10**, small colour photos in ten classes, using only 2,000 training images, which is far too few to train a ResNet from scratch. Save this as `transfer.py`:

<!-- file: transfer.py -->
```python
import torch
from torch import nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets
from torchvision.models import ResNet18_Weights, resnet18

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"
weights = ResNet18_Weights.DEFAULT
tf = weights.transforms()

def subset(train, n):
    data = datasets.CIFAR10(
        "data", train=train, download=True, transform=tf
    )
    gen = torch.Generator().manual_seed(0)
    idx = torch.randperm(len(data), generator=gen)[:n]
    return Subset(data, idx.tolist())

train_dl = DataLoader(
    subset(True, 2000), batch_size=64, shuffle=True
)
test_dl = DataLoader(subset(False, 1000), batch_size=128)

model = resnet18(weights=weights)
for p in model.parameters():
    p.requires_grad = False          # freeze everything
model.fc = nn.Linear(model.fc.in_features, 10)  # new head
model.to(device)
loss_fn = nn.CrossEntropyLoss()

def train(epochs, opt):
    for _ in range(epochs):
        model.train()
        for x, y in train_dl:
            x, y = x.to(device), y.to(device)
            loss = loss_fn(model(x), y)
            opt.zero_grad()
            loss.backward()
            opt.step()

def accuracy():
    model.eval()
    correct = total = 0
    with torch.inference_mode():
        for x, y in test_dl:
            pred = model(x.to(device)).argmax(1).cpu()
            correct += (pred == y).sum().item()
            total += len(y)
    return correct / total
```

Save the runner as `run_transfer.py`:

<!-- file: run_transfer.py -->
```python
import torch

from transfer import accuracy, model, train

train(3, torch.optim.AdamW(model.fc.parameters(), lr=3e-3))
print(f"new head only: {accuracy():.3f}")

for p in model.parameters():
    p.requires_grad = True
train(3, torch.optim.AdamW(model.parameters(), lr=1e-4))
print(f"fine-tuned:    {accuracy():.3f}")
```

<!-- approx -->
```python
import run_transfer  # noqa: F401
```

On the RTX 3060, roughly:

```text
new head only: 0.681
fine-tuned:    0.833
```

With only 200 images per class, a pretrained network reaches an accuracy that a network trained from scratch would not approach, and fine-tuning adds several points. Note the much smaller learning rate for fine-tuning: a large one destroys the knowledge you came for.

The frozen layers include batch normalisation, whose running statistics still update in `train()` mode even when its weights are frozen. For strict freezing, put those layers in `eval()` mode.

### Vision Transformers

A **Vision Transformer (ViT)** cuts the image into patches and treats them as a sequence, using the attention of Chapter 14. With large pretraining, ViTs match or beat CNNs. torchvision provides them (`vit_b_16`) with the same pattern, and Hugging Face (Chapter 15) provides many more. CNNs remain lighter and good enough for many tasks.

## Looking at the mistakes

An accuracy number hides where the model fails. Build a confusion matrix and look at the wrong images. Save this as `mistakes.py`:

<!-- file: mistakes.py -->
```python
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import torch
from sklearn.metrics import confusion_matrix
from torch.utils.data import DataLoader

from fashion import device, model, test_set

model.load_state_dict(
    torch.load(
        "fashion.pt",
        map_location=device,
        weights_only=True,
    )
)
model.eval()
preds, truth = [], []
with torch.inference_mode():
    for x, y in DataLoader(test_set, batch_size=512):
        preds += model(x.to(device)).argmax(1).tolist()
        truth += y.tolist()

cm = confusion_matrix(truth, preds)
names = test_set.classes
errors = [
    (cm[i, j], names[i], names[j])
    for i in range(10) for j in range(10) if i != j
]
for count, real, said in sorted(errors, reverse=True)[:3]:
    print(f"{real} read as {said}: {count}")

wrong = [i for i, (p, t) in enumerate(zip(preds, truth))
         if p != t][:16]
fig, axes = plt.subplots(4, 4, figsize=(6, 7))
for ax, i in zip(axes.flat, wrong):
    ax.imshow(test_set[i][0].squeeze(), cmap="gray")
    true_lbl = names[truth[i]]
    pred_lbl = names[preds[i]]
    ax.set_title(f"{pred_lbl} ({true_lbl})", fontsize=7)
    ax.axis("off")
fig.savefig("mistakes.png", dpi=120)
plt.close(fig)
```

<!-- approx -->
```python
import mistakes  # noqa: F401
```

On the book's run:

```text
Shirt read as T-shirt/top: 113
Coat read as Pullover: 100
T-shirt/top read as Shirt: 86
```

The confusions are the ones a person would make: shirts, T-shirts, pullovers and coats look alike at 28×28. Looking at them tells you what to do next: more resolution, more data for those classes, or accepting that some are ambiguous. Sometimes you find that the **labels** are wrong.

## Beyond classification

| Task | Output | torchvision |
|---|---|---|
| classification | one label per image | `models` |
| object detection | boxes and labels | `models.detection` |
| segmentation | a label per pixel | `models.segmentation` |
| embeddings | a vector per image | remove the head |

The same recipe, pretrained model, new head, small learning rate, works for all of them. For many tasks with no labelled data at all, a multimodal LLM such as Claude can describe or classify images directly (Chapter 16), at a much higher cost per image.

## Sharp edges

**Wrong normalisation.** A pretrained model given 0–255 values, or unnormalised ones, performs badly with no error. Use the weights' transforms.

**Augmenting the test set**, or breaking the label.

**Leakage between splits:** near-identical frames of one video, or many photos of one person, on both sides.

**Grey images into a colour network.** Repeat the channel three times.

**Forgetting `eval()`** with batch norm and dropout.

## Mental model checklist

- Images are `(N, C, H, W)` floats.
- Convolutions share small filters across positions.
- Pooling and stride shrink; padding preserves size.
- Pretrained first, from scratch rarely.
- Freeze, train the head, then unfreeze with a small rate.
- Look at the errors, not only the score.

## Key takeaways

- CNNs use locality; parameters do not grow with image size.
- Augmentation makes more of the data you have.
- Transfer learning is the default for vision tasks.
- Preprocessing must match the pretrained weights.
- Confusion matrices and misclassified images guide the next step.

## Review Questions

1. What shape is a batch of 16 colour images of 64×64?
2. What does a convolution compute at one position?
3. Why does a convolution have few parameters?
4. What is the output size of a 3×3 convolution with padding 1 and stride 1 on a 32×32 input?
5. What is it with stride 2?
6. What does max pooling keep?
7. Count the parameters of `Conv2d(3, 16, 3)`.
8. What do early and late layers tend to detect?
9. Why augment only the training data?
10. Give an augmentation that would break a label.
11. What is the difference between feature extraction and fine-tuning?
12. Why use a small learning rate to fine-tune?
13. Why must preprocessing match the pretrained model?
14. What happens to batch-norm statistics in `train()` mode in frozen layers?
15. How does a Vision Transformer read an image?
16. Why look at misclassified images?
17. What leakage can happen with video frames?
18. How can a grey image be fed to a colour network?
19. What does object detection output?
