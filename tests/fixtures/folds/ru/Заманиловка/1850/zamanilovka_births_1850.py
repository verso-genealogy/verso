from verso.ru.dsl import Gender, Month, birth, birth_month, birth_records, person

# An invented book for the folds' tests: the people, the days, the numbers and the archive are made up.
zamanilovka_births_1850 = birth_records(
    "ГА Глуповской области", "12", "3", "46", "Заманиловка", "Никольская", 1850,
    *birth_month(Month.MARCH,
                 birth(7, Gender.MALE, 4, 5,
                       child=person("Савва"),
                       father=person("Фома", "Лукинъ", "Брюквинъ"),
                       mother=person("Агафья", "Петрова"),
                       god_parent1=person("Савва", "Кузьминъ", "Чернилкинъ"),
                       god_parent2=person("Анна", "Иванова", "Брюквина"))),
)
