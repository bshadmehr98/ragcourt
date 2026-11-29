"""docs/cli.md names every option of every command, and neither it nor design/current.md names one the
command line does not have."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from ragcourt.cli import build_parser, common_options

CLI_DOC = Path(__file__).resolve().parents[2] / "docs" / "cli.md"
DESIGN = CLI_DOC.parents[1] / "design" / "current.md"
FLAG = re.compile(r"(?<![\w-])--?[a-z][a-z-]*")
LONG_FLAG = re.compile(r"(?<![\w-])--[a-z][a-z-]*")


def sections() -> dict[str, str]:
    """The text of each `## `command`` section of docs/cli.md, by command name."""
    found: dict[str, str] = {}
    for part in re.split(r"^## ", CLI_DOC.read_text(), flags=re.MULTILINE)[1:]:
        title, _, body = part.partition("\n")
        match = re.fullmatch(r"`(\w+)`", title.strip())
        if match:
            found[match.group(1)] = body
    return found


def commands() -> dict[str, argparse.ArgumentParser]:
    """Each command's parser, from the subparsers of the command line."""
    actions = [a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return dict(actions[0].choices)


def options(parser: argparse.ArgumentParser) -> set[str]:
    """The option strings of a parser, without --help."""
    found: set[str] = set()
    for action in parser._actions:
        found |= {option for option in action.option_strings if option not in ("-h", "--help")}
    return found


COMMON = options(common_options())


def synopsis_flags(body: str) -> set[str]:
    """The flags in the synopsis lines (`ragcourt …`) of a section's text blocks."""
    flags: set[str] = set()
    for block in re.findall(r"```text\n(.*?)```", body, flags=re.DOTALL):
        for line in block.splitlines():
            flags |= set(FLAG.findall(line.split("#", 1)[0]))  # a comment after # is not a synopsis
    return flags


def test_every_command_has_a_section() -> None:
    assert set(commands()) <= set(sections())


def test_every_option_is_in_its_section() -> None:
    texts = sections()
    missing: list[str] = []
    for name, parser in commands().items():
        for option in sorted(options(parser) - COMMON):
            if f"`{option}" not in texts[name]:
                missing.append(f"{name} {option}")
    common_text = CLI_DOC.read_text().split("## Options every command takes", 1)[1].split("\n## ", 1)[0]
    missing += [f"common {option}" for option in sorted(COMMON) if f"`{option}" not in common_text]
    assert not missing, f"docs/cli.md does not name: {missing}"


def test_every_synopsis_flag_exists() -> None:
    texts = sections()
    unknown: list[str] = []
    for name, parser in commands().items():
        known = options(parser) | COMMON | {"--help", "-h"}
        unknown += [f"{name} {flag}" for flag in sorted(synopsis_flags(texts[name]) - known)]
    assert not unknown, f"docs/cli.md names options that do not exist: {unknown}"


def test_the_design_names_only_options_that_exist() -> None:
    known = COMMON | {"--help"}
    for parser in commands().values():
        known |= options(parser)
    design = DESIGN.read_text()
    named = set(LONG_FLAG.findall(design))
    assert not named - known, f"design/current.md names options that do not exist: {sorted(named - known)}"
    common_line = next(line for line in design.splitlines() if line.startswith("Common: "))
    every_command = common_line.split(";", 1)[0]  # what follows ';' exists only on some commands (--json)
    assert set(FLAG.findall(every_command)) == COMMON - {"--quiet"}  # the design writes -q only
