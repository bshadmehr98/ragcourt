# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow semantic versioning. Why the
design changed is in [`design/changes/`](design/changes/).

## [Unreleased]

### Added

- `ScriptedReplies(extra={prefix: reply})` adds replies by how the prompt starts, so a test or example
  scripts doctor's prompts without subclassing it; the doctor example and chapter 23 use it.
- The chunker `llm_boundaries` (tier 3): a chat model chooses where chunks start between numbered
  sentences; its replies are kept and it never rewrites the text (D-071).
- The learned sparse retriever `sparse` (SPLADE-style, extra `local`, asked before any download) and the
  blame mechanism `retriever.sparse_only`; a non-commercial encoder can be named, with its licence shown.
- Chunker adapters `langchain.character`, `langchain.token`, `chonkie.fast`, `chonkie.semantic`,
  `chonkie.neural`, and `llamaindex.sentence` and `llamaindex.markdown` with the new extra `llamaindex`
  (change 0007, D-070).
- The reranker `colbert` (late interaction through PyLate, extra `colbert`) and the cross-encoder models
  of change 0007 named in `ragcourt stages` (D-070).
- Query-rewriting retrievers `multi_query` and `hyde` (a chat model rewrites, the base retriever
  searches), shown in the plan with their model and prompt; their rewritten texts are kept in the
  results, and the blame mechanism `retriever.rewrite`. Chat replies of stages are kept in
  `.ragcourt/cache/chat/`, so a second run asks nothing again (D-069).
- Chunkers `paragraph` and `semantic` and the small-to-big retriever `parent_child`, with the blame
  mechanism `retriever.child_split`; stages that embed are given an `embed` through the cache (D-068).
- Retrievers `hybrid:fusion=convex,alpha=0.5` (a weighted sum of normalised scores) and
  `mmr:base=dense,lambda_mult=0.7` (maximal marginal relevance), both in the default search, and the
  blame mechanism `ranking.diversified` (change 0007, D-067).
- `tests/real/test_model_tables.py` (by hand): measures the chat models of change 0007 as writer and
  judge, the embedders' speeds, and whether `bge-m3` changes a winner or a blame, into JSON lines under
  `design/history/`; setup's table and the default embedders change only from those files.
- Embedding models of change 0007 named in `ragcourt stages` with licence and download size, and the
  documented prefixes of `snowflake-arctic-embed2`, `nomic-embed-text-v2-moe` and `bge-large`; `bge-m3`
  stays out of the defaults until measured.
- `ragcourt stages`: every built-in stage and named model with its tier, needs, licence and level
  (`supported`, `smoke-tested` with its date and devices, or `measured`), computed from the smoke record
  and the demo; the README says exactly that and nothing stronger; `tests/real/test_smoke_stages.py`
  records smoke runs ([design/changes/0007-more-stages.md](design/changes/0007-more-stages.md), D-066).
- `ragcourt demo`: in under a minute, with no model and no network, a live audit of the bundled documents
  and a real run on them recorded with local models, labelled as recorded; the README now opens with its
  output ([design/changes/0003-demo-and-readme.md](design/changes/0003-demo-and-readme.md)).
- `ragcourt rank --pipeline NAME`: a retrieval system of your own, wrapped in one `@pipeline` function, is
  scored on the same questions and its misses are blamed; `--no-search` runs only yours
  ([design/changes/0006-your-own-pipeline.md](design/changes/0006-your-own-pipeline.md)).
- PDF documents with the optional extra `pdf` (`pip install 'ragcourt[pdf]'`); a PDF that cannot be read
  is skipped with its reason ([design/changes/0005-pdf.md](design/changes/0005-pdf.md)).
- `ragcourt rank --quick`: a quick look with 20 questions per category that shows where the misses are
  and never names a winner; the full run reuses its questions
  ([design/changes/0004-quick-look.md](design/changes/0004-quick-look.md)).
- The repository in the shape of the owner's other projects: the contributor rules, the Claude Code
  workflow (skills, hooks, reviewer agents), the GitHub workflows, `scripts/check.sh` with the
  import-layer check, and the package skeleton with its base error.
- The simplicity rules of CONTRIBUTING.md, checked by `scripts/check_simple.py` in the gate.
- Design 0001, accepted and implemented ([design/changes/0001-initial-design.md](design/changes/0001-initial-design.md)).
- Foundations (milestone 1, step 1): the typed errors; the `ragcourt.types` dataclasses and protocols;
  the stage registry with `@chunker`, `@embedder`, `@retriever` and `@reranker` and the user's
  `ragcourt_stages/` folder; `load_documents` for Markdown, text, reStructuredText and HTML;
  `load_config` for `ragcourt.toml`; `ragcourt.testing` with `FakeEmbedder`, `ScriptedModel` and a
  bundled corpus of thirteen documents.
- The audit (milestone 1, step 2): offsets found by code, the four native chunkers, the eight checks,
  `ragcourt audit` with measured or estimated sizes, `--show`, `--json` and `--fail-on`.
- Local models (step 3): one client for Ollama and OpenAI-compatible endpoints, the `ollama` and
  `endpoint` embedders with measured limits and documented prefixes, the plain-file embedding cache,
  `ragcourt setup`, `models` and `prompts`, every section of `ragcourt.toml`.
- Questions and the judge (step 4): six categories, the writer and judge prompts as files, code rules,
  the judge's checks with a reason on every verdict, its self-test, user questions, splits, `ragcourt
  questions` and `questions show`.
- Ranking (steps 5 and 6): dense, BM25 and hybrid retrievers; none, llm, endpoint and cross-encoder
  rerankers; chonkie, LangChain and sentence-transformers adapters; every metric with intervals, ties and
  the smallest difference; the greedy search; blame by stage and mechanism with probes, fixes, levels and
  ceilings; the plan, estimate and budgets; progress and resume; `ragcourt rank` and `explain`.
- The HTML report (step 7) and `ragcourt report`; doctor (step 8) with approval by hash and an isolated run.
- Documentation and twelve offline examples (step 9), and `tutorial/`: RAG retrieval and ragcourt from
  zero, including the real runs, with a quick tour in the README.
- Tutorial chapter 26 gains ten documentation sets run overnight with every setting at its default
  (Prometheus, pandas, scikit-learn, the Rust book, Kubernetes, React, Django, Redis, Docker and the
  Python standard library): the corpora, a table per run, what held across all ten, what not to read into
  them, and the problems in ragcourt they found.
- HTML pages keep only their marked main content and drop navigation (D-040).
- Embedders return token counts with their vectors and know questions from chunks (D-041, D-042).

### Changed

- The reference (`docs/`) and the tutorial cover the stages of change 0007: the new chunkers, retrievers
  and rerankers, what ragcourt gives a stage, `ragcourt stages` and levels, in-process downloads, the chat
  cache, the four new causes, and the extras `colbert` and `llamaindex`.
- The tutorial is reorganised into 27 chapters in four parts: RAG from zero (new chapters on documents and
  tokens, keyword search, hybrid search, k and the context budget, and evaluating retrieval), how ragcourt
  measures, making it yours (your own pipeline gets its own chapter), and in practice. Each chapter says
  what you will learn and ends with the next one.
- `docs/` is now a full reference in four tracks, with new pages for installing, the configuration file
  (every key), the files ragcourt writes and their formats, the Python API and troubleshooting; the
  command line, models, stages, audit, questions, judge, metrics and blame pages give every flag, default,
  parameter, code and condition.

### Fixed

- From the review of change 0007 (D-073): the new retriever causes can be the cause of a miss; a
  wrapper's base must be `dense`, `bm25` or `hybrid`; the `st` model of a `semantic` chunker and
  `langchain.token`'s tiktoken file are asked about before any download; the plan says which chunk counts
  and costs it cannot know; `model=qwen3:4b` after a comma stays with its spec; unreadable
  `llm_boundaries` replies are counted; two models that cannot run as listed left the catalog.
- An endpoint embedder's tokenizer, limit and prefixes can be set with the `endpoint` stage's spec
  (`endpoint:model=endpoint:NAME/MODEL,tokenizer=tiktoken:cl100k_base,max_tokens=8191`); a name starting
  with `endpoint:` was always read as `endpoint:NAME/MODEL`. The spec's model is what `[prices]` prices.
- The legend of `rank` states the configured `[search] budget_tokens`; it always said 400.
- The `llm` reranker samples with the run's seed (`--seed`), and its one retry with the seed + 1; it
  always sent seed 0 (D-064).
- In-process models (`st`, `cross-encoder`) are downloaded only after a yes: `rank` names each one with
  its host and size after the plan, a model on the machine is read with no request, and models that need
  `trust_remote_code` are refused; `st` applies each model's documented prefixes, the plan shows every
  embedder's prefixes, and the cross-encoder loads its model once per run, not once per question
  ([design/changes/0007-more-stages.md](design/changes/0007-more-stages.md), D-065).
- HTML that leaves out `</tr>`, `</td>` or `</head>` no longer loses tables or the whole body; nested
  tables and code in cells stay in their row; blank lines in `<pre>` are kept.
- An unreadable document, or a `ragcourt.toml` that is not UTF-8, is reported instead of crashing; a
  byte-order mark no longer hides a file's first heading.
- The stage registry refuses one name defined twice in one file, names that would break a stage spec,
  and non-functions; unknown kinds are a `ConfigError`; hidden files in `ragcourt_stages/` are not run,
  and a stage file can import a helper beside it.
- Before release (D-057), from a security review, a new user's test of the built wheel and real runs on
  Chroma's chunking benchmark and the FastAPI docs:
  - **Security:** a key is never sent to an address a server redirects to; corpus links that point
    outside the folder are skipped; control and bidirectional characters from documents or models are
    escaped on the terminal, and model-written code holding them is refused; approved code is re-hashed
    before every run, its output files capped and its process group stopped on a timeout; replies are
    size-capped and malformed ones are one-line errors; report filters use no inline JavaScript; HTML over
    5 MB is skipped; GitHub Actions are pinned to commits and the review workflow takes its instructions
    from `main`.
  - **Never a traceback:** a wrong run id, an unreadable questions file, a folder that cannot be written,
    unknown metrics, categories, retrievers or rerankers, out-of-range settings and chunker sizes are one
    message, before the plan; missing Ollama models are named before any question is written; `models
    set` never writes a model that is not installed; one ragcourt at a time per working folder.
  - **Results:** among entries tied on dev, the higher dev score now beats a few tokens less (the Chroma
    run kept `dense` over a separably better `hybrid`), and a choice behind on held-out is pointed out;
    the doctor's verdict uses the categories its board ranks; questions are drawn from every document in
    turn, so one long changelog no longer supplies most of them; a quote with Markdown links is prose.
  - **Speed and use:** chunking and the near-duplicate check are linear in a document's length (4 MB: 80
    s, now 9 s); runs on your own questions alone (`--questions 0`) call no writer or judge, and the plan
    counts them; output is line-buffered; `--json` is offered where it works; audit lists skipped files.
