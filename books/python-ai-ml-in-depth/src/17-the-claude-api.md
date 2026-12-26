# The Claude API

Part III built models. Part IV uses one that someone else built. **Claude** is Anthropic's family of large language models, and the **Claude API** is how a program talks to it. This chapter covers the whole request and response: messages, models, streaming, thinking, stop reasons, errors, cost, and input that is not text.

The calls in Part IV cost money. Each listing here is small, but a loop that runs one of them ten thousand times is not.

> **About the listings in Part IV.** They were run against the live API in December 2026 with `anthropic` 2.24.0. Where output is shown, it is what one run printed. Model output differs from run to run, so yours will not match word for word.

## Signing in

The API needs a credential. On your own machine, the simplest is a browser sign-in with Anthropic's command-line tool, `ant`:

```sh
ant auth login
```

It signs you in to the Claude Console and saves short-lived tokens. There is no key to copy, leak or rotate. On a server or in CI there is no browser, so set an API key from the Console in the environment variable `ANTHROPIC_API_KEY`, using the platform's secret store.

Never write a key in the source code, a notebook or a committed `.env` file.

```sh
uv add anthropic
```

The client finds the credential by itself:

```python
import anthropic

client = anthropic.Anthropic()

response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=1024,
    output_config={"effort": "low"},
    messages=[
        {"role": "user", "content": "Three uses of a heap?"}
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)
print(response.stop_reason, response.usage.output_tokens)
```

Three arguments are required: the `model`, the `messages`, and `max_tokens`, the most tokens the reply may use.

> **Coming from JS/TS.** `response.content` is a list of typed blocks, not a string. TypeScript users narrow on `block.type` for the same reason: a reply can hold thinking, text and tool calls in one list. `response.content[0].text` breaks the first time the first block is not text.

## Messages and roles

A conversation is a list of messages. Each has a `role`, `user` or `assistant`, and `content`, which is a string or a list of blocks.

The **system prompt** is separate. It holds what stays true for the whole conversation: who the model is working for, the rules, the format, the background facts.

The API is **stateless**. The server remembers nothing between requests, so to continue a conversation you send all of it again:

```python
import anthropic

client = anthropic.Anthropic()
SYSTEM = "You tutor a JavaScript developer learning Python."
history: list[anthropic.types.MessageParam] = []


def ask(text: str) -> str:
    candidate = [
        *history,
        {"role": "user", "content": text},
    ]
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=2000,
        system=SYSTEM,
        messages=candidate,
    )
    history.append({"role": "user", "content": text})
    history.append(
        {"role": "assistant", "content": response.content}
    )
    return "".join(
        b.text for b in response.content if b.type == "text"
    )


print(ask("What is a generator?"))
print(ask("Show me the JS equivalent."))
```

The second question only makes sense because the first exchange is sent with it. Two rules follow.

- **Append `response.content`, not only the text.** A reply may hold thinking blocks that must come back unchanged.
- **Do not edit earlier turns.** Recent models reject a history whose thinking no longer matches what came before it, and any edit also throws away the prompt cache. Add to the end; do not rewrite.

A long conversation costs more on every turn, because you pay for the whole history each time. Caching, later in this chapter, cuts that price.

## Models

The models available in December 2026:

| Model | ID | Input / output, $ per million tokens |
|---|---|---|
| Claude Fable 5.2 | `claude-fable-5-2` | 8 / 40 |
| Claude Opus 5.6 | `claude-opus-5-6` | 4 / 20 |
| Claude Sonnet 5.6 | `claude-sonnet-5-6` | 2 / 10 |
| Claude Haiku 5.5 | `claude-haiku-5-5` | from 0.10 / 0.50 |

All four accept text and images and take up to one million tokens of input. Opus 5.6 and Fable 5.2 require that Anthropic may retain data for 30 days, unless your organisation has been approved otherwise; check this before sending personal data. **Fable** is the most capable and the most expensive. **Opus** is the sensible default for hard work and is what this book uses. **Sonnet** is faster and half the price of Opus. **Haiku** is very cheap and fast, for classification, extraction and other high-volume jobs; its price rises for prompts over 100,000 tokens.

This table will be out of date before the book is old. Ask the API instead:

```python
import anthropic

client = anthropic.Anthropic()

for model in client.models.list():
    print(model.id, model.max_input_tokens, model.max_tokens)
```

Put the model ID in configuration, not scattered through the code, and change it only after your evals (Chapter 20) say the new one is as good on your task.

## Streaming

A long reply can take a minute or more. **Streaming** delivers it as it is produced, so the user sees words at once and no idle connection times out:

```python
import anthropic

client = anthropic.Anthropic()

with client.messages.stream(
    model="claude-opus-5-6",
    max_tokens=16000,
    messages=[
        {"role": "user", "content": "Explain the GIL."}
    ],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
    message = stream.get_final_message()

print("\n", message.usage.output_tokens, message.stop_reason)
```

`text_stream` yields pieces of text. `get_final_message()` returns the same `Message` object that `create` would have returned, so the rest of your code does not care which you used. Use streaming for anything with a long input or a large `max_tokens`. The SDK refuses a non-streaming request that it expects to take too long.

## Thinking and effort

Recent Claude models **think** before they answer: they generate reasoning that helps on hard problems. This is **adaptive thinking**: the model decides how much each request needs. On Opus 5.6 and Sonnet 5.6 it is always on.

You control the depth with **effort**, from `low` through `medium`, `high` and `xhigh` to `max`:

```python
import anthropic

client = anthropic.Anthropic()
QUESTION = (
    "A list has 10 million numbers. How would you find the "
    "median without sorting it all? Answer in 3 sentences."
)

for effort in ["low", "high"]:
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=8000,
        thinking={
            "type": "adaptive",
            "display": "summarized",
        },
        output_config={"effort": effort},
        messages=[{"role": "user", "content": QUESTION}],
    )
    kinds = [b.type for b in response.content]
    print(effort, kinds, response.usage.output_tokens)
```

One run printed this; yours will differ:

```text
low ['text'] 183
high ['text'] 206
```

Neither reply holds a thinking block: the question was easy enough to answer directly, and higher effort only made the answer a little longer. A harder question returns `thinking` blocks before the text.

Facts that catch people:

- The default effort on Opus 5.6 is `medium`.
- **Thinking is billed as output**, and it counts against `max_tokens`. A tiny `max_tokens` can be used up by thinking, leaving no answer.
- By default the thinking blocks come back with empty text. `"display": "summarized"` asks for a readable summary. You never get the raw reasoning.
- Higher effort means more tokens and more time. Try `low` first for simple routes and raise it only where your evals improve.

Older tutorials set `thinking={"type": "enabled", "budget_tokens": N}` and `temperature=0`. Current models reject `budget_tokens`, and reject `temperature`, `top_p` and `top_k` too; recent versions of the Python SDK no longer even accept the last three as arguments. Effort replaces the budget, and the prompt replaces the sampling knobs. They also start the reply for the model by ending the messages with a half-written `assistant` turn (**prefill**). That is rejected as well; Chapter 17 shows what to use.

## Stop reasons

`stop_reason` says why the reply ended. Check it before you use the reply.

| Value | Meaning | What to do |
|---|---|---|
| `end_turn` | The model finished | Use the reply |
| `max_tokens` | Cut off at your limit | Raise it, or stream |
| `stop_sequence` | Hit one of your stop strings | Use the reply |
| `tool_use` | It wants a tool run | Chapter 17 |
| `pause_turn` | A long server-side turn paused | Send it back to continue |
| `refusal` | Declined for safety | Do not use the content |
| `model_context_window_exceeded` | Input plus output filled the window | Shorten the input |

A truncated reply looks like an ordinary one, so code that ignores `stop_reason` stores half a JSON document without noticing.

```python
import anthropic


class Unusable(RuntimeError):
    pass


def text_of(response: anthropic.types.Message) -> str:
    if response.stop_reason == "refusal":
        details = response.stop_details
        category = details.category if details else None
        raise Unusable(f"refused: {category}")
    if response.stop_reason != "end_turn":
        raise Unusable(f"stopped: {response.stop_reason}")
    return "".join(
        b.text for b in response.content if b.type == "text"
    )


client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=2000,
    messages=[{"role": "user", "content": "What is PEP 8?"}],
)
print(text_of(response))
```

### Refusals and fallbacks

Safety classifiers can decline a request, sometimes wrongly, in areas such as security or biology. It is a normal HTTP 200 with `stop_reason == "refusal"`. You can ask the API to retry a declined request on another model within the same call:

```python
import anthropic

client = anthropic.Anthropic()

response = client.beta.messages.create(
    model="claude-opus-5-6",
    max_tokens=2000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",
    messages=[
        {"role": "user", "content": "How do I harden SSH?"}
    ],
)
print(response.model, response.stop_reason)
```

`response.model` tells you which model answered. The `beta` namespace and the `betas` list turn on features that can still change; check the documentation for the current header value. Keep the refusal check even with fallbacks, because the whole chain can decline.

## Errors, retries and timeouts

The SDK raises typed exceptions and already retries what is worth retrying, twice by default, with backoff. Do not wrap it in your own retry loop.

| Exception | Status | Retried |
|---|---|---|
| `BadRequestError` | 400 | No: fix the request |
| `AuthenticationError` | 401 | No |
| `PermissionDeniedError` | 403 | No |
| `NotFoundError` | 404 | No: often a wrong model ID |
| `RateLimitError` | 429 | Yes |
| `InternalServerError` | 500 and above | Yes |
| `APIConnectionError` | No reply | Yes |

Catch the specific ones first:

```python
import anthropic

client = anthropic.Anthropic(timeout=30.0, max_retries=3)

try:
    client.messages.create(
        model="claude-opus-5-6",
        max_tokens=100,
        thinking={"type": "enabled", "budget_tokens": 50},
        messages=[{"role": "user", "content": "Hi"}],
    )
except anthropic.BadRequestError as e:
    print("fix the request:", e.status_code)
except anthropic.RateLimitError:
    print("slow down")
except anthropic.APIStatusError as e:
    print("server said", e.status_code)
except anthropic.APIConnectionError:
    print("could not reach the API")
```

This one fails on purpose: a thinking budget is not accepted, so the request is a 400.

The default timeout is ten minutes, and a timed-out request is retried, so the worst case is several times the timeout. Set both numbers to fit the caller: a web request cannot wait ten minutes. `client.with_options(timeout=5.0)` changes them for one call. Every response also has `_request_id`; log it, because support will ask.

The SDK is built on `httpx2`, so custom transports and timeout objects must come from `httpx2`, not `httpx`.

## Async

For many requests at once, use `AsyncAnthropic` with the asyncio tools of Book 1, Chapter 14:

```python
import asyncio

import anthropic


async def label(client, limit, text: str) -> str:
    async with limit:
        response = await client.messages.create(
            model="claude-haiku-5-5",
            max_tokens=500,
            output_config={"effort": "low"},
            system="Reply with one word: bug or feature.",
            messages=[{"role": "user", "content": text}],
        )
    return "".join(
        b.text for b in response.content if b.type == "text"
    )


async def main() -> None:
    tickets = ["It crashes on save", "Please add dark mode"]
    limit = asyncio.Semaphore(5)
    async with anthropic.AsyncAnthropic() as client:
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(label(client, limit, t))
                for t in tickets
            ]
    for ticket, task in zip(tickets, tasks):
        print(ticket, "->", task.result())


asyncio.run(main())
```

One run printed this; yours will differ:

```text
It crashes on save -> Bug
Please add dark mode -> Feature
```

The semaphore keeps you under the **rate limit**, which counts requests and tokens per minute for your organisation. Firing a thousand requests at once earns a thousand 429 errors.

## Tokens and cost

A model reads and writes **tokens**, pieces of words (Chapter 14). English runs at roughly three quarters of a word per token; code and other languages differ. `count_tokens` gives the real number before you send, and it is free:

```python
import anthropic

client = anthropic.Anthropic()

count = client.messages.count_tokens(
    model="claude-opus-5-6",
    system="You are a code reviewer.",
    messages=[
        {"role": "user", "content": "def f(a=[]): pass"}
    ],
)
print(count.input_tokens)
```

One run printed this; yours will differ:

```text
28
```

Do not use another vendor's tokenizer to estimate; the counts differ. Every response reports what it used in `usage`. Turn that into money and keep a log:

```python
PRICE = {  # dollars per million tokens: input, output
    "claude-opus-5-6": (4.00, 20.00),
    "claude-sonnet-5-6": (2.00, 10.00),
}


def cost(model: str, inp: int, out: int,
         written: int = 0, read: int = 0) -> float:
    p_in, p_out = PRICE[model]
    total = inp * p_in + out * p_out
    total += written * p_in * 1.25  # 5-minute cache write
    total += read * p_in * 0.05     # cache read
    return total / 1_000_000


one = cost("claude-opus-5-6", inp=3000, out=800)
print(f"one call       ${one:.4f}")
print(f"100,000 calls  ${one * 100_000:,.0f}")
print(f"output share   {800 * 20 / 1e6 / one:.0%}")
```

```text
one call       $0.0280
100,000 calls  $2,800
output share   57%
```

Output costs five times as much as input, so a request for a short answer is a real saving. The three usual ways to pay less are a smaller model, lower effort, and the two features below.

### Prompt caching

If many requests start with the same long text, the API can **cache** it. Reading a cached token on Opus 5.6 costs 5% of the input price; writing it costs 25% more than normal. Mark the end of the stable part:

```python
import anthropic

client = anthropic.Anthropic()
HANDBOOK = "Rule: functions have type hints.\n" * 400

for question in ["Summarise the rules.", "How many?"]:
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=1000,
        system=[{
            "type": "text",
            "text": HANDBOOK,
            "cache_control": {"type": "ephemeral"},
        }],
        messages=[{"role": "user", "content": question}],
    )
    u = response.usage
    print(u.cache_creation_input_tokens,
          u.cache_read_input_tokens, u.input_tokens)
```

One run printed this; yours will differ:

```text
4802 0 14
0 4802 9
```

The first request writes 4,802 tokens to the cache and the second reads them. The cache matches a **prefix**, byte for byte, in the order tools, system, messages. Change one character early and everything after it is new. A date or a request ID in the system prompt is the classic reason for a cache that never hits, so put changing text last. The entry lives five minutes, renewed on each use; `"ttl": "1h"` buys an hour at a higher write price. A prefix below the model's minimum length is silently not cached.

In a chat, `cache_control={"type": "ephemeral"}` as a top-level argument caches up to the last block, so each turn reuses the previous one.

### Batches

Work that can wait, such as labelling a dataset or running an eval, goes to the **Message Batches API** at half price. Most batches finish within an hour; the limit is 24.

```python
import time

import anthropic
from anthropic.types.message_create_params import (
    MessageCreateParamsNonStreaming,
)
from anthropic.types.messages.batch_create_params import (
    Request,
)

client = anthropic.Anthropic()
reviews = {"r1": "Loved it.", "r2": "Broke in a day."}

batch = client.messages.batches.create(requests=[
    Request(
        custom_id=key,
        params=MessageCreateParamsNonStreaming(
            model="claude-opus-5-6",
            max_tokens=500,
            output_config={"effort": "low"},
            messages=[{
                "role": "user",
                "content": f"Positive or negative? {text}",
            }],
        ),
    )
    for key, text in reviews.items()
])

while batch.processing_status != "ended":
    time.sleep(60)
    batch = client.messages.batches.retrieve(batch.id)

for item in client.messages.batches.results(batch.id):
    if item.result.type == "succeeded":
        content = item.result.message.content
        words = [b.text for b in content if b.type == "text"]
        print(item.custom_id, words)
    else:
        print(item.custom_id, item.result.type)
```

One run printed this; yours will differ:

```text
r1 ['Positive.']
r2 ['Negative.']
```

Results come back in any order, so match them by `custom_id`.

## Images, PDFs and citations

Content blocks are how you send things that are not plain text. An image or a PDF goes in as base64 data, a URL, or the ID of an uploaded file. Put the document before the question.

```python
import base64
import io

import anthropic
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(4, 3))
ax.bar(["Q1", "Q2", "Q3"], [12, 30, 21])
buffer = io.BytesIO()
fig.savefig(buffer, format="png")
plt.close(fig)
data = base64.standard_b64encode(buffer.getvalue()).decode()

client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=1000,
    messages=[{
        "role": "user",
        "content": [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": data,
                },
            },
            {"type": "text", "text": "Which is highest?"},
        ],
    }],
)
print("".join(
    b.text for b in response.content if b.type == "text"
))
```

A large image costs a few thousand input tokens, so resize before sending if the detail does not matter. For a PDF, use `"type": "document"` with `"media_type": "application/pdf"`; the model sees both the text and the pages. A request is limited to 32 MB and 600 pages.

### The Files API

When you ask many questions about one file, upload it once and refer to it by ID:

```python
import io

import anthropic
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig = plt.figure()
fig.text(0.1, 0.5, "Invoice 17: total 420 EUR")
buffer = io.BytesIO()
fig.savefig(buffer, format="pdf")
plt.close(fig)

client = anthropic.Anthropic()
uploaded = client.files.upload(
    file=(
        "invoice.pdf",
        buffer.getvalue(),
        "application/pdf",
    )
)
try:
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=1000,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "file",
                        "file_id": uploaded.id,
                    },
                },
                {
                    "type": "text",
                    "text": "What is the total?",
                },
            ],
        }],
    )
    print("".join(
        b.text for b in response.content
        if b.type == "text"
    ))
finally:
    client.files.delete(uploaded.id)
```

The file stays on Anthropic's servers until you delete it with `client.files.delete(uploaded.id)`, so treat it as stored data. The upload does not make the question cheaper: the document's tokens are billed on every request that uses it, unless they are cached.

### Citations

When an answer must be checkable, turn on **citations** for a document. The reply is split into text blocks, and each claim carries the exact passage it rests on:

```python
import anthropic

client = anthropic.Anthropic()
DOC = (
    "Refunds are accepted within 30 days. "
    "Sale items are final. Shipping is not refunded."
)

response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=1000,
    messages=[{
        "role": "user",
        "content": [
            {
                "type": "document",
                "source": {
                    "type": "text",
                    "media_type": "text/plain",
                    "data": DOC,
                },
                "title": "Refund policy",
                "citations": {"enabled": True},
            },
            {"type": "text", "text": "Can I return a sofa?"},
        ],
    }],
)

for block in response.content:
    if block.type == "text":
        print(block.text)
        for c in block.citations or []:
            print("  from:", repr(c.cited_text))
```

One run printed this, in part:

```text
Refunds are accepted within 30 days.
  from: 'Refunds are accepted within 30 days. '
Sale items are final
  from: 'Sale items are final. '
```

The quoted text comes from your document, not from the model's memory, so a citation cannot be invented. It can still be irrelevant to the claim it sits under, and that needs an eval. Citations cannot be combined with structured outputs.

## Sharp edges

**Ignoring `stop_reason`.** Truncated and refused replies pass silently into your data.

**`content[0].text`.** The first block may be thinking.

**A `max_tokens` that only fits the answer.** Thinking shares the budget.

**Old parameters** from tutorials: `temperature`, `budget_tokens`, prefill.

**A timestamp in the system prompt,** so the cache never hits.

**Retrying around the SDK,** which multiplies the attempts.

**An API key in a notebook** that you later commit or share.

**Trusting a price in your code** without checking it against the pricing page.

## Mental model checklist

- A request is a model, a list of messages and a token limit; the server keeps no state.
- A reply is a list of typed blocks plus a reason it stopped.
- Effort sets how much the model works; you pay for what it thinks.
- A cache is a matched prefix: stable first, changing last.
- Anything that can wait goes in a batch at half price.
- `usage` is the truth about cost.

## Key takeaways

- Sign in with `ant auth login` on your machine; use an environment variable on servers.
- Check `stop_reason` before reading a reply.
- Stream long requests; let the SDK retry.
- Choose the model and effort per task, and confirm the choice with evals.
- Count tokens before large jobs, log `usage`, cache what repeats, batch what can wait.
- Images, PDFs and uploaded files are content blocks; citations tie claims to passages.

## Review Questions

1. How does the client find a credential when you pass none?
2. Name the three required arguments of `messages.create`.
3. What type is `response.content`?
4. Why is `response.content[0].text` unsafe?
5. What does it mean that the API is stateless?
6. Why should you append `response.content` to the history, not the text?
7. What is the system prompt for?
8. Which call lists the available models?
9. What does `get_final_message()` return?
10. Why stream a request with a large `max_tokens`?
11. Which parameter controls how much the model thinks?
12. Are thinking tokens billed? Against which limit do they count?
13. Name three parameters from old tutorials that current models reject.
14. What does `stop_reason == "max_tokens"` mean?
15. What is the HTTP status of a refusal?
16. What does `fallbacks` do?
17. Which errors does the SDK retry, and how many times by default?
18. Why can a 30-second timeout take longer than 30 seconds?
19. How do you find the number of input tokens before sending?
20. In the cost example, why is output more than half the cost?
21. In what order is the cached prefix built?
22. Why does a date in the system prompt break caching?
23. When would you use the Batches API, and what does it save?
24. Why match batch results by `custom_id`?
25. Does uploading a file make later questions about it cheaper?
26. What does a citation guarantee, and what does it not?
