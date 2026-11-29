# Privacy

With no configuration, the only address ragcourt contacts is Ollama on this machine
(`http://localhost:11434`, or `ollama_url`). An endpoint is contacted only when you configure it, and then
only for the models you name with `endpoint:NAME/MODEL`. No telemetry, no update check.

| Call | Sent | To |
|---|---|---|
| embed (audit, rank, doctor) | chunk texts, questions, and the quotes of missed questions (one text per call through Ollama) | the embedder's server |
| write a question | one passage of a document (about 2,000 characters), or two for a distractor | the writer's server |
| closed-book answer | the question only | the writer's server |
| judge | the question, its quote, the closed-book answer, for a distractor the other passage | the judge's server |
| `llm` reranker | a question and up to 20 chunk texts | the reranker's server |
| `multi_query`, `hyde` retrievers | the question only (never a quote or a document) | the writer's server, or the stage's `model` |
| `llm_boundaries` chunker | the sentences of one window of a document (about 2,000 tokens), numbered | the writer's server, or the stage's `model` |
| an in-process model (`st`, `cross-encoder`, `colbert`, `sparse`, `chonkie.semantic`, `chonkie.neural`) not yet on the machine | only the model's id, after your yes; no usage report and no token from your Hugging Face login (ragcourt sets `HF_HUB_DISABLE_TELEMETRY=1` and `HF_HUB_DISABLE_IMPLICIT_TOKEN=1` unless you set them) | `huggingface.co` |
| `langchain.token`, or an `endpoint` embedder with `tokenizer=tiktoken:...`, when tiktoken's encoding file is not cached | only the file's name, after your yes | `openaipublic.blob.core.windows.net` |
| `endpoint` reranker | a question and the candidate chunk texts | the endpoint |
| doctor | samples of up to 8 documents, 4,000 characters each | the doctor's server |
| setup, `models` | model names (list, show, pull after your yes) | Ollama |
| your own pipeline | each question's text, to your function | wherever your code sends it |

Keys are read from the environment variable `api_key_env` names, sent only in an `Authorization`
header, and never written to any file or message. Redirects are refused, so a key goes only to the
address you configured. Over plain `http://` a key travels unencrypted: use `https://` for any server not
on your machine or network. Document text never goes to logs. A link in your documents folder that points
outside it (to a key file, to `/proc`) is skipped, not read.

Run ragcourt from a folder you trust. The documents can come from anywhere, but the folder you run
it *in* is your project: its `ragcourt.toml` chooses which servers are contacted and which environment
variable holds a key, and every `.py` file in its `ragcourt_stages/` runs as your own code, on every
command. Don't run ragcourt inside a folder you downloaded; run it beside it: `ragcourt audit
downloaded_docs/`.

In-process models run on this machine. A model already downloaded (a folder, or a snapshot in the
Hugging Face cache) is read with no request at all, not even a check for updates. A missing one is
downloaded from `huggingface.co` only after `rank` has listed it with its size and you said yes (or passed
`--yes`); only its id is sent. The same holds for the tiktoken encoding file `langchain.token` needs, from
`openaipublic.blob.core.windows.net`. A model that needs `trust_remote_code` is refused, because its own Python
from the hub would run without being shown.

Everything ragcourt keeps is in `.ragcourt/` as plain files (see [files](files.md)): questions with their
quotes (which are text of your documents), cached vectors, the chat replies of stages
(`cache/chat/`: rewritten questions, and for `llm_boundaries` where chunks start), run results. Do not commit `.ragcourt/` from a
private corpus. Code a model writes runs only after you approve its exact hash, in a separate process with
a timeout and an environment without your keys; that is isolation, not a sandbox.
