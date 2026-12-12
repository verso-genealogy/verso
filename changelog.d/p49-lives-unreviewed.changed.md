- The people index (`verso.ru.persons.people.PeopleIndex`) no longer hides a person whose life only a record
  not yet checked against its scan (`reviewed=False`) rules out on the record's day — a misread age or burial.
  Such a person is offered after those every record lets stand, marked `PersonSuggestion.unreviewed_life`;
  what the checked records rule out stays out. A sighting says whether its record is checked (`Clue.draft`), and
  `verso.ru.persons.lives.checked_only` reads a clue as the checked records alone would date it.
