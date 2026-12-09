"""folds-index: write a village's index of personas to its cache, for the editor's fold rule (PRS001).

    verso folds-index --village Горюхино

`verso export-records` writes it too, when it exports into the workspace's `records/` (`verso.core.folds.cache`).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from verso.core.folds.cache import write_index_cache
from verso.core.pipeline.folds import village_index
from verso.ru.messages import t


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso folds-index", description=str(t("folds.cli.index_description")))
    ap.add_argument("--village", required=True, help=str(t("folds.cli.help_village")))
    args = ap.parse_args(argv)
    village = Path(args.village)
    index = village_index(village)
    path = write_index_cache(village, index)
    print(t("folds.cli.index_written", path=path, count=len(index)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
