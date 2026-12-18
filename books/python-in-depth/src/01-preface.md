# Preface

This book is for developers who already write JavaScript or TypeScript for a living and want to become productive, and then genuinely good, in Python. It does not teach programming. It assumes you know what a closure, a promise, a module and a unit test are, and it spends its time on the places where Python works differently from what your JavaScript instincts predict: scope, mutability, the data model, imports, typing, concurrency and the tooling around all of it.

The book covers two kinds of work. Part II is scripting and automation: command-line tools, files, HTTP clients, scheduled jobs. Part III is web backends with FastAPI, Pydantic and SQLAlchemy. Part I, the language itself, is the foundation for both and goes from the basics to descriptors and metaprogramming.

**Versions.** Everything targets **CPython 3.15** (released October 2026; examples were run on 3.15.2) using the standard build with the GIL. The free-threaded build is covered where it matters, in the concurrency chapter. Features that are new in 3.14 or 3.15, such as template strings, deferred evaluation of annotations, explicit lazy imports, `frozendict`, UTF-8 mode by default and the sampling profiler, are marked when they first appear, because you will meet code bases that still run older versions.

The tooling and libraries are:

| Tool or library | Version used |
|---|---|
| uv | 0.13 |
| ruff | 0.17 |
| pyright | 1.1.414 |
| pytest | 9.2 |
| Hypothesis | 6.177 |
| httpx | 0.29 |
| Typer | 0.29 |
| Pydantic | 2.14 |
| FastAPI | 0.168 |
| Uvicorn | 0.58 |
| SQLAlchemy | 2.1 |
| Alembic | 1.20 |

Smaller libraries, such as pydantic-settings, PyJWT, pwdlib, respx, pytest-asyncio and asyncpg, are introduced with their versions in the chapters that use them. The database examples were run against PostgreSQL 17.

**How the book was checked.** Facts were taken from the official Python documentation, *What's New in Python 3.15* and each library's own documentation. Every code example was run on CPython 3.15.2, and every "what does this print?" question, in the chapters and in the final tests, was answered by running it rather than by reasoning about it. Where the documentation and the behaviour disagreed, the chapter says so.

**How to use it.** Read Part I (Chapters 1–10) in order: later chapters lean on the data model, iteration and typing chapters. Parts II and III can be read in any order once Part I is done, although Part III uses the testing chapter (Chapter 15) and the HTTP chapter (Chapter 13). Each chapter has *Coming from JS/TS* notes where Python differs from what you expect, ends with key takeaways and 20–30 review questions, and the answers to all review questions are at the back of the book. After Chapter 20 there are three example projects to build, each with its own test suite, followed by six final tests of increasing difficulty and their answer key.

**Conventions.** Code blocks marked `python` are complete programs or modules unless the text says otherwise. Interactive sessions start with the REPL prompt `>>>`; output follows without a prompt. Shell commands are written for a POSIX shell (`bash`, `zsh`); where Windows PowerShell differs, both are shown.

Machine learning and AI with Python have their own companion volume, *Python for AI and ML in Depth*, which builds on this book.
