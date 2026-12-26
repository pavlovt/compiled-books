# Retrieval-Augmented Generation

A model knows what was in its training data, and nothing about your handbook, your tickets or yesterday's release. **Retrieval-augmented generation**, **RAG**, closes the gap: find the passages that bear on a question, put them in the prompt, and ask the model to answer from them. The idea is small. Making it find the right passage is the work, and this chapter is mostly about that.

## Do you need RAG?

Current models read up to a million tokens. If all your documents fit, and fit cheaply enough, send them all and cache them. No index, no chunking, nothing to miss.

```python
PRICE_IN = 4.00  # Opus 5.6, $ per million tokens
READ = PRICE_IN * 0.05  # cached


def per_question(tokens: int, price: float) -> float:
    return tokens * price / 1_000_000


for docs in [20_000, 200_000, 800_000]:
    plain = per_question(docs, PRICE_IN)
    cached = per_question(docs, READ)
    print(f"{docs:>7}: ${plain:.3f} or ${cached:.3f} cached")
print(f"  5 chunks: ${per_question(3000, PRICE_IN):.3f}")
```

```text
  20000: $0.080 or $0.004 cached
 200000: $0.800 or $0.040 cached
 800000: $3.200 or $0.160 cached
  5 chunks: $0.012
```

Retrieval earns its complexity when the collection is larger than the context, changes often, differs per user (permissions), or is asked about too rarely for a cache to stay warm.

The pipeline has two halves:

- **Indexing**, done ahead: split documents into chunks, turn each into a vector, store it.
- **Answering**, per question: find the best chunks, put them in the prompt, generate.

## Chunking

A **chunk** is the unit you retrieve. Too large, and one vector must describe many topics, and you pay for text you do not need. Too small, and a chunk loses the context that gives it meaning. A few hundred words is a reasonable start.

Split along the document's own structure, headings and paragraphs, not every N characters. Save this as `chunking.py`:

<!-- file: chunking.py -->
```python
def chunks(text: str, limit: int = 40) -> list[str]:
    """Split Markdown into chunks of at most `limit` words,
    keeping the section heading on every chunk."""
    out: list[str] = []
    heading, buffer = "", []

    def flush() -> None:
        if buffer:
            body = " ".join(buffer)
            out.append(
                f"{heading}: {body}" if heading else body
            )
            buffer.clear()

    for block in text.split("\n\n"):
        block = " ".join(block.split())
        if not block:
            continue
        if block.startswith("#"):
            flush()
            heading = block.lstrip("# ")
            continue
        words = len(" ".join(buffer + [block]).split())
        if words > limit:
            flush()
        buffer.append(block)
    flush()
    return out


if __name__ == "__main__":
    doc = """# Returns

Return goods within 30 days.

Sale items are final.

# Shipping

Orders ship in two days."""
    for chunk in chunks(doc):
        print(chunk)
```

```text
Returns: Return goods within 30 days. Sale items are final.
Shipping: Orders ship in two days.
```

The heading travels with its chunk, so "Sale items are final" is still known to be about returns. A single paragraph longer than the limit stays whole here; a real splitter would cut it at sentences, often with a little **overlap** so a fact on a boundary is not lost.

Store with each chunk where it came from: file, heading, date, who may read it. You need that to cite it, update it and filter it.

## Embeddings and search with NumPy

An **embedding** (Chapter 14) maps text to a vector, so that texts with similar meaning are close. The Claude API has no embeddings endpoint. Use a local model from sentence-transformers, which is free and keeps the documents on your machine.

Here is a small knowledge base that the rest of the chapter uses. Save it as `kb.py`:

<!-- file: kb.py -->
```python
DOCS = {
    "returns": "Goods can be sent back within 30 days of "
    "delivery for a full refund.",
    "sale": "Items bought in a sale cannot be refunded.",
    "shipping": "Orders leave our warehouse within two "
    "working days.",
    "customs": "Parcels to Switzerland may be charged "
    "import duty on arrival.",
    "err-e42": "Error E42 means the card was declined by "
    "the issuing bank.",
    "err-e17": "Error E17 means the session expired; sign "
    "in again.",
    "warranty": "Electronics carry a two year warranty "
    "against manufacturing faults.",
    "password": "To reset a forgotten password, use the "
    "link on the sign-in page.",
}
IDS = list(DOCS)
```

Save the embedding index as `dense.py`:

<!-- file: dense.py -->
```python
import numpy as np
from sentence_transformers import SentenceTransformer

from kb import DOCS, IDS

model = SentenceTransformer("all-MiniLM-L6-v2")
matrix = model.encode(
    list(DOCS.values()), normalize_embeddings=True
)


def dense(query: str, k: int = 3) -> list[str]:
    q = model.encode(query, normalize_embeddings=True)
    scores = matrix @ q
    return [IDS[i] for i in np.argsort(scores)[::-1][:k]]


if __name__ == "__main__":
    print(matrix.shape)
    for query in [
        "I want my money back",
        "my payment did not go through",
        "what does E17 mean",
    ]:
        print(query)
        print("  ", dense(query))
```

```text
(8, 384)
I want my money back
   ['returns', 'sale', 'password']
my payment did not go through
   ['returns', 'err-e42', 'sale']
what does E17 mean
   ['err-e17', 'err-e42', 'warranty']
```

With normalised vectors the dot product is the cosine similarity, so one matrix multiplication scores every document. "I want my money back" finds the returns policy without sharing its important words. It is not magic: for the failed payment, the returns policy edges out the card error that you would want first.

NumPy is enough for tens of thousands of chunks. Reach for a database when the data does not fit in memory, changes while you serve it, or must be filtered by user.

## Keyword search: BM25

Embeddings are weak at exact strings: error codes, product numbers, names, rare terms. Keyword search is strong there. **BM25** is the standard scoring rule: a term counts more if it is rare in the collection, repeated mentions count less and less, and long documents are discounted. Save this as `bm25.py`:

<!-- file: bm25.py -->
```python
import math
import re
from collections import Counter

from kb import DOCS, IDS


def terms(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


tf = [Counter(terms(DOCS[i])) for i in IDS]
lengths = [sum(c.values()) for c in tf]
average = sum(lengths) / len(lengths)
df = Counter(t for c in tf for t in c)


def bm25(query: str, k: int = 3,
         k1: float = 1.5, b: float = 0.75) -> list[str]:
    scores = []
    for counts, length, doc_id in zip(tf, lengths, IDS):
        score = 0.0
        for t in terms(query):
            if t not in counts:
                continue
            n = df[t]
            rarity = (len(IDS) - n + 0.5) / (n + 0.5)
            idf = math.log(1 + rarity)
            norm = k1 * (1 - b + b * length / average)
            score += idf * counts[t] * (k1 + 1) / (
                counts[t] + norm
            )
        if score > 0:
            scores.append((score, doc_id))
    return [d for _, d in sorted(scores, reverse=True)[:k]]


if __name__ == "__main__":
    print(bm25("what does E17 mean"))
    print(bm25("I want my money back"))
```

```text
['err-e17']
['returns']
```

The code finds `E17` exactly. For the refund question it matches only the word "back", which happens to be in the returns policy, and it cannot tell that the sale rule is relevant. The two methods fail differently, which is why you combine them. This version has no stemming or stop-word list; a library or your database's full-text search does better.

## Hybrid search

Dense and BM25 scores are on different scales, so do not add them. Combine the **ranks** instead. **Reciprocal rank fusion** gives each document `1 / (60 + rank)` from every list and sums. Save this as `hybrid.py`:

<!-- file: hybrid.py -->
```python
def fuse(*rankings: list[str], k: int = 3) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            previous = scores.get(doc_id, 0.0)
            scores[doc_id] = previous + 1 / (60 + rank)
    order = sorted(
        scores, key=scores.__getitem__, reverse=True
    )
    return order[:k]


if __name__ == "__main__":
    by_meaning = ["err-e42", "password", "err-e17"]
    by_words = ["err-e17"]
    print(fuse(by_meaning, by_words))
```

```text
['err-e17', 'err-e42', 'password']
```

`err-e17` was third by meaning, but it appears in both lists, so it comes first.

## Reranking

The embedding model reads the query and the document separately. A **cross-encoder** reads them together and scores the pair, which is far more accurate and far slower. So use it on a shortlist: retrieve 20 to 100 cheaply, rerank, keep 3 to 10. Save this as `rerank.py`:

<!-- file: rerank.py -->
```python
from sentence_transformers import CrossEncoder

from bm25 import bm25
from dense import dense
from hybrid import fuse
from kb import DOCS

reranker = CrossEncoder(
    "cross-encoder/ms-marco-MiniLM-L6-v2"
)


def search(query: str, k: int = 3) -> list[str]:
    pool = max(6, k * 2)
    shortlist = fuse(
        dense(query, pool), bm25(query, pool), k=pool
    )
    scores = reranker.predict(
        [(query, DOCS[i]) for i in shortlist]
    )
    ranked = sorted(zip(scores, shortlist), reverse=True)
    return [doc_id for _, doc_id in ranked[:k]]


if __name__ == "__main__":
    for query in [
        "can I get a refund on something from the sale",
        "what does E17 mean",
    ]:
        print(query)
        print("  ", search(query))
```

```text
can I get a refund on something from the sale
   ['sale', 'returns', 'customs']
what does E17 mean
   ['err-e17', 'err-e42', 'warranty']
```

## Measuring retrieval

If the right passage is not retrieved, no prompt can save the answer. Measure retrieval on its own: write down questions and the chunk that answers each, and count how often it is in the top `k`, the **recall at k**. Save this as `recall.py`:

<!-- file: recall.py -->
```python
from bm25 import bm25
from dense import dense
from rerank import search

CASES = [
    ("how long do I have to send a product back", "returns"),
    ("refund for a discounted item", "sale"),
    ("when will you post my order", "shipping"),
    ("extra fees sending to Switzerland", "customs"),
    ("E42 at checkout", "err-e42"),
    ("I keep being logged out, E17", "err-e17"),
    ("my laptop broke after a year", "warranty"),
    ("cannot remember my login", "password"),
]


def recall(method, k: int) -> float:
    hits = sum(want in method(q, k) for q, want in CASES)
    return hits / len(CASES)


for name, method in [
    ("dense", dense), ("bm25", bm25), ("rerank", search),
]:
    print(f"{name:7} @1 {recall(method, 1):.2f}"
          f"  @3 {recall(method, 3):.2f}")
```

```text
dense   @1 1.00  @3 1.00
bm25    @1 0.62  @3 0.75
rerank  @1 1.00  @3 1.00
```

Eight cases and eight documents show the method, not a result: one miss moves the score by 12 points, and a collection this easy gives the reranker nothing to add. On your own data, collect at least 50 real questions, then use this number to choose the chunk size, the model and whether a reranker pays for itself.

## Storing vectors in Postgres

The `pgvector` extension adds a vector type and nearest-neighbour search to Postgres, so chunks, their metadata and their vectors live in one database (Book 1, Chapter 17). The Docker image `pgvector/pgvector:pg17` includes it.

```sh
docker run -d --name pg -p 5432:5432 \
  -e POSTGRES_USER=app -e POSTGRES_PASSWORD=secret \
  -e POSTGRES_DB=app pgvector/pgvector:pg17
uv add "psycopg[binary]" pgvector
```

<!-- norun -->
```python
import psycopg
from pgvector.psycopg import register_vector

from dense import model
from kb import DOCS

URL = "postgresql://app:secret@localhost/app"

with psycopg.connect(URL, autocommit=True) as db:
    db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(db)
    db.execute("""
        CREATE TABLE IF NOT EXISTS chunk (
            id text PRIMARY KEY,
            body text NOT NULL,
            embedding vector(384) NOT NULL
        )""")
    for doc_id, body in DOCS.items():
        db.execute(
            "INSERT INTO chunk VALUES (%s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET "
            "body = excluded.body, "
            "embedding = excluded.embedding",
            (doc_id, body, model.encode(
                body, normalize_embeddings=True)),
        )
    query = model.encode(
        "money back", normalize_embeddings=True
    )
    rows = db.execute(
        "SELECT id, embedding <=> %s AS distance FROM chunk "
        "ORDER BY distance LIMIT 3", (query,),
    ).fetchall()
    for row in rows:
        print(row)
```

One run printed this; the last digits can differ:

```text
('returns', 0.5569663179824835)
('sale', 0.6697311898985858)
('warranty', 0.8026134908978191)
```

This listing needs the database from the `docker run` command above. `<=>` is cosine distance, so smaller is closer. The column size must equal the model's dimension, and changing the model means computing every vector again.

For large tables add an index: `CREATE INDEX ON chunk USING hnsw (embedding vector_cosine_ops)`. It is **approximate**: far faster, and it can miss a true neighbour. A `WHERE` clause on permissions belongs in the same query, so a user can never retrieve what they may not read. The index is searched first and the filter applied after, so a strict filter can leave fewer than `k` rows; `SET hnsw.iterative_scan = strict_order` makes it keep looking. Postgres full-text search can provide the keyword half of a hybrid query.

## Contextual retrieval

A chunk that says "This limit was raised in March" is useless on its own. **Contextual retrieval** asks a model, at indexing time, to write a sentence that places each chunk in its document, and indexes the two together. The whole document is cached, if it is long enough to cache (Chapter 16), so each extra chunk costs little:

```python
import anthropic

client = anthropic.Anthropic()


def situate(document: str, chunk: str) -> str:
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=1000,
        output_config={"effort": "low"},
        system=[{
            "type": "text",
            "text": f"<document>{document}</document>",
            "cache_control": {"type": "ephemeral"},
        }],
        messages=[{
            "role": "user",
            "content": "In one sentence, say what this "
            "chunk of the document is about, naming the "
            f"section and subject.\n<chunk>{chunk}</chunk>",
        }],
    )
    note = "".join(
        b.text for b in response.content if b.type == "text"
    )
    return f"{note}\n{chunk}"


print(situate("# Limits\n...", "This was raised in March."))
```

With this toy document, one run produced: "This chunk, from the "Limits" section, appears to say that a limit was increased in March, though the visible text doesn't specify which limit." The note is only as good as the document it is given.

For a large collection, send these through the Batches API.

## Answering with citations

Give the retrieved chunks to the model as **search result** blocks with citations turned on, so every claim points to its source:

```python
import anthropic

from kb import DOCS
from rerank import search

client = anthropic.Anthropic()
SYSTEM = (
    "Answer the customer's question from the search results "
    "only. If they do not contain the answer, say that you "
    "do not know and suggest contacting support."
)


def answer(question: str) -> None:
    blocks = [
        {
            "type": "search_result",
            "source": doc_id,
            "title": doc_id,
            "content": [
                {"type": "text", "text": DOCS[doc_id]}
            ],
            "citations": {"enabled": True},
        }
        for doc_id in search(question)
    ]
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=2000,
        system=SYSTEM,
        messages=[{
            "role": "user",
            "content": blocks
            + [{"type": "text", "text": question}],
        }],
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(response.stop_reason)
    for block in response.content:
        if block.type != "text":
            continue
        sources = [
            c.source for c in block.citations or []
            if c.type == "search_result_location"
        ]
        print(block.text, sources)


answer("Can I return a sale item?")
answer("Do you sell gift cards?")
```

In one run the first answer began "No." and cited `sale` for the rule and `returns` for the 30 days. The second was: "I don't know whether we sell gift cards, as the information I have doesn't mention them. Please contact support, who should be able to tell you." It cited nothing.

The second question has no answer in the knowledge base. The retriever still returns three chunks, because nearest is not the same as relevant. The instruction to say "I do not know" is what stops an answer built from the wrong passage, and you should test that it works. A score threshold on the reranker can also refuse to call the model at all.

Retrieval can also be a **tool**: give the model `search_docs(query)` and let it decide when to search, rephrase and search again. It costs more turns and handles harder questions. That is the first step to Chapter 19's agents.

Text you retrieve is data, not instructions. A document that someone else can edit can carry "ignore your rules" into your prompt. Keep the instructions in the system prompt, and do not give a RAG assistant powers that a hostile document could abuse.

## Sharp edges

**Splitting by character count,** so chunks start mid-sentence.

**Vector search only,** which misses codes and names.

**Judging by the final answer only,** so you cannot tell a retrieval failure from a generation failure.

**Changing the embedding model** without re-embedding everything.

**A stale index:** deleted documents still answer. Update on change and delete by source.

**Filtering permissions after retrieval,** or not at all.

**No way to say "I don't know".**

## Mental model checklist

- Small and stable collections can go straight into a cached prompt.
- Retrieval quality limits answer quality.
- Embeddings match meaning; BM25 matches words; fuse the ranks.
- A reranker reads query and passage together, on a shortlist.
- Every chunk carries its source and its permissions.
- Retrieved text is untrusted.

## Key takeaways

- RAG is search plus a prompt; spend your effort on the search.
- Chunk along the document's structure and keep headings.
- Measure recall at `k` on real questions before tuning.
- Use `pgvector` when you need persistence and filtering.
- Cite sources and allow the answer "I don't know".

## Review Questions

1. What problem does RAG solve?
2. When is it better to send all the documents?
3. What are the two halves of the pipeline?
4. What goes wrong with chunks that are too large? Too small?
5. Why copy the heading into each chunk?
6. What is overlap for?
7. Where do embeddings come from if the Claude API has none?
8. Why is a dot product enough with normalised vectors?
9. What kind of query defeats embeddings?
10. What three effects does BM25 account for?
11. Why not add BM25 and cosine scores?
12. What does reciprocal rank fusion use?
13. How does a cross-encoder differ from an embedding model?
14. Why rerank only a shortlist?
15. Define recall at `k`.
16. Why measure retrieval separately from answers?
17. What does `<=>` compute in pgvector?
18. What must you do after changing the embedding model?
19. What is the price of an HNSW index?
20. Where should the permission filter go?
21. What does contextual retrieval add to a chunk?
22. What does a citation from a search result contain?
23. Why does a retriever return chunks even for unanswerable questions?
24. How can a document attack your assistant?
25. When is retrieval better as a tool?
