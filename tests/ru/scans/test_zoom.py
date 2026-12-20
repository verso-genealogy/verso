"""The second reading tier's geometry: which box `--col`/`--row`/`--box` mean."""
from __future__ import annotations

import pytest

from verso.core.scans.window import Box
from verso.ru.scans.zoom import (COLUMNS, DEFAULT_FORM, DEFAULT_TOP, FORMS, column_window, columns_of, resolve,
                                 row_band)


class TestColumnWindow:
    def test_named_column_of_a_part(self):
        assert column_window(1, "godparents") == COLUMNS[1]["godparents"]

    def test_no_column_is_the_whole_width(self):
        assert column_window(1, None) == (0.0, 1.0)
        assert column_window(None, None) == (0.0, 1.0)

    def test_column_without_part_is_refused(self):
        # The same word means a different window in ч.1 and ч.3, so guessing a
        # part would silently crop the wrong columns.
        with pytest.raises(ValueError, match="needs --part"):
            column_window(None, "count")

    def test_unknown_column_lists_the_known_ones(self):
        with pytest.raises(ValueError, match="godparents"):
            column_window(1, "sureties")   # ч.2's column, not ч.1's

    @pytest.mark.parametrize("part", sorted(COLUMNS))
    def test_every_preset_is_a_valid_window(self, part):
        for name, (x0, x1) in COLUMNS[part].items():
            assert 0.0 <= x0 < x1 <= 1.0, f"ч.{part} {name}"

    def test_columns_overlap_rather_than_abut(self):
        # A scribe's column boundary wanders between leaves; an overlap costs
        # nothing and a name cut in half by an exact boundary costs a re-crop.
        parents = COLUMNS[1]["parents"]
        godparents = COLUMNS[1]["godparents"]
        assert godparents[0] < parents[1], "ч.1 parents/godparents must overlap"


class TestRowBand:
    def test_rows_partition_the_writing_area(self):
        first = row_band(1, 4, pad=0.0)
        last = row_band(4, 4, pad=0.0)
        assert first[0] == pytest.approx(DEFAULT_TOP)
        assert last[1] == pytest.approx(1.0)

    def test_consecutive_rows_meet(self):
        assert row_band(2, 5, pad=0.0)[1] == pytest.approx(row_band(3, 5, pad=0.0)[0])

    def test_pad_widens_both_sides_and_clamps(self):
        y0, y1 = row_band(1, 3, pad=0.5)
        assert (y0, y1) == (0.0, min(1.0, y1))
        assert y1 <= 1.0

    def test_single_row_is_the_whole_writing_area(self):
        assert row_band(1, 1, pad=0.0) == (DEFAULT_TOP, 1.0)

    @pytest.mark.parametrize("row,of", [(0, 3), (4, 3), (-1, 3)])
    def test_row_outside_the_page_is_refused(self, row, of):
        with pytest.raises(ValueError, match="within"):
            row_band(row, of)

    def test_zero_rows_is_refused(self):
        with pytest.raises(ValueError, match="M ≥ 1"):
            row_band(1, 0)


class TestResolve:
    def test_column_and_row_combine(self):
        box = resolve(part=3, column="age", row=(2, 4), pad=0.0)
        assert (box.x0, box.x1) == COLUMNS[3]["age"]
        assert (box.y0, box.y1) == row_band(2, 4, pad=0.0)

    def test_no_row_is_the_whole_writing_area(self):
        box = resolve(part=1, column="parents")
        assert (box.y0, box.y1) == (DEFAULT_TOP, 1.0)

    def test_box_overrides_everything(self):
        box = resolve(part=1, column="parents", row=(1, 5), box=(0.1, 0.2, 0.3, 0.4))
        assert box == Box(0.1, 0.2, 0.3, 0.4)

    def test_box_wants_fractions_not_pixels(self):
        # The mistake this catches is real: a leaf is ~950 px across, and typing
        # pixel coordinates would silently crop the top-left corner.
        with pytest.raises(ValueError, match="FRACTIONS"):
            resolve(box=(100.0, 200.0, 400.0, 600.0))

    def test_box_wants_x0_y0_x1_y1_in_order(self):
        with pytest.raises(ValueError, match="x0<x1"):
            resolve(box=(0.6, 0.2, 0.3, 0.4))

    def test_pixels_scale_to_the_frame(self):
        assert Box(0.0, 0.5, 0.5, 1.0).pixels(1000, 2000) == (0, 1000, 500, 2000)


class TestTheBoxItReadsInPractice:
    """The windows that actually settled a reading, kept as a regression."""

    def test_godparents_column_covers_the_hand_cut_window(self):
        # Which of two spellings a godparent's surname was got settled at 8× on
        # x 0.55–0.99 of a leaf; the preset must contain that window.
        x0, x1 = COLUMNS[1]["godparents"]
        assert x0 <= 0.55 and x1 >= 0.99

    def test_parents_column_covers_the_hand_cut_window(self):
        # A parents' column cut by hand, at x 0.28–0.66.
        x0, x1 = COLUMNS[1]["parents"]
        assert x0 <= 0.28 and x1 >= 0.66

    def test_part3_age_column_is_separable_from_the_name(self):
        # An age is the only thing a burial gives towards a birth date, and it
        # is read on its own — «1 мѣс.» vs «1 нед.» can decide a birth year.
        name = COLUMNS[3]["deceased"]
        age = COLUMNS[3]["age"]
        assert age[1] > name[1]


def test_a_box_may_run_past_the_leaf_across_onto_the_strip_by_the_gutter():
    assert resolve(box=(-0.08, 0.2, 0.3, 0.4)) == Box(-0.08, 0.2, 0.3, 0.4)
    assert resolve(box=(0.7, 0.2, 1.09, 0.4)) == Box(0.7, 0.2, 1.09, 0.4)
    with pytest.raises(ValueError, match="FRACTIONS"):
        resolve(box=(0.1, 0.2, 0.3, 1.2))
    with pytest.raises(ValueError, match="FRACTIONS"):
        resolve(box=(-0.3, 0.2, 0.3, 0.4))


class TestForms:
    """A book printed in the form before 1838 (`form = "pre1838"` in its album's stanza): the whole row on one page,
    the day written out at the head of the names column, the christening day a narrow column of its own."""

    def test_no_form_is_the_usual_presets(self):
        assert columns_of("") is COLUMNS
        assert columns_of(DEFAULT_FORM) is COLUMNS
        assert column_window(1, "godparents", form="") == COLUMNS[1]["godparents"]

    def test_an_unknown_form_is_refused_with_the_known_ones(self):
        with pytest.raises(ValueError, match="pre1838") as refused:
            columns_of("1802")
        assert "1838" in str(refused.value)

    def test_every_form_has_every_part(self):
        for form, parts in FORMS.items():
            assert sorted(parts) == sorted(COLUMNS), form

    @pytest.mark.parametrize("form", sorted(FORMS))
    def test_every_preset_is_a_valid_window_and_has_a_count(self, form):
        for part, windows in FORMS[form].items():
            assert "count" in windows, f"{form} ч.{part}"
            for name, (x0, x1) in windows.items():
                assert 0.0 <= x0 < x1 <= 1.0, f"{form} ч.{part} {name}"

    def test_the_names_column_answers_every_word_that_names_a_part_of_it(self):
        # «Первого числа у … родилась дочь …»: the day, the newborn and the parents are one column, so a command
        # written for the usual form still lands on it.
        names = column_window(1, "name", form="pre1838")
        assert column_window(1, "parents", form="pre1838") == names
        assert column_window(1, "dates", form="pre1838") == names
        assert column_window(2, "groom", form="pre1838") == column_window(2, "couple", form="pre1838")
        assert column_window(3, "dates", form="pre1838") == column_window(3, "deceased", form="pre1838")

    def test_the_christening_day_is_a_narrow_column_between_the_names_and_the_godparents(self):
        x0, x1 = column_window(1, "baptism", form="pre1838")
        names, godparents = column_window(1, "name", form="pre1838"), column_window(1, "godparents", form="pre1838")
        assert names[0] < x0 < names[1] < x1          # overlapping the names' right edge
        assert godparents[0] < x1 < godparents[1]    # and the godparents' left one
        assert x1 - x0 < 0.25

    def test_the_sureties_stand_on_the_same_page(self):
        # In the usual form they are a window on the facing recto; before 1838 the row is whole on one page.
        x0, x1 = column_window(2, "sureties", form="pre1838")
        assert x1 == 1.0 and x0 > column_window(2, "couple", form="pre1838")[0]

    def test_a_column_of_another_form_lists_this_forms_columns(self):
        with pytest.raises(ValueError, match="baptism"):
            column_window(1, "child", form="pre1838")
        with pytest.raises(ValueError, match="godparents"):
            column_window(1, "baptism")              # the usual form has no christening column

    def test_resolve_cuts_by_the_form(self):
        box = resolve(part=1, column="baptism", form="pre1838")
        assert (box.x0, box.x1) == FORMS["pre1838"][1]["baptism"]
