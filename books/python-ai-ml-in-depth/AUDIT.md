# Audit Report: *Python for AI and ML in Depth*

Audit date: December 2026  
Target runtime: CPython 3.15.3 (standard GIL build)  
Output EPUB: `dist/Python-for-AI-and-ML-in-Depth.epub` (2,210,732 bytes)

---

## Summary & Scope

- **Size:** 25 source files under `src/`, 15,460 lines, ~69,951 words (less than 40% the length of *Python 3.15 in Depth*'s ~178,020 words), 623 code blocks (376 Python blocks including indented blocks).
- **Structural checks:** All 25 files start with a single `# ` heading, all code fences are balanced and tagged, all pipe tables have consistent column counts, and all 32 XML/XHTML files inside `dist/Python-for-AI-and-ML-in-Depth.epub` are well-formed.
- **Note on line 1680 of `src/22-example-projects.md`:** A naive triple-backtick extractor flags an unterminated string, but the source actually uses a valid 4-backtick CommonMark/Pandoc fence (```` ````python ```` closed at line 1857) to embed a 3-backtick block inside `BOOK = """..."""`. All 18 Python blocks parse cleanly under CPython 3.15.3 `ast.parse`.
- **Q&A alignment:** All 20 chapters' Review Questions match `src/23-answers-to-chapter-review-questions.md` 1-to-1. All 6 Final Tests match `src/25-final-tests-answer-key.md` 1-to-1 (**132/132**).
- **Runtime verification on CPython 3.15.3:** 5/5 runnable pure-Python Final Test code-reading snippets matched verbatim. All Claude model IDs in Chapters 16–20 (`claude-fable-5-2`, `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`) are internally consistent across chapters.
- **Overall assessment:** Clear, modern coverage of the 2026 stack (NumPy 2.5, pandas 3.1 CoW & Arrow strings, Polars 2.2, scikit-learn 1.10, PyTorch 2.16, Hugging Face `transformers` 5.27, `anthropic` 2.24, `mcp` 2.4). However, several systemic issues require attention: 38 invisible module filenames in the EPUB, an inverted security gate example, severe MCQ answer bias, 11 wrong cross-references, missing figures, and noticeably thinner chapters/backmatter than `PLAN.md` and Book 1.

---

## Critical / Blocking Issues

### 1. 38 of 39 `<!-- file: ... -->` module filenames are invisible in the EPUB

`build.py` passes Markdown directly to Pandoc, which **strips HTML comments**. Readers never see what to name helper modules that subsequent listings `import`, contradicting `src/01-preface.md` (line 36: *"Code blocks marked `python` are complete programs unless the text says otherwise, and each one can be run with `uv run`"*).

All 38 affected locations (where the filename does not visibly appear in nearby prose):

| File & Line | Hidden Filename |
|---|---|
| `src/02-the-ml-mental-model-and-an-ai-workstation.md:467` | `first_model.py` |
| `src/04-pandas-in-depth.md:93` | `sales.py` |
| `src/05-exploring-and-cleaning-data.md:20` | `penguins.py` |
| `src/05-exploring-and-cleaning-data.md:318` | `messy.py` |
| `src/05-exploring-and-cleaning-data.md:470` | `cleaning.py` (also collides with Ch. 1's `cleaning.py`) |
| `src/07-the-scikit-learn-workflow.md:236` | `titanic.py` |
| `src/08-supervised-learning-models.md:9` | `moons.py` |
| `src/09-evaluating-and-tuning-models.md:9` | `fraud.py` |
| `src/10-features-text-and-time.md:277` | `news.py` |
| `src/10-features-text-and-time.md:351` | `sales_series.py` |
| `src/10-features-text-and-time.md:400` | `features.py` |
| `src/11-unsupervised-learning-and-serving-models.md:13` | `blobs.py` |
| `src/11-unsupervised-learning-and-serving-models.md:231` | `train_model.py` |
| `src/11-unsupervised-learning-and-serving-models.md:254` | `service.py` (only named later at line 328) |
| `src/13-training-neural-networks-well.md:9` | `toy.py` |
| `src/13-training-neural-networks-well.md:312` | `train_digits.py` |
| `src/14-computer-vision.md:96` | `fashion.py` |
| `src/14-computer-vision.md:132` | `train_fashion.py` |
| `src/14-computer-vision.md:249` | `transfer.py` |
| `src/14-computer-vision.md:303` | `run_transfer.py` |
| `src/14-computer-vision.md:342` | `mistakes.py` |
| `src/15-sequences-embeddings-and-transformers.md:174` | `tiny_gpt.py` |
| `src/15-sequences-embeddings-and-transformers.md:248` | `train_gpt.py` |
| `src/16-hugging-face.md:130` | `reviews.py` |
| `src/16-hugging-face.md:195` | `finetune.py` |
| `src/16-hugging-face.md:290` | `lora.py` |
| `src/19-retrieval-augmented-generation.md:45` | `chunking.py` |
| `src/19-retrieval-augmented-generation.md:104` | `kb.py` |
| `src/19-retrieval-augmented-generation.md:126` | `dense.py` |
| `src/19-retrieval-augmented-generation.md:174` | `bm25.py` |
| `src/19-retrieval-augmented-generation.md:229` | `hybrid.py` |
| `src/19-retrieval-augmented-generation.md:257` | `rerank.py` |
| `src/19-retrieval-augmented-generation.md:300` | `recall.py` |
| `src/20-agents.md:209` | `orders_server.py` |
| `src/21-evals-and-production.md:15` | `cases.py` |
| `src/21-evals-and-production.md:44` | `graders.py` |
| `src/21-evals-and-production.md:152` | `run_eval.py` |
| `src/21-evals-and-production.md:283` | `app.py` |

**Fix:** State each filename visibly in the introducing sentence (e.g., *"Save this as `sales.py`:"*) or add a visible `# sales.py` header line.

### 2. Inverted security logic in `gate()`

- **`src/20-agents.md` (lines 397–424):**
  `if tool in NEEDS_HUMAN or saw_untrusted: return "ask"` short-circuits without checking whether `tool` is even a known/allowed tool. As a result, `gate("drop_table", True)` returns `"ask"` instead of `"deny"` (directly contradicting line 424: *"Unknown tools are denied by default"*), and `"add_note"` becomes *more* permissive when `saw_untrusted=True` (`"ask"`) than when `False` (`"deny"`).
  - **Fix:** Check an explicit allowlist first (`if tool not in READ_ONLY | ALLOWED_WRITES | NEEDS_HUMAN: return "deny"`), then route `READ_ONLY`, `NEEDS_HUMAN`, and `saw_untrusted`.
- **`src/24-final-tests.md` (lines 1196–1208, Test 6 Q13):** Repeats the same inverted logic (`return "ask" if untrusted else "deny"`), returning `"ask"` for an unknown/write tool `"pay"` when untrusted and `"deny"` when trusted.

### 3. Extreme multiple-choice answer-letter bias

Across the 60 standalone MCQs (Q1–Q10) in `src/24-final-tests.md` / `src/25-final-tests-answer-key.md`:
- `a`: 9 (15.0%), **`b`: 47 (78.3%)**, `c`: 4 (6.7%), **`d`: 0 (0.0%)**
- Per-test counts including Q1–Q12:
  - Test 1: `a:1, b:6, c:3, d:0`
  - Test 2: `a:2, b:8, c:0, d:0`
  - Test 3: `a:1, b:9, c:0, d:0`
  - Test 4: `a:4, b:7, c:0, d:1`
  - Test 5: `a:3, b:8, c:1, d:0`
  - **Test 6: `a:0, b:11, c:1, d:0` (10 out of 10 in Q1–Q10 are `b`!)**
- **Fix:** Shuffle answer options across all 6 tests so `a`–`d` sit near 25% each.

### 4. Cross-reference errors (11 total)

| File & Line | Written Reference | Actual Target |
|---|---|---|
| `src/18-structured-output-and-tool-use.md:7` | `Book 1, Chapter 14` (Pydantic) | **Book 1, Chapter 16** (Ch. 14 is Concurrency) |
| `src/19-retrieval-augmented-generation.md:340` | `Book 1, Chapter 19` (Postgres) | **Book 1, Chapter 17** (Ch. 19 is WS/SSE/testing) |
| `src/21-evals-and-production.md:281` | `Book 1, Chapter 14` (FastAPI API) | **Book 1, Chapter 16** (and SSE in **Ch. 19**) |
| `src/03-numpy-in-depth.md:636` | Ch. 14 attention uses `einsum("bqd,bkd->bqk")` | Ch. 14 uses `Q @ K.transpose(-2, -1)` (no `einsum`) |
| `src/19-retrieval-augmented-generation.md:499` | "Chapter 18's agents" (self-reference inside Ch. 18) | **Chapter 19** (`20-agents.md`) |
| `src/20-agents.md:3` | "Chapter 16, the tool loop" | **Chapter 17** (`18-structured-output-and-tool-use.md`) |
| `src/20-agents.md:55` | "first two are Chapter 16's" (loop / Tool Runner) | **Chapter 17** |
| `src/22-example-projects.md:1108` | `pgvector` (Chapter 17) | **Chapter 18** (`19-retrieval-augmented-generation.md`) |
| `src/22-example-projects.md:1448` | "Chapter 16's" tool loop | **Chapter 17** |
| `src/25-final-tests-answer-key.md:287` (Test 4 Q17) | `DataLoader` `(Ch. 11)` | **Chapter 12** (`DataLoader` appears 0 times in Ch. 11) |
| `src/25-final-tests-answer-key.md:149, 370` | Test 2 Q21 cites `Ch. 8`; Test 5 Q22 cites `Ch. 19` | Outside stated scopes (`Ch. 6–7` and `Ch. 14–17`) |

*(Also minor: `src/25-final-tests-answer-key.md:191` Test 3 Q12 `TimeSeriesSplit` should cite `(Ch. 8, 9)`; `:62` Test 1 Q14 should cite `(Ch. 3, 4)`; `src/17-the-claude-api.md:307` could cite `Book 1, Chapter 14` explicitly.)*

### 5. Project 3 `evals.py` short-circuit contradiction

- **`src/22-example-projects.md` (lines 1652–1672):**
  `ok = contains and judge(client, question, text).faithful` short-circuits when `contains` is `False`, so `judge()` is **never called** on any failing `contains` case—contradicting line 1672 (*"the judge agreed, but it never used the word 'structural'"*).
  Furthermore, `judge()` receives neither retrieved chunks nor ground truth (so it cannot check faithfulness or what Book 1 covers), crashes if `reply.parsed_output is None`, ignores `stop_reason`, doesn't catch API errors, and excludes judge tokens from `cost`.

### 6. Metadata mismatch & broken Preface promises

- **`meta.yaml` (line 6):** Declares `lang: en-US`, while prose is heavily British English (100 GB matches vs 25 US matches: `labelled`, `colour`, `neighbours`, `vectorised`, `regularisation`, `memorise`, `normalisation`).
- **`src/01-preface.md` (line 34):** Promises *Coming from JS/TS* notes in every chapter, but **8 of 20 chapters** have zero: Ch. 7 (`08`), Ch. 9 (`10`), Ch. 12 (`13`), Ch. 13 (`14`), Ch. 14 (`15`), Ch. 15 (`16`), Ch. 18 (`19`), and Ch. 20 (`21`).
- **`src/01-preface.md` (lines 9–26):** Versions table omits `scipy`, `skops`, `fastapi`, and `pydantic`, all imported directly in Chapters 4, 6, 8, and 10.
- **`PLAN.md`:** Still references `claude-opus-5-5` in several sections and retains unanswered "Open questions" despite the book being marked complete.

---

## Code, Setup, Hardware, Math & Security Bugs

### Part I & II: Data Foundations & Classical ML (Chapters 1–10)
- **`src/02-the-ml-mental-model-and-an-ai-workstation.md` (lines 155–174, 211–212):** Workstation `uv add` setup omits `skops`, `pydantic`, `fastapi[standard]`, and `httpx` (causing `ModuleNotFoundError` in Ch. 4, 6, and 10). `default-groups` references `"dl"` *before* defining it and omits `"dev"` (silently disabling `pytest` syncing).
- **`src/02-the-ml-mental-model-and-an-ai-workstation.md` (lines 253–260, 432–458, 524–531):** Runnable listings missing output blocks (including deterministic `hashlib.sha256` and `first_model` predictions). Line 85–110 overfitting demo uses only 7 test points (degree-1 test MSE `0.20` < train MSE `0.49`, confusing small-sample luck).
- **`src/03-numpy-in-depth.md` (line 754):** `unit(v)` divides by norm without mentioning zero-vector `nan`.
- **`src/04-pandas-in-depth.md` (lines 421–428):** `case_when` without catch-all mixes float `4.0` with strings, silently producing `dtype: object`.
- **`src/05-exploring-and-cleaning-data.md` (lines 129–149 vs 233–255):** Simpson's paradox variable mismatch—text analyzes `bill_depth_mm` vs `body_mass_g`, while the 2×2 seaborn plot shows `bill_length_mm` vs `bill_depth_mm`.
- **`src/05-exploring-and-cleaning-data.md` (lines 477, 559):** `clean()` calls `drop_duplicates(subset="id")` *before* stripping/casting `id`; `df["price"].le(0).any()` returns `False` for `NaN`, letting missing prices slip past validation.
- **`src/07-the-scikit-learn-workflow.md` (line 450):** `sio.load("titanic.skops", trusted=unknown)` models the exact anti-pattern line 455 warns against; show `trusted=["numpy.dtype"]`.
- **`src/08-supervised-learning-models.md` (lines 154, 341–390):** Calls `KNeighborsClassifier` without `StandardScaler` right before warning k-NN needs scaling; evaluates `HistGradientBoostingRegressor` on training data `X.head(4)`; omits `enable_categorical=True` note for XGBoost; missing approx benchmark output block for lines 341–367.
- **`src/09-evaluating-and-tuning-models.md` (lines 125–146, 440, 449):** Sweeps thresholds directly on `X_test, y_test` and fits `RandomizedSearchCV` on the full dataset without a holdout right before warning against both; omits `enable_halving_search_cv` note for `HalvingRandomSearchCV`.
- **`src/10-features-text-and-time.md` (lines 103, 189–215, 407–475):** Unexplained `quantile_method="averaged_inverted_cdf"` with `strategy="uniform"`; custom `Clipper` doesn't inherit `OneToOneFeatureMixin` (breaks `get_feature_names_out()`); passes raw integer `weekday`/`month` to `LinearRegression` right after teaching cyclical/one-hot encoding.
- **`src/11-unsupervised-learning-and-serving-models.md` (lines 187–190, 284–294):** `predict([])` builds a 1D `(0,)` array and crashes `predict_proba` with HTTP 500; `[*item.model_dump().values()]` relies silently on field order matching training columns; t-SNE plot uses implicit `plt.scatter` instead of `fig, ax`.
- **Lines > 61 chars (hard-wrapped in EPUB):** `src/04-pandas-in-depth.md:428` (67 chars), `src/05-exploring-and-cleaning-data.md:69–73` (**79 chars**, breaks `describe()` column alignment), `:575` (66 chars), `src/11-unsupervised-learning-and-serving-models.md:324` (76 chars).
- **Math contradiction in Review Question Answers (`src/23-answers-to-chapter-review-questions.md`):** Ch. 5 Q15 (line 145) gives `1/51` (~2%) for a 1:50 false-alarm-to-miss cost ratio, while Ch. 8 Q9 (line 223) gives `2/100 = 0.02` for identically worded 2:100 costs. The `2/100` formula only applies when *every* flagged case (TP + FP) incurs the review cost of 2.

### Part III & IV: Deep Learning & Claude API (Chapters 11–20)
- **`src/12-pytorch-fundamentals.md` (lines 102–113, 305, 499 [Q15]):** Inaccurately says `.to(device)` always returns a copy (it returns `self` when already on `device`); `a @ c` mismatch demo doesn't trigger on CPU; Review Q15 asks *"Why use `model(x)` rather than `model.forward(x)`?"* but line 305 never explains `__call__` runs hooks / `torch.compile` instrumentation.
- **`src/13-training-neural-networks-well.md` (lines 85, 282–300, 382, 448–454):** `pin_memory=True` emits a `UserWarning` on CPU; checkpoint prose promises saving the scheduler but code omits it; `copy.deepcopy(model.state_dict())` duplicates weights on GPU VRAM and `best_state` stays `None` if `val_loss` is `NaN`; `torch.compile` save note omits `model._orig_mod.state_dict()`.
- **`src/14-computer-vision.md` (lines 95, 357–359, 381):** Unused `DataLoader` import in `fashion.py`; `torch.load("fashion.pt", weights_only=True)` omits `map_location=device` (fails loading CUDA weights on CPU); `mistakes.py` titles only predicted class without ground truth.
- **`src/15-sequences-embeddings-and-transformers.md` (lines 106–108, 231–244, 268–279):** `attention()` omits `device=Q.device` when creating the causal mask (crashes on CUDA) and assumes square `T_q == T_k`; `tiny_gpt.py` omits final `nn.LayerNorm` before `self.head`; `generate()` omits `model.eval()` and iterates CUDA tensor elements one by one (`idx[0].tolist()` avoids per-token sync).
- **`src/16-hugging-face.md` (lines 27–35, 226, 247, 229, 338):** Hardcoded `device=0` crashes on CPU-only machines; `bf16=gpu` crashes on pre-Ampere GPUs (use `torch.cuda.is_bf16_supported()`); inconsistent `shuffle(0)` vs `seed=0` and `text` fence instead of `<!-- norun -->` + `python`.
- **`src/17-the-claude-api.md` (lines 67–79, 516–520, 545, 559–562, 564–595):** `ask()` appends user message before API call (corrupting `history` on exception); `print(response.content[-1])` contradicts its own block-iteration rule; matplotlib examples omit `plt.close(fig)`; Files API example uploads `invoice.pdf` and never deletes it.
- **`src/18-structured-output-and-tool-use.md` (lines 172, 242–243, 500 [Q8]):** Review Q8 asks *"Why can you not force a tool call on Opus 5.6?"*, and neither line 172 nor `src/23-...md:452` explains *why* (always-on adaptive thinking is incompatible with forced `tool_choice`). Add a note explaining why `pause_turn` ending on an `assistant` message is allowed despite the no-prefill rule.
- **`src/19-retrieval-augmented-generation.md` (lines 52–65, 229, 267–273, 313, 472–490):**
  - `chunking.py`: Prepends `": "` when text precedes the first heading, and swallows body text if `# Heading\nBody` has no blank line.
  - `hybrid.py`: `sorted(scores, key=scores.get, ...)` fails strict type checkers (`scores.__getitem__` fixes it).
  - `rerank.py`: Hardcoded shortlist size `6` caps `search(query, k=10)` at 6 items.
  - `recall.py`: Calls `method(q)[:k]` instead of `method(q, k)`, silently computing Recall@3 whenever `k > 3`.
  - `answer()`: Doesn't check `response.stop_reason`.
- **`src/20-agents.md` (lines 64–86, 397–424):** `refund` approval gate allows `amount <= 0` and split-refund smurfing (no cumulative/idempotency note); `gate()` security bug (see Critical #2).
- **`src/21-evals-and-production.md` (lines 99–115, 123–146, 193–198, 294–297, 363–376, 399):** `judge()` and `run_eval.py` ignore `stop_reason`; `report()` only reports bad-answer recall (not false failures) and uses 80% vs prose's 90%; module-level `AsyncAnthropic` is never closed via FastAPI `lifespan`; `Bucket` initializes `self.last = 0.0` instead of `None`; `EMAIL` regex eats trailing sentence periods.

---

## Example Projects & Backmatter Bugs

### Project 1: House prices (`src/22-example-projects.md`, lines 14–433)
- **Thread-safety bug (`api.py`, lines 305, 312–329):** Sync `def` routes concurrently mutate (`append`) and iterate (`pd.DataFrame(state.recent, ...)`) a shared `deque(maxlen=1000)` with no `threading.Lock` (`RuntimeError: deque mutated during iteration`).
- **Validation gaps (`api.py`, lines 277–286):** `Infinity` passes `Field(gt=0)` (making `bed_share = nan`); missing `ConfigDict(extra="forbid", allow_inf_nan=False)`.
- **Unfulfilled warning (line 202 vs 288–291):** Line 202 says to disclose the 1990/$500,000 cap wherever predictions are shown, yet `Price` omits any disclaimer or clip.
- **Minor:** `folder.mkdir(exist_ok=True)` needs `parents=True` (line 127); `psi()` lacks empty/NaN guards (lines 215–230); `test_project.py` skips `/drift` `ready: True` and version-mismatch checks; intro line 8 uses POSIX `&&` and names the folder `churn` though none of the projects is churn.

### Project 2: Flower classifier (`src/22-example-projects.md`, lines 435–932)
- **Decompression-bomb 500 (`api.py`, lines 806–812):** `Image.DecompressionBombError` bypasses `except UnidentifiedImageError, OSError:` as an unhandled HTTP 500. Cap `Image.MAX_IMAGE_PIXELS` and catch it.
- **`GradScaler` + `OneCycleLR` ordering bug (`train.py`, lines 597–610):** `schedule.step()` executes unconditionally even when `scaler.step()` skips an overflow step; check `scaler.get_scale()` or use `bfloat16` without `GradScaler`.
- **Type mismatches:** `load_checkpoint(path: Path, ...)` (line 514) is called with `str` (lines 729, 794); `model: nn.Module` accesses ResNet-specific `model.fc` (lines 495–508, 573).
- **Minor:** `persistent_workers=True` on single-pass `"test"` `DataLoader` (lines 652–660); `413` oversized-image path untested.

### Project 3: Documentation assistant (`src/22-example-projects.md`, lines 934–1866)
- **Short-circuit contradiction in `evals.py`:** Lines 1652–1672 (see Critical #5).
- **Wrong chapter refs:** Line 1108 (`Chapter 17` → `Chapter 18`), line 1448 (`Chapter 16's` → `Chapter 17's`).
- **`docs.py` fence parser bug (line 994):** `line.startswith("```")` breaks on 4-backtick fences (ironically used at line 1680 of this file!), indented code blocks, and `~~~` tilde fences.
- **`app.py` thread race & Ch. 20 contradiction (lines 1530–1541):** Sync `check_rate` mutates shared `state.calls` without a lock; contradicts Ch. 20's `AsyncAnthropic` + `async def ask` SSE pattern.
- **Misleading eval case (lines 1596–1599):** Maps *"How do I stop SQL injection with t-strings?"* to Book 1's `18-databases.md` (only a 1-sentence sidebar) instead of `03-values-types-and-expressions.md`.
- **`pgstore.py` flaws (lines 1112–1158):** Re-embeds every chunk into RAM and drops/recreates `doc_chunk` on every startup, defeating persistence; `psycopg.connect(...)` is never closed and isn't thread-safe across sync FastAPI threads.
- **MCP/CLI/store fragility:** `claude mcp add pybook -- uv run mcp_server.py` (line 1457) lacks `--directory` and `-e BOOK_DIR=...`; `assistant.py` (lines 1423–1425) builds the entire index before checking `sys.argv[1]`; `tools.py` `run_python` (lines 1226–1242) hides nonzero exits with empty output; `store.py` (lines 1084, 1100) has potential division by zero, `key=fused.get` typing error, and hardcoded pool size `20`; `/ask` endpoint is untested.

### Review Question Answers & Final Tests Key
- **Missing explanation:** `src/25-final-tests-answer-key.md` (line 384, Test 6 Q6) is just `6. **b.** (Ch. 19)` with zero explanation text.
- **Terse/imprecise answers in `src/23-answers-to-chapter-review-questions.md`:** One-word/bare-number answers (e.g., Ch. 5 Q1 `5.`, Q4 `0.`, Ch. 11 Q9 `7.`, Ch. 16 Q15 `200.`, Ch. 19 Q17 `Secrets.`, Q22 `No.`); Ch. 2 Q5 formats an `ndarray` with a comma; Ch. 6 Q13 omits distance-based models/NNs; Ch. 9 Q18 defines seasonal naive too narrowly; Ch. 12 Q2 assumes `drop_last=False`; Ch. 15 Q15 calls `save_pretrained` output a file instead of a directory; Ch. 16 Q17 omits HTTP 408/409 retries.
- **Test wording polish:** Test 1 Q16 (`ChainedAssignmentError`), Test 3 Q16 (clarify *"for today's demand"*), Test 4 Q16 (missing division by `total`), Test 6 Q15 (also breaks prompt caching), Test 6 Q16 (prints `"worse"` when `new == old`).

---

## Depth Gap vs `PLAN.md` & Book 1

`PLAN.md` targets **700–1,100 lines** and **25–30 Review Questions** per chapter:

| File | Ch. | Lines | Review Qs | JS/TS Notes | Gap |
|---|---|---:|---:|---:|---|
| `02-...md` | 1 | 609 | 30 | 1 | Slightly short |
| `03-...md` | 2 | 868 | 30 | 3 | On target |
| `04-...md` | 3 | 897 | 28 | 2 | On target |
| `05-...md` | 4 | 677 | 26 | 1 | Close |
| `06-...md` | 5 | **537** | 25 | 1 | ~160+ lines short |
| `07-...md` | 6 | **508** | 26 | 1 | ~190+ lines short |
| `08-...md` | 7 | **533** | **24** | **0** | Short, <25 Qs, 0 JS/TS |
| `09-...md` | 8 | **559** | **24** | 1 | Short, <25 Qs |
| `10-...md` | 9 | **540** | **24** | **0** | Short, <25 Qs, 0 JS/TS |
| `11-...md` | 10 | **439** | **24** | 1 | ~260+ lines short |
| `12-...md`–`16-...md` | 11–15 | **396–513** | **19–22** | **0** (Ch. 12–15) | Very thin |
| `17-...md`–`21-...md` | 16–20 | 501–711 | 22–26 | **0** (Ch. 18, 20) | Moderate–short |

| Backmatter File | Book 1 | Book 2 | Key Difference |
|---|---:|---:|---|
| `22-example-projects.md` | 95.2 KB | 51.1 KB | Book 2 lacks overview table, `pyproject.toml` configs, ruff/pyright checks |
| `23-answers-to-chapter-review-questions.md` | 143.8 KB | 28.5 KB | Book 2 is ~5× terser and omits chapter titles in headings |
| `24-final-tests.md` | 73.6 KB | 24.0 KB | Fewer questions (22 vs 28–30), 78% `b` bias |
| `25-final-tests-answer-key.md` | 64.1 KB | 13.1 KB | 1-line fragments vs Book 1's multi-sentence rationales & trade-offs |

---

## Suggestions for Improvement

1. **Add 8–12 embedded figures/diagrams:** Book 2 currently has **0 embedded images** despite covering matplotlib/seaborn, CNNs, and attention (e.g., Simpson's paradox scatter, ROC/PR curves, learning curves, confusion matrix, attention heatmap, RAG pipeline).
2. **Add high-leverage missing concepts to thin chapters:**
   - *Ch. 5 (Math):* Worked chain-rule example (bridges to Ch. 11 backprop), vector binary cross-entropy formula, normal distribution/68-95-99.7 rule.
   - *Ch. 6–10 (Classical ML):* `set_output(transform="pandas")`, `make_column_selector`, `TransformedTargetRegressor`, multiclass classification, bias–variance trade-off, `CalibratedClassifierCV` + `brier_score_loss` code, `GroupKFold`, `OneToOneFeatureMixin`, categorical drift checks, OpenMP/joblib thread oversubscription under FastAPI.
   - *Ch. 11–15 (Deep Learning):* `torch.cuda.synchronize()` for GPU benchmarks, `tensor.to()` vs `model.to()` in-place trap, BatchNorm vs LayerNorm, `GradScaler` example, residual connections (ResNet), `AdaptiveAvgPool2d`, Encoder vs Decoder / RoPE / KV caching, `id2label`/`label2id`, loading saved LoRA adapters.
   - *Ch. 18–20 (RAG, Agents, Evals):* `pgvector` HNSW filtered-query under-retrieval (`hnsw.iterative_scan`), **critical stdio MCP rule** (never `print()` to `stdout`—it corrupts JSON-RPC), context editing invalidating prompt caches, idempotent mutating tools, **evaluating tool use & agents** (Ch. 20 currently evaluates only single-turn Q&A), SSE `X-Accel-Buffering: no` proxy header, and Wilson vs Wald confidence intervals near 0%/100%.
3. **Add `build.py` quality gates:** Warn on invisible `<!-- file: ... -->` comments, output lines > 62 chars, and Q&A mismatches; validate EPUB XML.
4. **Upgrade backmatter & rebalance MCQs:** Shuffle `a`–`d` options, add chapter titles to `src/23-...md`, expand 1-word answers and 1-line Final Test explanations, and add `pyproject.toml` + overview table to `src/22-example-projects.md`.
5. **Restore *Coming from JS/TS* callouts** in the 8 chapters lacking them and update `PLAN.md` to match the final `claude-opus-5-6` examples.
