# 25. Privacy and safety

**What you will learn**

- what leaves your machine, and to where;
- how keys are kept out of files and logs;
- why you should run ragcourt from a folder you trust;
- how ragcourt keeps you informed before any model is called.

## What leaves your machine

Nothing, by default. The only address ragcourt contacts is Ollama on `localhost`. A model elsewhere is used
only when you configure an endpoint for it (chapter 19), and then only that address, only for the models
you name. There is no telemetry and no update check. Models are downloaded only after you say yes: Ollama models by
`setup` or `models set`, and the models that run inside ragcourt (`st`, `cross-encoder`, `colbert`,
`sparse`) from huggingface.co by `rank`, which shows each one and its size first; a model that would run
its own code from the hub is refused.

What each model is shown, and therefore what reaches its server:

| Call | Sent |
|---|---|
| embedding (audit, rank, doctor) | chunk texts, questions, and the quotes of missed questions |
| writing a question | one passage of a document (about 2,000 characters), or two for a distractor |
| the closed-book answer | the question alone |
| the judge | the question, its quote, the closed-book answer, for a distractor the other passage |
| the `llm` reranker | a question and up to 20 chunk texts |
| `multi_query`, `hyde` | the question alone |
| `llm_boundaries` | the numbered sentences of one window of a document |
| an in-process model not yet on your machine | only its name, to huggingface.co, after your yes |
| doctor | samples of up to 8 documents, about 4,000 characters each |
| your own pipeline | each question's text, to your function, which sends it wherever your code does |

The full list is in [the privacy reference](../docs/privacy.md).

## Keys

API keys are read from environment variables you name (`api_key_env`), never from `ragcourt.toml`. A key
is sent only in a request header, never to an address a server redirects to (redirects are refused), and
never written to any file or message. Use `https://` for a server that is not on your own machine or
network: over plain `http://` the key travels unencrypted.

Document text never goes to logs. A link in your documents folder that points outside it (to a key file,
say) is skipped, not read. Terminal control characters in documents or model replies are printed as
escapes, so a document cannot rewrite your terminal.

## Run it from a folder you trust

The documents can come from anywhere, but the folder you run ragcourt *in* is your project: its
`ragcourt.toml` chooses which servers are contacted and which environment variable holds a key, and every
`.py` file in its `ragcourt_stages/` runs as your own code, on every command. Don't run ragcourt inside a
folder you downloaded; run it beside it:

```text
ragcourt audit downloaded_docs/
```

## Code a model wrote

Code is never run because a model wrote it. Doctor's chunker (chapter 23) is printed in full with its
SHA-256, runs only after you approve that exact hash, in a separate process with a time limit and an
environment without your keys, and its output is checked before it is used. That is isolation from hangs
and crashes, not a sandbox: your approval is the safety step, and ragcourt says so.

## Nothing happens blindly

Before any model is called you see the plan: each role, its model, where that choice came from, and what
the model is shown. Before the first judge call, what the judge is asked and shown and what it never
decides. Every prompt is a file you can read (`ragcourt prompts`), every verdict keeps its reason
(`ragcourt questions show`), and every table ends with a legend of its words (`-q` leaves it out).

## What ragcourt writes

Only `.ragcourt/` in the folder you run it from, and `ragcourt.toml` when `setup` or `models set` writes
it. The question files hold quotes of your documents: don't commit `.ragcourt/` for private documents
(chapter 24).

**Next:** Part 4 begins: [real runs: what we tested and what we saw](26-real-runs.md).
