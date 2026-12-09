from verso.ru.dsl import CensusRole, census_records, household, member, page, person

# An invented roll for the folds' tests: the people, their ages and the archive are made up.
zamanilovka_census_1850 = census_records(
    "ГА Глуповской области", "12", "3", "47", "Заманиловка",
    1850,
    *page("5об-6",
          household("4",
                    member(1, person("Нилъ", "Игнатьевъ", "Брюквинъ"), CensusRole.HEAD, age=40),
                    member(2, person("Фома", "Игнатьевъ", "Брюквинъ"), CensusRole.BROTHER, ref_member=1, age=30))),
)
