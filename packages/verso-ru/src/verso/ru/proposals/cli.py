"""proposals: readings offered beside a record's fields, checked, counted and written out for a server.

    verso proposals check  --village DIR [ID …] [--who] [--records DIR]
    verso proposals status --village DIR [--records DIR]
    verso proposals export --village DIR [--out FILE]

The proposals are `<village>/proofsheets/<id>/proposals.toml`, the owner's refusals `<village>/proofsheets/kept.toml`
(docs/scans.md, «Proposals in the card»). Nothing here changes a record.

`check` alone holds every file of the village to its format and reads no record: the data's lint. With the names of
folders (ID) it also holds theirs to the records — is each quoted as it stands, does it offer something new —: before
new proposals are sent. `--who` first writes into those folders' proposals whom each is about, where it is not said.
`status` counts how the open sheets' proposals stand, and names those that no longer have anything to decide because
the field was changed otherwise, or the record or the person is not there. `export` writes the open sheets' proposals
and every refusal as JSON (`--out`, default stdout), once `check` has nothing to say.

The records are read from the village's export, `--records` or `records/` beside the village (`verso export-records`);
one that is not the DSL's any more is refused.

Exit codes: 0 — done, 1 — refused, with a line for each reason, 2 — input that cannot be used.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from verso.core.pipeline.records import StaleRecords, read_files
from verso.core.proposals import wire
from verso.core.proposals.spec import FILE, Who, folders, place
from verso.core.proposals.state import ABSENT, CHANGED, STATES
from verso.core.proposals.write import ProposalsError, add_who
from verso.ru.messages import t
from verso.ru.proofsheet.records import RecordIndex, RecordsMissing
from verso.ru.proposals.check import DIRECTORY, Found, Proposals, held_of, ready, stands, structure

__all__ = ["main"]

_PROG = "verso proposals"


class Unusable(Exception):
    """Input that cannot be used: exit 2."""


def _records(args: argparse.Namespace, village: Path) -> RecordIndex:
    root = Path(args.records) if args.records else village.resolve().parent / "records"
    try:
        read_files(village.resolve(), root)             # refuses an export that is not the DSL's any more
        return RecordIndex.load(root, village.resolve().name)
    except (StaleRecords, RecordsMissing) as error:
        raise Unusable(str(error)) from None


def _say(found: Sequence[Found]) -> None:
    for one in found:
        print(one)


def _write_who(village: Path, sheet: str, proposals: Proposals, records: RecordIndex) -> int:
    """The `who` missing in the proposals of `sheet`, from the records as they stand; how many were written."""
    who: dict[str, Who] = {}
    for p in (p for one in proposals.sheets if one.id == sheet for p in one.proposals):
        if p.gone or p.who is not None or place(p.sets[0].path).role is None:
            continue
        held = held_of(records, p.record)
        found = held.who(p.sets[0].path) if held is not None else None
        if found is not None:
            who[p.id] = found
    return add_who(village / DIRECTORY / sheet / FILE, who) if who else 0


def check(args: argparse.Namespace) -> int:
    village: Path = args.village
    found = structure(village)
    names = {folder.name for folder in folders(village / DIRECTORY)}
    unknown = [id_ for id_ in args.id if id_ not in names]
    if unknown:
        raise Unusable(str(t("proposals.cli.no_sheet", id=", ".join(unknown), village=str(village))))
    if args.who and not args.id:
        raise Unusable(str(t("proposals.cli.who_needs_id")))
    refusals = list(found.findings)
    warnings: list[Found] = []
    if args.id:
        records = _records(args, village)
        if args.who:
            written = sum(_write_who(village, id_, found, records) for id_ in args.id)
            print(t("proposals.cli.who", count=written))
            found = structure(village)
            refusals = list(found.findings)
        strict, warnings = ready(found, args.id, records)
        refusals += strict
    _say([*refusals, *(Found(w.where, t("proposals.cli.warning", text=str(w.message))) for w in warnings)])
    print(t("proposals.cli.checked", sheets=len(found.sheets), proposals=sum(len(s.proposals) for s in found.sheets),
            kept=len(found.kept), refusals=len(refusals), warnings=len(warnings)))
    return 1 if refusals else 0


def status(args: argparse.Namespace) -> int:
    village: Path = args.village
    found = structure(village)
    if found.findings:
        _say(found.findings)
        return 1
    counts: dict[str, int] = dict.fromkeys(STATES, 0)
    proposals = found.open()
    records = _records(args, village) if proposals else None
    named: list[str] = []
    for p in proposals:
        assert records is not None
        state = stands(p, records, found.kept).state
        counts[state] += 1
        if state in (CHANGED, ABSENT):
            paths = ", ".join(s.path for s in p.sets)
            text = t("proposals.cli.changed", proposal=p.name, record=p.record, paths=paths) if state == CHANGED \
                else t("proposals.cli.absent", proposal=p.name, record=p.record, paths=paths)
            named.append(str(text))
    for line in named:
        print(line)
    print(t("proposals.cli.status", **counts))
    return 0


def export(args: argparse.Namespace) -> int:
    village: Path = args.village
    found = structure(village)
    if found.findings:
        for one in found.findings:
            print(one, file=sys.stderr)
        return 1
    document = wire.dump(village.resolve().name, found.open(), found.kept)
    text = json.dumps(document, ensure_ascii=False, indent=1) + "\n"
    if args.out is None:
        sys.stdout.write(text)
        return 0
    try:
        Path(args.out).write_text(text, encoding="utf-8")
    except OSError as error:
        raise Unusable(str(error)) from None
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog=_PROG, description=str(t("proposals.cli.description")))
    sub = ap.add_subparsers(dest="action", required=True, metavar="check|status|export")
    for name, run, message in (("check", check, t("proposals.cli.check_help")),
                               ("status", status, t("proposals.cli.status_help")),
                               ("export", export, t("proposals.cli.export_help"))):
        said = str(message)
        p = sub.add_parser(name, help=said, description=said)
        p.add_argument("--village", required=True, type=Path, metavar="DIR", help=str(t("proposals.cli.village_help")))
        if name == "check":
            p.add_argument("id", nargs="*", metavar="ID", help=str(t("proposals.cli.id_help")))
            p.add_argument("--who", action="store_true", help=str(t("proposals.cli.who_help")))
        if name == "export":
            p.add_argument("--out", metavar="FILE", help=str(t("proposals.cli.out_help")))
        else:
            p.add_argument("--records", metavar="DIR", help=str(t("proposals.cli.records_help")))
        p.set_defaults(run=run)
    args = ap.parse_args(argv)
    if not args.village.is_dir():
        print(f"{_PROG}: {t('proposals.cli.no_village', village=str(args.village))}", file=sys.stderr)
        return 2
    try:
        return args.run(args)
    except (Unusable, ProposalsError) as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
