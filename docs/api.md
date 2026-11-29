# Python API

ragcourt is a command-line tool first. Its Python API is what you need to write stages of your own, to
read documents and settings the way ragcourt does, and to run it offline in tests. Four modules are meant
for you; everything else (`ragcourt.core`, `ragcourt.io`, `ragcourt.flows`, `ragcourt.commands`) is
internal and may change.

| Module | For |
|---|---|
| [`ragcourt`](#ragcourt) | the version, the errors, `load_documents`, `load_config` |
| [`ragcourt.stages`](#ragcourtstages) | the decorators that register your stages, and the registry |
| [`ragcourt.types`](#ragcourttypes) | the dataclasses and protocols stages receive and return |
| [`ragcourt.testing`](#ragcourttesting) | fakes and the bundled documents: ragcourt with no model and no network |

The command line itself is `ragcourt.cli.main(argv) -> int`: it runs one command and returns its exit
code, as the examples on these pages do.

## `ragcourt`

| Name | Is |
|---|---|
| `__version__` | `"0.1.0"` |
| `load_documents(path) -> Corpus` | the documents under a folder (recursively), or one document file, as ragcourt reads them ([below](#reading-documents)) |
| `load_config(project, file=None) -> Config` | the settings of the project folder: its `ragcourt.toml` (or `file`) over the defaults ([configuration](configuration.md)) |
| `Config` | the settings, every default filled in (a frozen dataclass; `config.role(name)` gives a role's models) |
| `Corpus`, `Document`, `Skipped` | see [`ragcourt.types`](#ragcourttypes) |
| `RagCourtError` | the base of every error ragcourt raises on purpose; its message says what happened and what to do |
| `ConfigError` | a wrong setting, stage name, parameter, file or folder |
| `ExtraMissing` | a stage needs an optional extra that is not installed |
| `ChunkNotInSource` | a chunker returned text that is not in its document |
| `EndpointError` | a model server failed; `.retryable` says whether trying again may help |
| `BudgetExceeded` | a run would go over its time or money budget |
| `FormatVersionError` | a question or results file was written by a newer ragcourt |
| `GeneratedCodeRejected` | code a model wrote was not approved, timed out or returned invalid output |

### Reading documents

```python
import tempfile
from pathlib import Path

from ragcourt import load_documents

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "guide.md").write_bytes(b"# Guide\r\n\r\nHello.\r\n")
    (root / "notes").mkdir()
    (root / "notes" / "a.txt").write_text("Plain text.")
    (root / "notes" / "old.txt").write_bytes(b"\xff\xfe not UTF-8")
    (root / ".hidden.md").write_text("never read")
    corpus = load_documents(root)

assert [document.id for document in corpus.documents] == ["guide.md", "notes/a.txt"]
assert corpus.documents[0].text == "# Guide\n\nHello.\n"  # line endings become \n; nothing else changes
assert corpus.skipped[0].path == "notes/old.txt" and "not valid UTF-8" in corpus.skipped[0].reason
```

| Rule | |
|---|---|
| Read | `.md`, `.markdown`, `.txt`, `.rst`, `.html`, `.htm`; `.pdf` with the extra `pdf` ([PDF](pdf.md)) |
| A document's id | its path relative to the folder, with `/` |
| Text files | UTF-8 (a leading byte-order mark is dropped); line endings become `\n`; nothing else changes, so offsets are offsets into what you wrote |
| HTML | its readable text, shaped like Markdown: headings as `#` lines, tables as `\| a \| b \|` rows, `<pre>` as fenced code; only `<main>` (or `role="main"`) when the page marks it; `<nav>`, `<aside>`, scripts and styles dropped; over 5 MB skipped |
| Skipped, with the reason | a file that is not UTF-8 or cannot be read; a link to a folder or to nothing; a link to a file outside the folder |
| Left out silently | hidden files and folders (a name starting with `.`, so `.ragcourt/` too), other file types |

## `ragcourt.stages`

| Name | Is |
|---|---|
| `chunker(name)`, `embedder(name)`, `retriever(name)`, `reranker(name)` | decorators: register the function as a stage of that kind under `name` and return it unchanged ([stages](stages.md#your-own-stage-in-one-file)) |
| `pipeline(name)`, `pipeline_chunks(name)` | decorators for [your own pipeline](stages.md#your-own-pipeline) and the optional list of its chunks |
| `register(kind, name, function) -> Stage` | what the decorators call |
| `find(kind, name) -> Stage` | the registered stage, or a `ConfigError` listing the names there are |
| `names(kind) -> list[str]` | the registered names of a kind, sorted |
| `load_builtins() -> list[str]` | import every built-in stage (importing twice does nothing) |
| `load_folder(path) -> list[Path]` | import every `.py` file of a stage folder, in sorted order |
| `KINDS` | `("chunker", "embedder", "retriever", "reranker", "pipeline", "pipeline_chunks")` |
| `Stage` | `kind`, `name`, `function`, `file`, `line` (where it is defined) |

`ragcourt.stages.specs.parse_spec(text)` reads a spec into a `StageSpec` (`name`, `params`,
`.kwargs()`); `check_params(function, spec)` refuses a parameter the function does not take
([specs](stages.md#specs-a-stage-and-its-parameters)).

```python
from ragcourt import stages

stages.load_builtins()
assert stages.names("retriever") == [
    "bm25",
    "dense",
    "hybrid",
    "hyde",
    "mmr",
    "multi_query",
    "parent_child",
    "sparse",
]
fixed = stages.find("chunker", "fixed")
assert fixed.function("one two three four five six", size=2, overlap=0) == [
    "one two",
    "three four",
    "five six",
]
```

## `ragcourt.types`

Data only: frozen dataclasses and protocols, no logic.

| Name | Is |
|---|---|
| `Document(id, text)` | one source file as text |
| `Skipped(path, reason)` | a file that was not loaded, and why |
| `Corpus(documents, skipped)` | a folder's documents (sorted by id) and the files skipped |
| `Chunk(document, index, start, end, text)` | a chunk at the span ragcourt found for it; `text` is the source text of the span |
| `Embedded(vectors, token_counts)` | what an embedder returns: one vector per text, and each text's token count, or `None` when it cannot count |
| `Embedder` | the protocol an embedder object implements: `model`, `max_tokens`, `tokenizer`, `embed(texts, *, as_query=False)` |
| `Vector` | `list[float]` |
| `Chunker`, `Retriever`, `Search`, `Reranker`, `Pipeline` | the signatures of each kind, as type aliases |
| `ModelClient` | the protocol of ragcourt's one model client: `chat(request) -> str`, `embed(model, texts) -> Embedded`, `show(model) -> ModelInfo`, `rerank(model, query, documents) -> list[float]` |
| `ChatRequest(model, prompt, json_reply=True, temperature=0.0, seed=0)` | one chat call |
| `ModelInfo(name, context_length=None, size_bytes=None, digest=None)` | what a server says about a model |

An embedder stage that takes a parameter named `client` is given the `ModelClient`, so it can call any
configured model the way ragcourt does.

## `ragcourt.testing`

Everything needed to run ragcourt with no model and no network, as the tests, the examples and these
pages do.

| Name | Is |
|---|---|
| `corpus_path() -> Path` | the 13 bundled documents about a made-up job queue, Larkspur (Markdown, text, reStructuredText, HTML), with planted cases for every check and cause |
| `offline_project(folder, replies=None, per_category=6)` | a context manager: starts a fake Ollama, writes a small `ragcourt.toml` pointing at it in `folder` and makes `folder` the current folder, so every `ragcourt` command runs offline; yields the fake server's state (`.models`, `.requests`, `.pulled`) |
| `ScriptedReplies(known=set(), invalid=set(), lenient=False, unverbatim=False, extra={})` | the fake writer and judge: they reply from the prompt the way a careful model would. `known`: questions the writer can answer from memory; `invalid`: questions the judge rejects; `lenient`: a judge that grades refusals as correct (it fails its self-test); `unverbatim`: a writer whose quotes are not in the passage; `extra`: replies of your own by how the prompt starts (`{"You advise on how to chunk": advice}`), checked first |
| `FakeEmbedder(model="fake-embedder", max_tokens=512, dimensions=256)` | a deterministic embedder: hashed words and word pairs, so texts sharing words are close; it counts tokens and reads only `max_tokens` of them |
| `fake_embedder(max_tokens=512, dimensions=256)`, `register_fakes()` | the `fake` embedder stage, and registering it (`offline_project` does) |
| `ScriptedModel(replies=(), embedder=None)` | a `ModelClient` answering from a list of replies or a function, recording every request |
| `fake_ollama()`, `FakeOllamaState` | a fake Ollama on a free local port (a context manager yielding its URL and state) |
| `fake_endpoint(state=None)`, `FakeEndpointState` | a fake OpenAI-compatible endpoint, recording each request and its headers |
| `fake_tokens(text)` | the fake embedder's tokens |

The `ragcourt.toml` that `offline_project` writes uses the fake chat model as every chat role, the
embedders `fake-embed` (served by the fake Ollama, input limit 64) and `fake`, `per_category` questions
(6), `min_held_out = 2`, three chunkers and 300 resamples.

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import ScriptedReplies, corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["audit", str(corpus_path()), "--embedder", "fake", "-q"]) == 0
    assert main(["rank", str(corpus_path()), "--yes", "-q"]) == 0
    assert main(["explain", "-q"]) == 0

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder), ScriptedReplies(lenient=True)):
    assert main(["models", "test", "judge", "-q"]) == 1  # a judge that accepts refusals is refused
```
