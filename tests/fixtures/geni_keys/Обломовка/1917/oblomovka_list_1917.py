from verso.ru.dsl import listed_person, name_list_records, person

# Invented lists for the tests of the Geni keys (tests/test_geni_keys.py): the people, their numbers, the scan and the
# archive are made up. Two lists of one case: two documents of one book, the second tagged among its sets.
oblomovka_list_1917 = name_list_records(
    "ГА Глуповской области", "30", "1", "8", "Обломовка", 1917,
    listed_person(12, person("Сидор", "Антипович", "Храпов"), age=63),
    listed_person(13, person("Нил", "Прохорович", "Храпов"), age=61),
    document_type="Список избирателей",
    district="1",
)

oblomovka_list_1917_2 = name_list_records(
    "ГА Глуповской области", "30", "1", "8", "Обломовка", 1917,
    listed_person(4, person("Глеб", "Ефремович", "Ворчунов"), age=63),
    document_type="Список избирателей",
    district="2",
    scan_file="scans/list_1917_2.jpg",
    tag="district2",
)
