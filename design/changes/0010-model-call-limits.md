# 0010: Limits on every model call, and saying when one is hit

## Status

`accepted` (accepted by the maintainer 2026-11-29, proposed the same day; not yet built). The owner's
answers take the record's recommendations: the caps as proposed; a chat 500 is treated like a timeout; a
per-endpoint `max_tokens_field`; the 300 s timeout kept as a backstop; `num_ctx` for chat calls in a later
record. From ISSUES.md problem 1 of the ten real runs of 2026-11-28/29
(`~/Projects/ragcourt-runs/`). Touches design §6.2, §6.6, §10.3, §10.4, §11.1, §11.4, §13.2, §13.3, §16 and
§18, D-057 point 7, and the reply-reading of every model role.

## Context

Every chat call goes through the one client (§11.1):

- `io/ollama.py` sends `/api/chat` with `stream: false`, `think: false`, `format: "json"` when a JSON
  reply is wanted, and `options: {temperature, seed}`, nothing else: no `num_predict` (Ollama's output
  cap) and no `num_ctx`.
- `io/openai_compat.py` sends `/chat/completions` with `temperature` and `seed`: no `max_tokens`.
- `io/http.py` waits 300 s for any reply and retries timeouts, 429 and 5xx three more times (after 1, 2
  and 4 s): four tries of the same body.
- Every role but the `llm` reranker asks at temperature 0 with the run's seed (`io/project.Project.chat`);
  the reranker asks at temperature 0 and, after a refusal, once more at 0.7 with seed 1
  (`stages/rerankers/llm.py`, D-057 point 7).
- A writer call refused after its retries skips its passage, which is asked again on a later run
  (`core/generate._safe_attempt`); `MAX_REFUSED` (5) refusals in a row stop the run. Only that count of
  refusals in a row exists (it is reset after every outcome, `core/generate.py`), and it is never printed:
  no run total of refused calls is kept.

On scikit-learn's `doc/modules` (45 files, 1.16 MB), `gemma4` as writer sometimes never stopped: about
32,000 generated tokens at about 110 tokens/s, until the client gave up at 300 s. `journalctl -u ollama`
shows each such call answered `500 | 5m0s` (Ollama's log line when the client hangs up), and each prompt
sent three or four times, looping every time: the request is identical and deterministic. In all, 21 calls
ended that way, about 105 of the run's 175.78 minutes, where a default run spends about 6 s per kept
question (D-057). It was not seen on prometheus or pandas. Nothing in `rank.txt` or `rank.err` said a call had
timed out, so the user saw a three-hour run and no reason.

Rule 7 (nothing happens blindly) and rule 3 (numbers are measured; unknown is said) both apply: the user
was not told what a model was allowed to return, and the run's time was reported without what spent it.

What each prompt needs back, from `src/ragcourt/prompts/` and the code that reads the replies:

| Prompt | Reply it asks for | Read by | Largest useful reply |
|---|---|---|---|
| `writer.*` (6) | `{"question": …, "quote": …}` | `core/verdicts.read_draft` | quotes over 120 reference tokens are dropped by rule (§6.2); of the 4,295 questions the ten runs kept, the longest question and quote together is 153 reference tokens and 722 characters of JSON, the 99th percentile 109 tokens and 499 characters (measured on their `questions.jsonl`) |
| `answer.closed_book` | one or two sentences, or `UNKNOWN` | `core/verdicts` | a few dozen tokens |
| `judge.*` (5) | `{"verdict": …, "reason": "one sentence"}` | `core/verdicts` | under 100 tokens |
| `reranker.llm` | `{"order": [20 numbers]}` | `stages/rerankers/llm.read_order` | about 70 tokens |
| `doctor.describe` | the structure and up to three recommendations, JSON | `core/doctor` | a few hundred tokens |
| `doctor.write` | one Python function, standard library only | `flows/doctor` | up to a few thousand tokens |

## Problem

A model call can run until the client's timeout and be sent again unchanged, so one passage can cost 20
minutes, and the run never says so. Bound what each call may return, by what its prompt needs; never send
the same deterministic request again after it failed the same way; and show every call that hit a limit,
with the time it cost.

## Options

1. **Leave it as it is.** A rare model fault; the run finishes.
2. **A shorter timeout.** Cuts the loss per try, but a cap in time is a cap in tokens that depends on the
   machine: 60 s is 6,600 tokens on the owner's GPU and 600 on a CPU, so it would cut honest replies on
   slow machines and still allow long loops on fast ones. And it is still retried unchanged.
3. **A cap on output tokens per prompt, a changed retry, and counts** (chosen). The cap is in tokens, so it
   means the same on every machine; it is chosen from what the prompt asks for; a reply that reaches it is
   not read; the one retry changes the seed; every capped and timed-out call is counted and shown.
4. **Stream the reply and stop on a repeated pattern.** Catches loops sooner but needs a streaming reader
   and a loop detector: heuristics where a cap is one number.

## Decision

Option 3.

### 1. A cap on every chat call

`ChatRequest` (in `types/models.py`) gains `max_tokens: int`, `role: str` and `prompt_name: str`, with
defaults for a user's own stage (`1024`, `"stage"`, `""`). `Project.chat` takes the role and the prompt
name and fills all three; the cap is looked up by prompt name, and `ReplyCapped`, the `CallLog` and the
`call_capped` events name the prompt by it. The client sends the cap in each dialect:

- **Ollama:** `options.num_predict = max_tokens`. A reply that stopped there has `done_reason: "length"`.
- **OpenAI-compatible:** `max_tokens`, or the field the endpoint names: `[endpoints.NAME]` gains
  `max_tokens_field` (default `"max_tokens"`; `"max_completion_tokens"` for OpenAI's newer models, which
  refuse `max_tokens`). Any other value is an error naming the two allowed. A reply that stopped there has
  `finish_reason: "length"`.
- A server that does not say why it stopped: a reply whose reported output tokens (`eval_count`,
  `usage.completion_tokens`) equal the cap is taken as capped; with no count either, the reply is read as
  today, and the run says once that this server cannot tell a capped reply (unknown is said).

The cap comes from the prompt: each prompt has a default, kept beside the prompts
(`prompts/reply_tokens.json`, one line per prompt name, read by `io/prompts.py`), about two to three times
the largest useful reply above:

| Prompt | Cap (tokens) | Why |
|---|---|---|
| `writer.*` | 512 | the longest kept reply was 722 characters of JSON (about 200 to 250 tokens) |
| `answer.closed_book` | 256 | two sentences |
| `judge.*` | 256 | a verdict and one sentence |
| `reranker.llm` | 256 | 20 numbers |
| `doctor.describe` | 1,024 | a description and three recommendations |
| `doctor.write` | 4,096 | one function; doctor's isolated run already limits its output, not its source |
| 0007's `multi_query`, `hyde`, `llm_boundaries`; 0008's `context.llm`, `compressor.llm` | 256, 512, 512, 256, 256 | set with their prompts, by the same rule |

At 110 tokens/s a capped writer call ends in about 5 s, not 300.

- A user who replaces a prompt (`prompts_dir`, §6.6) or needs more sets the cap by prompt name in
  `ragcourt.toml`:

  ```toml
  [reply_tokens]
  "writer.paraphrase" = 1024
  ```

  An unknown prompt name is an error (D-039). A cap set there is named in the plan with its source, like a
  role's model (§11.4).
- `ragcourt prompts show NAME` prints the cap under the prompt; the plan's role table says, in the
  "returns" column, "JSON {question, quote}; at most 512 tokens".
- A model that ignores `think: false` (`qwen3:4b` did when it was measured, change 0007's chat table) spends its cap on reasoning: its
  capped replies are counted like any other, and the first one's message says so ("a model that reasons
  before answering uses its cap on reasoning; `[reply_tokens]` raises it").

### 2. A capped or timed-out reply is not read, and is tried once, changed

- **A capped reply is never parsed.** A JSON reply cut short might still parse (a judge's `{"verdict":
  "yes"` with the rest cut is not JSON, but a writer's quote cut at a sentence end could be found
  verbatim and become a shorter, wrong gold). So the client raises `ReplyCapped` (an `EndpointError`,
  §14) with the role, the model, the prompt name, the cap and the seconds spent.
- **Failures say what they were.** `EndpointError` (`errors.py`) gains `kind`: `"timeout"`, `"busy"`
  (429, 502, 503, 504), `"server_error"` (500 and any other 5xx), `"capped"` (`ReplyCapped`) or
  `"other"`, set where the error is raised, in `io/http.py` and the client. `retryable` stays, derived from
  the kind, so existing callers keep working.
- **A chat call that times out is not retried unchanged.** `request_json` gains `retry_kinds`, the kinds
  it retries with backoff: embedding, `show` and `tags` calls pass `{"timeout", "busy", "server_error"}`
  (today's behaviour: they do not generate, and their timeouts are the server's load, which passes); chat
  calls pass `{"busy"}` only.
- **One retry, changed:** a chat call that ends `timeout`, `server_error` or `capped` is sent once more
  with the run's seed + 1 and temperature 0.7, the change the `llm` reranker makes today (D-057 point 7;
  it uses a fixed seed 1, which becomes seed + 1), now made by the client, so the reranker's own retry is
  removed. The retry is deterministic for a given server and seed (AC 21 holds). A third call is never
  made. **Not for judges**: the `judge` and closed-book roles get no sampled retry (below), so no kept
  question rests on a sampled verdict.
- **429, 502, 503 and 504** (`busy`: the server says so) keep the backoff retries, unchanged. **A 500**
  from a chat call is treated like a timeout: Ollama answers 500 to a model fault such as "token repeat
  limit reached", which an identical request repeats (open question 2).
- **The chat cache** (0007's `CachedChat`, `io/chat_cache.py`, keyed by the request) stores a reply that
  passed on the retry under the original request's key, with the request actually sent recorded on the
  line (`"retry": {"seed": …, "temperature": 0.7}`), so a later run gets the same reply with no call and
  still says it came from a retry. A call that failed twice is not cached.
- **What a role does when the retry also fails**, each said with its reason:

  | Role | After the call fails (for the writer, reranker and doctor: twice) |
  |---|---|
  | writer | the draft is **dropped** (not skipped) with the reason "the writer's reply stopped at its 512-token cap, twice" or "timed out after 300 s, twice", so a later run does not ask that passage again and loop again; counted with the other drops (§6.2) |
  | closed-book answerer | no sampled retry: after the first capped, timed-out or 500 reply the question is **kept without the closed-book check** and counted, as a judge failure is today (§6.6): a cut answer is not read, so it can neither drop the question nor clear it |
  | judge | no sampled retry: after the first such reply the question is **kept** and the failure counted, as an unreadable verdict is today (§6.6) |
  | `llm` reranker | the candidates **keep the retriever's order**, counted under the board, as today (D-057) |
  | doctor | describe: stops with the reason; write: "the model's chunker stopped at its 4,096-token cap: nothing to approve" (nothing is shown as runnable code) |

  A reply that passes on the retry is used, and the draft records `"retry": {"seed": <run seed + 1>,
  "temperature": 0.7}` beside its other reasons, so `questions show` says which questions were written from
  a sampled reply.
- **Limits in a row stop the run.** `MAX_REFUSED` cannot count these: `generate()` resets its count after
  every outcome, and a dropped draft is an outcome. So the client's `CallLog` keeps a second count, calls
  of one role that failed on a limit in a row (capped, timed out or 500 after the retry), reset by a call
  that passes; at `MAX_LIMITED = 5` the run stops with the cap or timeout in the message and `--resume`
  continues, so a model that is capped every time stops in under a minute instead of spending the night.
- **The judge's self-test** is cached per model and prompt version (§6.6, `io/judge_record.py`); its key
  gains the caps of the judge prompts, so changing a judge cap runs the self-test again.

### 3. Every limit hit is shown, with what it cost

The client keeps a `CallLog`, a plain record per role and model: calls made, capped, timed out, answered
500, passed on the retry, failed, total seconds, and seconds spent on calls that hit a limit (from the
client's own clock, and Ollama's `total_duration` when given). Flows read it; nothing else changes.

- **While it runs** (§10.4): the first capped or timed-out call of each role prints one line at once,

  ```text
    writer (gemma4): a reply stopped at its 512-token cap after 4.7 s; asked once more with another seed.
  ```

  and each later one is counted in the category's progress line:

  ```text
    paraphrase: 61/90 kept, 40 dropped, 101 asked; 3 calls capped (14 s); about 4 min left in this category
  ```

  Each event also goes to `progress.jsonl`: `{"event": "call_capped", "role": "writer", "model": "gemma4",
  "prompt": "writer.paraphrase", "tokens": 512, "seconds": 4.7, "retry": true}`. No document text, no
  prompt, no reply (§11.2).
- **At the end** of `questions` and `rank`, a short section after the summary (or one line when nothing
  hit a limit: "No model call reached its cap or timed out."); the numbers here are illustrative:

  ```text
  Model calls
  ===========
  role      model   calls  capped  timed out  passed on retry  failed  minutes on them
  writer    gemma4   1,840      21          0               15       6              1.7
  judge     gemma4   1,212       0          0                0       0              0.0
  reranker  gemma4   1,080       2          0                2       0              0.1
  ```

- **In the files:** `results.json` and the question file's header gain `model_calls`, the table as data;
  a run that reuses a question set says "questions written by an earlier run; its calls are in
  questions.jsonl" and its own table covers only its own calls.
- The run's time in the summary is unchanged; the table says how much of it went on limits, so a run
  like scikit-learn's would read "1.7 minutes on calls that hit a limit" instead of hiding 105.

### What it would have done on scikit-learn

Inferred, not measured: each looping prompt would have cost two calls of about 5 s instead of four of
300 s, so about 105 minutes become about 2, and the run about 73 minutes instead of 176. Its looping
drafts would have been dropped with their reason and counted. PR 4 measures it by running the same corpus
again with the same models.

## Consequences

- Code: `types/models.py` (`max_tokens`, `role`, `prompt_name`), `io/project.py` (`Project.chat` takes the
  role and prompt name), `io/ollama.py` and `io/openai_compat.py` (send the cap, read the stop reason;
  `max_tokens_field`), `io/http.py` (`kind` on every error it raises, `retry_kinds`), `errors.py`
  (`EndpointError.kind`, `ReplyCapped`), `io/client.py` (the changed retry, `CallLog`, `MAX_LIMITED`),
  `io/chat_cache.py` (the retried request recorded), `io/prompts.py` and `prompts/reply_tokens.json`,
  `io/config.py` (`[reply_tokens]`, `max_tokens_field`), `io/judge_record.py` (caps in the key),
  `core/generate.py` (drop, not skip, after a capped retry), `flows/judge.py` (no sampled retry),
  `stages/rerankers/llm.py` (its retry removed; `max_tokens` from its prompt), `io/rank_output.py` and
  `io/question_output.py` (the line and the table), `io/plan_output.py` (the caps).
- A stage of the user's own that calls `client.chat` builds a `ChatRequest`: `max_tokens`, `role` and
  `prompt_name` get defaults (`1024`, `"stage"`, `""`), so existing user stages work unchanged and are
  capped and counted too.
- Design §6.2 (a capped draft is a drop reason), §6.6 (a capped verdict keeps the question), §10.3 (the
  plan names the caps), §10.4 (the progress line), §11.1 (the cap, the stop reason, timeouts of chat calls
  are not retried unchanged; one changed retry), §11.4 (`[reply_tokens]`), §13.2, §13.3, §16, §18 (the
  time budget is still checked between steps; a single call can no longer exceed its cap).
- Docs: `docs/models.md` (its "Retries" row, a "Limits" row, `max_tokens_field`), `docs/configuration.md`
  (`[reply_tokens]`, `max_tokens_field`),
  `docs/judge.md`, `docs/questions.md`, `docs/cli.md`, `docs/privacy.md` (nothing new is sent; the counts
  hold no text). D-057 point 7 gets a line pointing here.

## Risks answered

- **Numbers are measured:** a cut reply is never read, so no shortened quote becomes gold and no half
  verdict decides; the time a run spent on limits is reported, not hidden in its total.
- **Gold independent of chunking**, **blame stays code**, **layers**: untouched (the cap lives in the
  client and the prompts; stages get it through `ChatRequest`, a layer 0 type).
- **Privacy:** no new address, no new data; `progress.jsonl` holds counts and names, never text.
- **Files:** `model_calls` (results and question header) and a draft's `retry` are optional keys;
  `format_version` stays "1"; one new drop reason, which the question file already stores as text.
- **Nothing happens blindly:** each prompt's cap is in `prompts show` and the plan; every hit is said when
  it happens and counted at the end; the retry's change is recorded on what it produced.
- **Determinism** (AC 21): the retry's seed and temperature are fixed, so two runs against the same server
  give the same files.
- **Simplicity:** one field per request, one file of numbers beside the prompts, one retry rule for every
  role in one place (the reranker's own retry goes); no streaming, no loop detector.

## Acceptance cases (design §16)

61. **Every chat call has a cap.** Against the fake Ollama server, every `/api/chat` body carries
    `options.num_predict` equal to its prompt's cap, and against the fake endpoint every chat body carries
    `max_tokens`; `prompts show` and the plan print each cap; a `[reply_tokens]` entry changes it and the
    plan names where it came from; an unknown prompt name there is an error; an endpoint with
    `max_tokens_field = "max_completion_tokens"` gets that field and no `max_tokens`, and any other value
    is an error.
62. **A capped reply is not read and not sent again unchanged.** When the fake server answers
    `done_reason: "length"`, the client sends exactly one more request, with seed + 1 and temperature 0.7,
    and never a third; a writer draft capped twice is dropped with its reason and is not asked again by a
    later run; a capped judge or closed-book reply is not retried at all, keeps the question and is
    counted; a capped reranker reply keeps the retriever's order and is counted; a reply that passes on the
    retry is used and records the retry, and 0007's chat cache keeps it with the request actually sent, so
    a second run makes no call and still records the retry; five writer calls in a row that fail on a
    limit stop the run with the cap in the message, although each one is a dropped draft; changing a judge
    cap runs the judge's self-test again.
63. **A chat timeout is tried once more, changed, not four times.** A fake server that answers no chat
    request within a short timeout receives two chat requests for one call, the second with seed + 1; an
    embedding call that times out is still retried as today.
64. **Limits hit are shown.** The first capped call of a role prints its line before the next call; the
    progress lines and `progress.jsonl` count capped and timed-out calls with their seconds; the end of the
    run prints the "Model calls" table (or the one line when none hit a limit); `results.json` and the
    question file's header hold `model_calls`; no document text is in any of them.

## Tests

- `tests/e2e/test_ac61_reply_caps.py` to `test_ac64_limits_shown.py`, on the bundled corpus, with the fake
  Ollama server and the fake endpoint (`ragcourt.testing`) taught to answer `done_reason: "length"`,
  `finish_reason: "length"`, and to hang for a given request.
- Unit: the stop reason read from each dialect's reply (with and without it, with a count at the cap);
  `ReplyCapped`'s message; the changed retry's request; `CallLog`'s counts; the drop reason in the question
  file.
- `tests/real/` (`real-model-tests`): one call per prompt to `gemma4` with its cap, checking that Ollama
  reports `done_reason` and `eval_count` as expected and that no default cap cuts a reply of the bundled
  corpus; recorded as fixtures. AC 26's real test still passes.
- AC 21 (determinism), 25 (the judge's self-test, which now runs with its cap) and 28 (the plan) still
  pass.

## Implementation plan (small pull requests, in order)

1. **The cap**: `ChatRequest.max_tokens`, `role` and `prompt_name`, `Project.chat`, both dialects,
   `max_tokens_field`, `prompts/reply_tokens.json`, `[reply_tokens]`, `prompts show` and the plan. AC 61.
2. **Not read, retried once, changed**: the stop reason, `EndpointError.kind` in `errors.py` and
   `io/http.py`, `ReplyCapped`, `retry_kinds`, the changed retry in the client, the reranker's retry
   removed, no sampled retry for judges, `MAX_LIMITED`, the chat cache's record of the retry, the
   self-test key, each role's handling. AC 62, 63.
3. **Shown**: `CallLog`, the progress line and events, the table, `model_calls` in both files. AC 64.
4. **Measured**: the scikit-learn corpus run again with the default models on the owner's machine;
   minutes, calls capped and drafts dropped recorded in a history note, with the default caps confirmed or
   changed from what the runs show.

## Migration and compatibility

Nothing a user keeps needs a migration: the new keys are optional, and question sets written before stay
reusable (their drafts were never capped). A user's own stage that builds `ChatRequest` keeps working with
the defaults. Runs are slightly different from before only where a call hit a limit, which before this
change was a timeout. The time estimate (D-057 point 8) is unchanged; PR 4 updates it if the measurement
moves it.

## Open questions for the maintainer (answered 2026-11-29: each as proposed)

1. **The default caps** (512 for the writer, 256 for judges and the reranker, 1,024 and 4,096 for doctor):
   proposed as above, from the longest kept replies of the ten runs and the prompts; PR 4 may change them
   from measurement.
2. **A 500 from a chat call**: treat it like a timeout (one changed retry), as proposed, or keep the
   backoff retries for endpoints, where a 500 is more often a passing server fault? Proposed: like a
   timeout for both; a hosted endpoint that fails twice costs one question, not the run.
3. **OpenAI's newer models** take `max_completion_tokens`, and refuse `max_tokens`; most OpenAI-compatible
   servers (llama.cpp, vLLM, LM Studio) take `max_tokens`. Proposed: send `max_tokens`, with an endpoint
   setting `max_tokens_field = "max_completion_tokens"` in `[endpoints.NAME]` for servers that need the
   other.
4. **The prompt side**: chat calls send no `num_ctx`, so Ollama reads at most its default context; the
   `llm` reranker's prompt (20 passages of up to 1,200 characters) can pass 6,000 tokens and may be cut at
   its start without a word. Not measured; a different `num_ctx` per call reloads the model. Proposed: a
   separate record after measuring what Ollama does with today's prompts.
5. **The 300 s timeout** of a chat call: keep it as a backstop now that output is capped, or lower it
   (a capped writer call takes about 5 s on the owner's GPU and under a minute on a CPU)? Proposed: keep 300
   s; a model loading on a slow disk can take minutes.
