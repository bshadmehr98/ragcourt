# 0006: Smoke runs of every stage

What "smoke-tested" means in `ragcourt stages`, `docs/stages.md` and the README
([changes/0007](../changes/0007-more-stages.md), guarantees 43 and 44): a stage was run once for real,
with its real library or model, and a `rank --quick` on the bundled corpus that included it finished.
A smoke run holds **no score**: it says that a stage works, never how well.

## Where the runs are

One line per run in [`src/ragcourt/stages/smoke_runs.jsonl`](../../src/ragcourt/stages/smoke_runs.jsonl),
appended by `tests/real/test_smoke_stages.py` and shipped in the wheel, so `ragcourt stages` reads it
anywhere (D-066). Each line:

| Key | Holds |
|---|---|
| `kind`, `name` | the catalog entry: a stage (`chunker`, `recursive`) or a model (`model`, `bge-m3`) |
| `date` | the day of the run (UTC) |
| `commit` | ragcourt's commit |
| `version` | the library's version (adapters and in-process stages), the Ollama model's digest, or `ragcourt <commit>` for a native stage |
| `machine` | a short description of the machine (`RAGCOURT_TEST_MACHINE`), never a host name |
| `device` | `gpu` or `cpu` (`RAGCOURT_TEST_DEVICE`) |
| `seconds` | the wall time of the quick look |
| `passed` | whether it finished and evaluated the stage |

A stage is shown as smoke-tested only with a passing run whose library version is at least its extra's
current lower bound in `pyproject.toml`; a failed run, or an older one, leaves it `supported`.

## How they are made

On the owner's machine only (owner, 2026-11-29), twice, so the cost columns hold for laptops without a GPU:

```text
RAGCOURT_TEST_DEVICE=gpu RAGCOURT_TEST_MACHINE="..." uv run pytest -m real_model tests/real/test_smoke_stages.py
CUDA_VISIBLE_DEVICES= RAGCOURT_TEST_DEVICE=cpu RAGCOURT_TEST_MACHINE="..." uv run pytest -m real_model tests/real/test_smoke_stages.py
```

For the CPU run, Ollama must also be started with the GPU hidden (`CUDA_VISIBLE_DEVICES= ollama serve`).
In-process models are downloaded only with `RAGCOURT_TEST_ALLOW_DOWNLOAD=1` (that is the yes); without it
a model not on the machine is skipped, and a skip is recorded as nothing. The `release` skill runs the
suite again before each release.

## Runs

None yet: every stage is `supported` or, for those the demo's recorded run ranked, `measured` until the
owner's two runs are recorded.
