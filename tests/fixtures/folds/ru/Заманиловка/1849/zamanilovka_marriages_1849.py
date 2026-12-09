from verso.ru.dsl import Month, marriage, marriage_month, marriage_records, person

# An invented book for the folds' tests: the people, the days, the numbers and the archive are made up.
zamanilovka_marriages_1849 = marriage_records(
    "ГА Глуповской области", "12", "3", "45", "Заманиловка", "Никольская", 1849,
    *marriage_month(Month.JANUARY,
                    marriage(3, 20,
                             groom=person("Фома", "Лукинъ", "Брюквинъ"), groom_age=22, groom_marriage_num=1,
                             bride=person("Агафья", "Петрова"), bride_age=19,
                             witness1=person("Савва", "Кузьминъ", "Чернилкинъ"))),
)
