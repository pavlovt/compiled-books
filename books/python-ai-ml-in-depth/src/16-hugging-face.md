# Hugging Face

**Hugging Face** is where most open models and datasets live, and `transformers` and `datasets` are the libraries that load them. This chapter shows how to use a ready-made model in three lines, how to take it apart, how to fine-tune one on a 12 GB GPU, and how to decide whether you should fine-tune at all.

## The Hub

The **Hub** is a collection of git repositories of models, datasets and demo apps. A model is named `owner/name`, such as `distilbert/distilbert-base-uncased`. Downloads are cached in `~/.cache/huggingface`, so a model is fetched once.

Before you use a model, read its **model card**:

- **Licence.** Some allow commercial use, some forbid it, some add conditions. "Open weights" is not one thing.
- **What it was trained for and on**, and in which languages.
- **Reported metrics** and known limitations.
- **Size**, which decides whether it fits your GPU.

Pin what you deploy. A repository can change, so pass `revision=` with a commit hash. Prefer models that ship **`safetensors`** files, which hold only numbers; older `pytorch_model.bin` files are pickles that can run code. Never set `trust_remote_code=True` for a repository you have not read: it executes the author's Python on your machine.

## Pipelines

A **pipeline** bundles the tokenizer, the model and the post-processing:

<!-- approx -->
```python
import torch
from transformers import pipeline

clf = pipeline(
    "text-classification",
    model="distilbert/"
    "distilbert-base-uncased-finetuned-sst-2-english",
    device=0 if torch.cuda.is_available() else -1,
)
for r in clf(["A wonderful film.", "I want my money back."]):
    print(r["label"], round(r["score"], 3))
```

```text
POSITIVE 1.0
NEGATIVE 0.999
```

`device=0` uses the first GPU (`-1` runs on CPU). Other tasks include `token-classification` (finding names), `question-answering`, `fill-mask`, `automatic-speech-recognition` and `image-classification`. Pass a list and `batch_size` to process many inputs efficiently.

> **Coming from JS/TS.** The Hugging Face Hub is the npm of models and datasets, without a lock file: `from_pretrained` fetches the latest version unless you pin a commit with `revision=`.

<!-- approx -->
```python
from transformers import pipeline

fill = pipeline(
    "fill-mask", model="distilbert/distilbert-base-uncased"
)
for r in fill("The capital of France is [MASK].")[:3]:
    print(r["token_str"], round(r["score"], 3))
```

```text
marseille 0.143
nantes 0.09
toulouse 0.088
```

Paris is not among the three guesses. A small model completes a sentence plausibly, not reliably.

## Tokenizers and models directly

Under the pipeline are two objects. The **tokenizer** turns text into ids; the **model** turns ids into outputs.

<!-- approx -->
```python
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(
    "distilbert/distilbert-base-uncased"
)
enc = tok("Transformers are everywhere.")
print(enc["input_ids"])
print(tok.convert_ids_to_tokens(enc["input_ids"]))

batch = tok(
    ["short", "a somewhat longer sentence here"],
    padding=True, truncation=True, max_length=16,
    return_tensors="pt",
)
print(batch["input_ids"].shape)
print(batch["attention_mask"][0])
```

```text
[101, 19081, 2024, 7249, 1012, 102]
['[CLS]', 'transformers', 'are', 'everywhere', '.', '[SEP]']
torch.Size([2, 7])
tensor([1, 1, 1, 0, 0, 0, 0])
```

`[CLS]` and `[SEP]` are special tokens added by this model. **Padding** makes the sequences in a batch equally long, and the **attention mask** tells the model to ignore the padding.

The `Auto` classes pick the right architecture from the repository:

<!-- approx -->
```python
import torch
from transformers import (
    AutoModelForSequenceClassification, AutoTokenizer
)

name = ("distilbert/"
        "distilbert-base-uncased-finetuned-sst-2-english")
tok = AutoTokenizer.from_pretrained(name)
model = AutoModelForSequenceClassification.from_pretrained(
    name
).eval()

batch = tok(["not bad at all"], return_tensors="pt")
with torch.inference_mode():
    logits = model(**batch).logits
probs = logits.softmax(-1)[0]
print(model.config.id2label)
print([round(p, 3) for p in probs.tolist()])
```

```text
{0: 'NEGATIVE', 1: 'POSITIVE'}
[0.001, 0.999]
```

The same pattern with `AutoModel` returns the hidden states, and `AutoModelForCausalLM` a text generator.

## Datasets

`datasets` downloads and processes data with a memory-mapped, cached format. Save this as `reviews.py`:

<!-- file: reviews.py -->
```python
from datasets import load_dataset

ds = load_dataset(
    "cornell-movie-review-data/rotten_tomatoes"
)
```

<!-- approx -->
```python
from reviews import ds

print(ds)
print(ds["train"][0])
print(ds["train"].features["label"])
```

```text
DatasetDict({
    train: Dataset({
        features: ['text', 'label'],
        num_rows: 8530
    })
    validation: Dataset({
        features: ['text', 'label'],
        num_rows: 1066
    })
    test: Dataset({
        features: ['text', 'label'],
        num_rows: 1066
    })
})
{'text': 'the rock is destined to be the 21st century\'s
    new " conan " and that he\'s going to make a ...',
 'label': 1}
ClassLabel(names=['neg', 'pos'])
```

`map` applies a function to every example (in batches, and cached), and `filter`, `select` and `shuffle` work as you would expect:

<!-- approx -->
```python
from reviews import ds

small = ds["train"].shuffle(seed=0).select(range(1000))
lengths = small.map(
    lambda b: {"words": [len(t.split()) for t in b["text"]]},
    batched=True,
)
print(len(small), round(sum(lengths["words"]) / 1000, 1))
print(small.filter(lambda r: r["label"] == 1).num_rows)
```

```text
1000 21.0
487
```

For huge data, `load_dataset(..., streaming=True)` gives an iterator that downloads as it goes.

## Fine-tuning a classifier

We fine-tune DistilBERT, a small encoder, to classify movie reviews. The `Trainer` provides the training loop with evaluation, mixed precision, checkpoints and logging; `accelerate` underneath handles devices. Save this as `finetune.py`:

<!-- file: finetune.py -->
```python
import numpy as np
import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
    set_seed,
)

from reviews import ds

set_seed(0)
NAME = "distilbert/distilbert-base-uncased"
tok = AutoTokenizer.from_pretrained(NAME)

def encode(batch):
    return tok(batch["text"], truncation=True)

data = ds.map(encode, batched=True)
gpu = torch.cuda.is_available()
if not gpu:  # a smaller run on a CPU
    small = data["train"].shuffle(seed=0)
    data["train"] = small.select(range(800))

id2label = {0: "neg", 1: "pos"}
label2id = {"neg": 0, "pos": 1}
model = AutoModelForSequenceClassification.from_pretrained(
    NAME, num_labels=2,
    id2label=id2label, label2id=label2id,
)

def metrics(pred):
    guess = np.argmax(pred.predictions, axis=1)
    return {"accuracy": (guess == pred.label_ids).mean()}

args = TrainingArguments(
    output_dir="out-clf",
    num_train_epochs=2,
    per_device_train_batch_size=32,
    per_device_eval_batch_size=64,
    learning_rate=2e-5,
    weight_decay=0.01,
    eval_strategy="epoch",
    save_strategy="no",
    logging_strategy="no",
    bf16=torch.cuda.is_bf16_supported(),
    report_to="none",
)
trainer = Trainer(
    model=model,
    args=args,
    train_dataset=data["train"],
    eval_dataset=data["validation"],
    processing_class=tok,
    data_collator=DataCollatorWithPadding(tok),
    compute_metrics=metrics,
)
trainer.train()
test = trainer.evaluate(data["test"])
print(f"test accuracy: {test['eval_accuracy']:.3f}")
```

<!-- approx -->
```python
import time

start = time.perf_counter()
import finetune  # noqa: F401

print(f"{time.perf_counter() - start:.0f} seconds")
```

Besides the progress and evaluation lines that the Trainer prints, on the RTX 3060 this ends with, roughly:

```text
test accuracy: 0.842
57 seconds
```

Things to note:

- the **validation** set is for choosing epochs and settings; the test set is used once;
- the learning rate is small, as for any fine-tuning;
- `DataCollatorWithPadding` pads each batch only to its own longest text, which saves time;
- the classification head starts random, which is why a warning mentions newly initialised weights.

### Memory on a 12 GB card

If you run out of memory, in order: smaller batch size; shorter `max_length`; `bf16=True`; `gradient_accumulation_steps` to make a large effective batch from small ones; `gradient_checkpointing=True`, which recomputes values instead of storing them.

## LoRA

A large model has too many parameters to fine-tune on one consumer GPU. **LoRA** (low-rank adaptation) freezes them all and adds two small matrices beside some layers. Only those are trained, here about 1% of the total, and the result is a small file of adapters that sits on top of the unchanged base model. The `peft` library does this. Save this as `lora.py`:

<!-- file: lora.py -->
```python
import torch
from peft import LoraConfig, TaskType, get_peft_model
from transformers import AutoModelForSequenceClassification

torch.manual_seed(0)
base = AutoModelForSequenceClassification.from_pretrained(
    "distilbert/distilbert-base-uncased", num_labels=2
)
config = LoraConfig(
    task_type=TaskType.SEQ_CLS,
    r=8,
    lora_alpha=16,
    lora_dropout=0.1,
    target_modules=["q_lin", "v_lin"],
)
model = get_peft_model(base, config)
model.print_trainable_parameters()
```

<!-- approx -->
```python
import lora  # noqa: F401
```

```text
trainable params: 739,586 || all params: 67,694,596
    || trainable%: 1.0925
```

`r` is the rank of the added matrices, and `target_modules` names the layers to adapt, which depend on the architecture (`q_lin` and `v_lin` are DistilBERT's query and value projections). The model trains with the same `Trainer`. `model.save_pretrained("adapters")` writes a small directory (`adapter_model.safetensors` and `adapter_config.json`) holding only the adapter and the new head; reload it later with `PeftModel.from_pretrained(base, "adapters")` (or fold it back into the base weights with `merge_and_unload()`). **QLoRA** also loads the base model in 4 bits, so that models of several billion parameters can be adapted on a 12 GB card.

## Fine-tune or call an API?

| Situation | Better choice |
|---|---|
| fixed labels, millions of items, low latency | fine-tuned small model |
| data must not leave your machines | local model |
| little or no labelled data | LLM API with a good prompt |
| task changes often | LLM API |
| needs reasoning, long documents, tools | LLM API |
| very high volume of a simple task | fine-tuned small model |

Work through it in order: write a prompt and measure it on an eval set (Chapter 20); if it is good enough, stop. If it is too costly or slow at your volume, use its outputs, checked by people, as training data for a small model. Fine-tuning is a **maintenance commitment**: data collection, retraining, hosting and monitoring. It is worth it when the volume or privacy demands it, rarely for a better result alone.

## Saving and serving

<!-- norun -->
```python
model.save_pretrained("my-model")
tokenizer.save_pretrained("my-model")
```

The folder loads with `from_pretrained("my-model")`. Serve it from FastAPI exactly as in Chapter 10: load once, in the lifespan; batch; run the prediction in a thread; record the model version. For serving large language models, use a dedicated server such as vLLM or llama.cpp rather than writing your own.

## Sharp edges

**Licence** surprises when a prototype becomes a product.

**`trust_remote_code=True`** and pickle weights from strangers.

**Unpinned revisions**, so the model changes under you.

**Tokenizer and model from different checkpoints**, which gives nonsense without an error.

**Padding without a mask**, which lets padding influence the result.

## Mental model checklist

- Card first: licence, size, data.
- Pipeline = tokenizer + model + post-processing.
- `Auto*` classes load by name.
- `datasets` maps, caches and streams.
- Fine-tune with a small rate and a validation set.
- LoRA trains little and saves little.
- Prompt and measure before you train.

## Key takeaways

- The Hub holds models and data; pin revisions and prefer safetensors.
- Pipelines are the quickest start; tokenizer and model give control.
- The `Trainer` covers the usual training loop.
- LoRA makes large models trainable on modest hardware.
- Choosing an API or a local model is a question of volume, privacy and maintenance.

## Review Questions

1. What should you check on a model card first?
2. Why pin a `revision`?
3. Why prefer `safetensors`?
4. What does `trust_remote_code=True` do?
5. What three things does a pipeline combine?
6. What does the attention mask mark?
7. What do the `Auto` classes do?
8. How do you get hidden states instead of class scores?
9. What does `map(..., batched=True)` pass to your function?
10. When is `streaming=True` useful?
11. Why does a fine-tuned head start random?
12. What does `DataCollatorWithPadding` save?
13. Name three remedies for running out of GPU memory.
14. What does LoRA train?
15. What does `save_pretrained` write for a LoRA model?
16. What does `r` set?
17. When would a local model beat an API?
18. What should you try before fine-tuning?
19. What happens with a tokenizer from another checkpoint?
20. Which tool would you use to serve a large language model?
