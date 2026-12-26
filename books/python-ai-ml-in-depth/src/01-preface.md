# Preface

This book is for developers who write JavaScript or TypeScript for a living, know some Python, and want to do real work with data, machine learning and large language models. It does not teach programming, and it does not re-teach the language. It assumes what *Python 3.15 in Depth* covers: the data model, iterators, typing, uv, pytest, FastAPI and Pydantic. Where one of those matters, the book points back to it instead of repeating it.

The book goes in one direction. Part I is the data foundation: NumPy, pandas, plotting, cleaning, and the small amount of mathematics that the rest uses. Part II is classical machine learning with scikit-learn, which remains the right tool for most tables of data. Part III is deep learning with PyTorch and Hugging Face. Part IV is applications and agents built on the Claude API: structured output, tools, retrieval, agents and, above all, how to tell whether any of it works.

**Versions.** Everything targets **CPython 3.15**, the standard build with the GIL. The main libraries are:

| Library | Version used |
|---|---|
| NumPy | 2.5 |
| pandas | 3.1 |
| Polars | 2.2 |
| scipy | 1.18 |
| matplotlib | 3.11 |
| seaborn | 0.13 |
| scikit-learn | 1.10 |
| XGBoost | 3.5 |
| LightGBM | 4.7 |
| skops | 0.14 |
| PyTorch | 2.16 (CUDA 13.2 build) |
| torchvision | 0.29 |
| transformers | 5.27 |
| datasets | 5.2 |
| sentence-transformers | 6.3 |
| anthropic | 2.24 |
| mcp | 2.4 |
| fastapi | 0.168 |
| pydantic | 2.14 |
| JupyterLab | 4.7 |

**Hardware.** Training times, losses and accuracies were measured on a desktop with an NVIDIA RTX 3060 with 12 GB of memory, under Windows. They are approximate and yours will differ. You do not need a GPU for Parts I, II and IV. In Part III every example has a fallback for a CPU, with a smaller model or less data, so you can follow all of it, more slowly, on a laptop.

**Cost.** Parts I to III use only free software and public datasets that the libraries download for you. Part IV calls the Claude API, which is paid. The examples are small, and running every Part IV listing and the third project once cost about one dollar in December 2026. Chapter 16 shows how to count tokens before a call and read the cost after it. Check the current prices before you start.

**How the book was checked.** Code examples were run on CPython 3.15, and the printed output was compared with what the chapter shows. Examples that use random numbers set a seed. Results from training and from a language model depend on hardware or chance, and the text marks them as approximate or as examples. Every "what does this print?" question uses deterministic code only.

**How to use it.** Read Part I in order: the array and table chapters are the language of everything after them. Part II should come before Part III, because evaluation, leakage and baselines are introduced there and apply to every model. Part IV can be read on its own if you know Part I. Each chapter has *Coming from JS/TS* notes, ends with sharp edges, key takeaways and review questions, and the answers are at the back of the book. After Chapter 20 there are three example projects, then six final tests and their answer key.

**Conventions.** Code blocks marked `python` are complete programs unless the text says otherwise, and each one can be run with `uv run`. Output follows in a plain block. Shell commands are written for a POSIX shell, and they work unchanged in PowerShell unless shown otherwise. Code lines are kept short so that they fit a reader's screen.
