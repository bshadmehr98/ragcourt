"""Evaluating one pipeline on every question, with chunkings and vectors shared between pipelines (§8.1).

Chunking costs nothing and is kept in memory; vectors come through the embedding cache (design §10.2), so a
chunker and embedder pair is embedded once per corpus, ever. Each finished evaluation is written to the run's
folder, so a resumed run does not measure it again (design §10.4).
"""

from __future__ import annotations

import functools
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from ragcourt import stages
from ragcourt.core.chunking import Chunked, chunk_corpus
from ragcourt.core.generate import MAX_REFUSED
from ragcourt.core.pipeline import Rerank, Settings, Timing, run_pipeline
from ragcourt.core.relevance import TokenMap
from ragcourt.core.sizes import percentile
from ragcourt.errors import EndpointError
from ragcourt.flows.stage_inputs import Given, stage_inputs, with_rewrites
from ragcourt.io import run_files
from ragcourt.io.chat_cache import CachedChat
from ragcourt.io.embedders import endpoint_model
from ragcourt.io.project import Project
from ragcourt.stages.specs import RERANKER_INJECTED, check_params, parse_spec
from ragcourt.text_units import count_tokens, estimate_tokens
from ragcourt.types import Chunk, Corpus, Embedder, Search, Vector
from ragcourt.types.questions import Question
from ragcourt.types.results import Costs, Evaluation, PipelineSpec, QuestionResult, is_lexical


@dataclass
class Evaluator:
    """Evaluates pipelines for one run; its state is what it has already chunked, embedded and measured."""

    project: Project
    corpus: Corpus
    questions: list[Question]
    settings: Settings
    tokens: TokenMap
    folder: Path
    chunkings: dict[str, Chunked] = field(default_factory=dict[str, Chunked])
    embedders: dict[str, Embedder] = field(default_factory=dict[str, Embedder])
    vectors: dict[tuple[str, str], tuple[list[Vector], list[int] | None]] = field(
        default_factory=dict[tuple[str, str], tuple[list[Vector], list[int] | None]]
    )
    queries: dict[str, dict[str, Vector]] = field(default_factory=dict[str, dict[str, Vector]])
    chat: CachedChat | None = None  # the client with chat replies kept, made when first needed (0007)

    def client(self) -> CachedChat:
        """The one client, with the chat replies of stages kept in ``.ragcourt/cache/chat/``."""
        if self.chat is None:
            self.chat = CachedChat(self.project.client, self.project.workdir / "cache" / "chat")
        return self.chat

    def text_of(self, document: str) -> str:
        """A document's text."""
        return next(item.text for item in self.corpus.documents if item.id == document)

    def chunked(self, spec_text: str) -> Chunked:
        """The corpus cut by one chunker (checked parameters, spans found)."""
        if spec_text not in self.chunkings:
            spec = parse_spec(spec_text)
            stage = stages.find("chunker", spec.name)
            check_params(stage.function, spec)
            model = str(spec.kwargs().get("model") or self.project.role("embedders").models[0])
            given = Given(self.client(), self._embed(model))
            inputs = stage_inputs(self.project, "chunker", spec, given)
            chunk = functools.partial(stage.function, **spec.kwargs(), **inputs)
            self.chunkings[spec_text] = chunk_corpus(self.corpus.documents, chunk, str(spec))
        return self.chunkings[spec_text]

    def embedder(self, name: str) -> Embedder:
        """The embedder, behind the cache, built once."""
        if name not in self.embedders:
            self.embedders[name] = self.project.embedder(name)
        return self.embedders[name]

    def chunk_vectors(self, chunker: str, embedder: str) -> tuple[list[Vector], list[int] | None]:
        """The vectors of a chunking and their token counts (None when the embedder cannot count)."""
        key = (chunker, embedder)
        if key not in self.vectors:
            embedded = self.embedder(embedder).embed([chunk.text for chunk in self.chunked(chunker).chunks])
            self.vectors[key] = (embedded.vectors, embedded.token_counts)
        return self.vectors[key]

    def query_vector(self, embedder: str) -> Callable[[str], Vector]:
        """A function from a question's text to its vector, every question embedded in one go."""
        if embedder not in self.queries:
            texts = sorted({question.question for question in self.questions})
            vectors = self.embedder(embedder).embed(texts, as_query=True).vectors
            self.queries[embedder] = dict(zip(texts, vectors, strict=True))
        known = self.queries[embedder]

        def embed_query(text: str) -> Vector:
            if text not in known:
                known[text] = self.embedder(embedder).embed([text], as_query=True).vectors[0]
            return known[text]

        return embed_query

    def evaluate(self, spec: PipelineSpec) -> Evaluation:
        """Every question through one pipeline, from the run's folder when already measured."""
        saved = run_files.load_evaluation(self.folder, spec)
        if saved is not None and set(saved.results) == {question.id for question in self.questions}:
            return saved  # measured on these very questions before an interruption
        chunks = self.chunked(spec.chunker).chunks
        needs_vectors = not is_lexical(spec.retriever) and spec.embedder is not None
        vectors, counts = (
            self.chunk_vectors(spec.chunker, spec.embedder)
            if needs_vectors and spec.embedder
            else (None, None)
        )
        embed_query = self.query_vector(spec.embedder) if spec.embedder and needs_vectors else _no_vectors
        rewrites: dict[str, list[str]] = {}
        search_of = self._search_of(spec.retriever, embed_query, spec.embedder, rewrites.__setitem__)
        failures: list[str] = []
        results, timing = run_pipeline(
            chunks,
            search_of,
            vectors,
            _guarded(self._rerank(spec.reranker), failures),
            self.questions,
            (self.settings, self.tokens, time.perf_counter),
        )
        results = with_rewrites(results, self.questions, rewrites)
        costs = replace(self._costs(spec, (vectors, counts), results, timing), rerank_failures=len(failures))
        evaluation = Evaluation(spec, results, costs)
        run_files.save_evaluation(self.folder, evaluation)
        return evaluation

    def _search_of(
        self,
        retriever: str,
        embed_query: Callable[[str], Vector],
        embedder: str | None,
        note: Callable[[str, list[str]], None],
    ) -> Callable[[list[str], list[Vector] | None], Search]:
        spec = parse_spec(retriever)
        stage = stages.find("retriever", spec.name)
        check_params(stage.function, spec)
        given = Given(self.client(), self._embed(embedder) if embedder else None, note)
        inputs = stage_inputs(self.project, "retriever", spec, given)

        def search_of(texts: list[str], vectors: list[Vector] | None) -> Search:
            built: Search = stage.function(texts, vectors, embed_query, **spec.kwargs(), **inputs)
            return built

        return search_of

    def _rerank(self, reranker: str) -> Rerank | None:
        spec = parse_spec(reranker)
        if spec.name == "none":
            return None
        stage = stages.find("reranker", spec.name)
        check_params(stage.function, spec, injected=RERANKER_INJECTED)
        extra = stage_inputs(self.project, "reranker", spec, Given(self.client()))
        return functools.partial(stage.function, **spec.kwargs(), **extra)

    def _embed(self, embedder: str) -> Callable[[list[str]], list[Vector]]:
        """Texts embedded as documents by ``embedder``, through the cache; built only when first used."""

        def embed(texts: list[str]) -> list[Vector]:
            return self.embedder(embedder).embed(texts).vectors

        return embed

    def _costs(
        self,
        spec: PipelineSpec,
        embedded: tuple[list[Vector] | None, list[int] | None],
        results: dict[str, QuestionResult],
        timing: Timing,
    ) -> Costs:
        vectors, counts = embedded
        chunks = self.chunked(spec.chunker).chunks
        sizes = counts or [estimate_tokens(chunk.text) for chunk in chunks]
        per_query = [self._top_tokens(chunks, result) for result in results.values()]
        latencies = sorted(timing.query_ms)
        return Costs(
            vectors=len(vectors or []),
            chunk_tokens_median=percentile(sizes, 0.5),
            chunk_tokens_p95=percentile(sizes, 0.95),
            tokens_measured=counts is not None,
            tokens_per_query=statistics.fmean(per_query) if per_query else 0.0,
            latency_ms_p50=round(latency_at(latencies, 0.5), 2),
            latency_ms_p95=round(latency_at(latencies, 0.95), 2),
            index_ms=timing.index_ms,
            cost_usd=self._price(spec.embedder, sum(sizes) if vectors else 0),
        )

    def _top_tokens(self, chunks: list[Chunk], result: QuestionResult) -> int:
        """Reference tokens in the top k chunks: what a model would be given to answer."""
        return sum(count_tokens(chunks[index].text) for index in result.final[: self.settings.k])

    def _price(self, embedder: str | None, tokens: int) -> float | None:
        """Dollars for the embedding: local models cost nothing; an endpoint's price must be configured."""
        model = None if embedder is None else endpoint_model(embedder)
        if model is None:
            return 0.0
        price = self.project.config.prices.get(model)
        return None if price is None else round(price * tokens / 1_000_000, 6)


def _no_vectors(text: str) -> Vector:
    """The query embedder of a pipeline that has none (a lexical retriever never calls it)."""
    del text
    return []


def latency_at(ordered: list[float], share: float) -> float:
    """The value at ``share`` (0..1) of sorted latencies; 0 for none."""
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else 0.0


def _guarded(rerank: Rerank | None, failures: list[str]) -> Rerank | None:
    """A reranker whose call the server refused even after its retries (a 5xx, a timeout) keeps the
    retrieval order for that question and is counted, so one refused call does not end an hour-long run
    (D-057). A server that cannot be reached still stops the run."""
    if rerank is None:
        return None

    streak: list[str] = []  # refusals in a row

    def guarded(query: str, candidates: list[str]) -> list[float]:
        try:
            scores = rerank(query, candidates)
        except EndpointError as error:
            if not error.retryable or len(streak) + 1 >= MAX_REFUSED:  # the server is gone or broken
                raise
            streak.append(str(error))
            failures.append(str(error))
            return [float(len(candidates) - position) for position in range(len(candidates))]
        streak.clear()
        return scores

    return guarded
