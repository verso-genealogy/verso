"""`verso remove-duplicates` merges the repeated rows of the old names table, and goes in 0.2 with it."""
import csv

import pytest

from verso.ru.cli import remove_duplicates

COLUMNS = ['Пол', 'Имя', 'Имя-основа', 'От', 'Склонения, связи', 'Родительный падеж', 'Отчество старое М',
           'Отчество старое Ж', 'Отчество М', 'Отчество Ж', 'Источник']


def test_the_command_is_deprecated_and_still_finds_the_repeats(tmp_path, monkeypatch, capsys):
    table = tmp_path / 'names.csv'
    row = ['Ж', 'Ефросиния'] + [''] * (len(COLUMNS) - 2)
    with table.open('w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows([COLUMNS, row, row])
    monkeypatch.setattr('sys.argv', ['remove-duplicates', '--csv', str(table), '--dry-run'])
    with pytest.warns(DeprecationWarning, match='0.2'):
        remove_duplicates.main()
    assert table.read_text(encoding='utf-8').count('Ефросиния') == 2  # a dry run writes nothing
    assert '2' in capsys.readouterr().out
