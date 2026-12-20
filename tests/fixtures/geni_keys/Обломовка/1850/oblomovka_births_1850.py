from verso.ru.dsl import Gender, Month, Relationship, birth, birth_month, birth_records, person, relative

# An invented book for the tests of the Geni keys (tests/test_geni_keys.py): the people, the days, the numbers and
# the archive are made up.
oblomovka_births_1850 = birth_records(
    "ГА Глуповской области", "21", "4", "62", "Обломовка", "Покровская", 1850,
    *birth_month(Month.MARCH,
                 birth(3, Gender.MALE, 4, 5,
                       child=person("Илья"),
                       father=person("Захар", "Трофимов", "Лежебокин"),
                       mother=person("Анисья", "Ильина"),
                       god_parent1=person("Михей", "Андреев", "Сонин"),
                       god_parent2=person("Пелагея", "Ивановна", "Сонина"),
                       relatives=[relative(person("Фома", "Ильич", "Сонин"), Relationship.HUSBAND,
                                           "восприемника №2")]),
                 birth(3, Gender.FEMALE, 9, 10,
                       child=person("Агафья"),
                       mother=person("Ульяна", "Петрова", "Храпова"),
                       god_parent1=person("Савва", "Ильин", "Небывалов"),
                       relatives=[relative(person("Петр", "Ильин", "Храпов"), Relationship.FATHER, "мать")])),
    *birth_month(Month.APRIL,
                 birth(5, Gender.MALE, 2, 3,
                       child=person("Тит"),
                       father=person("Антип", "Саввин", "Храпов"),
                       mother=person("Мавра", "Захарова")),
                 # The scribe entered the same christening twice: the second states its tag among the No. 5s.
                 birth(5, Gender.MALE, 2, 3,
                       child=person("Тит"),
                       father=person("Антип", "Саввин", "Храпов"),
                       mother=person("Мавра", "Захарова"),
                       tag="repeat")),
)
