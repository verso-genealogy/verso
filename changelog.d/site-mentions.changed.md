- The site (`verso site`): the search lists what it finds as a table — the year, who the person is in the record, the name as
  written with the modern form under it, the record by its kind and number — and counts it as the pages do («17 упоминаний»).
  The tables of a surname and of a person say a mention in the same words: the role in small letters, a woman's by a woman's
  word, a relative by kinship and whose («отец невесты», «сын умершей»), a record as «Рождение № 7 (м)» with its book in the
  hint and a parish other than the site's own under it; a godmother's or a woman surety's husband is no longer a man's
  («муж восприемницы № 2»); a book's own page names whose relative one is the same way. `search/index.json` lists the records apart: `[book,
  anchor, name, unread]`, and a mention is `[folded, written, modern, record, role]`.
- A person's page: the children of a marriage stand on a line of their own, «дети», under the spouse, those of no known
  other parent under «другие дети»; what a roll of a later year tells of a life names that year («Семья № 21, 1850»).
- New catalog keys `site.record.*`, `site.search.mentions_of`, `site.persons.role.*`; `site.search.found`,
  `site.search.found_of` and `site.col.book` are gone. Only the site moves.
