from verso.ru.dsl import Month, Relationship, marriage, marriage_month, marriage_records, person, relative

# An invented book for the tests of the Geni keys (tests/test_geni_keys.py): the people, the days, the numbers and
# the archive are made up.
oblomovka_marriages_1849 = marriage_records(
    "ГА Глуповской области", "21", "4", "61", "Обломовка", "Покровская", 1849,
    *marriage_month(Month.JANUARY,
                    marriage(8, 16,
                             groom=person("Захар", "Трофимов", "Лежебокин"), groom_age=24, groom_marriage_num=1,
                             bride=person("Анисья", "Ильина", "Ворчунова"), bride_age=26, bride_marriage_num=2,
                             witness1=person("Михей", "Андреев", "Сонин"),
                             witness2=person("Пелагея", "Ивановна", "Сонина"),
                             relatives=[relative(person("Трофим", "Лукин", "Лежебокин"), Relationship.FATHER, "жених"),
                                        relative(person("Илья", "Петров", "Ворчунов"), Relationship.FATHER, "невеста"),
                                        relative(person("Кузьма", "Фомин", "Небывалов"), Relationship.HUSBAND, "невеста"),
                                        relative(person("Фома", "Ильич", "Сонин"), Relationship.HUSBAND,
                                                 "поручитель №2")]),
                    marriage(9, 23,
                             groom=person("Антип", "Саввин", "Храпов"), groom_age=20, groom_marriage_num=1,
                             bride=person("Мавра", "Захарова"), bride_age=18)),
)
