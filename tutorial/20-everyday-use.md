# 20. Everyday use: commands, flags and ragcourt.toml

**What you will learn**

- every command, in the order you will use them;
- the flags every command takes, and where a value comes from;
- `ragcourt.toml`: the settings you are most likely to change;
- exit codes, for scripts and CI.

## The commands

| Command | What it does | Calls a model? |
|---|---|---|
| `ragcourt demo` | a live audit and a recorded real run of the bundled documents, in seconds | no, and no network |
| `ragcourt setup [--yes]` | once per machine: checks Ollama, recommends and pulls models, writes `ragcourt.toml`, tests the judge | Ollama, after your yes |
| `ragcourt models` | each role, its model, where the choice came from, installed or not, the judge's test | no |
| `ragcourt models set ROLE MODEL` | change a role's model in `ragcourt.toml` (comments kept); a new judge is tested at once | the judge's self-test |
| `ragcourt models test judge` | run the judge's self-test again, case by case | the judge |
| `ragcourt prompts` / `prompts show NAME` | list every prompt with its hash / print one exactly | no |
| `ragcourt stages [--kind KIND] [--markdown]` | every built-in stage and named model: tier, what it needs, licence, and level (chapter 19) | no |
| `ragcourt audit FOLDER` | check how chunkers cut your documents (chapter 13) | the embedder, only to count tokens |
| `ragcourt questions FOLDER` | write, resume or reuse the question set (chapter 14) | writer and judge |
| `ragcourt questions show [--dropped] [--reason TEXT]` | read the kept or dropped questions and their verdicts | no |
| `ragcourt rank FOLDER` | the search, leaderboards and blame (chapter 16) | every role in the plan, printed first |
| `ragcourt explain [RUN] [--show ID]` | every miss of a finished run, or one in detail (chapters 17 and 18) | no |
| `ragcourt report [RUN]` | the run as one HTML file that fetches nothing | no |
| `ragcourt doctor FOLDER` | a model suggests (and may write) a chunker, which is measured (chapter 23) | doctor, writer, judge, an embedder |
| `ragcourt cache clear` | delete the cached embeddings and the kept chat replies | no |

`RUN` is a run id, a folder name in `.ragcourt/runs/`; the latest when left out. `ragcourt COMMAND
--help` lists a command's flags. Every flag, default and output is in
[the command-line reference](../docs/cli.md).

## A typical session

```text
ragcourt audit docs/                                   # how the chunkers cut; fix boilerplate first
ragcourt rank docs/ --quick                            # minutes: where the misses are
ragcourt explain                                       # read the causes
ragcourt rank docs/                                    # the full ranking; reuses the questions
ragcourt rank docs/ --chunkers "markdown:size=256,overlap=32;markdown" --rerankers llm   # try a fix
ragcourt report                                        # share it
```

## Flags of every command

| Flag | Means |
|---|---|
| `--workdir DIR` | the folder ragcourt keeps its files in (default: `.ragcourt/` in the current folder) |
| `--config FILE` | another `ragcourt.toml` |
| `--stages DIR` | the folder of your own stages (chapter 21) |
| `--seed N` | the seed of every random choice |
| `-q` | fewer explanations: no legends under tables |

`audit` and `explain` also take `--json`, for scripts.

## The flags of `rank`

| Flag | Means |
|---|---|
| `--embedders LIST`, `--chunkers SPECS`, `--retrievers LIST`, `--rerankers LIST` | what to compare (chunker specs separated by `;`, the others by `,`) |
| `--metric NAME`, `--k N` | the metric to rank by (chapter 11), how many chunks count (chapter 9) |
| `--questions N` | questions per kind (default 90) |
| `--quick` | a quick look: 20 questions per kind; shows the misses, names no winner; the full run reuses them |
| `--questions-file FILE` | add your own questions (chapter 14) |
| `--writer MODEL`, `--judge MODEL` | a different model for this run only |
| `--pipeline NAME`, `--no-search` | measure your own retrieval system (chapter 22) |
| `--budget-minutes M`, `--budget-usd X` | refuse or stop a run that would go over (chapter 24) |
| `--resume` | continue a stopped run |
| `--yes` | start without asking |
| `--html` | also write `report.html` |

## ragcourt.toml

Every setting lives in `ragcourt.toml` in the folder you run from, and every line is optional. Where a
value comes from, in order: a command-line flag, then `ragcourt.toml`, then the built-in default. A
misspelled key is an error that lists the right ones. The settings you are most likely to change:

```text
[models]
embedders = ["nomic-embed-text", "bge-m3"]

[questions]
per_category = 90                          # questions per kind
categories = ["paraphrase", "keyword", "exact_term", "negation", "numeric"]   # leave one out

[search]
chunkers = ["markdown:size=512,overlap=64", "markdown:size=256,overlap=32", "recursive:size=256,overlap=32"]
retrievers = ["dense", "hybrid", "hybrid:dense_weight=2,bm25_weight=0.5"]
rerankers = ["llm"]
k = 5                                      # chunks a language model reads
budget_tokens = 400                        # the budget of recall_at_budget

[budget]
minutes = 60                               # refuse or stop a run that would take longer
```

The first chunker in `[search] chunkers` is the one step 1 uses to compare embedders. Every key, its type,
default and allowed values are in [the configuration reference](../docs/configuration.md).

```python
import tempfile
from pathlib import Path

from ragcourt import load_config

with tempfile.TemporaryDirectory() as folder:
    (Path(folder) / "ragcourt.toml").write_text("[search]\nk = 3\n")
    config = load_config(Path(folder))
    assert config.search.k == 3  # what the file sets
    assert config.search.metric == "recall_at_budget"  # what it does not: the default
    assert config.role("embedders").models == ("nomic-embed-text", "embeddinggemma", "mxbai-embed-large")
```

## Exit codes

| Code | Means |
|---|---|
| 0 | done (also when you answered no and nothing started) |
| 1 | an error: one plain message, never a traceback |
| 2 | the command line was wrong |
| 3 | an audit check named by `--fail-on` fired |
| 4 | stopped or refused by a budget (`--resume` continues) |
| 130 | interrupted with Ctrl-C (`--resume` continues) |

When something goes wrong, [troubleshooting](../docs/troubleshooting.md) lists each message and what to do.

**Next:** [your own chunker, embedder, retriever or reranker](21-your-own-stages.md).
