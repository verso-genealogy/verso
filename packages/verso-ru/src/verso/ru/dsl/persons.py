"""The facade of a person fold: what `<village>/persons/*.py` imports.

    from verso.ru.dsl.persons import Death, Known, Name, different, mention, person

    person("ivan_petrovich_brjukvin",
        mention("r1:…/1850/birth/m12/father", "ivan_petrovich_brjukvin"),
        mention("r1:…/1858/death/m3/deceased", "ivan_petrovich_brjukvin"),
        name=Name(surname="Брюквин", aliases=["Брюковин"]),
        known=[Known(Death(after=1894))],
    )

A submodule of the facade, as the catalogs are: the records' `person` (`verso.ru.dsl.person`) and a fold's are two
calls, which one namespace could not hold. Part of DSL v1 (`verso dsl-surface`), and IMP001 holds a fold file to it.
"""

from verso.ru.folds.calls import different, implied, mention, person
from verso.ru.folds.vocabulary import (Accepted, Baptism, Birth, Burial, CauseOfDeath, Date, Death, Known, Name, Occupation,
                                       Reject, Residence, Sex)
from verso.ru.gender import Gender

__all__ = [
    "Accepted", "Baptism", "Birth", "Burial", "CauseOfDeath", "Date", "Death", "Gender", "Known", "Name", "Occupation", "Reject",
    "Residence", "Sex", "different", "implied", "mention", "person",
]
