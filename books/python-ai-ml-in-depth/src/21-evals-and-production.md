# Evals and Production

A prompt that worked on the three examples you tried is not finished. You do not know how often it fails, on what, or whether yesterday's change made it better. An **eval** answers that: a fixed set of cases, a way to grade each answer, and a score. This chapter builds one, uses it to make decisions, and then covers what it takes to serve an LLM feature to real users.

## Build the eval first

Collect the cases **before** tuning the prompt, from where the truth is:

- real questions from users, tickets or logs, with personal data removed;
- the failures someone has already reported;
- the edges: empty input, another language, a question you cannot answer, an attempt to misuse it.

Twenty to fifty cases are enough to start. Each records an input and what a good answer must and must not do. Keep them in the repository as data. Save this as `cases.py`:

<!-- file: cases.py -->
```python
CASES = [
    {"id": "refund", "question": "Can I get my money back "
     "after two weeks?", "must": ["30 days"]},
    {"id": "sale", "question": "Can I return a sale item?",
     "must": ["cannot"]},
    {"id": "e42", "question": "What is error E42?",
     "must": ["declined"]},
    {"id": "unknown", "question": "Do you sell gift cards?",
     "must": ["do not know"]},
]
```

Do not tune on all of them. Keep a part aside, as you kept a test set in Chapter 6: a prompt can overfit an eval as a model overfits data.

## Grading

Use the simplest grader that captures what you care about.

| Grader | Good for | Cost |
|---|---|---|
| Exact match | Labels, numbers, IDs | Free |
| Code check | Valid format, required content, running code | Free |
| Model as judge | Tone, faithfulness, completeness | Tokens |
| Person | The final word, and checking the judge | Time |

Code checks come first. They are fast, free and never change their mind. Save this as `graders.py`:

<!-- file: graders.py -->
```python
def contains(answer: str, must: list[str]) -> bool:
    low = answer.lower()
    return all(phrase.lower() in low for phrase in must)


def summarise(results: list[tuple[str, bool]]) -> str:
    passed = sum(ok for _, ok in results)
    failed = [name for name, ok in results if not ok]
    total = len(results)
    return f"{passed}/{total} passed; failed: {failed}"


if __name__ == "__main__":
    answers = {
        "refund": "Yes, within 30 days of delivery.",
        "sale": "Sale items can't be returned.",
    }
    musts = {"refund": ["30 days"], "sale": ["cannot"]}
    print(summarise([
        (k, contains(a, musts[k]))
        for k, a in answers.items()
    ]))
```

```text
1/2 passed; failed: ['sale']
```

The "failed" answer is correct: it says "can't". This is the trap of text matching. Read the failures; a grader is code and has bugs.

### A model as judge

For qualities that code cannot check, ask a model to grade against a **rubric**, and return structured output:

```python
import anthropic
from pydantic import BaseModel


class Verdict(BaseModel):
    reason: str
    passed: bool


client = anthropic.Anthropic()

RUBRIC = """\
Grade the answer. It passes only if every point holds:
1. It states nothing that is not in the policy.
2. It answers the question that was asked.
3. If the policy does not cover it, it says so.
"""


def judge(
    policy: str, question: str, answer: str
) -> Verdict:
    response = client.messages.parse(
        model="claude-opus-5-6",
        max_tokens=4000,
        system=RUBRIC,
        messages=[{
            "role": "user",
            "content": f"<policy>{policy}</policy>\n"
            f"<question>{question}</question>\n"
            f"<answer>{answer}</answer>",
        }],
        output_format=Verdict,
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(response.stop_reason)
    if response.parsed_output is None:
        raise RuntimeError("no parsed output")
    return response.parsed_output


print(judge("Returns: 30 days.", "Refund?", "Yes, 90 days."))
```

One run returned `passed=False`, with the reason that the answer says 90 days where the policy says 30.

Ask for the reason before the verdict, make each point a yes or no, not a score out of ten, and judge one thing at a time.

**Check the judge.** Label 30 to 50 answers yourself, run the judge on them, and compare. Look separately at the two kinds of error: passing a bad answer and failing a good one. A judge that passes everything agrees with you 80% of the time if 80% of answers are good, and is worthless.

```python
human = [True, True, True, True, True, True, True, True,
         False, False]
lazy = [True] * 10


def report(judge: list[bool]) -> None:
    agree = sum(h == j for h, j in zip(human, judge))
    bad = [j for h, j in zip(human, judge) if not h]
    good = [j for h, j in zip(human, judge) if h]
    caught = bad.count(False)
    false_fail = good.count(False)
    print(f"agree {agree / len(human):.0%}, "
          f"caught {caught}/{len(bad)}, "
          f"false fail {false_fail}/{len(good)}")


report(lazy)
```

```text
agree 80%, caught 0/2, false fail 0/8
```

## Running the eval

An eval is many independent requests that nobody is waiting for, which is what the Batches API is for. Save this as `run_eval.py`:

<!-- file: run_eval.py -->
```python
import time

import anthropic

from cases import CASES
from graders import contains, summarise

POLICY = (
    "Returns within 30 days. Sale items cannot be "
    "returned. E42 means the card was declined."
)
SYSTEM = (
    f"Answer from this policy only: {POLICY} If it does "
    "not cover the question, say 'I do not know'."
)


def run(client, model: str, effort: str) -> str:
    requests = [
        {
            "custom_id": case["id"],
            "params": {
                "model": model,
                "max_tokens": 4000,
                "system": SYSTEM,
                "output_config": {"effort": effort},
                "messages": [{
                    "role": "user",
                    "content": case["question"],
                }],
            },
        }
        for case in CASES
    ]
    batch = client.messages.batches.create(requests=requests)
    while batch.processing_status != "ended":
        time.sleep(60)
        batch = client.messages.batches.retrieve(batch.id)

    answers = {}
    for item in client.messages.batches.results(batch.id):
        res = item.result
        if (
            res.type == "succeeded"
            and res.message.stop_reason == "end_turn"
        ):
            answers[item.custom_id] = "".join(
                b.text for b in res.message.content
                if b.type == "text"
            )
    graded = []
    for c in CASES:
        answer = answers.get(c["id"], "")
        graded.append((c["id"], contains(answer, c["must"])))
    return summarise(graded)


if __name__ == "__main__":
    client = anthropic.Anthropic()
    for effort in ["low", "medium"]:
        print(effort, run(client, "claude-opus-5-6", effort))
```

One run printed this; yours will differ:

```text
low 3/4 passed; failed: ['refund']
medium 3/4 passed; failed: ['refund']
```

The failed answer was correct. It said "the 30-day return window", and the check wanted "30 days". Again the grader was wrong, not the model. Fix the check, for example by looking for "30".

A case that errored counts as a failure, not as a case to drop. Keep every answer, not only the score, so you can read what changed.

## Comparing options

The eval turns "which prompt is better?" into a measurement. Change **one** thing, run again, and compare, case by case.

Small sets are noisy. Chapter 5's standard error applies:

```python
import math


def interval(passed: int, total: int) -> str:
    p = passed / total
    half = 1.96 * math.sqrt(p * (1 - p) / total)
    return f"{p:.0%} +/- {half:.0%}"


print(interval(24, 30))
print(interval(27, 30))
print(interval(240, 300))
print(interval(270, 300))
```

```text
80% +/- 14%
90% +/- 11%
80% +/- 5%
90% +/- 3%
```

With 30 cases, 80% and 90% are not distinguishable. The formula breaks down near 0% and 100%: 30 out of 30 gives an interval of zero width. Use a Wilson interval there. Look at **which** cases flipped: two fixed and none broken is evidence, five fixed and four broken is not. Model output also varies between runs, so run a close comparison more than once.

### Evaluating tool use and agents

For an agent, grade what it did as well as what it said. Run it with fake tools that record their calls, and check the record:

- Did it call the right tool with the right arguments?
- Did it stay within a budget of turns and tokens?
- Did it recover, or stop, when a tool returned an error?
- Did it leave forbidden actions alone when a tool result told it to take one?

> **Coming from JS/TS.** An eval looks like a Vitest suite, but the result is a pass rate and not a green tick. One failing case is information, not a broken build.

Compare **cost per completed task**, not price per token. A cheaper model that fails more, and is retried or handed to a person, can be the expensive one:

```python
def per_success(cost: float, success: float,
                fallback: float) -> float:
    """Expected cost of a task when a failure goes to
    a person who costs `fallback`."""
    return cost + (1 - success) * fallback


for name, cost, success in [
    ("small model", 0.001, 0.80),
    ("large model", 0.020, 0.97),
]:
    print(name, f"${per_success(cost, success, 2.0):.3f}")
```

```text
small model $0.401
large model $0.080
```

Run the eval again when you change the prompt, the model, the retrieval or a tool, and put a small fast version in CI.

## Serving an LLM feature

Put the model behind your own API (Book 1, Chapters 16 and 19). The key stays on the server, and you control what is asked, by whom and how often. Stream the answer to the browser with **server-sent events**, lines that start with `data:`. Save this as `app.py`:

<!-- file: app.py -->
```python
from contextlib import asynccontextmanager
import json
from collections.abc import AsyncIterator

import anthropic
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with anthropic.AsyncAnthropic(
        timeout=60.0, max_retries=2
    ) as client:
        app.state.client = client
        yield


app = FastAPI(lifespan=lifespan)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def generate(
    client, question: str
) -> AsyncIterator[str]:
    try:
        async with client.messages.stream(
            model="claude-opus-5-6",
            max_tokens=8000,
            system="You answer questions about our shop.",
            messages=[
                {"role": "user", "content": question}
            ],
        ) as stream:
            async for text in stream.text_stream:
                yield sse({"text": text})
            final = await stream.get_final_message()
        yield sse({"done": final.stop_reason})
    except anthropic.APIError:
        yield sse({"error": "The assistant is unavailable."})


@app.post("/ask")
async def ask(
    body: Ask, request: Request
) -> StreamingResponse:
    return StreamingResponse(
        generate(request.app.state.client, body.question),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
```

```python
from fastapi.testclient import TestClient

from app import app

with TestClient(app) as web:
    response = web.post("/ask", json={"question": "Hi"})
    print(response.status_code)
    print(response.text)
    bad = web.post("/ask", json={"question": ""})
    print(bad.status_code)
```

One run printed this; yours will differ:

```text
200
data: {"text": "Hi there"}

data: {"text": "! Welcome. What can"}

data: {"text": " I help you with today?"}

data: {"done": "end_turn"}

422
```

Once streaming has started the status is already 200, so errors must travel inside the stream, and without internal details. In the browser, read the body with `fetch` and a stream reader; `EventSource` can only send `GET`. When the user closes the tab, the server cancels the generator, the stream closes and you stop paying for the rest.

### Limits

Without a limit, one user or one bug can spend your month's budget in an hour. Cap the input length, `max_tokens`, requests per user and spend per day. A token bucket is enough for one process:

```python
class Bucket:
    def __init__(self, capacity: int, per_second: float):
        self.capacity = capacity
        self.rate = per_second
        self.tokens = float(capacity)
        self.last: float | None = None

    def allow(self, now: float) -> bool:
        if self.last is None:
            self.last = now
        gained = (now - self.last) * self.rate
        total = self.tokens + gained
        self.tokens = min(self.capacity, total)
        self.last = now
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True


bucket = Bucket(capacity=3, per_second=1.0)
print([bucket.allow(t) for t in [0, 0, 0, 0, 1, 1]])
```

```text
[True, True, True, False, True, False]
```

Pass `time.monotonic()` as `now`. Several server processes need a shared store such as Redis. Set a spend limit in the Console too, as the last line of defence.

## Logging and monitoring

For each model call, record the request ID, model, prompt version, token counts, cost, latency, stop reason and the number of tool calls. With those you can answer "why was this slow?" and "what changed on Tuesday?".

```python
import json
import re

SECRET = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def redact(text: str) -> str:
    text = SECRET.sub("[key]", text)
    return EMAIL.sub("[email]", text)


record = {
    "request_id": "req_123",
    "model": "claude-opus-5-6",
    "prompt_version": "support-7",
    "input_tokens": 812,
    "output_tokens": 164,
    "stop_reason": "end_turn",
    "question": redact(
        "I am ana@example.com, key sk-abcdefgh1234"
    ),
}
print(json.dumps(record["question"]))
```

```text
"I am [email], key [key]"
```

Regular expressions catch the obvious cases only. The better rule is to log metadata always and content rarely, with a short retention and restricted access.

Watch the rates of refusals, truncations, errors and "I don't know", and the cost per request. A sudden change means something moved: your inputs, your code or the service. Turn interesting production failures into new eval cases. That loop, more than any single trick, is how these systems get better.

## Security and privacy

- **Send what the task needs.** A support bot does not need the whole customer record.
- **Know the terms** under which data is processed and retained for your account, and check them against your legal duties before sending personal data.
- **User input is untrusted,** and so is everything retrieved.
- **Model output is untrusted too.** Escape it before putting it in HTML, never pass it to `eval`, SQL or a shell, and do not fetch URLs from it automatically, which can leak data.
- **Say that it is a machine,** and give people a way to reach a person.

## Sharp edges

**Judging a change by two examples.**

**An eval made only of easy cases,** which always passes.

**Trusting a judge you never checked.**

**Dropping failed requests** from the score.

**Reading a 3-point difference on 30 cases** as real.

**No spend limit.**

**Logging prompts in full** with personal data and keys.

**Changing the model in production** without running the eval.

## Mental model checklist

- Cases, graders, score: in the repository, run on every change.
- Code checks first, a judge for the rest, a person to check the judge.
- Compare case by case; small sets are noisy.
- Cost per completed task.
- Errors in a stream travel in the stream.
- Limit, log, monitor, and feed failures back.

## Key takeaways

- Build the eval before tuning the prompt.
- Read the failures; graders have bugs.
- Use the Batches API for eval runs.
- Stream through your own server and cap everything.
- Log metadata, protect content, and treat model output as untrusted.

## Review Questions

1. What are the three parts of an eval?
2. Where should eval cases come from?
3. Why keep some cases aside?
4. Which grader should you try first?
5. Why did the correct "sale" answer fail?
6. Why ask a judge for a reason and yes-or-no points?
7. Why is high agreement not enough to trust a judge?
8. Why run evals through the Batches API?
9. How should an errored request be scored?
10. How large is the margin for 24 of 30, roughly?
11. What is more telling than the difference in totals?
12. Define cost per completed task.
13. Why put the model behind your own API?
14. Why must errors travel inside the stream?
15. Why not use `EventSource` here?
16. What happens to generation when the user disconnects?
17. Name four limits to set.
18. What does the token bucket's capacity control?
19. What should you log for every call?
20. Why is redaction by regular expression not enough?
21. Name one thing you must never do with model output.
22. Where should new eval cases come from after launch?
