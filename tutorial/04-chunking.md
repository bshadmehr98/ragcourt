# 4. Chunking: cutting documents into pieces

**What you will learn**

- why documents are cut into chunks, and what goes wrong when they are cut badly;
- size and overlap;
- the four chunkers built into ragcourt, and the library ones it can compare;
- how to write a chunker and its parameters as one spec;
- the one rule every chunker must follow.

## Why chunks

A retriever does not return whole documents; it returns **chunks**, pieces of a few hundred words. Whole
documents would be too long to embed (chapter 3's input limit) and too long to give a language model, and
one vector for a whole document blurs everything in it. A **chunker** decides where to cut.

- **Too big**, and the answer is drowned in unrelated text: the chunk's vector is about everything at once,
  it costs more of the model's context (chapter 9), and it may run past what the embedder reads.
- **Too small**, and the answer loses its context ("Set it to 30" without "Timeouts") or is cut in half.
- **In the wrong place**, and a sentence, a table or a code example ends up split across two chunks, so no
  chunk holds the whole answer.

## Size and overlap

**Size** is the largest a chunk may be, in tokens. **Overlap** is how many tokens a chunk repeats from
the end of the one before, so an answer cut at a boundary is still whole in one of the two. Overlap costs
more chunks to store and embed.

```python
from ragcourt import stages

stages.load_builtins()
fixed = stages.find("chunker", "fixed").function
text = "one two three four five six seven eight"

assert fixed(text, size=4, overlap=0) == ["one two three four", "five six seven eight"]
assert fixed(text, size=4, overlap=2) == ["one two three four", "three four five six", "five six seven eight"]
```

## The built-in chunkers

Here is one short document cut by three of ragcourt's chunkers:

```python
from ragcourt import stages

stages.load_builtins()
text = """# Retries

When a job fails, Larkspur tries it again later. The first retry waits 10 seconds, and each later retry waits three times as long.

## Errors that are not retried

A job that raises Abort is never retried. Jobs whose arguments cannot be decoded are not retried either.
"""
fixed = stages.find("chunker", "fixed").function(text, size=20, overlap=0)
recursive = stages.find("chunker", "recursive").function(text, size=30, overlap=0)
markdown = stages.find("chunker", "markdown").function(text, size=60, overlap=0)

assert fixed[0].endswith("waits 10 seconds,")  # cut in the middle of a sentence
assert recursive[1].startswith("## Errors")  # cut at the paragraph boundary
assert markdown[1].startswith("## Errors that are not retried")  # one section per heading
```

| Chunker | Defaults | How it cuts | Good for | Watch out |
|---|---|---|---|---|
| `fixed` | `size=256, overlap=32` | every `size` tokens, ignoring the text's shape | text without structure; a baseline | cuts sentences, tables and code anywhere |
| `recursive` | `size=512, overlap=64` | tries paragraph breaks first, then sentence ends, then line breaks, then words, and packs neighbouring pieces up to `size` | most prose | a chunk in the middle of a section loses its heading |
| `sentence` | `size=256` | packs whole sentences up to `size`; never cuts a sentence | short factual text | one very long sentence can pass `size`; no overlap |
| `markdown` | `size=512, overlap=64` | one chunk per section, from one heading to the next, the heading kept at its start; a section over `size` is cut like `recursive` | documentation with headings | many tiny chunks when sections are short |
| `chonkie.token`, `chonkie.sentence`, `chonkie.recursive` | | the chonkie library's chunkers | comparing with chonkie | `pip install 'ragcourt[chonkie]'` |
| `langchain.recursive`, `langchain.markdown` | `size=2000, overlap=200` (characters) | LangChain's text splitters | comparing with LangChain | `pip install 'ragcourt[langchain]'`; sizes in characters |
| `paragraph` | `size=512` | packs whole paragraphs (blank-line separated) up to `size` | text written in paragraphs | a long paragraph passes `size` |
| `semantic` | `size=512, percentile=25` | embeds every sentence and starts a new chunk where two neighbouring sentences are least alike | text that changes topic without headings | one embedding per sentence (kept in the cache); needs an embedding model |
| `llm_boundaries` | `window=2000` | a chat model reads the numbered sentences of a window and says where chunks should start; it never changes the text | trying what a model would choose | slow: one chat call per window (kept, so paid once) |
| `chonkie.token`, `chonkie.sentence`, `chonkie.recursive`, `chonkie.fast` | | the chonkie library's chunkers (`fast` counts bytes) | comparing with chonkie | `pip install 'ragcourt[chonkie]'` |
| `chonkie.semantic`, `chonkie.neural` | | chonkie's semantic chunker, and a BERT model that predicts chunk starts | comparing with chonkie | `pip install 'ragcourt[chonkie,local]'`; the model is downloaded only after your yes |
| `langchain.recursive`, `langchain.markdown`, `langchain.character` | `size=2000, overlap=200` (characters) | LangChain's text splitters | comparing with LangChain | `pip install 'ragcourt[langchain]'`; sizes in characters |
| `langchain.token` | `size=512, overlap=64` | LangChain's tiktoken windows | comparing with LangChain | also `pip install 'ragcourt[tokens]'` |
| `llamaindex.sentence`, `llamaindex.markdown` | `size=1024, overlap=200` for the first | LlamaIndex's default splitter, and its Markdown sections | comparing with LlamaIndex | `pip install 'ragcourt[llamaindex]'` |
| your own | | any function from text to a list of strings | your documents' quirks | chapter 21 |

The native chunkers count sizes in reference tokens (chapter 3), the same for every embedder, so they
compare fairly. None of them ever rewrites the text: every chunk is a piece of the document, which is
what lets a question's quote be found in it. `ragcourt stages` lists every chunker with what it needs
(chapter 20). Every parameter and default is in [the stages reference](../docs/stages.md#chunkers).

## Specs: a chunker and its parameters

A chunker and its parameters are written as one **spec**: `name:key=value,key=value`.

```text
recursive                         the defaults: size 512, overlap 64
recursive:size=256,overlap=32
sentence:size=200
markdown:size=1024,overlap=0
```

A misspelled parameter is an error that lists the right ones. Specs carry commas, so a list of chunkers
on the command line is separated by `;`: `--chunkers "markdown;recursive:size=256,overlap=32"`.

## The one rule

A chunker must return text that is in the document, unchanged. ragcourt finds where each chunk lies in
the source (exactly, or with differences in spaces and line breaks ignored), because it judges every
chunker against the same gold quotes, which are spans of the documents (chapter 10). A chunker that adds
text (a summary, the document's title in front of every chunk) cannot be placed, and fails with an error
naming the chunk.

```python
from ragcourt import ChunkNotInSource, Document
from ragcourt.core.offsets import chunk_spans

document = Document("a.md", "First line.\nSecond   line.")
chunks = chunk_spans(document, ["First line.", "Second line."], "mine")  # spaces may differ
assert [(chunk.start, chunk.end) for chunk in chunks] == [(0, 11), (12, 26)]

try:
    chunk_spans(document, ["Title: First line."], "mine")
except ChunkNotInSource as error:
    message = str(error)
assert "not in the source" in message
```

## Choosing

You don't have to choose by guessing. `ragcourt audit` shows how each chunker cuts your documents, by
code, in seconds (chapter 13), and `ragcourt rank` measures every chunker in its list on your own
questions (chapter 16). In the real runs of chapter 26, the chunker mattered as much as the embedder,
and the default `recursive` at 512 tokens was beaten by smaller or heading-aware chunks on three sets of
documents.

**Next:** [embeddings and vector search](05-embeddings.md).
