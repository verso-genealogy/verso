"""Assemble a Familio submission ``.xlsx`` справочник from a parish's records.

Reads the record sets of a village's DSL files (the records export with ``VERSO_RECORDS``) across a year range
and writes one workbook with a tab per record type (рождение / брак / смерть) and a continuous сквозная
нумерация — the form Familio's indexing program expects. Only proofread records go in: a record held back as
``reviewed=False`` is left out and counted (``--with-unreviewed`` puts them in).

The workbook is the one the library builds of the МК template's layout (its record sheets, ``about`` and
``location``); ``--template FILE`` fills Familio's own file instead.

``--kind rs`` makes a revision roll's file instead, by Familio's РС template: one case of one year, a row for each
person (:mod:`verso.ru.exporters.familio_census`). ``--cases`` picks the case where the year has several.

Usage::

    python -m verso.ru.cli.familio_spravochnik <parish> <from_year> <to_year> \
        [--village-dir DIR] [--out FILE] [--template FILE] [--with-unreviewed]
    python -m verso.ru.cli.familio_spravochnik <village> <year> --kind rs \
        [--cases FUND-INVENTORY-CASE] [--village-dir DIR] [--out FILE] [--template FILE] [--with-unreviewed]

``<parish>`` is the parish the books are of — a record set's village — and, unless ``--village-dir`` says
otherwise, the directory holding them.

Example::

    python -m verso.ru.cli.familio_spravochnik Горюхино 1832 1840
    python -m verso.ru.cli.familio_spravochnik Горюхино 1834 --kind rs
"""
import argparse
from pathlib import Path

from verso.core import places
from verso.core.pipeline.load import record_namespace, village_modules
from verso.ru import corpus_data
from verso.ru.domain.statuses import catalog
from verso.ru.exporters.familio_census import (
    CONSENT_ROWS, At, FamilioRollWriter, Roll, RollRefused, collect_roll, landlords_by_status, names_in,
    read_roll_about, read_roll_locations, roll_location_rows)
from verso.ru.exporters.familio_spravochnik import (
    FamilioTemplateWriter, archives_of, blank_places, build_spravochnik, collect, known_from, location_rows, read_about,
    read_location_rows, referenced_places, unticked_consents, years_label_for)
from verso.ru.messages import t
from verso.ru.naming.transliteration import generate_res_name

__all__ = ["default_out_path", "main", "record_sets", "years_label_for"]


class NotImported(Exception):
    """DSL files of the years asked for that do not import: a справочник without them would be short."""

    def __init__(self, files: list[Path]) -> None:
        super().__init__(", ".join(str(f) for f in files))
        self.files = files


def record_sets(village_dir: Path, years: list[int], *, csv_skip: bool = True) -> list[object]:
    """The record sets of the village's DSL files of `years`, in the order of the files — each once, the files
    `village.toml` names in `[csv] skip` passed over (they wrote no CSV, and go into no справочник of metric books;
    a roll's file is of no CSV, so `csv_skip=False` reads them). A file that does not import is refused
    (`NotImported`), never skipped."""
    skip = set(corpus_data.village(village_dir).csv_skip) if csv_skip else set()
    skipped: list[tuple[Path, Exception]] = []
    found: dict[int, object] = {}
    for path, module in village_modules(village_dir, year=years, skipped=skipped):
        if path.relative_to(village_dir).as_posix() in skip:
            continue
        for value in record_namespace(module).values():
            found.setdefault(id(value), value)
    broken = [path for path, _ in skipped if path.relative_to(village_dir).as_posix() not in skip]
    if broken:
        raise NotImported(broken)
    return list(found.values())


def default_out_path(village_dir: Path, village: str, years_label: str, kind: str = "mk") -> Path:
    slug = generate_res_name(village)
    suffix = years_label.replace(", ", "_").replace(" ", "")
    return village_dir / "familio_submissions" / f"{kind}_{slug}_{suffix}.xlsx"


def _say_consents(path: Path) -> None:
    """The consents are the compiler's own: what is not ticked is said, never ticked."""
    unticked = unticked_consents(path)
    if unticked is None:
        print(t("cli.familio_spravochnik.consents_unread"))
    elif unticked:
        print(t("cli.familio_spravochnik.consents_unticked", cells=", ".join(unticked)))


def _say_archives(written: list[str], names: corpus_data.FamilioNames) -> None:
    """The archives the corpus's table of Familio's names does not know — nothing where the corpus has no table."""
    unknown = [a for a in written if a not in names.archives.values()] if names.archives else []
    if unknown:
        print(t("cli.familio_spravochnik.archives_unnamed", archives=", ".join(unknown)))


# How many places of a kind of doubt are listed one by one; the rest are counted.
_LISTED = 20


def _say_each(said: object, lines: list[str]) -> None:
    """`said` and its lines under it; nothing where there is none."""
    if not lines:
        return
    print(said)
    for line in lines[:_LISTED]:
        print(f"    {line}")
    if len(lines) > _LISTED:
        print("    " + str(t("cli.familio_spravochnik.roll_more", count=len(lines) - _LISTED)))


def _at(at: At) -> str:
    return str(t("cli.familio_spravochnik.roll_at", page=at.page or "?", household=at.household, number=at.number))


def _say_doubts(roll: Roll) -> None:
    doubts = roll.doubts
    _say_each(t("cli.familio_spravochnik.roll_parents", count=len(doubts.parents)), [
        str(t("cli.familio_spravochnik.roll_parents_row", at=_at(child), parent=parent.number, years=years))
        for parent, child, years in doubts.parents])
    _say_each(t("cli.familio_spravochnik.roll_gaps", count=len(doubts.gaps)), [
        str(t("cli.familio_spravochnik.roll_gaps_row", at=_at(at), years=years, between=between))
        for at, years, between in doubts.gaps])
    if doubts.women_as_born_here:
        print(t("cli.familio_spravochnik.roll_women", count=doubts.women_as_born_here,
                wives=doubts.wives_as_born_here))
    if doubts.no_relation:
        print(t("cli.familio_spravochnik.roll_no_relation", count=doubts.no_relation))
    if doubts.repeated_households:
        print(t("cli.familio_spravochnik.roll_repeated", numbers=", ".join(doubts.repeated_households)))
    _say_each(t("cli.familio_spravochnik.roll_statuses", count=sum(count for _, count in doubts.unknown_statuses)),
              [f"{status} ({count})" for status, count in doubts.unknown_statuses])
    if doubts.unnamed_landlords:
        print(t("cli.familio_spravochnik.roll_landlords", keys=", ".join(doubts.unnamed_landlords)))


def _roll(args: argparse.Namespace, parser: argparse.ArgumentParser, village_dir: Path, years: list[int]) -> int:
    """`--kind rs`: the file of one revision roll."""
    if len(years) != 1:
        parser.error(str(t("cli.familio_spravochnik.roll_one_year", years=years_label_for(years))))
    (year,) = years
    cases = [c.strip() for c in (args.cases or "").split(",") if c.strip()]      # «137 А» is a case's number
    if len(cases) > 1:
        parser.error(str(t("cli.familio_spravochnik.roll_one_case", cases=", ".join(cases))))
    names = corpus_data.familio()
    owners = {*corpus_data.estates().landlords, *names.landlords}
    submissions = village_dir / "familio_submissions"
    dated = read_roll_locations(args.location_csv or submissions / "location_rs.csv") or ()
    try:
        roll = collect_roll(record_sets(village_dir, years, csv_skip=False), village=args.village, year=year,
                            case=cases[0] if cases else None, reviewed_only=not args.with_unreviewed,
                            archives=names.archives, statuses=landlords_by_status(catalog(), owners),
                            landlords=names.landlords, owners=owners, names=names_in(dated, year))
        about_json: Path = args.about_json or submissions / "about_rs.json"
        about = read_roll_about(about_json, roll)
    except NotImported as refused:
        parser.error(str(t("cli.familio_spravochnik.not_imported", count=len(refused.files), files=str(refused))))
    except RollRefused as refused:
        parser.error(str(refused))
    label = f"{year}, {roll.shelfmark}" if cases else str(year)     # one of several of the year: a file of its own
    out_path = args.out or default_out_path(village_dir, args.village, label, "rs")
    locations = roll_location_rows(roll.places(), year, dated=dated,
                                   curated=read_location_rows(submissions / "location.csv") or (),
                                   known=known_from(places.current()))
    FamilioRollWriter(args.template).write(roll, out_path, locations, about)

    print(f"Wrote {out_path}")
    print(t("cli.familio_spravochnik.roll_written", rows=len(roll.rows), households=roll.households,
            case=f"{roll.archive} {roll.shelfmark}"))
    if roll.left_out:
        print(t("cli.familio_spravochnik.left_out", count=roll.left_out))
    if roll.hidden:
        print(t("cli.familio_spravochnik.roll_hidden", count=roll.hidden))
    if roll.ages_dropped:
        print(t("cli.familio_spravochnik.roll_ages_dropped", count=roll.ages_dropped))
    print(f"  location: {len(locations)} places")
    unlinked = [row.place for row in locations if not row.link]
    if unlinked:
        print(t("cli.familio_spravochnik.roll_unlinked", count=len(unlinked), places=", ".join(unlinked)))
    undivided = [row.place for row in locations if not row.region]
    if undivided:
        print(t("cli.familio_spravochnik.roll_undivided", count=len(undivided), year=year, places=", ".join(undivided)))
    if about is None:
        print(t("cli.familio_spravochnik.roll_no_about", path=str(about_json)))
    elif about.blank():
        print(t("cli.familio_spravochnik.roll_about_blank", path=str(about_json), case=roll.shelfmark,
                keys=", ".join(about.blank())))
    _say_archives([roll.archive], names)
    _say_doubts(roll)
    if args.template is not None:
        _say_consents(out_path)
    else:
        print(t("cli.familio_spravochnik.consents_unticked",
                cells=", ".join(f"about!D{row}" for row in CONSENT_ROWS)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("village", help="The parish of the books (and their directory, without --village-dir)")
    parser.add_argument("from_year", type=int, nargs="?", help="First year (inclusive)")
    parser.add_argument("to_year", type=int, nargs="?", help="Last year (inclusive)")
    parser.add_argument("--kind", choices=("mk", "rs"), default="mk",
                        help=str(t("cli.familio_spravochnik.help_kind")))
    parser.add_argument(
        "--years", default=None,
        help="Explicit comma-separated years instead of a from/to range, e.g. 1799,1805",
    )
    parser.add_argument(
        "--cases", default=None,
        help=str(t("cli.familio_spravochnik.help_cases")),
    )
    parser.add_argument(
        "--years-label", default=None,
        help="Override the year label shown in the about sheet (e.g. 1760-1817) "
             "instead of the auto comma-list — useful for many non-contiguous years",
    )
    parser.add_argument(
        "--village-dir", type=Path, default=None,
        help="Directory holding the village's per-year folders (default: ./<village>)",
    )
    parser.add_argument("--out", type=Path, default=None, help="Output .xlsx path")
    parser.add_argument(
        "--template", type=Path, default=None,
        help=str(t("cli.familio_spravochnik.help_template")),
    )
    parser.add_argument(
        "--location-csv", type=Path, default=None,
        help="Curated location.csv whose rows open the workbook's location sheet "
             "(default: <village-dir>/familio_submissions/location.csv if present)",
    )
    parser.add_argument(
        "--about-json", type=Path, default=None,
        help="Per-village about.json to fill the workbook's about sheet "
             "(default: <village-dir>/familio_submissions/about.json if present)",
    )
    parser.add_argument(
        "--with-unreviewed", action="store_true",
        help=str(t("cli.familio_spravochnik.help_with_unreviewed")),
    )
    parser.add_argument(
        "--no-regenerate", action="store_true",
        help=str(t("cli.familio_spravochnik.help_no_regenerate")),
    )
    args = parser.parse_args(argv)

    if args.template is not None and not args.template.is_file():
        parser.error(f"template not found: {args.template}")
    village_dir: Path = args.village_dir or Path(args.village)
    if not village_dir.is_dir():
        parser.error(f"village directory not found: {village_dir}")

    if args.years:
        years = sorted({int(y) for y in args.years.replace(" ", "").split(",") if y})
        if not years:
            parser.error("--years did not contain any years")
    elif args.from_year is not None and args.to_year is not None:
        years = list(range(args.from_year, args.to_year + 1))
    elif args.from_year is not None and args.kind == "rs":
        years = [args.from_year]
    else:
        parser.error("provide from_year and to_year, or --years")
    if args.kind == "rs":
        return _roll(args, parser, village_dir, years)
    from_year, to_year = years[0], years[-1]
    years_label = args.years_label or years_label_for(years)

    cases = (
        frozenset(c.strip() for c in args.cases.replace(" ", "").split(",") if c)
        if args.cases else None
    )

    try:
        sets = record_sets(village_dir, years)
    except NotImported as refused:
        parser.error(str(t("cli.familio_spravochnik.not_imported", count=len(refused.files), files=str(refused))))
    collected = collect(sets, parish=args.village, years=years, reviewed_only=not args.with_unreviewed)
    names = corpus_data.familio()
    spravochnik = build_spravochnik(
        args.village, from_year, to_year, collected.records_by_type, years_label=years_label, cases=cases,
        archives=names.archives,
    )

    if not spravochnik.sheets:
        left_out = (" — " + str(t("cli.familio_spravochnik.only_unreviewed", count=collected.left_out))
                    if collected.left_out else "")
        parser.error(f"no records found for {args.village} {years_label}{left_out}")

    out_path = args.out or default_out_path(village_dir, args.village, years_label)
    location_csv: Path = args.location_csv or (village_dir / "familio_submissions" / "location.csv")
    curated = read_location_rows(location_csv)
    locations = location_rows(referenced_places(spravochnik), curated=curated or (),
                              known=known_from(places.current()))
    about_json: Path = args.about_json or (village_dir / "familio_submissions" / "about.json")
    about = read_about(about_json, args.village, from_year, to_year, years_label)
    FamilioTemplateWriter(args.template).write(spravochnik, out_path, location_rows=locations, about=about)

    print(f"Wrote {out_path}")
    for sheet in spravochnik.sheets:
        print(f"  {sheet.title}: {len(sheet.rows)} records")
    if collected.left_out:
        print(t("cli.familio_spravochnik.left_out", count=collected.left_out))
    source = f" ({len(curated)} from {location_csv})" if curated is not None else ""
    print(f"  location: {len(locations)} places{source}")
    if blank_places(locations):
        print(t("cli.familio_spravochnik.blank_places", count=blank_places(locations)))
    if about is not None:
        print(f"  about: filled from {about_json}")
    _say_archives(archives_of(spravochnik), names)
    if args.template is not None:
        _say_consents(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
