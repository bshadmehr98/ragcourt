# ragcourt reference

These pages say exactly what ragcourt does: every command and flag, every setting, every file it writes,
every stage, check, metric and cause. They are written for looking things up. To learn RAG and ragcourt
from zero, read [the tutorial](../tutorial/README.md) first; it explains the ideas these pages assume.
Why ragcourt behaves as it does is in the design, [`../design/current.md`](../design/current.md).

The reference has four tracks:

1. **Using it**: installing, the command line, the settings file, the files it writes, models.
2. **Extending it**: stages of your own, your own pipeline, the Python API.
3. **What it computes**: the audit, the questions, the judge, the metrics, the blame.
4. **Data and safety**: what is sent where, and how PDF is read.

Every Python block on these pages is run by the tests (`tests/e2e/test_docs.py`), offline, so the
examples are what the code does today.

## 1. Using it

| Page | What it holds |
|---|---|
| [Install](install.md) | requirements, installing, the optional extras, checking the install |
| [Command line](cli.md) | every command and flag with its default, what each prints and writes, exit codes |
| [Configuration](configuration.md) | `ragcourt.toml`: every key, its type, default and allowed values; precedence; environment variables |
| [Files](files.md) | everything under `.ragcourt/`, and the formats of `questions.jsonl`, `results.json` and your own questions file |
| [Models](models.md) | the five roles, the defaults, `setup`, model names, endpoints, prices, prefixes, input limits, retries |
| [Troubleshooting](troubleshooting.md) | each message you may see, what it means and what to do |

## 2. Extending it

| Page | What it holds |
|---|---|
| [Stages](stages.md) | the registry, the spec syntax, every built-in stage with its parameters, your own stage, your own pipeline |
| [Python API](api.md) | what `ragcourt`, `ragcourt.stages`, `ragcourt.types` and `ragcourt.testing` export |

## 3. What it computes

| Page | What it holds |
|---|---|
| [Audit checks](audit.md) | the eight check codes: what triggers each, its near miss, its threshold, what to do |
| [Questions](questions.md) | the six categories, the filters and drop reasons, the split, how many, your own questions |
| [The judge](judge.md) | what the judge is asked and shown, what it never decides, its prompts and self-test |
| [Metrics](metrics.md) | every metric, the intervals, ties, the smallest difference, too few to rank |
| [Blame](blame.md) | the sixteen cause codes, their exact conditions and fixes, the probes, confirmed or indicated, ceilings |
| [One question](one-question.md) | one question followed from its document to its blame, with real output |

## 4. Data and safety

| Page | What it holds |
|---|---|
| [Privacy](privacy.md) | what is read, what is sent to which address, what is stored where |
| [PDF](pdf.md) | reading PDF with the extra `pdf`: what the text looks like, what is skipped and why |

## Quick answers

- *Which flags does `rank` take?* [Command line, `rank`](cli.md#rank).
- *What is the default chunker list?* [Configuration, `[search]`](configuration.md#search).
- *What does `chunker.diluted` mean?* [Blame](blame.md#the-causes).
- *How do I write `recursive:size=256,overlap=32`?* [Stages, specs](stages.md#specs-a-stage-and-its-parameters).
- *Where are my results?* [Files, `results.json`](files.md#resultsjson).
- *What is sent to the model?* [Privacy](privacy.md).
