# 3. Documents, text and tokens

**What you will learn**

- how documents become the text a RAG system works on;
- what a span is, and why exact positions matter;
- what a token is, and why two models count the same text differently;
- what an input limit is, and how text past it silently disappears.

## Documents become text

A retrieval system works on text, so every document is first read as text. ragcourt reads Markdown,
plain text, reStructuredText and HTML as they are, and PDF with an extra. Each document gets an **id**:
its path relative to the folder.

```python
from ragcourt import load_documents
from ragcourt.testing import corpus_path

corpus = load_documents(corpus_path())
ids = [document.id for document in corpus.documents]
assert ids[:3] == ["changelog.md", "configuration.md", "faq.txt"] and len(ids) == 13

monitoring = next(document for document in corpus.documents if document.id == "monitoring.html")
assert monitoring.text.startswith("# Monitoring")  # HTML arrives as Markdown-shaped text
assert "| Metric | Type | Meaning |" in monitoring.text  # its table as | a | b | rows
```

Text files are read as they are written; only line endings are made the same (`\n`). HTML is the one
format that has to be turned into text first: ragcourt keeps the page's readable content, writes headings
as `#` lines and tables as `| a | b |` rows, and drops menus and scripts, so a site's navigation does not
become part of every document. A file that cannot be read (not UTF-8, say) is skipped with the reason,
never guessed.

Whatever you use to build RAG, look at the text your system actually gets. PDF is the usual surprise:
columns read across, words broken at line ends, a header on every page ([PDF](../docs/pdf.md)).

## Positions and spans

Because the text is kept exactly, any piece of it can be named by two numbers: where it starts and where
it ends, counted in characters from the start of the document. That pair is a **span**, written
`[start, end)`: the start is included, the end is not.

```python
text = "Every running job has a timeout. The default timeout is 300 seconds."
start = text.index("The default")
end = start + len("The default timeout is 300 seconds.")
assert (start, end) == (33, 68)
assert text[start:end] == "The default timeout is 300 seconds."
```

Spans are how ragcourt knows, by arithmetic, whether a chunk holds an answer: a chunk is a span, a gold
answer is a span, and one contains the other or not (chapter 10). That is why a chunker must return text
of the document unchanged: ragcourt finds where each chunk lies, and a chunk with added or rewritten text
lies nowhere (chapter 4).

## Tokens

Models do not read characters; they read **tokens**. A token is a word, a piece of a word, or a
punctuation mark; each model has its own **tokenizer** that decides how text is cut. The same sentence
is often a different number of tokens for two models, so a size measured in one model's tokens does not
transfer to another.

To compare chunkers fairly, whatever the embedder, ragcourt has its own fixed way of counting:
**reference tokens**, which are words (runs of letters, digits and `_`) and single punctuation marks. Its
chunkers' sizes, and every token metric (chapter 11), are in reference tokens.

```python
from ragcourt.text_units import count_tokens, estimate_tokens, token_spans

text = "Set max_inflight to 200."
assert [text[a:b] for a, b in token_spans(text)] == ["Set", "max_inflight", "to", "200", "."]
assert count_tokens(text) == 5  # reference tokens
assert estimate_tokens(text) == 6  # characters / 4, rounded up: the estimate when no model can count
```

When ragcourt reports a chunk's size in an **embedder's** tokens, it says how that size was found:
**measured** when the model counted them (through Ollama, each chunk's count is the one Ollama reports),
**estimated** (characters / 4) when it could not. You will see these two words next to every size.

## The input limit

Every embedding model reads at most a fixed number of tokens, its **input limit** (also called its
context length or maximum sequence length), and **silently ignores the rest**. A 900-token chunk given
to a model that reads 512 is embedded as if it ended at token 512. If the answer sits in the last part,
the vector never saw it, and nothing tells you so.

Worse, the limit actually in force can be lower than the model advertises. Measured with Ollama on the
owner's machine, `bge-m3` advertises 8,192 tokens and read 2,048 by default (chapter 26). ragcourt asks
Ollama for the full length and measures the limit in force once per model, and both the audit
(`size.over_limit`, chapter 13) and the blame (`chunker.over_limit`, chapter 17) use that measured limit.

**The lesson for any RAG system**: know your embedder's limit in force, and keep your chunks under it.

**Next:** [chunking: cutting documents into pieces](04-chunking.md).
