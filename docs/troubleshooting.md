# Troubleshooting

Every error ragcourt raises on purpose is one message on standard error, prefixed `ragcourt:`, saying what
happened and what to do; never a traceback. The exit code says which kind it is
([command line](cli.md#exit-codes)). Below, `…` stands for the part of a message that varies.

## Models and servers

| You see | It means | Do |
|---|---|---|
| `Ollama does not answer at http://localhost:11434: start it (ollama serve) or set ollama_url.` | a run needs Ollama and it is not running (checked after the plan, before the first model call) | start it (`ollama serve`), or set `ollama_url` |
| `Not installed in Ollama: …. Install with ollama pull …` | a run needs a model Ollama does not have (checked before any question is written) | `ollama pull NAME`, or `ragcourt models set ROLE MODEL` |
| `… is not installed (… GB). Pull it now? [y/N]` | `models set` names a model Ollama does not have | answer yes; on no, `ragcourt.toml` is left unchanged |
| `… could not be reached: [Errno 111] Connection refused. Is the server running, and is the address right?` | a server stopped answering during a run | start it again, then `rank … --resume` |
| `… answered 500: …` | the server refused a call, after three retries | a passage or a reranker call is skipped and counted; five refusals in a row stop the run: fix the server, then `--resume` |
| `The model's server refused 5 calls in a row (…)` | the same, five times in a row | fix the server (memory, a model that cannot load), then `--resume`: nothing was lost |
| `The server of '…' answered in an unexpected shape (…)` | a server that is not Ollama or OpenAI-compatible, or a model of the wrong kind (a chat model as an embedder) | check the address and the model |
| `… redirected (301) to …; ragcourt does not follow redirects` | an endpoint's address moved | put the final address in `base_url` |
| `'endpoint:…' names no configured endpoint (endpoints: …)` | an `endpoint:NAME/MODEL` whose `NAME` has no `[endpoints.NAME]` | add the section, or fix the name |
| `Endpoint '…' reads its key from $…, which is not set.` | the variable `api_key_env` names is empty | `export THAT_VARIABLE=…` in the shell you run ragcourt from |
| `Ollama has no rerank route; …` | the `endpoint` reranker was given an Ollama model | name an endpoint model, or use the `llm` reranker |
| `tiktoken's … file is not on this machine, and ragcourt lets it be fetched from openaipublic.blob.core.windows.net only after you agree` | `langchain.token`, or an `endpoint` embedder that counts with tiktoken, needs an encoding file tiktoken has not cached, and this command does not ask | run `ragcourt rank` and answer yes when it lists the file (or pass `--yes`) |
| `… is not on this machine, and ragcourt downloads a model only after you agree` | an in-process model (`st`, `cross-encoder`, `colbert`, `sparse`, `chonkie.semantic`, `chonkie.neural`) is not downloaded yet, and this command does not ask | run `ragcourt rank` and answer yes when it lists the model (or pass `--yes`) |
| `Not downloaded: …; nothing was run.` | you answered no to the download `rank` asked about | answer yes, or leave that stage out of the candidates |
| `… is refused: it needs trust_remote_code …` | the model needs its own Python from the hub, which ragcourt never runs | serve it yourself and name it through an endpoint, at your own risk; or pick another model |
| `… needs a chat model; ragcourt gives it one in rank.` | `multi_query`, `hyde` or `llm_boundaries` was called outside `rank` (for example in `audit`) | use it in `rank`, which gives it the client and its prompt |
| `PermissionError: Security Violation [pathsec.open]: refusing multiply-linked file …` | recent NLTK refuses data files that the installer hard-linked (uv does by default); LlamaIndex's own splitter reads such files | ragcourt's `llamaindex.sentence` does not use NLTK; for other code, reinstall with `UV_LINK_MODE=copy` |

## The judge

| You see | It means | Do |
|---|---|---|
| `Score 80% on 40 labelled cases (90% needed): FAILED.` and `The judge … agreed with 80% …` | the judge model is not reliable enough to filter questions | a larger judge (`ragcourt models set judge gemma4`); `ragcourt models test judge` shows every case |
| many questions dropped `not valid (judge)` | the judge rejects the writer's questions | read the reasons: `ragcourt questions show --dropped --reason valid` |
| many dropped `answerable without the documents (judge)` | the facts are public knowledge the model already has | expected on well-known documentation; such questions would test the model's memory, not your retrieval |

## Documents and stages

| You see | It means | Do |
|---|---|---|
| `No documents to rank: give a folder of .md, .txt, .rst, .html or .pdf files.` (or `to audit`, with every file skipped and why) | nothing in the folder could be read | check the path; for PDFs install `ragcourt[pdf]` |
| `skipped …: not valid UTF-8 (byte N); save it as UTF-8` | a file in another encoding | convert it to UTF-8 |
| `skipped …: install 'ragcourt[pdf]' to read PDF` | a PDF, without the extra | `pip install 'ragcourt[pdf]'` ([PDF](pdf.md)) |
| `skipped …: a link to a file outside the folder, not followed` | a symbolic link out of the documents folder | copy the file in, if you mean it to be read |
| `Chunker '…' returned chunk N of '…', which is not in the source: …` | a chunker changed the text (added a heading, rewrote, joined) | return text from the document, unchanged ([stages](stages.md#chunkers)) |
| `No chunker is named '…'. Known chunkers: …` | a misspelled stage, or your stages folder was not loaded | check the name; run from the folder holding `ragcourt_stages/`, or pass `--stages DIR` |
| `The stage '…' has no parameter '…'; its parameters: …` | a misspelled parameter | use one from the list |
| `'…' is not a stage spec: write name:key=value,key=value.` | a malformed spec (`recursive:256`) | `recursive:size=256` |
| `size must be a whole number of tokens from 1, and overlap from 0 to below size` | a native chunker's size or overlap is out of range | for example `size=256,overlap=32` |
| `Two chunkers are named '…': one in …, one in …. Rename one of them.` | two of your stages share a name | rename one |
| `Loading your stage file … failed: …` | a stage file raised an error when imported | fix the file |
| `… needs …: pip install 'ragcourt[…]'.` | a stage of an optional extra | install the extra ([install](install.md#optional-extras)) |

## Settings

| You see | It means | Do |
|---|---|---|
| `…ragcourt.toml: unknown setting …. The settings are: …` | a typo in `ragcourt.toml` | use a name from the list ([configuration](configuration.md)) |
| `…: k must be int, not '5'.` | a value of the wrong type | write numbers without quotes, lists in `[…]` |
| `… is not valid TOML: …` | a syntax error | fix that line |
| `Unknown metric '…'; the metrics are …` / `Unknown question categories …` | a misspelled name | use one from the list |
| `search.depth must be at least 5, not 3.` | a value out of range | [configuration](configuration.md) lists the ranges |

## Running

| You see | It means | Do |
|---|---|---|
| `Not started. Run again with --yes to start without asking.` | you answered no, or there was no terminal to answer from (a script, CI) | `--yes` |
| `Another ragcourt (process N) is using …; wait for it to finish, …` | a second ragcourt in the same working folder | wait, or use another `--workdir`; if no other ragcourt runs, delete the `lock` file it names |
| `the whole run would take about N minutes, over the budget of M; nothing more was run.` (exit 4) | the estimate is over `--budget-minutes` | a larger budget, fewer candidates, or `--quick` |
| `the reranker step would take about …, over the budget …; Finished steps: …; kept in …` (exit 4) | a budget stopped the run before a step | `--resume`, with a larger `--budget-minutes` |
| `A money budget is set but the cost cannot be bounded (…); nothing was run.` | ragcourt cannot bound the cost: an endpoint has no price, or a stage embeds texts not counted before the run | add the price to `[prices]`, or leave such stages out of a run with a money budget |
| `ragcourt: interrupted; rank --resume continues where it stopped.` (exit 130) | Ctrl-C | `rank … --resume` |
| `No unfinished run has this plan (documents, models or settings changed): starting a new one.` | `--resume` found no stopped run with the same plan | expected after a change; the new run reuses the questions and the cached embeddings |
| `Only N questions were kept: too few to choose on some and report on others.` | not enough questions survived to have both dev and held-out | more per category (`--questions 30`), more documents, your own questions, or read the drops |
| `These documents already have a question set large enough to rank (…): a quick look adds nothing.` | `--quick` after a full question set exists | run without `--quick` |
| `--quick writes 20 questions per category (14 held-out), and questions.min_held_out is …` | `min_held_out` is low enough for a quick look to name winners | `--questions N`, or leave `min_held_out` at its default |
| `No finished run in …/runs: run ragcourt rank DOCS first.` | `explain` or `report` before any finished run | run `rank` |
| `… has format_version 2; this ragcourt reads 1. Upgrade ragcourt.` | a file from a newer ragcourt | upgrade ragcourt |
| `… line N is damaged (…); delete the file to start it again.` | a question file was edited or corrupted by hand | delete it; the questions are written again |

## Results that look wrong

| You see | It means | Do |
|---|---|---|
| `No significant difference between … : no winner.` | the entries cannot be told apart on these questions | pick the cheaper or simpler; more questions see smaller differences |
| `…: too few to rank (N held-out questions).` | that category has fewer than `min_held_out` held-out questions | more questions, or accept it: it is left out of the overall score |
| every board `indicative` | every category is too few (always so for `--quick`) | the full run, without `--quick` |
| `distractor` always too few | your documents have few look-alike passages in different documents | normal for small or varied document sets |
| `Note: on held-out questions … is separably better than this choice` | the dev questions were too few to see a difference the held-out ones see | prefer that pipeline, or more questions |
| `Note: on paraphrase questions this choice scores …, separably below …` | the overall tie hides one kind of question the choice fails | if your users ask that way, prefer the other entry |
| `Note: the reranker of … failed on N questions` | the reranker's server refused some calls; those questions kept their retrieval order | its score is a little low; check the server |
| `estimated` next to sizes | the embedder did not answer, or cannot count (an endpoint) | start Ollama for measured sizes |
| `The input limit is unknown, so size.over_limit is skipped.` | the embedder did not answer and is not in the table of known limits | start Ollama |
| the first run is slow | writing about 540 questions takes about 45 minutes on an 8 GB GPU, the `llm` reranker about 3 seconds a question | try `--quick` first, or leave `llm` out of `--rerankers`; later runs reuse the questions and embeddings |

## Making runs faster

- `--quick` while you explore, then the full run for the decision (it reuses the quick look's questions).
- Compare less: `--embedders nomic-embed-text --chunkers "markdown;recursive:size=256,overlap=32"`.
- Leave out the reranker step's model: `--rerankers none` (only `none` is compared).
- Later runs reuse the questions and the cached embeddings: only new chunkers and embedders cost time.
- A smaller writer and judge (`qwen3:4b`) are faster but must pass the judge's self-test.

## Reporting a problem

`ragcourt COMMAND --help` says what a command calls. To report a problem, give the command, its output and
`ragcourt --version`, and never your documents or a `.ragcourt/` folder that holds private text
([issues](https://github.com/bshadmehr98/ragcourt/issues)). Security problems go privately, as
[SECURITY.md](../SECURITY.md) says.
