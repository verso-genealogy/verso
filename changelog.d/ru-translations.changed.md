- verso-ru, the Russian catalog: every key has its Russian text. A test refuses a key left untranslated without a
  reason and a translation that loses or adds a placeholder.
- verso-ru, dsllint: a check that lists the findings of one line in the order of their text (status, census and birth
  redundancy, relatives, witnesses' sides, retractions, `reviewed=`, the civil registry) orders them by the text in
  English (`verso.ru.linters.issue.in_order`), so a finding's place is the same in every language: the one it had in
  English. In a Russian workspace two findings of one line may change places.
