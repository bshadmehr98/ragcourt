"""Measurements behind setup's tables (marker ``real_model``; change 0007 PRs 3, 4 and 8).

Run by hand on the owner's machine; each test appends one JSON line per model to a file under
``design/history/`` and asserts only what holds for any model that works (rule 3: the numbers are kept,
never assumed). Nothing here changes a default: that is a later change to ``core/recommend.py`` and the
default embedders, made from these files.

- ``RAGCOURT_TEST_CHAT_MODELS``: the chat models to measure (default: change 0007's table). Per model:
  questions kept and quotes not found verbatim, the judge's self-test score, seconds per kept question,
  whether ``think: false`` is honoured, and the memory Ollama reports for it.
- ``RAGCOURT_TEST_EMBED_MODELS``: the embedders to time on the bundled corpus's chunks (texts per second,
  one text per call, as ragcourt embeds).
- ``RAGCOURT_TEST_BGE_M3_CORPORA``: folders (``:``-separated) on which the default embedders are ranked
  with and without ``bge-m3``; it joins the defaults only if it changes a winner or a blame on one of them.
"""

import datetime
import json
import os
import shutil
import time
import urllib.request
from pathlib import Path

import pytest

from ragcourt.cli import main
from ragcourt.testing import corpus_path

pytestmark = [pytest.mark.real_model, pytest.mark.slow]
OLLAMA = os.environ.get("RAGCOURT_TEST_BASE_URL", "http://localhost:11434")
HISTORY = Path(__file__).resolve().parents[2] / "design" / "history"
CHAT_MODELS = "gemma4,gemma4:e2b,gemma4:12b,qwen3.5:4b,qwen3.5:9b,qwen3:4b,ministral-3:3b,ministral-3:8b,"
CHAT_MODELS += "granite4:micro,granite4:3b-h,llama3.2:3b,gpt-oss:20b"
EMBED_MODELS = "nomic-embed-text,embeddinggemma,mxbai-embed-large,bge-m3,qwen3-embedding:0.6b,all-minilm"
DEFAULTS = "nomic-embed-text,embeddinggemma,mxbai-embed-large"
DEVICE = os.environ.get("RAGCOURT_TEST_DEVICE", "gpu")  # cpu: the models are CPU-only aliases (num_gpu 0)


def listed(variable: str, default: str) -> list[str]:
    return [name.strip() for name in os.environ.get(variable, default).split(",") if name.strip()]


def post(path: str, body: dict[str, object]) -> dict[str, object]:
    request = urllib.request.Request(  # noqa: S310 (the local test server)
        f"{OLLAMA}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as reply:  # noqa: S310
        return json.loads(reply.read())


def installed() -> set[str]:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as reply:  # noqa: S310
            names = [model["name"] for model in json.loads(reply.read())["models"]]
    except OSError:
        return set()
    return {name.removesuffix(":latest") for name in names}


def record(file: str, row: dict[str, object]) -> None:
    row = {"date": datetime.datetime.now(tz=datetime.UTC).date().isoformat(), **row}
    with (HISTORY / file).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def needs(model: str) -> None:
    models = installed()
    if not models:
        pytest.skip(f"Ollama does not answer at {OLLAMA}")
    if model not in models:
        pytest.skip(f"{model} is not in Ollama (ollama pull {model})")


@pytest.mark.parametrize("model", listed("RAGCOURT_TEST_CHAT_MODELS", CHAT_MODELS))
def test_a_chat_model_as_writer_and_judge(
    model: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    needs(model)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ragcourt.toml").write_text(
        f'ollama_url = "{OLLAMA}"\n[models]\nwriter = "{model}"\njudge = "{model}"\n'
        "[questions]\nper_category = 4\nmin_held_out = 2\n"
    )
    started = time.monotonic()
    code = main(["questions", str(corpus_path())])
    seconds = time.monotonic() - started
    kept = (tmp_path / ".ragcourt" / "questions.jsonl").read_text().splitlines()[1:]
    dropped = [json.loads(line) for line in (tmp_path / ".ragcourt" / "questions.dropped.jsonl").open()]
    thinking = post(
        "/api/chat",
        {
            "model": model,
            "think": False,
            "stream": False,
            "messages": [{"role": "user", "content": "Say yes."}],
        },
    )
    loaded = post("/api/show", {"model": model})
    record(
        "0007-chat-models.jsonl",
        {
            "model": model,
            "exit_code": code,
            "kept": len(kept),
            "not_verbatim": sum(1 for row in dropped if row.get("reason") == "quote not found verbatim"),
            "dropped": len(dropped),
            "seconds_per_kept_question": round(seconds / max(1, len(kept)), 1),
            "think_false_honoured": not thinking.get("message", {}).get("thinking"),  # type: ignore[union-attr]
            "size_bytes": loaded.get("size"),
        },
    )
    assert code in (0, 1)  # a judge that fails its self-test is a result, recorded as such


@pytest.mark.parametrize("model", listed("RAGCOURT_TEST_EMBED_MODELS", EMBED_MODELS))
def test_an_embedder_s_speed_on_the_bundled_corpus(model: str) -> None:
    needs(model)
    texts = [path.read_text()[:1500] for path in sorted(corpus_path().iterdir())] * 8
    post("/api/embed", {"model": model, "input": ["warm up"]})
    started = time.monotonic()
    for text in texts:
        post("/api/embed", {"model": model, "input": [text]})
    rate = len(texts) / (time.monotonic() - started)
    record(
        "0007-embedder-speeds.jsonl",
        {"model": model, "texts": len(texts), "texts_per_second": round(rate, 1), "device": DEVICE},
    )
    assert rate > 0


@pytest.mark.parametrize(
    "folder", [p for p in os.environ.get("RAGCOURT_TEST_BGE_M3_CORPORA", "").split(":") if p]
)
def test_whether_bge_m3_changes_a_winner_or_a_blame(
    folder: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An earlier run's questions, judge record and cache beside the folder (``../.ragcourt``) are copied,
    never written, so both runs score the same questions."""
    needs("bge-m3")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ragcourt.toml").write_text(f'ollama_url = "{OLLAMA}"\n')
    earlier = Path(folder).parent / ".ragcourt"
    for name in ("questions.jsonl", "questions.dropped.jsonl", "judge", "cache"):
        source = earlier / name
        if source.is_dir():
            shutil.copytree(source, tmp_path / ".ragcourt" / name)
        elif source.is_file():
            (tmp_path / ".ragcourt").mkdir(exist_ok=True)
            shutil.copy(source, tmp_path / ".ragcourt" / name)
    outcome: dict[str, object] = {}
    for label, embedders in (("without", DEFAULTS), ("with", f"{DEFAULTS},bge-m3")):
        assert main(["rank", folder, "--yes", "--embedders", embedders]) == 0
        run = sorted((tmp_path / ".ragcourt" / "runs").glob("*"))[-1]
        outcome[label] = summary(json.loads((run / "results.json").read_text()))
    without, with_it = outcome["without"], outcome["with"]
    differs = {key: without[key] != with_it[key] for key in ("chosen", "winners", "causes")}  # type: ignore[index]
    corpus = Path(folder).parent.name
    record("0007-bge-m3.jsonl", {"corpus": corpus, **outcome, "differs": differs})


def summary(results: dict) -> dict[str, object]:  # type: ignore[type-arg]
    """What the decision looks at: the chosen pipeline, each board's winner, the blamed mechanisms, and the
    embedder board's rows (held-out mean and interval)."""
    rows = [
        [row["label"], row["overall"]["mean"], row["overall"]["low"], row["overall"]["high"]]
        for row in results["boards"][0]["rows"]
    ]
    return {
        "chosen": results["chosen"],
        "winners": [board.get("winner") for board in results["boards"]],
        "causes": sorted(blame["mechanism"] for blame in results["blames"]),
        "embedder_board": rows,
        "minutes": results["time_minutes"],
    }


@pytest.mark.parametrize(
    "spec", listed("RAGCOURT_TEST_RERANKERS", "cross-encoder:model=cross-encoder/ms-marco-MiniLM-L6-v2")
)
def test_a_reranker_s_speed(spec: str) -> None:
    """Seconds per call over 50 candidates (the search's depth), on the device torch sees."""
    torch = pytest.importorskip("torch")
    from ragcourt import stages
    from ragcourt.stages.local_models import on_machine
    from ragcourt.stages.specs import parse_spec

    parsed = parse_spec(spec)
    model = str(parsed.kwargs().get("model", ""))
    if model and not on_machine(model) and os.environ.get("RAGCOURT_TEST_ALLOW_DOWNLOAD") != "1":
        pytest.skip(f"{model} is not on this machine")
    stages.load_builtins()
    rerank = stages.find("reranker", parsed.name).function
    candidates = ([path.read_text()[:1200] for path in sorted(corpus_path().iterdir())] * 4)[:50]
    rerank("warm up", candidates[:2], **parsed.kwargs(), allow_download=True)
    started = time.monotonic()
    for question in ("how are jobs retried", "what does the sweeper do", "where are logs kept"):
        assert len(rerank(question, candidates, **parsed.kwargs(), allow_download=True)) == len(candidates)
    seconds = (time.monotonic() - started) / 3
    device = "gpu" if torch.cuda.is_available() else "cpu"
    row = {"reranker": spec, "device": device, "seconds_per_call_of_50": round(seconds, 3)}
    record("0007-reranker-speeds.jsonl", row)
