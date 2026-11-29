# 27. Glossary

Every word the tutorial and ragcourt's output use, with the chapter that explains it.

| Word | Meaning | Chapter |
|---|---|---|
| **also seen** | a later cause that also holds for a miss; printed after the one cause | 17 |
| **audit** | checks of how chunks were cut, by code, with no chat model | 13 |
| **BM25** | keyword search: chunks score by the question's words they share, rare words more | 6 |
| **blame / cause** | the stage and mechanism that lost a missed question, such as `chunker.split` | 17 |
| **bootstrap** | redrawing the questions at random, with replacement, to see how much a score could vary | 12 |
| **budget (context)** | how many tokens the language model reads; `recall_at_budget` counts within it | 9 |
| **budget (run)** | a limit of minutes or dollars a run must stay under | 24 |
| **cache** | the stored vectors of every text already embedded, so it is never embedded again | 5, 24 |
| **ceiling** | the share of questions still answerable after a stage: chunker, retrieval, hit@k | 18 |
| **check** | one audit rule with a stable code, such as `cut.mid_sentence` | 13 |
| **chunk** | a piece of a document, the unit a retriever returns | 4 |
| **chunker** | the stage that cuts documents into chunks | 4 |
| **closed-book answer** | the writer's answer to a question *without* the documents, to drop questions a model knows | 14, 15 |
| **confirmed / indicated** | a cause backed by a measured alternative that finds the question / by the probes only | 18 |
| **cosine similarity** | how close two vectors point: 1 the same direction, 0 unrelated | 5 |
| **dense retrieval** | search by the embedder's vectors: by meaning | 5 |
| **depth** | how many chunks the retriever returns (50) | 9 |
| **dev / held-out** | questions used to choose (one third) / to report (two thirds) | 12 |
| **distractor** | a question worded like a look-alike passage that does not answer it | 14 |
| **doctor** | a model's suggestion of chunkers (and maybe its own code), then measured | 23 |
| **document** | one source file, loaded as text, with an id (its path) | 3 |
| **embedder / embedding** | a model turning text into a vector / that vector | 5 |
| **endpoint** | a model server other than Ollama (OpenAI-compatible), named `endpoint:NAME/MODEL` | 19 |
| **estimated / measured** | a size from characters / 4 / from the embedder's own token count | 3, 13 |
| **gold quote** | the exact text from your document that answers a question | 10 |
| **greedy search** | choosing one stage at a time, keeping the best so far | 16 |
| **hit** | a chunk that holds the whole gold quote | 10 |
| **hybrid** | dense search and BM25 merged by reciprocal-rank fusion | 7 |
| **HyDE** | searching a passage a chat model wrote as if it answered the question (`hyde`) | 7 |
| **indicative** | a board whose every kind of question is too few to rank: numbers, no winner | 12 |
| **input limit** | the most tokens an embedder reads; the rest is ignored silently | 3 |
| **interval** | the range a score would likely fall in with other questions like these (95%) | 12 |
| **judge** | the model that filters questions, after passing its self-test | 15 |
| **k** | how many chunks the language model reads (5) | 9 |
| **kind / category** | the kind of a question, each testing one weakness: paraphrase, keyword, exact_term, distractor, negation, numeric, user | 14 |
| **late interaction** | scoring by matching each question word's vector with a passage's word vectors (`colbert`) | 8 |
| **leaderboard** | one search step's pipelines, ranked, with intervals | 16 |
| **level** | what was run of a stage: supported (contract-tested offline), smoke-tested (run once for real), measured (ranked in a recorded run); never which is better | 19 |
| **metric** | a number from 0 to 1 scoring one retrieval | 11 |
| **miss** | a held-out question with no hit in the chosen pipeline's top k | 17 |
| **MMR** | maximal marginal relevance: re-ordering results so near-duplicates do not fill the top (`mmr`) | 7 |
| **no significant difference** | two entries whose paired difference interval contains 0: no winner | 12 |
| **overall** | the mean of the per-kind means: every kind weighs the same | 12 |
| **overlap** | tokens a chunk repeats from the previous one | 4 |
| **paired difference** | the difference of two pipelines on the same questions; decides ties | 12 |
| **pipeline** | one chunker, embedder, retriever and reranker together | 1 |
| **plan** | what a run will do, which models, and how long, printed before any model is called | 16 |
| **prefix** | a marker some embedders want before questions or passages | 5 |
| **probe** | an extra measurement made to tell causes apart | 17 |
| **quick look** | `rank --quick`: 20 questions per kind, the misses, no winner | 16 |
| **RAG** | retrieval-augmented generation: find passages, then let a model answer from them | 1 |
| **reciprocal-rank fusion** | merging ranked lists by `1 / (60 + rank)` | 7 |
| **reference tokens** | words and punctuation, counted the same for every model | 3 |
| **reranker** | the stage that re-orders retrieved chunks | 8 |
| **retriever** | the stage that finds candidate chunks for a question | 5, 6, 7 |
| **role** | a job a model does: writer, judge, embedders, reranker, doctor | 19 |
| **run** | one `rank`: its plan, its results, its folder in `.ragcourt/runs/` | 24 |
| **self-test** | 40 labelled cases a judge must agree with (90%) before it is used | 15 |
| **smallest difference** | the smallest gap a board's questions can tell apart | 12 |
| **span** | a start and end position in a document | 3 |
| **sparse retrieval** | ranking by learned per-word weights, a trained cousin of BM25 (`sparse`, SPLADE) | 6 |
| **spec** | a stage and its parameters: `recursive:size=256,overlap=32` | 4 |
| **stage** | one of the four parts of a pipeline | 1 |
| **token** | roughly a word or a piece of one; each model counts its own | 3 |
| **too few to rank** | a kind with too few held-out questions to score fairly; left out of the overall | 12 |
| **twin passage** | the look-alike passage of a distractor question | 14 |
| **vector** | a list of numbers representing a text's meaning | 5 |
| **window** | a passage of whole paragraphs offered to the writer | 14 |
| **wrapper** | a retriever that changes what another one, its base, returns (`mmr`, `parent_child`, `multi_query`, `hyde`) | 7 |
| **writer** | the model that writes questions | 14 |
| **your pipeline** | a retrieval system of your own, wrapped in one function, measured and blamed | 22 |

When something goes wrong: [troubleshooting](../docs/troubleshooting.md). Every command, setting and file:
[the reference](../docs/README.md). Back to [the start](README.md).
