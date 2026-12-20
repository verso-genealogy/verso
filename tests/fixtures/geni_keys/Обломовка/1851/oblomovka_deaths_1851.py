from verso.ru.dsl import Gender, Month, Relationship, death, death_month, death_records, person, relative

# An invented book for the tests of the Geni keys (tests/test_geni_keys.py): the people, the days, the numbers and
# the archive are made up.
oblomovka_deaths_1851 = death_records(
    "ГА Глуповской области", "21", "4", "63", "Обломовка", "Покровская", 1851,
    *death_month(Month.MAY,
                 death(4, Gender.MALE, 7, 9,
                       deceased=person("Тит"), age="1 год",
                       witness1=person("Савва", "Ильин", "Небывалов"),
                       relatives=[relative(person("Антип", "Саввин", "Храпов"), Relationship.FATHER)]),
                 death(6, Gender.FEMALE, 12, 14,
                       deceased=person("Ульяна", "Петрова", "Храпова"), age=40,
                       relatives=[relative(person("Петр", "Ильин", "Храпов"), Relationship.HUSBAND)])),
)
