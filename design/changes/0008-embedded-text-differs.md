# 0008: The text embedded may differ from the span

## Status

`accepted` (accepted by the maintainer 2026-11-29, proposed the same day; not yet built). The owner's
answers take the record's recommendations: the context is shown to the generator and counts against the
budget; contexts are a search step of their own; a compressed pipeline returns only its top k; (context,
text) pairs from your own pipeline wait for a later record; `headings` joins the defaults only if measured
to help; the `llm` context asks before a long run like other long steps. Named by change 0007 (`changes/0007-more-stages.md`, accepted, being built on its
own branch), which deferred these stages to this record. Depends on two pieces 0007 builds: the injected
`embed` (its PR 6) and the cache of chat replies (its PR 7). Touches design §2, §4.2, §5, §7, §8.2, §8.3,
§9.1, §9.2, §9.4, §10.1, §11.4, §13.3, §16, §17 and §18.

## Context

Design §4.2 finds every chunk in its document; a chunker that "adds text (a heading prefix, a summary) or
reorders text cannot be evaluated in 0.1" (§18, D-010). That rule keeps gold exact: a hit is a span that
holds the quote's span (§8.2), and every token measure counts reference tokens of the source (§8.3). It also
shuts out three things many RAG pipelines do:

1. **Contextual chunk headers.** The document title and the heading path ("Install > Linux > From
   source") are put before each chunk before it is embedded and indexed, so a chunk that says "run
   `make`" can be found by a question about installing from source. LangChain's
   `MarkdownHeaderTextSplitter` puts the headings in metadata that users prepend; LlamaIndex prepends
   metadata to the embedded text by default; "contextual retrieval" has a chat model write one or two
   sentences that situate the chunk in its document, and prepends them.
2. **Table chunks that repeat the header row.** A long table cut into row groups, each with the header row
   and separator repeated, so every chunk still says what its columns are (`chonkie.table`). The repeated
   header is not contiguous with the rows in the source, so §4.2 cannot find the chunk.
3. **Extractive compression.** After retrieval, each returned chunk is cut down to the sentences that bear
   on the question (LangChain's `EmbeddingsFilter` over sentences, LlamaIndex's sentence postprocessors),
   so more chunks fit in the context window. The returned text is part of the chunk, no longer all of it.

The audit already flags the problem the first two solve: `context.no_heading` (a chunk under a heading
that does not hold it) and `split.table` (part of a table) are among the most frequent checks on real
documentation. In the audits of the ten real runs of 2026-11-28/29 (`~/Projects/ragcourt-runs/*/audit.json`,
every default chunker, 131,943 chunks) `context.no_heading` fired 91,491 times, `split.code` 41,277,
`cut.mid_sentence` 19,920 and `split.table` 3,331. Today ragcourt can say "this chunk lost its heading" but cannot measure the
usual fix.

## Problem

Let the text that is embedded, indexed and shown differ from the chunk's span, and the text returned be
less than the span, while keeping exact what makes ragcourt worth trusting:

- **gold** stays a span of the source, found verbatim, independent of chunking (AGENTS.md rule 5, §6);
- a **hit** stays "the source the pipeline returns holds the whole quote", decided on offsets;
- **`recall_at_budget`** and the other token measures cannot be won by text that is free (D-062 point 3:
  words that hold no quote count against precision and the budget);
- **blame** stays code, one cause per miss, and can say when the added context or the compression lost
  the question;
- the user sees, before any model call, **what each model is shown** (rule 7), including the added text.

## Options

1. **Leave it as it is.** The audit names the missing heading and the split table; the user cannot
   measure prepending them. A user can wrap their own system with `--pipeline` (change 0006), but every
   returned text with a prefix is "not text of your documents" and scores nothing.
2. **Fuzzy placement.** Accept any chunk text and place it by its longest part found in the source,
   treating the rest as added. Rejected: "verbatim" would stop being verbatim (D-010), a heading copied into
   the prefix would be placed at the heading, and which part is "added" would be a guess.
3. **Let a chunker return pairs** (`(span text, added text)`). Every chunker would need to know about
   context, and comparing one chunker with and without headers would mean two chunkers. Blame could not
   tell "the headers hurt" from "the cut differs".
4. **Two new stage kinds, each one function, with what they add kept apart from the span** (chosen): a
   `context` stage adds text before each chunk of any chunker; a `compressor` stage keeps parts of each
   returned chunk. The span stays what is scored; the added text is indexed and shown and counted, never
   scored as source.

## Decision

Option 4.

### Three texts per chunk

| Text | What it is | Used for |
|---|---|---|
| **span** | the chunk as today: found in the source by §4.2 | hits, graded relevance, every quote-token count; `explain --show` boundaries |
| **context** | text a `context` stage put before the chunk: may be any text; never searched for gold | counted in the chunk's tokens (precision, IoU, budget); shown in the audit and `explain` |
| **indexed text** | `context + "\n\n" + span text` (just the span text when the context is empty) | what the embedder embeds, what `bm25` indexes, what the reranker is shown, what the embedding cache is keyed by (`sha256` of it, §10.2) |

A `compressor` returns, per returned chunk, the **kept parts**: sub-spans of the span. What the pipeline
returns is then the context followed by the kept parts.

### The `context` kind

```python
from ragcourt.stages import context

@context("headings")
def headings(
    text: str, spans: list[tuple[int, int]], structure: Structure, document: str, title: bool = True
) -> list[str]:
    """The heading path above each chunk, with the document's first heading first when ``title``."""
```

- Signature `(text, spans, structure, document) -> list[str]`: the document's text, the spans the
  chunker's strings were found at (§4.2), the document's `Structure` (headings, tables, code blocks, as
  `types/audit.py` defines it) and the document's id (its path relative to the corpus folder, §2). Both
  are computed by the flow and **injected**, as `client` and `embed` are (§3.1): a stage imports no
  `core`, and the audit and the `headings` context read headings by the same rules.
- `Structure.headings` gains a **level** per heading (today it holds spans only: `types/audit.py`,
  `core/structure._headings`). Computed in `core/structure.py` and shared with the audit: an ATX heading's
  level is its count of `#`; an HTML `h1`–`h6` (already read as `#` lines, §4.1) the same; a setext
  heading's level is set by the order in which each underline character first appears in the document,
  as reStructuredText does (the first underline style seen is level 1, the next new one level 2); a
  Markdown setext `===` and `---` keep levels 1 and 2. `context.no_heading` is unchanged by it. It returns one string per span, `""` for none. A different count is refused with a message naming
  the stage, as a chunk not in the source is (§4.2).
- Built-ins (one file each, `stages/contexts/`):

  | Name | Adds | Model | Cost |
  |---|---|---|---|
  | `none` | nothing (the default; today's behaviour) | — | — |
  | `headings` | `Title > Section > Subsection`: the headings whose sections contain the span's start, outermost first, as their source lines without the `#` marks; with `title=false`, without the document's first heading | — | ms |
  | `title` | the document's first heading, else its file name (from the injected `document`) | — | ms |
  | `table_header` | for a span that starts inside a table below its header row: the header row and its separator line, as in the source | — | ms |
  | `llm` | one or two sentences a chat model writes to situate the chunk in its document ("contextual retrieval"); prompt `prompts/context.llm.txt`; replies cached in 0007's chat cache, keyed by the prompt's hash, the document's hash and the span | the `context` role (default: the writer's model) | one chat call per chunk: about 1,000 to 7,000 calls on 1 to 7 MB of documents with 256-token chunks, 0.5 to 4 hours on the owner's GPU at about 2 s per call (inferred), once per chunking |

  `table_header` reproduces `chonkie.table` as a pair: the chunker cuts the rows, the context repeats the
  header. A library splitter that prepends headings (LangChain's `MarkdownHeaderTextSplitter` with its
  header metadata put back in the text, LlamaIndex's metadata prefix) is adapted the same way: its splitter
  gives the spans, `headings` gives what it prepends, and the adapter's test checks that the indexed text
  equals the library's own output, up to whitespace, on the bundled corpus.
- A user's own context is one file in `ragcourt_stages/`, like any stage (§7.2).

### The `compressor` kind

```python
from ragcourt.stages import compressor

@compressor("sentences")
def sentences(query: str, text: str, embed: Embed, keep: int = 3) -> list[str]:
    """The ``keep`` sentences of the chunk most similar to the query, in their order in the chunk."""
```

- Signature `(query, text) -> list[str]`, with `embed` or `client` injected when declared. `text` is the
  chunk's span text (never its context). Each returned string must be found in `text`, in order, by the
  rules of §4.2 (exact, then whitespace-insensitive), so a compressor can only remove. A string not found is
  refused with `ChunkNotInSource` naming the compressor, the question's id and the string's first 80
  characters. An empty list is allowed: the chunk keeps its rank and returns nothing.
- It runs on the top `k` chunks after the reranker, the chunks a generator would be given. A pipeline with a
  compressor returns those `k` and nothing after them, so `recall_at_budget` reads at most `k` compressed
  chunks where an uncompressed pipeline may read on past `k` (open question 3). That is never in the
  compressor's favour.
- Built-ins (`stages/compressors/`):

  | Name | Keeps | Model | Cost |
  |---|---|---|---|
  | `none` | everything (the default) | — | — |
  | `bm25_sentences:keep=3` | the `keep` sentences (reference sentence rules, D-043) with the highest BM25 score for the query among the chunk's sentences | — | ms |
  | `sentences:keep=3` (or `threshold=0.5`) | the sentences most similar to the query by the step's embedder, through the injected `embed` and the cache (each sentence of the corpus is embedded once per embedder) | the step's embedder | one embedding per sentence, once: about the cost of 0007's `semantic` chunker |
  | `llm:keep=3` | the sentence numbers a chat model picks from the numbered sentences of the chunk; the text is never rewritten; prompt `prompts/compressor.llm.txt`; cached | the `reranker` role's model | one chat call per question per chunk in the top k: about 2,700 calls for 540 questions, 1 to 2 hours (inferred); free on later runs |

- Rejected: token-level pruning (LLMLingua and its kind: the result is not a sequence of sentences of the
  source, so no quote can be found in it) and abstractive summaries (not source text). Both stay in §18.

### How each number stays exact

Represented in `types`: `Chunk` gains `context: str = ""` and `kept: tuple[Span, ...] | None = None`
(`None`: the whole span). All of §8 then reads one function, `core/relevance.chunk_tokens(chunk)`, instead of
the span's tokens:

- **Hit** (§8.2): a returned chunk is a hit when one of its **kept runs** holds the whole quote. A kept run
  is a maximal sequence of kept parts with only whitespace between them in the source, so two adjacent kept
  sentences count as one. Without a compressor the only run is the span: today's rule. A quote that only
  appears in a context (a heading copied into `headings`) is never a hit: the context is not searched.
- **Graded relevance** (nDCG): the share of the quote's reference tokens inside the kept parts. The ideal of
  nDCG stays the best `k` chunks of the chunking, uncompressed, so compression cannot raise its own ideal.
- **Token counts** (precision, IoU, `recall_at_budget`, `tokens_per_query`): a chunk's tokens are its
  context's reference tokens followed by the reference tokens of its kept parts. The context's tokens are
  counted the way change 0006 counts the words of a text with no place (D-062 point 3): as tokens of a
  pseudo-document of their own, one per chunk (`"\0context:<chunking>:<index>"`), so they are never quote
  tokens and the same context returned by two chunks is counted twice, because it is read twice. In
  `recall_at_budget` each chunk is read in that order, context first, and the last chunk is cut at the
  budget as today; overlapping spans are still counted once.
- **Sizes** (§4.3): chunk sizes, `size.over_limit` and the input limit are counted on the indexed text,
  which is what the embedder reads. A chunker's `size` parameter still sizes the span; the context comes on
  top, and the audit says how much.

So `headings` can only help a pipeline's score by finding the right chunk more often; it pays for every
word it adds, in the budget and in precision.

### The search

Two steps join the greedy search of §10.1, each varying one stage, so each gives blame alternatives
(§9.3; for contexts, `confirmed` needs the extra configuration of the blame section):

```text
1. embedders   2. chunkers   3. contexts   4. retrievers   5. rerankers   6. compressors
```

- **Contexts**, after chunkers: the best chunker with `none` and each candidate context; the default
  candidates are `none` and `headings`, if the measurement of PR 7 says `headings` changes a winner or a
  blame on at least one of history/0004's corpora and the bundled corpus (0007's rule for a default);
  otherwise `none` only, and the step is skipped. Cost of `headings`: one more embedding of one chunking,
  about 1 to 3 minutes on 1 to 7 MB (inferred from 44 to 107 chunks/s).
- **Compressors**, last: `none` and each candidate; no default candidate, so the step is skipped unless
  `--compressors` or `ragcourt.toml` names one.
- A skipped step prints one line ("contexts: only `none`; skipped") and has no board. Flags and settings:
  `--contexts LIST`, `--compressors LIST`, `[search] contexts`, `[search] compressors`.
- The label grows only when a stage is set: `markdown:size=512 +headings | nomic-embed-text | dense | llm`
  and `… | llm >sentences:keep=3`. A pipeline with neither has today's label, so old results and new ones
  name it the same way.

### Blame

| Mechanism | Stage, placed | Holds when | Evidence | Fix |
|---|---|---|---|---|
| `chunker.context` | chunker, after `over_limit`, before `diluted` | a chunk holds the quote; with its context it is not in the top 50, and the same chunking with context `none` has it in the top 50 | both ranks; the context text | context `none`: `confirmed` when the chosen pipeline with context `none` was measured (below), else `indicated` from step 3's rank |
| `compression.dropped` | a new stage, `compression`, checked last | a chunk in the top k held the whole quote before the compressor, and no kept run of it does | the quote's sentences the compressor dropped; what it kept | compressor `none` or a larger `keep` (measured in step 6, so `confirmed`) |

- `chunker.over_limit` counts the quote's token position in the **indexed** text, so a context that
  pushes the quote past the limit is said: "the context takes 41 of the 512 tokens the embedder reads".
- `chunker.diluted` compares the quote alone with the indexed text, as embedded.
- `compression.dropped` holds only when the chunk was in the top k, so no `ranking` mechanism holds for
  that question: one cause per miss stays true. The ceilings (§9.2) gain one level when a compressor is
  chosen, **hit@k before compression**, between the retrieval ceiling and hit@k; they stay
  non-increasing.
- Probes (§9.4) gain one: the rank of the chunk with context `none`, which step 3 already measured.
- Steps 4 to 6 may change the retriever and the reranker after step 3, so step 3's `none` entry can
  differ from the chosen pipeline in more than the context, and §9.3 allows `confirmed` only for a
  configuration that differs in the blamed stage alone. So when the chosen pipeline has a context, the
  run measures **one more configuration at the end**, the chosen pipeline with context `none`, as step 6
  always includes compressor `none`. It costs no new embedding (step 3 embedded that chunking with that
  embedder) and, with an `llm` reranker, one reranker pass. It appears on no board, is kept in
  `results.json` beside the others, and the plan names it.

### The audit

`ragcourt audit DOCS --chunker 'markdown:size=512' --context headings` (repeatable, `none` by default):

- `context.no_heading` and `split.table` are computed on the span as today, and each gets a column "fixed
  by the context": `context.no_heading` is fixed when the context holds the heading line's text;
  `split.table` when the context holds the table's header row. "830 chunks lose their heading; the
  `headings` context gives it back to 812."
- `size.*` and the size summary are on the indexed text; one more line per chunker: "context: median 9
  tokens, p95 23, 6% of the indexed tokens".
- `--show DOC` prints each chunk's context before its start mark: `⟦12 +"Install > Linux"⟧`.
- `cut.mid_sentence`, `duplicate.near` and `boilerplate.repeated` stay on the span: they describe the
  cut, not what is added. (Near-duplicates for `retriever.crowded` and `ranking.duplicates` stay on spans
  too.)

### What each model is shown

The plan (§10.3) and each role's "is shown" column say it, before any call:

| Model | Shown |
|---|---|
| embedder | the indexed text: "each chunk with its heading path before it" |
| `bm25` | (no model) indexes the indexed text |
| `llm` reranker | the indexed text of each candidate, cut to 1,200 characters as today (a compressor runs after it) |
| `llm` context | the chunk and its document, cut to the 4,000 characters around the chunk; it returns one or two sentences; it is never shown a question, a quote or a score |
| `llm` compressor | the question and the chunk's numbered sentences; it returns sentence numbers |
| writer, judge | unchanged: documents' windows, questions and quotes; never a chunk, a context or a compressed text |

Model-written contexts are kept with the chunking in the run's folder and shown by `explain` beside each
miss, so a user reads exactly what was embedded. `prompts show context.llm` and `compressor.llm` print the
two new prompts; replacing them works as for every prompt (§6.6).

### Your own pipeline

Unchanged in this record (open question 4): a returned text with a prefix is still "not text of your
documents".

## Consequences

- Two stage kinds, `context` and `compressor`, with decorators in `stages/__init__.py`, signatures in
  `types/stages.py`, and folders `stages/contexts/` (4 built-ins and `llm`) and `stages/compressors/`
  (3 built-ins and `llm`), each file under 100 lines; two prompts; `PipelineSpec` gains `context` and
  `compressor` (default `"none"`); `Chunk` gains `context` and `kept`; `Structure` (`types/audit.py`) gains heading levels, computed in
  `core/structure.py`; `core/relevance.py` gains
  `chunk_tokens` and kept runs; `core/blame/chunker.py` one mechanism; `core/blame/compression.py` one
  mechanism; `core/search.py` two steps.
- "Four kinds" becomes six kinds ragcourt runs, plus `pipeline`: design §2, §7.1, §7.3, §9.1 (a fifth
  blame stage, `compression`), §10.1 (six steps), §13.1 (`--contexts`, `--compressors`, `audit
  --context`), §16 (AC 17 says six steps, and a skipped step is named), §17, §18 (the limit "chunkers must
  return text found in the source" is narrowed: the span must be; added text goes in a context).
- `docs/stages.md` (two kinds, their tiers by 0007's rules: `none`, `headings`, `title`, `table_header`,
  `bm25_sentences` tier 1; `sentences` tier 1; both `llm` stages tier 3), `docs/metrics.md` (how context
  and kept parts are counted, with a worked example), `docs/blame.md`, `docs/audit.md`, `docs/cli.md`,
  `docs/privacy.md` (the `llm` context sends windows of documents to the configured chat model, as the
  writer does), a tutorial chapter on contextual chunking, and `examples/contextual_headers.py`.
- A run with every default is as today until PR 7's measurement adds `headings`; with it, about 1 to 3
  minutes more.

## Risks answered

- **Numbers are measured** (§8): every token added is counted; nothing added is ever a hit; compression
  is never allowed to read past `k`; the defaults change only by measurement.
- **Blame stays code**: two mechanisms from ranks and offsets that the run already measured; one cause per
  miss, since `compression.dropped` needs the chunk in the top k and the ranking mechanisms need it below.
- **Gold independent of chunking**: questions, quotes and splits are untouched; contexts and compressed
  texts are never shown to the writer or the judge; a quote is searched only in the source.
- **Layers**: the stages import only the registry and `stages/splitting`; `Structure` (layer 0 type) is
  injected by the flow; `core` stays pure; `check_layers.py` needs only the two new stage folders.
- **Privacy**: the two `llm` stages use the one client and the configured model; nothing new leaves the
  machine without an endpoint.
- **Files**: `context`, `compressor`, a chunk's `context` and kept parts, and the new ceiling are optional
  keys of `results.json`; `format_version` stays "1"; stage names and check codes keep their meaning; the
  embedding cache is keyed by text, so indexed texts get their own entries without a layout change.
- **Nothing happens blindly**: the plan names each context and compressor, the models, their prompts and
  calls; model-written contexts are kept and shown.
- **Generated code**: none.
- **Simplicity**: each stage is one file at a new but ordinary extension point; one representation
  (`context`, `kept`) carries both features through §8 and §9; no class hierarchy, thread or database.
  The smaller option (contexts only, no compressors) is PRs 1 to 4 and 7 on their own.

## Acceptance cases (design §16)

50. **Added text never counts as source.** With context `headings`, every question, quote and split is
    unchanged; a quote found only in a context is not a hit; `hit_at_k`, `recall_at_k` and `ndcg_at_k`
    equal their hand-worked values on the spans, and token precision, IoU and `recall_at_budget` equal
    theirs with each chunk's context tokens counted (context first, counted per chunk returned).
51. **Models are shown what the plan says.** With a recording fake embedder and scripted reranker, the
    texts embedded and ranked are `context + "\n\n" + span text`; the plan names the context before any
    call; a second identical run makes no embedding call.
52. **The audit says what the context fixes.** On the bundled corpus, `audit --context headings` reports
    `context.no_heading` and `split.table` with the counts the context fixes, sizes on the indexed text,
    and the context's share of tokens; `--show` prints each context before its chunk.
53. **A compressor only removes.** A compressor returning a string not in its chunk is refused with
    `ChunkNotInSource` naming it; a hit needs one kept run to hold the whole quote (two adjacent kept
    sentences hold a quote across them; a gap does not); a compressed pipeline's metrics read only its
    top k, with only the kept tokens counted.
54. **Blame names the context and the compression.** `chunker.context` and `compression.dropped` fire on
    their planted cases and not on their near misses; `chunker.over_limit` counts the context's tokens
    in the quote's position; a `chunker.context` blame is `confirmed` only when the chosen pipeline with
    context `none` was measured and hits the question; every miss still has exactly one cause; the
    ceilings stay non-increasing.
55. **Model-written context is shown and paid once.** An `llm` context run names its model, prompt and
    number of calls in the plan, keeps every context with the run and shows it in `explain`, is never
    sent a question or a quote, and makes no chat call on a second identical run.

## Tests

- Default suite: AC 50 to 55 in `tests/e2e/` on the bundled corpus with the fake embedder and the scripted
  model. Hand-worked metric fixtures in `tests/unit/test_metrics.py` for a chunk with a 3-token context
  and a chunk with two kept parts (one run, then two runs with a gap). Unit tests per context
  (`headings` on ATX, setext and HTML headings, and on nested reStructuredText setext levels (`===`,
  then `---`, then `~~~`, then `---` again, which is level 2); `title` with no heading falls back to the
  document's id; `table_header` on a Markdown and an HTML table; a span
  before the first heading; an empty document) and per compressor (`keep` larger than the sentences; a
  chunk of one sentence; Unicode). A contract test for each kind: one string per span, deterministic;
  every kept string found in its chunk; context `none` and compressor `none` give exactly today's
  results file on the bundled corpus (so the change is invisible until used).
- Planted cases in the bundled corpus for `chunker.context` (a section whose heading path is about another
  subject than its text) and `compression.dropped` (a quote whose first sentence shares no word with the
  question), each with a near miss.
- `tests/real/`: the `llm` context and the `llm` compressor once with a real chat model (`real-model-tests`),
  recorded as fixtures for the scripted model; the measurement of `headings` as a default (PR 7) recorded
  as a history note.

## Implementation plan (small pull requests, in order)

1. **Counting added and kept text** (no new stage): `Chunk.context`, `Chunk.kept`, `chunk_tokens`, kept
   runs, every metric of §8.3 through them; hand-worked fixtures. No output changes. AC 50 (metric part),
   AC 53 (metric part).
2. **The `context` kind** with `none`, `headings`, `title`, `table_header`; heading levels in
   `Structure`; `Structure` and the document id injected; the
   indexed text embedded and indexed; `PipelineSpec.context`, the label, the results keys; step 3 of the
   search; `--contexts`. AC 50, 51.
3. **The audit with contexts**: `audit --context`, the "fixed by the context" columns, sizes on the indexed
   text, `--show`. AC 52.
4. **Blame with contexts**: `chunker.context`, `over_limit` and `diluted` on the indexed text, the probe,
   and the chosen pipeline measured with context `none`. AC 54 (context part).
5. **The `compressor` kind** with `none`, `bm25_sentences` and `sentences` (needs 0007's `embed`);
   `compression.dropped`, the new ceiling, step 6, `--compressors`. AC 53, 54.
6. **The two `llm` stages** (needs 0007's chat cache and change 0010's reply caps), their prompts, the
   `context` role. AC 55.
7. **Measurement**: `headings` and `table_header` on history/0004's corpora, the ten corpora of 2026-11-28/29 and the bundled corpus;
   `headings` joins the defaults only if it changes a winner or a blame; history note in `design/history/` (numbered when it lands); design §17 and §18.

## Migration and compatibility

Nothing changes for an existing run: with `none` for both stages (the defaults until PR 7), the results
file is the same as today's (tested), labels are unchanged, and the question file is untouched. New keys in
`results.json` are optional, so `format_version` stays "1" and older results stay readable. The embedding
cache needs no migration. `ragcourt.toml` gains two optional keys under `[search]` and one role,
`context`.

## Open questions for the maintainer (answered 2026-11-29: each as proposed)

1. **Is the context also given to the generator?** Proposed: yes, and its tokens count against the
   budget and precision. The alternative, a `shown=false` option (indexed only, the generator reads just
   the span), is what some pipelines do; it would make contexts free in the budget, so it would need its
   own label on the board.
2. **Six search steps, or contexts folded into the chunker step** (each chunker tried with each context)?
   Proposed: a step of its own, which costs one board and keeps `confirmed` blame for contexts; folding
   them in multiplies the chunker step by the number of contexts.
3. **Compression and the budget past k.** Proposed: a compressed pipeline returns only its top k, so its
   `recall_at_budget` never reads past k. Compressing every rank to `depth` instead would be fairer to
   code-based compressors, but makes the `llm` compressor cost 50 calls per question.
4. **Your own pipeline with a prefix** (change 0006): let `@pipeline` return `(context, text)` pairs, so
   a system that prepends headings can be scored with this record's rules? Proposed: a later, small record;
   it changes what the user's function returns.
5. **`headings` in the defaults**, if its measurement agrees (as `bge-m3` in 0007)? Proposed: yes.
6. **The `llm` context's cost** (one call per chunk, 0.5 to 4 hours) puts it in tier 3. Should the plan
   refuse it without `--budget-minutes`, or only ask as for any long run? Proposed: only ask.
