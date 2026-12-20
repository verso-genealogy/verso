from verso.ru.dsl import EventDate, Month, external_source_records, person, wwii_record

# Invented cards for the tests of the Geni keys (tests/test_geni_keys.py): the people, the addresses and the scans
# are made up.
oblomovka_cards_1941 = external_source_records(
    "Обломовка",
    wwii_record(person("Иван", "Глебович", "Ворчунов", residence="Обломовка"),
                source_url="https://example.org/cards/person-1001",
                date=EventDate(1941, Month.JULY, 3), age=20,
                scan_file=["scans/card_1001_a.jpg", "scans/card_1001_b.jpg"]),
    wwii_record(person("Петр", "Глебович", "Ворчунов", residence="Обломовка"),
                source_url="https://example.org/cards/person-1002",
                date=EventDate(1941, Month.AUGUST, 9), age=18),
)
