from verso.ru.dsl.persons import Death, Known, Name, Reject, Residence, implied, mention, person

# Фома: жених 1849 года и отец 1850-го.
person("foma_lukich_brjukvin",
       mention("r1:Заманиловка/12-3-45/1849/marriage/3/groom", "foma_lukich_brjukvin"),
       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "foma_lukich_brjukvin"),
       name=Name(surname="Брюквин", aliases=["Брюквинъ"]),
       reject=[Reject(Name(patronymic="Игнатьевич"))],
       known=[Known(Death(after=1890))],
       fixed=[Residence("Заманиловка")])

person("agafija_petrovna_brjukvina",
       mention("r1:Заманиловка/12-3-45/1849/marriage/3/bride", "agafija_petrovna"),
       mention("r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_petrovna_brjukvina"),
       known=[Known(Name(surname="Брюквина", maiden="Чернилкина"))])

# Отец Нила и Фомы, в сказке не записан.
person("ignatij_brjukvin",
       implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin"),
       known=[Known(Name(given="Игнатий"))])
