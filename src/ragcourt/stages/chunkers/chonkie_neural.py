"""``chonkie.neural``: chonkie's NeuralChunker, a BERT model that predicts where chunks start (change 0007).

Extras ``chonkie`` and ``local`` (which brings transformers). ragcourt loads the model and its tokenizer,
from the machine or after the user's yes (``stages/local_models.py``), and hands both to chonkie.
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker
from ragcourt.stages.local_models import load, quiet_hub


@chunker("chonkie.neural")
def chonkie_neural(
    text: str, model: str = "mirth/chonky_distilbert_base_uncased_1", *, allow_download: bool = False
) -> list[str]:
    """The chunks chonkie's boundary model finds."""
    quiet_hub()  # before the library reads its settings
    try:
        from chonkie import NeuralChunker  # noqa: PLC0415 (optional extras)
        from transformers import AutoModelForTokenClassification, AutoTokenizer  # noqa: PLC0415
    except ImportError as error:
        raise ExtraMissing("chonkie.neural needs them: pip install 'ragcourt[chonkie,local]'.") from error
    network = load(AutoModelForTokenClassification.from_pretrained, model, allow_download=allow_download)
    tokenizer = load(AutoTokenizer.from_pretrained, model, allow_download=allow_download)
    splitter = NeuralChunker(model=network, tokenizer=tokenizer, device_map="cpu")
    return [chunk.text for chunk in splitter.chunk(text) if chunk.text.strip()]
