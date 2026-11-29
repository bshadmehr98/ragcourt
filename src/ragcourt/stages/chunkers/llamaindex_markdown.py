"""``llamaindex.markdown``: LlamaIndex's MarkdownNodeParser, a thin adapter (0007; extra ``llamaindex``).

One node per heading section, the heading kept, as LlamaIndex cuts Markdown; a section is not cut to a
size (that is LlamaIndex's behaviour, so ``chunker.too_small`` cannot happen and long sections dilute).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker


@chunker("llamaindex.markdown")
def llamaindex_markdown(text: str) -> list[str]:
    """LlamaIndex's Markdown sections."""
    try:
        from llama_index.core import Document  # noqa: PLC0415 (an optional extra)
        from llama_index.core.node_parser import MarkdownNodeParser  # noqa: PLC0415
    except ImportError as error:
        raise ExtraMissing("llamaindex.markdown needs it: pip install 'ragcourt[llamaindex]'.") from error
    nodes = MarkdownNodeParser().get_nodes_from_documents([Document(text=text)])
    return [node.get_content() for node in nodes if node.get_content().strip()]
