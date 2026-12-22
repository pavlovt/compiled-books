# Plan: *Python for AI and ML in Depth*

Subtitle: *Data, machine learning, deep learning and Claude-powered apps for JavaScript and TypeScript developers*

Status: complete draft (December 2026): all chapters, answers, example projects and final tests. Part IV and Project 3 calls are checked against a local stand-in only; a run against the live API, and the pgvector and Managed Agents listings, are still to be verified. Examples use claude-opus-5-6 (re-checked 2026-12-22 in the model docs).

## Decisions

| Topic | Decision |
|---|---|
| Python version | CPython 3.15, the standard GIL build |
| Format | Same as the *in Depth* books: preface, 20 chapters, answers to review questions, six final tests, answer key |
| Extras | One example-projects chapter after Chapter 20, as in Book 1 |
| Tests | Review questions at the end of each chapter, plus six final tests in the Book 1 format |
| Reader | An experienced JS/TS developer who has read *Python 3.15 in Depth* or knows the same material. The book points back to Book 1 instead of re-teaching the language, uv, pytest, FastAPI or Pydantic |
| Order | Data foundations, then classical ML, then deep learning, then LLM apps and agents |
| Data stack | NumPy, pandas 3 (Polars as a comparison), matplotlib and seaborn |
| Classical ML | scikit-learn, with XGBoost and LightGBM for gradient boosting |
| Deep learning | PyTorch with CUDA, torchvision, Hugging Face `transformers`, `datasets` and `accelerate`, sentence-transformers |
| LLM apps | The Claude API through the official `anthropic` SDK; MCP through the `mcp` SDK; the Claude Agent SDK for one section |
| Notebooks | JupyterLab for exploration in Parts I–III; every listing in the book is also a plain script that runs with `uv run` |
| API budget | Up to $20 in total for checking Part IV and Project 3 (agreed December 2026). Spending is tracked from `usage` in a running cost log; work stops and asks before the log passes $20 |
| Data | Only datasets that ship with a library or download through its own loader (scikit-learn, seaborn, torchvision, Hugging Face Hub). Nothing is committed to the repo |

## Checked before writing (December 2026)

- **3.15 wheels exist on PyPI for the whole stack:** numpy 2.5.5, pandas 3.1.2, polars 2.2.0, scipy 1.18.1, scikit-learn 1.10.0, matplotlib 3.11.2, seaborn 0.13.2, xgboost 3.5.0, lightgbm 4.7.0, torch 2.16.0, torchvision 0.29.2, transformers 5.27.1, datasets 5.2.0, accelerate 1.16.0, sentence-transformers 6.3.0, anthropic 2.24.0, mcp 2.4.0, claude-agent-sdk 0.2.199, jupyterlab 4.7.0.
- **GPU:** an NVIDIA RTX 3060 with 12 GB, driver 616.92 (CUDA 13.4). The PyTorch `cu132` index has `torch 2.16.0+cu132` for 3.15; the `cu130` and `cu126` indexes stop at 2.14.1, so the book installs from `cu132` and shows the `[tool.uv.sources]` setup for it.
- **Claude models (from the Claude API reference, cached 2026-11-03):** `claude-opus-5-5` (the default in the book), `claude-sonnet-5-5`, `claude-haiku-5-5` and `claude-fable-5-2`. These must be re-checked with the Models API (`client.models.list()`) when Part IV is written.
- **API shapes the book must use, not the older ones readers will find online:**
  - adaptive thinking, with `output_config.effort` as the control; `budget_tokens` is rejected on current models;
  - no `temperature`, `top_p` or `top_k` (rejected from API version `2026-10-21`);
  - no assistant prefill;
  - no forced `tool_choice` on Opus 5.5 and Sonnet 5.5 (use `strict: true` tools or structured outputs);
  - structured outputs through `output_config.format` and `client.messages.parse()`;
  - the Files API without a beta header;
  - the `refusal` stop reason and server-side `fallbacks`;
  - the SDK is built on `httpx2` (already covered in Book 1, Chapter 13).

## File layout

```
books/python-ai-ml-in-depth/
  meta.yaml                      title: Python for AI and ML in Depth
  src/01-preface.md
  src/02-...md to 21-...md       Chapters 1–20
  src/22-example-projects.md
  src/23-answers-to-chapter-review-questions.md
  src/24-final-tests.md
  src/25-final-tests-answer-key.md
```

## Chapter conventions

The same as Book 1:

- `## ` sections, each with working code.
- `> **Coming from JS/TS.**` callouts. Fewer than in Book 1, aimed where a JS developer's habits mislead: array methods vs vectorised NumPy, `Array.sort` vs `argsort`, mutation and views, `fetch` vs the SDK's retries, Zod vs Pydantic schemas for tools, the Vercel AI SDK and LangChain.js vs the plain `anthropic` SDK.
- **Sharp edges**, then `## Mental model checklist`, `## Key takeaways` and 25–30 `## Review Questions`.
- Code lines of 61 characters at most, because the build hard-wraps at 62.
- Roughly 700–1,100 Markdown lines a chapter.
- Math is explained in words and code first. Formulas appear only where they help, as plain text or code (`y = w @ x + b`), because EPUB readers render LaTeX badly.

## How the book is checked

- Every listing runs on CPython 3.15.2 in a scratch folder that is not committed. A checker script compares the printed output with what the chapter says.
- Results that depend on random numbers use fixed seeds. "What does this print?" questions use only deterministic code: no training metrics, timings or float results that change between CPU and GPU.
- Training results quoted in the text (accuracy, loss, time per epoch) are measured on the RTX 3060 and stated as approximate, naming the hardware.
- **Part IV calls the paid Claude API.** The author signs in with `ant auth login` or sets `ANTHROPIC_API_KEY` themselves; Claude never enters a key. Each chapter's calls are costed with `count_tokens` and `usage` before they run, and the total stays within the $20 budget. To fit it:
  - Listings use `claude-opus-5-5` with small `max_tokens` and low or medium effort, unless a section is about effort.
  - Eval runs and model comparisons use small eval sets (20–30 cases) and run through the Batches API at half price.
  - Repeated context, such as the RAG document set and long system prompts, is cached.
  - Each listing is run once for the book. Re-runs happen only when the code changes.
  - Model outputs quoted in the book are real outputs, marked as examples that will differ run to run.

## Contents

### Preface (01)
Who the book is for, what it assumes from Book 1, the versions and hardware it was checked on, GPU vs CPU-only readers (every Part III example has a CPU fallback with a smaller model or dataset), and the cost of running Part IV.

### Part I: Data foundations

**1. The ML mental model and an AI workstation (02)**
- What ML is to a programmer: learning a function from examples instead of writing it; training vs inference; where classical ML, deep learning and LLMs each fit
- A uv project for ML: dependency groups, installing PyTorch from the CUDA 13.2 index, checking `torch.cuda.is_available()`
- JupyterLab with a uv kernel; when to use notebooks and when to move code into modules
- Reproducibility: seeds, pinned versions, recording the hardware
- A first end-to-end example: load a dataset, fit a model, measure it, in 30 lines

**2. NumPy in depth (03)**
- `ndarray`: dtype, shape, strides; why it is not a JS array
- Vectorisation instead of loops, with timings
- Broadcasting rules, step by step
- Indexing: slices, views vs copies, boolean masks, fancy indexing
- Reductions along axes, `argsort`, `where`, `einsum`
- Random numbers with `np.random.default_rng`
- Linear algebra: `@`, `solve`, norms

**3. pandas in depth (04)**
- Series and DataFrame, the index, dtypes, Arrow-backed strings in pandas 3
- Copy-on-write in pandas 3 and what it removed (`SettingWithCopyWarning`)
- Selecting with `loc` and `iloc`, filtering, `assign`, method chaining
- `groupby`, `agg`, `pivot_table`, `merge`, `concat`
- Time series: datetime index, `resample`, rolling windows
- Reading and writing CSV, Parquet and SQL (the Book 1 Postgres database)
- The same pipeline in Polars, and when to choose it

**4. Exploring and cleaning data (05)**
- Exploratory analysis: `describe`, distributions, correlations
- Plots with matplotlib (the figure and axes model) and seaborn (statistical plots)
- Missing values, outliers, duplicates, wrong types, inconsistent categories
- Data validation with Pydantic or pandera-style checks written by hand
- Saving plots for the book's figures; plotting from scripts vs notebooks

**5. Just enough math (06)**
- Vectors, matrices and dot products as NumPy code
- Derivatives and gradients; gradient descent written from scratch in NumPy
- Probability: distributions, expectation, sampling, Bayes' rule with a worked example
- Statistics for ML: mean, variance, standard error, confidence intervals, why a test set gives an estimate, not the truth
- Loss functions: squared error and cross-entropy, and why they are used

### Part II: Classical machine learning

**6. The scikit-learn workflow (07)**
- The estimator API: `fit`, `predict`, `transform`, `score`
- Train, validation and test splits; baselines with `DummyClassifier`
- `Pipeline` and `ColumnTransformer`: scaling, one-hot encoding, imputation
- Data leakage and how pipelines prevent it
- Saving a fitted pipeline (joblib and skops) and its security caveats

**7. Supervised learning models (08)**
- Linear and logistic regression, regularisation (L1, L2)
- k-nearest neighbours and support vector machines, briefly
- Decision trees, random forests
- Gradient boosting: `HistGradientBoosting`, XGBoost, LightGBM, and how they differ
- Reading coefficients and feature importances; permutation importance

**8. Evaluating and tuning models (09)**
- Metrics for regression and classification: accuracy, precision, recall, F1, ROC AUC, PR AUC, the confusion matrix
- Imbalanced classes, thresholds and probability calibration
- Cross-validation, including grouped and time-series splits
- Hyperparameter search: grid, random, successive halving
- Learning curves, overfitting and underfitting
- Comparing models fairly; choosing the metric from the business cost

**9. Features, text and time (10)**
- Feature engineering: interactions, binning, target encoding and its leakage risk
- Text as features: bag of words, TF-IDF, a spam classifier
- Time-series features: lags, rolling statistics, a forecasting baseline
- Custom transformers with `BaseEstimator` and `TransformerMixin`

**10. Unsupervised learning and serving models (11)**
- Clustering: k-means, DBSCAN, choosing k
- Dimensionality reduction: PCA, and t-SNE or UMAP for plots
- Anomaly detection with Isolation Forest
- Serving a scikit-learn pipeline with FastAPI (Book 1, Part III): loading at startup, input validation with Pydantic, batching
- Monitoring a model in production: data drift, retraining

### Part III: Deep learning

**11. PyTorch fundamentals (12)**
- Tensors compared to NumPy arrays; devices and moving data to the GPU
- Autograd: the computation graph, `backward`, `no_grad`
- Linear regression trained by hand, then with `nn.Linear` and an optimizer
- The training loop, step by step
- CPU vs GPU speed on the RTX 3060, and what makes code GPU-friendly

**12. Training neural networks well (13)**
- `nn.Module`, layers and activations; an MLP for tabular data
- `Dataset` and `DataLoader`, workers on Windows
- Optimizers (SGD, AdamW), learning-rate schedules
- Regularisation: dropout, weight decay, early stopping
- Mixed precision with `torch.autocast`, gradient clipping, checkpointing
- Debugging training: overfit one batch, watch the loss, common shape bugs
- `torch.compile` and when it helps

**13. Computer vision (14)**
- Convolutions and pooling, explained with small tensors
- A CNN for a small image dataset, trained from scratch
- Data augmentation with torchvision transforms v2
- Transfer learning: fine-tuning a pretrained ResNet or ViT
- Looking at mistakes: confusion matrix, misclassified images

**14. Sequences, embeddings and transformers (15)**
- Tokenisation and embeddings
- Attention written from scratch in PyTorch
- A small transformer trained on characters, generating text
- What changes at LLM scale: pretraining, instruction tuning, context windows
- Sentence embeddings and similarity search, the base for RAG in Chapter 18

**15. Hugging Face (16)**
- The Hub, model cards and licences
- `pipeline` for quick inference; tokenizers and models directly
- `datasets`: loading, mapping, streaming
- Fine-tuning a text classifier with the `Trainer` and `accelerate` on 12 GB
- Parameter-efficient fine-tuning (LoRA), if `peft` has a 3.15 wheel when the chapter is written
- When to fine-tune a local model and when to call an LLM API instead

### Part IV: LLM apps and agents with Claude

**16. The Claude API (17)**
- Signing in: `ant auth login`, or an API key in the environment; never in code
- The Messages API: roles, content blocks, system prompts, the stateless conversation
- Models and how to choose one; the Models API
- Streaming, and `get_final_message()`
- Adaptive thinking and effort; why the book never sets `budget_tokens` or `temperature`
- Stop reasons, including `refusal`, and server-side fallbacks
- Errors, retries and timeouts in the SDK; the async client
- Tokens and cost: `usage`, `count_tokens`, prompt caching, the Batches API
- Images and PDFs as input, the Files API, citations

**17. Structured output and tool use (18)**
- Structured outputs with Pydantic models and `client.messages.parse()`
- Defining tools: JSON Schema, `strict: true`, good tool descriptions
- The manual tool loop, parallel tool calls, `is_error` results
- The Tool Runner with `@beta_tool`
- Server tools: web search, web fetch, code execution
- Prompting that works: clear instructions, examples, roles, and what older prompts get wrong

**18. Retrieval-augmented generation (19)**
- Why RAG, and when a long context window is enough
- Chunking documents; local embeddings with sentence-transformers (the Claude API has no embeddings endpoint)
- Vector search: NumPy first, then pgvector in the Book 1 Postgres database
- Hybrid search (BM25 plus vectors) and reranking
- Contextual retrieval and prompt caching for the document set
- Answers with citations; saying "I don't know"

**19. Agents (20)**
- When to build an agent and when a workflow is enough
- Four ways to build one: the manual loop, the Tool Runner, the Claude Agent SDK, and Managed Agents; what each supplies
- Building an MCP server with the `mcp` SDK, and using it from an agent
- Context management: compaction, context editing, memory
- Safety: permissions, human approval for risky tools, prompt injection through tool results
- Cost and latency of agents; task budgets

**20. Evals and production (21)**
- Why evals come first: building an eval set from real cases
- Grading: exact checks, code checks, LLM-as-judge with a rubric, and how to check the judge
- Comparing prompts, models and effort levels on the eval; cost per completed task
- Serving an LLM feature with FastAPI: streaming to the browser with server-sent events, timeouts, rate limits
- Logging, tracing and monitoring; keeping secrets out of logs
- Security and privacy: what not to send, data retention, user input as untrusted

### Example projects (22)

Three projects, each built step by step with complete code, its own pytest suite and exercises at the end.

1. **House prices or customer churn: a tabular model from notebook to API** (Parts I–II). Exploration, cleaning, a scikit-learn pipeline with gradient boosting, cross-validated tuning, a saved model, and a FastAPI service with tests and a drift check.
2. **An image classifier fine-tuned on the GPU** (Part III). A pretrained vision model fine-tuned on a torchvision dataset of a few hundred MB, with augmentation, mixed precision, checkpointing, an error analysis and a small inference API. It runs on the RTX 3060 in under 30 minutes and has a reduced CPU setting.
3. **A documentation assistant: RAG, tools and evals with Claude** (Part IV). It answers questions about the Markdown sources of *Python 3.15 in Depth*, using local embeddings, pgvector, citations and a tool to run code snippets. It has an MCP server, an eval set with code and LLM grading, a FastAPI streaming endpoint, and a cost report.

### Back matter
- **23. Answers to chapter review questions:** one `## Chapter N` section per chapter.
- **24. Final tests:** six tests in the Book 1 format.
  1. Test 1: NumPy, pandas and cleaning data (Ch. 1–5)
  2. Test 2: the scikit-learn workflow and models (Ch. 6–7)
  3. Test 3: evaluation, features, unsupervised learning and serving (Ch. 8–10)
  4. Test 4: PyTorch and training (Ch. 11–13)
  5. Test 5: transformers, Hugging Face and the Claude API (Ch. 14–17)
  6. Test 6: RAG, agents, evals and mixed scenarios (Ch. 18–20)
- **25. Final tests: answer key**

## Writing order

1. `meta.yaml` and the preface
2. Chapters 1–5, then their answers
3. Chapters 6–10, then their answers
4. Chapters 11–15, then their answers (GPU runs)
5. Chapters 16–20, then their answers (paid API runs, within the agreed budget)
6. Example projects, each run and with its tests passing on 3.15
7. Final tests and the answer key
8. A README table row, then `python build.py python-ai-ml-in-depth`

## Open questions

1. **Project 1 dataset.** California housing (regression, a download through scikit-learn) or a churn dataset from OpenML (classification, closer to business use).
2. **The Claude Agent SDK and Managed Agents.** The plan gives them one section each in Chapter 19. They could get more room if agents matter more to the reader than classical ML.
