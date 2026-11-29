"""The whole file shown in docs/configuration.md is the defaults: read, it changes nothing."""

from __future__ import annotations

import re
from pathlib import Path

from ragcourt import load_config
from ragcourt.types.config import ROLES

CONFIG_DOC = Path(__file__).resolve().parents[2] / "docs" / "configuration.md"


def test_the_documented_file_is_the_defaults(tmp_path: Path) -> None:
    documented = tmp_path / "documented"
    empty = tmp_path / "empty"
    documented.mkdir()
    empty.mkdir()
    first_block = re.search(r"```text\n(.*?)```", CONFIG_DOC.read_text(), flags=re.DOTALL)
    assert first_block is not None
    (documented / "ragcourt.toml").write_text(first_block.group(1))

    shown, default = load_config(documented), load_config(empty)

    assert shown.file is not None  # the file was read, not skipped
    settings = ("seed", "ollama_url", "stages_dir", "prompts_dir", "endpoints", "prices")
    for name in (*settings, "questions", "search", "audit", "budget"):
        assert getattr(shown, name) == getattr(default, name), name
    for role in ROLES:
        assert shown.role(role).models == default.role(role).models, role
