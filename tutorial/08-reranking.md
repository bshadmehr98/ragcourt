# 8. Reranking: putting the best first

**What you will learn**

- what a reranker does, and what it cannot do;
- the rerankers ragcourt can compare;
- why a reranker must earn its cost.

## A second, closer look

A retriever is fast because it compares the question with every chunk in a rough way: one vector each,
or shared words. A **reranker** takes the retriever's candidates (ragcourt retrieves 50, the **depth**)
and looks at each one *together with the question*, more carefully, then re-orders them.

It cannot find what the retriever missed: it only re-orders what it was given. Its job is to lift the
right chunk from rank 12 into the top 5, or keep a look-alike from taking its place. It can also do harm:
push a right chunk out of the top k.

```python
from ragcourt.core.pipeline import reorder

retrieved = [7, 3, 9, 1]  # chunk numbers, as the retriever ranked them
scores = [0.1, 0.2, 0.9, 0.3]  # the reranker's score for each candidate, in that order
assert reorder(retrieved, scores) == [9, 1, 3, 7]  # sorted by score; ties keep the retrieval order
```

## The rerankers

| Reranker | How it works | Needs |
|---|---|---|
| `none` | keeps the retriever's order | — |
| `llm` | a chat model (the `reranker` role, `gemma4` by default) reads the question and the top 20 candidates and returns them in order, in one call per question | a local chat model |
| `endpoint` | a `/rerank` route (vLLM, llama.cpp, TEI, Jina, Cohere): `endpoint:model=endpoint:NAME/MODEL` | a configured endpoint |
| `cross-encoder` | a sentence-transformers cross-encoder, in-process: a small model trained to score (question, passage) pairs; `ragcourt stages` names larger ones (bge-reranker-v2-m3, mxbai-rerank, Qwen3-Reranker) | `pip install 'ragcourt[local]'`; a model is downloaded only after your yes |
| `colbert` | late interaction: one vector per word of the question and of each passage, and a passage scores the best match of each question word, added up (MaxSim) | `pip install 'ragcourt[colbert]'` |
| your own | any function scoring candidates | chapter 21 |

Ollama has no rerank route, which is why the local default is the `llm` reranker. Its parameters are
`model` (the reranker role by default) and `top` (20): `llm:model=qwen3:4b,top=10`. Its prompt is a file
you can read, `ragcourt prompts show reranker.llm`; it samples at temperature 0 with the run's seed
(`--seed`), so its replies are kept in the chat cache and a second identical run asks nothing. When its
reply cannot be read, the retriever's order is kept; when the server refuses a call even after retries, that question keeps its retrieval order and the
failure is counted under the board.

## It must earn its cost

A reranker costs one model call per question, about 2 to 3 seconds each with `gemma4` on an 8 GB GPU. The
last step of ragcourt's search compares "no reranker" with each candidate reranker on the best pipeline
so far (chapter 16), and it is worth keeping only when the numbers say so. In the real runs (chapter 26):

- on 25 pages of the Kubernetes docs, `llm` raised the score from 0.70 to 0.80, the only step there with
  a clear winner;
- on Chroma's benchmark it raised it by 0.11 overall, but pushed 7 answers out of the top 5
  (`ranking.reranker_demoted`, chapter 17);
- on the FastAPI docs it could not be told apart from no reranker.

**Next:** [how much the model reads: k, depth and the context budget](09-k-and-budgets.md).
