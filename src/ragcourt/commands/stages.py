"""``ragcourt stages``: every built-in stage with its tier, what it needs, its licence and its level.

The level says what was run, never what is better (change 0007): ``supported``, ``smoke-tested`` (run
once for real, dated) or ``measured`` (ranked in a recorded run, on that corpus only). Your own stages are
listed after the built-ins.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ragcourt import stages
from ragcourt.flows.levels import stage_levels
from ragcourt.io.project import AddParser, Project, open_project
from ragcourt.io.stages_output import LEVELS, claim, markdown_table, stages_table
from ragcourt.io.terminal import for_people, table

NAME = "stages"
HELP = "list the built-in stages with their tier, needs, licence and level"
STAGE_KINDS = ("chunker", "embedder", "retriever", "reranker")
KINDS = (*STAGE_KINDS, "model")


def register(add_parser: AddParser, common: argparse.ArgumentParser) -> None:
    """Add ``stages``."""
    parser = add_parser(NAME, help=HELP, description=for_people(__doc__), parents=[common])
    parser.add_argument("--kind", choices=KINDS, help="only this kind (model: the models named for a stage)")
    parser.add_argument("--markdown", action="store_true", help="the table as Markdown, for docs/stages.md")
    parser.set_defaults(run=run)


def run(args: argparse.Namespace) -> int:
    """Print the table, the levels' meaning, the claim, and your own stages."""
    project = open_project(args.options)
    rows = [(entry, shown) for entry, shown in stage_levels() if args.kind in (None, entry.kind)]
    if args.markdown:
        print(markdown_table(rows))
        return 0
    print(stages_table(rows))
    print(f"\n{LEVELS}")
    if args.kind is None:
        print(f"\n{claim(rows)}")
    own = _own_stages(project, args.kind)
    if own:
        print("\nYour own stages:\n" + table(["kind", "name", "file"], own))
    return 0


def _own_stages(project: Project, only: str | None) -> list[list[str]]:
    rows: list[list[str]] = []
    for kind in STAGE_KINDS:
        if only in (None, kind):
            rows += [
                [kind, name, Path(stages.find(kind, name).file).name]
                for name in project.user_stage_names(kind)
            ]
    return rows
