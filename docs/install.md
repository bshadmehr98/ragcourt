# Install

## Requirements

| Need | For |
|---|---|
| Python 3.11 or newer | everything |
| [Ollama](https://ollama.com), running on this machine | every command that calls a local model: `setup`, `questions`, `rank`, `doctor`, and measured sizes in `audit` |
| nothing else | `demo`, `prompts`, `explain`, `report`, `cache clear`, and `audit` with estimated sizes |

The core has no dependencies outside the Python standard library. A model server other than Ollama (a
hosted API, vLLM, llama.cpp, LM Studio) can be used instead of, or beside, Ollama: see
[models](models.md#endpoints-models-outside-ollama).

## Installing

ragcourt 0.1 is not on PyPI yet. Install it from the repository:

```text
pip install git+https://github.com/bshadmehr98/ragcourt
```

With an extra (see below):

```text
pip install 'ragcourt[pdf] @ git+https://github.com/bshadmehr98/ragcourt'
```

From the first release on PyPI these become `pip install ragcourt` and `pip install 'ragcourt[pdf]'`.

The install provides the command `ragcourt` and the same as `python -m ragcourt`.

## Optional extras

Each extra brings one library and the stages or readers that use it. Nothing in the core imports them
until a stage that needs one is used; a missing extra is an `ExtraMissing` error that names the install
command.

| Extra | Brings | Enables |
|---|---|---|
| `pdf` | `pypdf>=5` | reading `.pdf` documents ([PDF](pdf.md)); without it each PDF is skipped with the reason |
| `tokens` | `tiktoken>=0.7` | exact token counts for the `endpoint` embedder (see the limit in [stages](stages.md#embedders)) |
| `local` | `sentence-transformers>=5.0` (and torch) | the `st` embedder, the `cross-encoder` reranker and the `sparse` retriever, in-process; with `chonkie`, `chonkie.semantic` and `chonkie.neural` |
| `colbert` | `pylate>=1.1` (and torch) | the `colbert` reranker |
| `chonkie` | `chonkie>=1.0` | the chunkers `chonkie.token`, `chonkie.sentence`, `chonkie.recursive`, `chonkie.fast` |
| `langchain` | `langchain-text-splitters>=0.3` | the chunkers `langchain.recursive`, `langchain.markdown`, `langchain.character`; with `tokens`, `langchain.token` |
| `llamaindex` | `llama-index-core>=0.12` | the chunkers `llamaindex.sentence`, `llamaindex.markdown` |

## Checking the install

```text
ragcourt --version      # ragcourt 0.1.0
ragcourt demo           # no model, no network: a live audit and a recorded real run, in seconds
ragcourt setup          # with Ollama running: picks models for this machine, asks before downloading
```

The same check from Python, offline:

```python
import ragcourt
from ragcourt.testing import corpus_path

assert ragcourt.__version__ == "0.1.0"
assert len(list(corpus_path().iterdir())) == 13  # the bundled documents the demo and examples use
```

## Uninstalling

`pip uninstall ragcourt`. ragcourt writes only inside the folders you run it in: `.ragcourt/` and, from
`setup` or `models set`, `ragcourt.toml`. Delete them to remove everything (see [files](files.md)). Models
downloaded through Ollama stay in Ollama; `ollama rm NAME` removes one.
