# 0009: When dev and held-out questions disagree

## Status

`accepted` (accepted by the maintainer 2026-11-29, proposed the same day; not yet built). The maintainer
chose options 2 and 4 below together. Part 5 of the decision (the dev score leaves out the categories the
boards leave out), found while writing the record, was added by the maintainer the same day (open question
0); it restores design §8.4 and §10.1 as written. Open questions 1 to 4 were answered by the maintainer the same day, each as proposed: no 120 per category now (decided after PR 3's re-scoring), no `dev_share` setting, time is not a tie-break, no ceilings or blames for the pipeline a board ranks higher. After review (2026-11-29) part 1 names only each board's own disagreement, with no best taken across boards. Touches design §6.4, §6.5, §6.8, §10.1, §13.2, §13.3, §16, §17 and
§18, and D-011, D-032, D-050 and D-057 points 1 and 2.

## Context

ragcourt chooses on dev questions and reports on held-out ones (§6.4, D-011): each step of the greedy
search keeps the top entry on dev, and every leaderboard number is from held-out questions, so the number
reported for the choice is not flattered by the choosing. Since D-057, when the held-out board ranks
another entry separably above the dev choice, the board prints a note: "on held-out questions X is
separably better than this choice; the dev questions could not tell them apart. Prefer it, or write more
questions". The final "Chosen pipeline" section, `results.json`'s `chosen` and `explain` name only the dev
choice.

Ten real runs on 2026-11-28/29 (documentation of prometheus, pandas, scikit-learn, the Rust book,
Kubernetes, React, Django, Redis, Docker and the Python standard library; default models and settings, 90
questions per category; `~/Projects/ragcourt-runs/`, REPORT.md and ISSUES.md there) showed how often that
note is the most important line of the run:

| Run | Step | Carried forward (dev) | Held-out board ranks higher, separably |
|---|---|---|---|
| kubernetes | rerankers | `recursive:size=256 \| - \| bm25 \| none`, 0.72 [0.69, 0.76] | `… \| bm25 \| llm`, 0.77 [0.73, 0.80], printed "Winner" three lines above |
| python-stdlib | embedders | `mxbai-embed-large`, 0.35 (top on dev, **not** tied) | `embeddinggemma`, 0.41 [0.36, 0.46], printed "Winner" |
| prometheus | embedders | `nomic-embed-text` (tied on dev with 2) | `mxbai-embed-large` |
| redis | chunkers | `fixed:size=256`, 0.38 | `markdown:size=512`, 0.46 |
| pandas | retrievers | `dense`, 0.62 | `bm25`, 0.73 |
| django | retrievers | `dense`, 0.59 | `bm25`, 0.67 |

Six of ten runs carried forward a choice the held-out board ranks separably lower; in five of them every
later board was built on it. On kubernetes the final pipeline is not the one the last board names as its
winner. On python-stdlib the note's own words are wrong: the dev questions did tell the two apart, in the
other direction. Eleven of the 40 boards named a winner (counted from the ten `rank.txt` files).

Two smaller problems showed in the same runs:

- **The tie note names a rule that did not decide.** "tied on dev with 1 more; kept the cheaper, then the
  higher on dev, then the smaller". Cost is dollars (`core/search.py`, `_tie_break`), every local model
  costs $0, so on a default run "cheaper" never decides: kubernetes kept `none` over the `llm` reranker
  and redis kept `llm` over `none`, both by dev score, both under "kept the cheaper". A reader takes it to
  mean no reranker.
- **`chosen_spec.embedder` names an embedder for a BM25 pipeline**, which uses none (its label shows `-`):
  the search carries the embedder forward for the next step and for blame's dense probes, and
  `results.json` writes the carried spec as it is. The test for "uses no embedder" is also written three
  ways: the label splits off parameters (`bm25:k1=1.2` shows `-`), while `flows/evaluate.py` and
  `flows/results.py` compare the whole spec with `"bm25"`, so `bm25:k1=1.2` would embed every chunk for
  nothing.

**Found while writing this record.** The dev score that chooses is not computed the way §10.1 says.
§10.1 chooses "by the overall score (the mean of the categories, §8.4)", and §8.4 leaves out a category too
few to rank. `core/search.choose` calls `ranked_categories(dev, 1)`: every category with at least one dev
question counts, each with the same weight. A `distractor` category of 1 dev question (six of the ten runs
had one) is a sixth of the dev score, and that one question scores 0 or 1, while every board leaves the
category out as too few to rank. On python-stdlib's embedder step it decided the choice: mxbai-embed-large
0.44 on dev against embeddinggemma 0.26 and nomic-embed-text 0.30, with the single dev `distractor`
question at 1.0 for mxbai-embed-large and 0.0 for the other two; without that category the dev scores are
0.33, 0.32 and 0.36. Recomputed from the saved evaluations of the ten runs (no model call; the top on dev
before the tie rule), scoring dev on the categories the boards rank changes 10 of the 40 step choices
(django twice, kubernetes, pandas twice, python-stdlib twice, redis, the Rust book twice),
including two of the six disagreements above: redis's chunker step would choose `markdown:size=512` and
django's retriever step `bm25`, the entries the held-out boards rank first.

## Problem

When the two halves of the evidence disagree, say so where the user reads the result, plainly enough that
nobody ships the pipeline the leaderboards rank lower without knowing; and make dev and held-out disagree
less often, at a cost that is stated.

## Options

1. **Leave it as it is.** The note under each board is there; the chosen pipeline is honest about its own
   numbers.
2. **Keep choosing on dev; name what the boards rank higher in the result** (chosen, with 4). The choice
   and its held-out number stay clean; the summary and `results.json` also name, for each board whose
   held-out top is separably above the dev choice, that top with its numbers (refined after review: per
   board only, no best taken across boards; see part 1).
3. **Choose on held-out when it disagrees.** Simple to read, but every reported number would then be the
   best of several on the same questions: the flattering that the split exists to prevent (D-011).
4. **Choose on one half instead of one third** (chosen, with 2). Dev intervals narrow by about a fifth
   (√(30/45) ≈ 0.82), so fewer ties are broken by rule and fewer dev choices are noise; held-out intervals
   widen by about a sixth (√(60/45) ≈ 1.15).
5. **Write more questions by default** (120 per category keeps 60 held-out with half for dev): the same
   gain without the wider intervals, at about a third more writing time (about 15 to 25 minutes on a
   default run). Left as open question 1.

## Decision

Options 2 and 4, and part 5 (found after the acceptance, above; added by the maintainer 2026-11-29).

### 1. The result names what the boards rank higher

The choice stays on dev at every step; AC 9 holds unchanged (changing only held-out results never changes
the chosen pipeline). What changes is what is said about it.

**A disagreement** is a step whose held-out board puts its top entry separably above the step's dev
choice, by that board's own paired bootstrap (§8.4): the test D-057's note already makes, one board at a
time. ragcourt does not pick a "best" across boards: taking the highest of about 15 configurations on
held-out questions and then testing it with an ordinary paired bootstrap would test after choosing, and
the interval would overstate the difference. So the result names, for each disagreement, the board's own
top, with its numbers.

The end of a run (kubernetes as it ran, before part 5):

```text
Chosen pipeline (on dev questions)
==================================
recursive:size=256,overlap=32 | - | bm25 | none        0.72 [0.69, 0.76] held-out

The leaderboards rank another pipeline higher
=============================================
step 4 (rerankers): recursive:size=256,overlap=32 | - | bm25 | llm   0.77 [0.73, 0.80] held-out
  Better than the chosen pipeline on this board's held-out questions by 0.04 […, …] (paired): separably.
  The dev questions tied them (0.81 and 0.81); the tie kept the higher on dev.
  ragcourt ranks it higher on held-out questions and could not tell them apart on dev ones; which to use
  is yours. Choosing it after reading this board makes its 0.77 flattered, and the chosen pipeline's 0.72
  is not. To settle it on new questions: ragcourt rank DOCS --questions 120.
```

and, when an earlier step disagreed (python-stdlib, recomputed with part 5, which makes
nomic-embed-text the dev choice of step 1):

```text
step 1 (embedders): embeddinggemma 0.41 [0.36, 0.46] against the chosen nomic-embed-text 0.35 [0.30, 0.40];
  on dev questions nomic-embed-text scored higher (0.36 against 0.32), so the two halves point opposite
  ways. Later steps were built on nomic-embed-text and never measured embeddinggemma with them:
  ragcourt rank DOCS --embedders embeddinggemma
```

The held-out numbers are the runs' own boards; the dev scores are recomputed from their saved evaluations;
the paired difference is left as `[…, …]` because `results.json` does not keep it today.

- Ceilings, blame, `explain` and the report stay about the chosen pipeline: it is the one whose numbers
  are unbiased. `explain`'s first line and the report's header say how many steps disagreed and point at
  the section.
- The note under each board keeps its place and gets two wordings: "the dev questions could not tell them
  apart" only when the two were tied on dev; otherwise "on dev questions this choice scored higher (a
  against b): the two halves disagree, which is what noise looks like at this size".
- `results.json` gains one optional key, one entry per disagreement, in step order:

  ```json
  "held_out_disagreements": [{"step": "reranker", "chosen": "…", "chosen_held_out": {"mean": 0.7246, …},
                              "better": "…", "better_held_out": {"mean": 0.7674, "low": 0.73, "high": 0.8045},
                              "difference": {"mean": …, "low": …, "high": …},
                              "dev": {"chosen": 0.81, "better": 0.81, "tied": true}}]
  ```

  The list is empty when no board disagrees, and the section is then not printed. The demo replays it
  like the boards.

### 2. The tie note names the rule that decided

`core/search.choose` returns, with the kept entry, which comparison kept it over the runner-up of the tie
(the order of D-057 is unchanged: cheaper, then higher on dev, then smaller, then first listed), and the
note prints that one with its numbers:

| Decided by | Note |
|---|---|
| cost | `(tied on dev with 1 more; kept the cheaper: $0.00 against $0.41 for the embeddings)` |
| dev score | `(tied on dev with 1 more; same cost ($0 each), kept the higher on dev: 0.71 against 0.70)` |
| size | `(tied on dev with 1 more; same cost and dev score, kept the smaller: 180 tokens per query against 410)` |
| order | `(tied on dev with 1 more; same cost, dev score and size, kept the first listed)` |

An unknown cost is said as unknown ("cost unknown for X, so it is not preferred"), never as cheaper. The
legend gets one line: "cost: dollars for endpoint embeddings; local models cost $0, and time is not a cost".

### 3. Half the questions choose

`core/split.assign_splits`: within each category, ordered by the hash of id and seed as today, the first
`n // 2` are dev (at least 1 when `n ≥ 2`), the rest held-out; an odd count gives the extra question to
held-out. Because the order is the same, **every question that was dev under one third stays dev**: no
question used to choose becomes one used to report.

What it costs, at the default 90 per category (45 dev and 45 held-out, was 30 and 60):

- **Wider held-out intervals**, about ×1.15; so does the smallest difference each category can tell apart
  (kubernetes `exact_term`: 0.11 would be about 0.13, inferred).
- **Fewer named winners**: more boards say "no significant difference". How many fewer is measured in PR 3
  by re-scoring the ten runs of 2026-11-28/29 from their saved evaluations with the new split (no model is
  called) and recorded in a history note, with the number of disagreements before and after.
- **A category needs 59 kept questions to rank** (30 held-out, `questions.min_held_out`; an odd count gives
  the extra question to held-out), not 45. In the
  ten runs this moves one category to "too few to rank": the Rust book's `exact_term`, 47 kept (32 held-out
  today, 24 after).
- **Dev choices are firmer**: dev intervals about ×0.82, so fewer ties are broken by rule.

`--quick` (20 per category) becomes 10 dev and 10 held-out, so its dev choice rests on 10 questions per
category, not 6 or 7. Its guard (`flows/run_plan.check_run`) refuses `--quick` when
`questions.min_held_out` is at most the quick held-out count, which is now 10, not 14; the count is
computed by the split's own function, `held_out_count(n)`, so the two cannot drift apart again. The plan's
sentence becomes "differences under about N points cannot be seen with 10 questions".

The legend's line "held-out: the two thirds of questions every number here comes from" is printed from the
results file's `questions.dev_share` (below), so an old run replayed by `explain`, `report` or `demo` keeps
saying "two thirds".

### 4. A pipeline without an embedder names none

- Whether a retriever uses vectors is said once, by the stage: `@retriever("bm25", uses_vectors=False)`
  (default `True`), and read through `stages.uses_vectors(spec)`, which parses the spec; 0007's wrappers
  ask their base. `types` (layer 0) cannot ask the registry, so the flow asks once, when it builds a
  `PipelineSpec`, and carries the answer: `PipelineSpec` gains `uses_vectors: bool = True`, which the label
  reads instead of comparing the name with `"bm25"`, and blame's `Facts` gains the same field, which
  replaces the `== "bm25"` / `!= "bm25"` tests in `core/blame/chunker.py` (`over_limit`, `diluted`),
  `core/blame/embedder.py` and `core/blame/retriever.py` (`keyword_only`). `flows/evaluate.py` and
  `flows/results.py` read the field too.
- `results.json`: `chosen_spec.embedder` and every `configurations[].spec.embedder` are `null` when the
  retriever uses no vectors. The embedder the search carried (the next step's, and the one whose dense
  ranks blame's probes compare with: `retriever.keyword_only`) is kept beside it as
  `probe_embedder: "nomic-embed-text"`, and the explain legend says what it was used for.

### 5. The dev score leaves out what the boards leave out

`choose` scores dev questions on the categories that the held-out boards rank: those with at least
`questions.min_held_out` held-out questions (when none has, all of them, as the boards do today), each
category's dev mean weighted equally, as §8.4 and §10.1 say. A category too few to rank then neither
chooses nor reports. The tie test on dev (the paired bootstrap) uses the same categories. The plan of
step-by-step choices changes on real corpora (10 of 40 steps in the ten runs, recomputed as above, before
the tie rule, each step on the entries it measured); PR 3 commits the script that recomputes it
(`scripts/rescore_runs.py`, reading only saved evaluations) with its history note, which records the
effect of parts 3 and 5 together and apart.

## Consequences

- Code: `core/split.py` (the share and `held_out_count`), `core/search.py` (the deciding comparison),
  `flows/results.py` (the two keys, `probe_embedder`), `io/rank_output.py` (the two sections, the notes, the
  legend), `io/explain_output.py` and `io/html_report.py` (one sentence each), `flows/run_plan.py` (the quick
  guard, `dev_share` in the plan), `io/question_file.py` (the `dev_share` header), `stages/__init__.py`
  (`uses_vectors`), `types/results.py` (`PipelineSpec.uses_vectors`, the label), `core/blame/facts.py`,
  `core/blame/chunker.py`, `core/blame/embedder.py`, `core/blame/retriever.py` (the `bm25` name tests),
  `flows/evaluate.py`.
- Design §6.4 ("one half `dev`, one half `held-out`, 45 and 45"), §6.5 (`dev_share`), §6.8 (45 and 45; the
  quick look's 10), §10.1 (each board's disagreement is named in the result; the tie note), §13.2, §13.3, §16 (new AC 56 to 60),
  §17, §18 (the limit "dev and held-out choices can disagree; the output says so" points here); D-011 and
  D-032 get a line pointing here; D-050 and D-057 points 1 and 2 are superseded in their wording.
- Docs: `docs/metrics.md`, `docs/questions.md`, `docs/configuration.md`, `docs/cli.md`; tutorial chapters
  10, 12, 14, 16 and 27 (they say "one third" and "two thirds"); README.
- The demo is recorded again (§13.1: a change in how numbers are made), with a new `recording.json`.

## Risks answered

- **Numbers are measured**: no number is moved from held-out to dev or back; each disagreement is tested
  on its own board only, never after picking a best across boards, and printed with the sentence that
  choosing it after reading the board flatters it; the effect of the new split on winners is
  measured on the ten runs before the docs quote it.
- **Search on dev, report on held-out** (AC 9): unchanged; the choice never reads held-out questions.
- **Blame stays code**: unchanged; `probe_embedder` only names what the probes already used.
- **Gold independent of chunking**: questions and quotes are untouched; only which half a question is in
  moves, by code, with no model call.
- **Files**: `held_out_disagreements`, `probe_embedder`, `questions.dev_share` are new
  optional keys. `chosen_spec.embedder` becomes `null` for lexical pipelines: a change of value, not of
  meaning (it always meant "the pipeline's embedder"; the old value was wrong), so `format_version` stays
  "1" and nothing reads the key today (`grep chosen_spec` finds only its writer); the CHANGELOG says so
  under "Fixed".
- **Nothing happens blindly**: the result says which pipeline the boards rank higher, why it was not
  chosen, and what to run; the tie note says the rule that decided.
- **Simplicity**: one comparison more in `choose`, two sections in the output, one keyword on a decorator;
  no new setting (the split share is not configurable, open question 2).
- Privacy, layers, generated code: untouched.

## Acceptance cases (design §16)

Five cases, 56 to 60.

56. **The result names what the boards rank higher.** On a fixture where the last step's dev choice is
    separably behind on held-out, the "Chosen pipeline" section is followed by one naming that board's top
    with both held-out scores, the paired difference from that board's own test, the step, the dev scores
    and the sentence that choosing it after reading the board flatters it; `results.json` holds
    `held_out_disagreements`; an earlier step's disagreement is listed with the command that would measure
    it; an entry that is highest on held-out across boards but not separably above the choice on its own
    board is not named; when no board disagrees the section is not printed and the key is `[]`; the chosen
    pipeline is the dev choice in every case.
57. **The tie note names the rule that decided.** Tied entries at $0 each print "same cost ($0 each), kept
    the higher on dev" with both dev scores; different costs print "kept the cheaper" with both costs; equal
    cost and dev score print "kept the smaller" with both sizes; "kept the cheaper" never appears when the
    costs are equal; a board note says "could not tell them apart" only when the two were tied on dev.
58. **Half the questions choose.** Every category of `n ≥ 2` questions has `n // 2` dev questions (at least
    one) and the rest held-out; every question dev under the one-third rule is dev under this one; a
    question file without `dev_share` is split again on reuse with no model call, says so, and is written
    back with `dev_share`; `--quick` is refused when `min_held_out` is 10 or less and accepted at 11; the
    legend of an old results file still says "two thirds".
59. **A pipeline without an embedder names none.** For `bm25` and `bm25:k1=1.2`, `chosen_spec.embedder` is
    `null` and `probe_embedder` names the carried embedder; evaluating `bm25:k1=1.2` embeds no chunk; a
    miss of a `bm25:k1=1.2` pipeline is never `chunker.over_limit`, `chunker.diluted` or an `embedder`
    mechanism, and can be `retriever.keyword_only`, exactly as for `bm25`.
60. **A category too few to rank does not choose.** On a fixture where one entry wins only the single dev
    question of a category with too few held-out questions, and another leads every ranked category on dev,
    the second is chosen; changing that one question's result changes no choice.

## Tests

- `tests/e2e/test_ac56_disagreements_named.py`, `test_ac57_tie_rule_said.py`, `test_ac58_half_dev.py`,
  `test_ac59_no_embedder_named.py`, `test_ac60_too_few_do_not_choose.py`, on the bundled corpus with the scripted model and the fake embedder;
  AC 56's fixture is a saved set of evaluations in `tests/fixtures/` whose held-out and dev numbers are
  hand-made to disagree, so the test does not depend on the corpus happening to.
- Unit: `assign_splits` on counts 0, 1, 2, 3, 90 and 91 (dev 0, 0, 1, 1, 45, 45), and the subset property
  for 1 to 200 questions; `choose`'s deciding comparison for each row of the table; `uses_vectors` for
  `bm25`, `bm25:k1=1.2`, `dense`, `hybrid` and a user's retriever.
- Files: `tests/fixtures/` gains a question file of the one-third split (no `dev_share`) and a results
  file without the new keys; both are read, the first re-split, the second rendered with its own legend.
- AC 9, 12, 17, 21 and 38 still pass; AC 38's expected text changes from 14 to 10 questions.

## Implementation plan (small pull requests, in order)

0. **The dev score leaves out the categories too few to rank** (`core/search.py`, one argument). AC 60.
   First, because it changes the most choices and is the smallest change.
1. **The tie note and the board note say what decided** (`core/search.py`, `io/rank_output.py`). AC 57.
2. **The disagreements** in the summary, `results.json`, `explain`, the report and the
   demo's replay. AC 56.
3. **Half the questions choose**: `core/split.py`, `held_out_count`, the quick guard, `dev_share` in the
   question file and the results, the legend from the file; the ten runs re-scored offline and recorded as
   a history note in `design/history/`, numbered when it lands (the effect of parts 3 and 5, together and apart: winners named,
   disagreements, chosen pipelines); the demo recorded again. AC 58.
4. **Lexical pipelines name no embedder**: `uses_vectors`, `probe_embedder`. AC 59.

Each follows `implement-change` and `sync-docs`. PR 4 is independent and may land first.

## Migration and compatibility

- **Question files** keep `format_version` "1". A file written before this change has no `dev_share`; on
  reuse its questions, quotes and ids are kept and their splits are computed again by the new rule (no
  model call, nothing written by a model changes), the header gains `dev_share: "1/2"`, and the run says:
  "These questions were split one third for choosing by an older ragcourt; they are now split in half
  (every question that chose before still chooses)". An older ragcourt reading a new file uses the splits
  stored in it, which are valid splits.
- **Results files** keep `format_version` "1" and stay readable: `explain`, `report` and `demo` read only
  the results file, which holds its own numbers; a file without `questions.dev_share` is labelled with one
  third. Old and new runs on the same questions are not comparable number for number (their held-out sets
  differ), and the CHANGELOG says so.
- **A run left unfinished** by an older ragcourt starts afresh on `--resume`, saying why: the plan gains
  `dev_share` ("1/2"), so the plan's hash differs from the older plan's, which has none, and the existing
  rule (a run whose plan changed starts afresh) applies; its questions and embeddings are reused.
- No flag, setting or stage name changes, so nothing is deprecated (`deprecate-and-migrate`).

## Open questions for the maintainer (answered 2026-11-29: each as proposed)

0. **Part 5** (found after the acceptance): the dev score leaves out the categories the boards leave out,
   as §8.4 and §10.1 already say. Proposed: yes, as PR 0. It is a fix of documented behaviour, but it
   changes about a quarter of the step choices on real corpora, so it is put to the maintainer here
   rather than made quietly. **Answered 2026-11-29: yes**: dev is scored on the categories the boards rank,
   and a category too few to rank is left out on dev too.
1. **120 questions per category** (60 dev, 60 held-out) as the new default, to win back the held-out
   intervals at about a third more writing time? Proposed: not now; first read PR 3's re-scoring of the ten
   runs.
2. **A setting for the share** (`questions.dev_share`)? Proposed: no; one rule keeps runs comparable.
   D-011 once proposed `--holdout 0.5` and it was never built.
3. **Time as a tie-break** after cost (the `llm` reranker costs about 2.7 s per query and $0): kubernetes
   and redis would then keep `none` whenever tied. Proposed: no; the note says time is not a cost, and the
   board shows latency.
4. **Should a pipeline a board ranks higher also get its ceilings and blames** in `explain`? Proposed: no; its numbers
   are flattered, and blame is for the pipeline the run stands behind.
