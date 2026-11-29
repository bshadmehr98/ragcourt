# The ragcourt tutorial

Learn RAG retrieval and ragcourt together, from zero. Each chapter explains one idea in plain words,
shows it on a small concrete example (usually the bundled Larkspur documents), and ends with the next
chapter to read. No earlier knowledge of RAG is assumed; you need to read Python a little.

The tutorial has four parts, written to be read in order, because each builds on the one before:

1. **RAG from zero**: what retrieval-augmented generation is and every idea it rests on: documents and
   tokens, chunking, embeddings, keyword and hybrid search, reranking, k and the context budget, test
   questions, metrics and honest statistics. True of any RAG system, not only ragcourt.
2. **How ragcourt measures**: the audit, how test questions are written and checked, the judge, the
   greedy search and its leaderboards, and the blame of every missed question.
3. **Making it yours**: models and setup, everyday commands and settings, stages of your own, your own
   retrieval system, doctor, files and long runs, privacy.
4. **In practice**: what real runs on real documents showed, and a glossary.

For exact flags, settings and file formats, use [the reference](../docs/README.md) beside it.

## Where to start

- **New to RAG?** Read in order, from chapter 1.
- **Know RAG, want to use ragcourt?** Chapters 2, 13, 16, 17 and 18, then 19 and 20.
- **Want ragcourt to measure your existing system?** Chapters 2, 16 and 22.
- **Want to plug in your own code?** Chapter 21.

## 1. RAG from zero

| | |
|---|---|
| [1. What RAG is, and why retrieval fails](01-what-is-rag.md) | the two moves of RAG, the four stages of retrieval, how each loses an answer |
| [2. Install ragcourt and see it work](02-install-and-first-run.md) | install, `ragcourt demo`, every command offline with the fakes, a first real run |
| [3. Documents, text and tokens](03-documents-and-tokens.md) | documents as text, spans, tokens and reference tokens, the input limit |
| [4. Chunking](04-chunking.md) | why chunks, size and overlap, the built-in chunkers, specs, the one rule |
| [5. Embeddings and vector search](05-embeddings.md) | vectors, cosine similarity, dense search, limits and prefixes, which embedders |
| [6. Keyword search with BM25](06-keyword-search.md) | how BM25 scores, what it finds that dense search misses, and the reverse |
| [7. Hybrid search](07-hybrid-search.md) | reciprocal-rank fusion of dense search and BM25, and its weights |
| [8. Reranking](08-reranking.md) | a second, closer look at the candidates; the rerankers; earning their cost |
| [9. k, depth and the context budget](09-k-and-budgets.md) | how much the model reads, and why `recall_at_budget` is the default |
| [10. Evaluating retrieval](10-evaluating-retrieval.md) | test questions, gold answers as spans, hits, what makes a question useless |
| [11. The metrics, one by one](11-metrics.md) | seven metrics on one worked example, and which to rank by |
| [12. Held-out questions, intervals and ties](12-honest-numbers.md) | dev and held-out, the bootstrap, "no significant difference", too few to rank |

## 2. How ragcourt measures

| | |
|---|---|
| [13. The audit](13-the-audit.md) | the eight checks of how chunks were cut, measured and estimated sizes, CI |
| [14. Writing and checking questions](14-writing-questions.md) | windows, the six kinds, the filters, how many, your own questions |
| [15. The judge and its self-test](15-the-judge.md) | what the judge is asked and shown, its 40-case test, its prompts |
| [16. Ranking](16-ranking.md) | the plan, the greedy search, reading a leaderboard, a quick look, how long it takes |
| [17. Why a question was missed](17-why-questions-fail.md) | the sixteen causes, stage by stage, and the probes that tell them apart |
| [18. Confirmed or indicated, fixes and ceilings](18-confirmed-and-ceilings.md) | evidence levels, where fixes come from, what each stage costs |

## 3. Making it yours

| | |
|---|---|
| [19. Models, roles and setup](19-models-and-setup.md) | the five roles, `setup`, `models set`, endpoints and prices |
| [20. Everyday use](20-everyday-use.md) | every command, the flags, `ragcourt.toml`, exit codes |
| [21. Your own stages](21-your-own-stages.md) | a chunker, embedder, retriever or reranker in one file |
| [22. Your own retrieval system](22-your-own-pipeline.md) | measure the system you already have with one function |
| [23. Doctor](23-doctor.md) | a model suggests a chunker; it is shown, approved, isolated, measured |
| [24. Files, the cache and long runs](24-files-and-long-runs.md) | `.ragcourt/`, what makes later runs fast, resume, budgets |
| [25. Privacy and safety](25-privacy-and-safety.md) | what leaves your machine, keys, trusted folders, nothing blindly |

## 4. In practice

| | |
|---|---|
| [26. Real runs](26-real-runs.md) | what we tested with real models on real documents, and what we saw |
| [27. Glossary](27-glossary.md) | every word, with the chapter that explains it |

Every Python example in these chapters runs offline and is run by ragcourt's tests
(`tests/e2e/test_docs.py`), so what you read is what the code does. The fakes they use are not real
models: for real-looking numbers the chapters quote the recorded run of `ragcourt demo` and the real runs
of chapter 26.
