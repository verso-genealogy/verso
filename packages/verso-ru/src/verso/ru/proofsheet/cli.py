"""`verso scans proofsheet check|build|answers` — a proofsheet's spec checked against the records and the frames, its
page built, the owner's answers taken.

`check SPEC` parses the spec (C1, C8, C9), then plans every image (`verso.ru.proofsheet.plan`): one line a finding
(`C5 q2.crop[1]: …`), then the count of questions, images, refusals and warnings. `--structure` stops after the parse
— no records, no frames: the data lint's mode. The village defaults to the directory the spec's directory lies two
levels under, when it holds a `scans.toml` (the data's `<village>/proofsheets/<id>/spec.toml`); the records to
`records/` beside the village. Exit 0 done (warnings allowed), 1 refusals, 2 unusable input.

`build SPEC --frames ROOT [--out DIR]` plans as `check` does and refuses (1) on any refusal, writing nothing; else
cuts the crops into `--out` (`verso.ru.proofsheet.cut`), prints the warnings, the manifest, the page's path and each
contact sheet with its size. A non-empty `--out` that no build made is refused (1), untouched; a frame that does
not read is unusable input (2), and `--out` is left as it was.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from verso.core.proofsheet.spec import Finding, Spec, SpecError, load_spec
from verso.core.scans import stanza
from verso.ru.messages import t
from verso.ru.proofsheet import cut
from verso.ru.proofsheet.kinds import CROP_KINDS
from verso.ru.proofsheet.plan import Context, plan
from verso.ru.proofsheet.records import RecordIndex, RecordsMissing

__all__ = ["HELP", "add_arguments", "run"]

HELP = t("proofsheet.cli.help")
_PROG = "verso scans proofsheet"


def add_arguments(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True, metavar="check|build|answers")
    check = sub.add_parser("check", help=str(t("proofsheet.cli.check_help")),
                           description=str(t("proofsheet.cli.check_help")))
    check.add_argument("spec", metavar="SPEC")
    check.add_argument("--village", metavar="DIR", help=str(t("proofsheet.cli.village_help")))
    check.add_argument("--records", metavar="DIR", help=str(t("proofsheet.cli.records_help")))
    check.add_argument("--frames", metavar="ROOT", help=str(t("proofsheet.cli.frames_help")))
    check.add_argument("--export-hint", metavar="T", help=str(t("proofsheet.cli.export_hint_help")))
    check.add_argument("--remember-hint", metavar="T", help=str(t("proofsheet.cli.remember_hint_help")))
    check.add_argument("--structure", action="store_true", help=str(t("proofsheet.cli.structure_help")))
    build_ = sub.add_parser("build", help=str(t("proofsheet.cli.build_help")),
                            description=str(t("proofsheet.cli.build_help")))
    build_.add_argument("spec", metavar="SPEC")
    build_.add_argument("--village", metavar="DIR", help=str(t("proofsheet.cli.village_help")))
    build_.add_argument("--records", metavar="DIR", help=str(t("proofsheet.cli.records_help")))
    build_.add_argument("--frames", metavar="ROOT", required=True, help=str(t("proofsheet.cli.frames_help")))
    build_.add_argument("--export-hint", metavar="T", help=str(t("proofsheet.cli.export_hint_help")))
    build_.add_argument("--remember-hint", metavar="T", help=str(t("proofsheet.cli.remember_hint_help")))
    build_.add_argument("--out", metavar="DIR", help=str(t("proofsheet.cli.out_help")))
    later = sub.add_parser("answers", help=str(t("proofsheet.cli.not_yet", action="answers")))  # V9
    later.add_argument("rest", nargs=argparse.REMAINDER)


def run(args: argparse.Namespace) -> int:
    actions: dict[str, Callable[[argparse.Namespace], int]] = {"check": check, "build": build}
    action = actions.get(args.action)
    if action is None:
        print(f"{_PROG}: {t('proofsheet.cli.not_yet', action=args.action)}", file=sys.stderr)
        return 2
    return action(args)


def default_village(spec: Path) -> Path | None:
    """`<village>/proofsheets/<id>/spec.toml` → `<village>`, when it holds a `scans.toml`."""
    village = spec.resolve().parent.parent.parent
    return village if (village / stanza.FILE).is_file() else None


def _spec(path: Path) -> tuple[Spec | None, list[Finding]] | int:
    try:
        return load_spec(path, CROP_KINDS)
    except SpecError as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 2


def _context(args: argparse.Namespace, path: Path) -> Context | int:
    """The context the spec at `path` is planned against, or the exit code (2) of input that cannot be used."""
    village = Path(args.village) if args.village else default_village(path)
    if village is None:
        print(f"{_PROG}: {t('proofsheet.cli.no_village', spec=str(path))}", file=sys.stderr)
        return 2
    records_root = Path(args.records) if args.records else village.resolve().parent / "records"
    try:
        records = RecordIndex.load(records_root, village.resolve().name)
    except RecordsMissing as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 2
    try:
        ctx = Context.load(village, frames=Path(args.frames) if args.frames else None, records=records,
                           export_hint=args.export_hint, remember_hint=args.remember_hint)
    except stanza.StanzaError as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 2
    return ctx


def check(args: argparse.Namespace) -> int:
    path = Path(args.spec)
    loaded = _spec(path)
    if isinstance(loaded, int):
        return loaded
    spec, findings = loaded
    if spec is None or args.structure:
        report(spec, findings, [], images=_declared(spec))
        return 1 if findings else 0
    ctx = _context(args, path)
    if isinstance(ctx, int):
        return ctx
    plans, refusals, warnings = plan(spec, ctx)
    refusals = findings + refusals
    report(spec, refusals, warnings, images=len(plans))
    return 1 if refusals else 0


def build(args: argparse.Namespace) -> int:
    path = Path(args.spec)
    loaded = _spec(path)
    if isinstance(loaded, int):
        return loaded
    spec, findings = loaded
    if spec is None or findings:
        report(spec, findings, [], images=_declared(spec))
        return 1
    ctx = _context(args, path)
    if isinstance(ctx, int):
        return ctx
    out = (Path(args.out) if args.out else
           Path.home() / ".cache" / "verso" / "proofsheets" / ctx.village.resolve().name / f"{spec.id}-r{spec.rev}")
    try:
        result = cut.build(spec, ctx, out, source=path)
    except cut.BuildRefused as refused:
        report(spec, refused.refusals, refused.warnings, images=0)
        return 1
    except cut.OutRefused as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 1
    except cut.CutError as error:
        print(f"{_PROG}: {error}", file=sys.stderr)
        return 2
    for finding in result.warnings:
        print(f"{finding.code} {finding.where}: {finding.message}")
    print(result.manifest, end="")
    print(t("proofsheet.cli.page", path=str(result.page)))
    for sheet, (width, height) in zip(result.contacts, result.sizes, strict=True):
        print(f"{sheet}: {width}×{height}")
    return 0


def _declared(spec: Spec | None) -> int:
    """The crops a spec declares — what `--structure`, which plans nothing, counts as its images."""
    if spec is None:
        return 0
    notes = sum(len(n.crops) for n in spec.notes)
    return notes + sum(len(q.crops) + sum(len(m.crops) for m in q.more) for q in spec.questions)


def report(spec: Spec | None, refusals: Sequence[Finding], warnings: Sequence[Finding], *, images: int) -> None:
    for finding in (*refusals, *warnings):
        print(f"{finding.code} {finding.where}: {finding.message}")
    questions = len(spec.questions) if spec is not None else 0
    print(t("proofsheet.cli.summary", questions=questions, images=images, refusals=len(refusals),
            warnings=len(warnings)))
