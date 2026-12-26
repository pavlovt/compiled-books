# Sequences, Embeddings and Transformers

Text, audio, logs and clickstreams are sequences: order matters and lengths vary. The **transformer** is the architecture that handles them today, and every large language model is one. This chapter builds its pieces from scratch, trains a tiny one to write text, and uses a pretrained model to turn sentences into vectors that capture meaning.

## Tokens

A model reads numbers, so text is split into **tokens**, each with an integer id. The simplest scheme uses characters:

```python
text = "to be or not to be"
vocab = sorted(set(text))
to_id = {ch: i for i, ch in enumerate(vocab)}

ids = [to_id[ch] for ch in text]
print(len(vocab), vocab)
print(ids[:8])
print("".join(vocab[i] for i in ids))
```

```text
7 [' ', 'b', 'e', 'n', 'o', 'r', 't']
[6, 4, 0, 1, 2, 0, 4, 5]
to be or not to be
```

Words as tokens would give a huge vocabulary with no way to handle new words. Real models use **subword** tokenisation (byte-pair encoding and relatives): start from characters or bytes, and repeatedly merge the most frequent adjacent pair into a new token.

```python
from collections import Counter

def merge(seq, pair, new):
    out, i = [], 0
    while i < len(seq):
        if tuple(seq[i:i + 2]) == pair:
            out.append(new)
            i += 2
        else:
            out.append(seq[i])
            i += 1
    return out

tokens = list("low lower lowest")
for _ in range(3):
    pairs = Counter(zip(tokens, tokens[1:]))
    pair = pairs.most_common(1)[0][0]
    tokens = merge(tokens, pair, "".join(pair))
    print(pair, tokens[:6])
```

```text
('l', 'o') ['lo', 'w', ' ', 'lo', 'w', 'e']
('lo', 'w') ['low', ' ', 'low', 'e', 'r', ' ']
(' ', 'low') ['low', ' low', 'e', 'r', ' low', 'e']
```

Common words become single tokens and rare ones split into pieces. This is why you count an LLM's limits and prices in **tokens**, not words: in English text one token is roughly three quarters of a word, and many other languages use more.

## Embeddings

A token id is just a label. An **embedding** layer is a table with one learned vector per token; looking up an id returns its vector:

```python
import torch
from torch import nn

torch.manual_seed(0)
table = nn.Embedding(num_embeddings=10, embedding_dim=4)
ids = torch.tensor([[1, 2, 1]])
out = table(ids)
print(out.shape)
print(torch.equal(out[0, 0], out[0, 2]))
```

```text
torch.Size([1, 3, 4])
True
```

The vectors start random and training shapes them so that tokens used in similar ways end up close together. A sequence of `T` tokens becomes a matrix `(T, d)`, and a batch `(B, T, d)`.

A table lookup carries no information about **order**, so a transformer also adds a **position** vector to each token.

## Attention

Meaning depends on context. In "the bank of the river", "bank" is understood from "river". **Attention** lets each position look at others and take what it needs.

Each token produces three vectors:

- a **query**: what am I looking for?
- a **key**: what do I contain?
- a **value**: what do I pass on?

The score between a query and a key is their dot product. Softmax turns the scores into weights, and the output is the weighted sum of values:

```text
attention = softmax(Q @ K.T / sqrt(d)) @ V
```

```python
import torch
import torch.nn.functional as F

def attention(Q, K, V, causal=False):
    d = Q.shape[-1]
    scores = Q @ K.transpose(-2, -1) / d ** 0.5
    if causal:
        T = scores.shape[-1]
        mask = torch.triu(
            torch.ones(
                T, T, dtype=torch.bool, device=Q.device
            ),
            diagonal=1,
        )
        scores = scores.masked_fill(mask, float("-inf"))
    weights = F.softmax(scores, dim=-1)
    return weights @ V, weights

Q = torch.tensor([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
K = Q.clone()
V = torch.tensor([[10.0], [20.0], [30.0]])
out, w = attention(Q, K, V, causal=True)
print(w)
print(out)
```

```text
tensor([[1.0000, 0.0000, 0.0000],
        [0.3302, 0.6698, 0.0000],
        [0.2483, 0.2483, 0.5035]])
tensor([[10.0000],
        [16.6976],
        [22.5523]])
```

With the **causal mask**, position `i` can only look at positions up to `i`, never ahead. That is required to train a model that predicts the next token: the answer must be invisible. Dividing by `sqrt(d)` keeps the scores from growing with the dimension, which would make softmax nearly one-hot and gradients vanish.

### Multiple heads

One attention can follow one kind of relation. **Multi-head attention** runs several in parallel on smaller slices of the vector, then joins the results. PyTorch provides an efficient version, `F.scaled_dot_product_attention`, which gives the same answer as the function above:

```python
import torch
import torch.nn.functional as F

torch.manual_seed(0)
x = torch.randn(1, 4, 5, 8)  # batch, heads, tokens, dim
out = F.scaled_dot_product_attention(
    x, x, x, is_causal=True
)
print(out.shape)

scores = x @ x.transpose(-2, -1) / 8 ** 0.5
mask = torch.triu(torch.ones(5, 5), diagonal=1).bool()
scores = scores.masked_fill(mask, float("-inf"))
mine = scores.softmax(-1) @ x
print(torch.allclose(out, mine, atol=1e-6))
```

```text
torch.Size([1, 4, 5, 8])
True
```

## The transformer block

A block has two parts, each with a **residual connection** (the input is added to the output) and a **layer norm**:

1. attention, which mixes information **between** positions;
2. a small feed-forward network, applied to each position **separately**.

A model is an embedding, a stack of such blocks and a final linear layer that gives a score for every token in the vocabulary. This is the whole design of a GPT-style language model.

**Encoder** models, such as DistilBERT in Chapter 15, leave out the causal mask, so each token reads in both directions; they are used to classify and to embed text. **Decoder** models, such as GPT, keep the mask and generate from left to right. When generating, a decoder stores the keys and values of earlier tokens in a **KV cache** instead of computing them again for every new token.

## A tiny language model

We train one on characters. To stay self-contained, its corpus is the source code of a few modules of the standard library. Save this as `tiny_gpt.py`:

<!-- file: tiny_gpt.py -->
```python
import argparse
import collections
import dataclasses
import inspect
import json
import textwrap

import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"

# the source of some standard modules, as a corpus
mods = [argparse, collections, dataclasses, json, textwrap]
text = "\n".join(inspect.getsource(m) for m in mods)
chars = sorted(set(text))
to_id = {c: i for i, c in enumerate(chars)}
data = torch.tensor([to_id[c] for c in text])

BLOCK, BATCH, DIM, HEADS, LAYERS = 128, 64, 128, 4, 4
STEPS = 1500 if device == "cuda" else 200

def get_batch():
    i = torch.randint(len(data) - BLOCK - 1, (BATCH,))
    x = torch.stack([data[j:j + BLOCK] for j in i])
    y = torch.stack([data[j + 1:j + BLOCK + 1] for j in i])
    return x.to(device), y.to(device)

class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.ln1 = nn.LayerNorm(DIM)
        self.qkv = nn.Linear(DIM, 3 * DIM)
        self.proj = nn.Linear(DIM, DIM)
        self.ln2 = nn.LayerNorm(DIM)
        self.mlp = nn.Sequential(
            nn.Linear(DIM, 4 * DIM), nn.GELU(),
            nn.Linear(4 * DIM, DIM),
        )

    def forward(self, x):
        B, T, C = x.shape
        q, k, v = self.qkv(self.ln1(x)).chunk(3, dim=-1)
        q, k, v = (
            t.view(B, T, HEADS, C // HEADS).transpose(1, 2)
            for t in (q, k, v)
        )
        y = F.scaled_dot_product_attention(
            q, k, v, is_causal=True
        )
        x = x + self.proj(y.transpose(1, 2).reshape(B, T, C))
        return x + self.mlp(self.ln2(x))

class GPT(nn.Module):
    def __init__(self):
        super().__init__()
        self.tok = nn.Embedding(len(chars), DIM)
        self.pos = nn.Embedding(BLOCK, DIM)
        self.blocks = nn.Sequential(
            *[Block() for _ in range(LAYERS)]
        )
        self.ln_f = nn.LayerNorm(DIM)
        self.head = nn.Linear(DIM, len(chars))

    def forward(self, idx):
        T = idx.shape[1]
        pos = torch.arange(T, device=idx.device)
        x = self.tok(idx) + self.pos(pos)
        return self.head(self.ln_f(self.blocks(x)))
```

Save the training script as `train_gpt.py`:

<!-- file: train_gpt.py -->
```python
import torch
from torch.nn import functional as F

from tiny_gpt import (
    BLOCK, GPT, STEPS, chars, device, get_batch, to_id
)

model = GPT().to(device)
opt = torch.optim.AdamW(model.parameters(), lr=3e-3)

for step in range(STEPS + 1):
    x, y = get_batch()
    logits = model(x)
    loss = F.cross_entropy(
        logits.flatten(0, 1), y.flatten()
    )
    if step % (STEPS // 3) == 0:
        print(f"step {step:5} loss {loss.item():.2f}")
    opt.zero_grad()
    loss.backward()
    opt.step()

@torch.inference_mode()
def generate(prompt, n, temperature=0.8):
    model.eval()
    idx = torch.tensor(
        [[to_id[c] for c in prompt]], device=device
    )
    for _ in range(n):
        logits = model(idx[:, -BLOCK:])[0, -1]
        probs = (logits / temperature).softmax(-1)
        nxt = torch.multinomial(probs, 1)
        idx = torch.cat([idx, nxt[None]], dim=1)
    return "".join(chars[i] for i in idx[0].tolist())

print(sum(p.numel() for p in model.parameters()))
print(generate("def parse", 200))
```

<!-- approx -->
```python
import train_gpt  # noqa: F401
```

On the RTX 3060, in well under a minute (the sample is cut short):

```text
step     0 loss 4.76
step   500 loss 1.04
step  1000 loss 0.59
step  1500 loss 0.55
834143
def parsers.from an iterable.
                        d moption_strings.append(mapping)
                     return help

            # set the default is not option_string, use that
```

The output looks like Python seen from across a room: keywords, indentation, brackets and names in plausible places, no meaning. The model was never told any rule of the language. It learned them from the single task of predicting the next character.

**The loss** starts near `ln(vocabulary size)`, which is guessing. **Temperature** divides the logits before softmax: low values make the output repetitive and safe, high values varied and error-prone.

## From this to a large language model

The same design, scaled up, is what you call through an API.

| | this chapter | a large model |
|---|---|---|
| parameters | under a million | billions or more |
| data | a few hundred kB | a large part of the public web and books |
| tokens | characters | subwords |
| training | a minute | weeks on thousands of GPUs |

Training happens in stages. **Pretraining** learns to continue any text. Further **post-training**, with examples of good behaviour and feedback, turns a text continuer into an assistant that follows instructions. **The context window** is the maximum number of tokens the model can attend to at once, and every request starts from that and nothing else: the model keeps no memory between calls.

Two consequences matter when building with them. The model produces **plausible** continuations, which are not guaranteed to be true. And what it knows was fixed at training; anything newer or private must be put into the context (Chapter 18).

## Sentence embeddings

A pretrained transformer can turn a whole sentence into one vector, so that similar meanings lie close. **sentence-transformers** makes this a two-line job. The model is downloaded on first use:

<!-- approx -->
```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
docs = [
    "How do I reset my password?",
    "Steps to recover access to your account",
    "Our office is closed on public holidays",
]
query = "I forgot my login details"
d = model.encode(docs, normalize_embeddings=True)
q = model.encode(query, normalize_embeddings=True)
print(d.shape)
for doc, score in zip(docs, d @ q):
    print(f"{score:.2f}  {doc}")
```

```text
(3, 384)
0.58  How do I reset my password?
0.55  Steps to recover access to your account
0.06  Our office is closed on public holidays
```

The two account sentences score far above the holiday one although they share almost no words with the query. TF-IDF (Chapter 9) would have scored them near zero. With normalised vectors the dot product **is** cosine similarity.

This is the base of **semantic search**: embed the documents once, embed each question and return the nearest. It is also used for clustering, deduplication and classification (train a small model on the embeddings). Chapter 18 builds retrieval on it.

Embedding models differ in size, languages and quality. Always use the **same model** for documents and queries, and re-embed everything if you change it.

## Before transformers

**Recurrent networks** (RNN, LSTM) process a sequence one step at a time, carrying a state. They are compact and still used for some signals, but they train slowly, because steps cannot run in parallel, and they forget long-range context. Transformers look at all positions at once, at a cost that grows with the **square** of the length, which is why long context is expensive.

## Sharp edges

**Forgetting the causal mask**: the model sees the answer and the loss becomes absurdly low, then generation is nonsense.

**Position limit**: an input longer than `BLOCK` fails, so crop it, as `generate` does.

**Mixing embedding models** in one index.

**Comparing unnormalised vectors** with a dot product, which favours long ones.

**Trusting fluent output.** Fluency and correctness are separate.

## Mental model checklist

- Text becomes subword tokens, tokens become vectors.
- Attention is a weighted look-up over the sequence.
- The causal mask hides the future.
- A block is attention then a feed-forward network, with residuals.
- An LLM predicts the next token; instructions come from post-training and context.
- Sentence embeddings turn meaning into geometry.

## Key takeaways

- Tokens are the unit of length and cost.
- Embeddings are learned lookup tables.
- Query, key, value and softmax make attention.
- A working language model is under 100 lines.
- Cosine similarity of sentence embeddings finds related text.

## Review Questions

1. Why not use whole words as tokens?
2. What does byte-pair encoding repeat?
3. What does an embedding layer store?
4. Why does a transformer need position information?
5. What do the query, key and value do?
6. Why divide the scores by `sqrt(d)`?
7. What does the causal mask prevent?
8. What does multi-head attention add?
9. What are the two parts of a transformer block?
10. What is a residual connection?
11. What is the starting loss for a vocabulary of 100 tokens?
12. What does a higher temperature do?
13. What is the difference between pretraining and post-training?
14. What is a context window?
15. Why can a model not know about yesterday's events without help?
16. Why do sentence embeddings beat TF-IDF for paraphrases?
17. Why normalise embeddings?
18. What must be done after changing the embedding model?
19. How does an RNN differ from a transformer in processing order?
20. How does attention cost grow with sequence length?
