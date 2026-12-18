- `modernize_orthography` gives «й» for the «і» of a few loanwords, where «і» before a vowel stood for «й»: a word
  that starts with маіор-, маіол-, маіонез-, раіон-, іодист-, іодоформ- or іорк-, and the word іодъ, its case kept
  (маіоръ → майор, Нью-Іоркъ → Нью-Йорк; Іодко keeps «и»). The stems are data, `verso.ru.naming`'s
  `data/orthography/i_as_short_i.toml`, each with the pre-reform text it is written in. Every other «і» is «и», as
  before (Марія, Родіоновъ, Іоаннъ). The reading vocabulary's key (`verso.ru.reading.people`) follows it. A name of a
  corpus that starts with one of the stems and has no `last_name_modern_orth=` moves: its modern form, and what is
  made of it.
