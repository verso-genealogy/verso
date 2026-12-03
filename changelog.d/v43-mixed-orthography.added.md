- verso-ru: **a name in two orthographies is flagged, as a warning.** `NOR001` (`name_orthography`): in a book before
  the reform (a record set whose year is before 1918, not `civil=True`), a person whose name has a word in the old
  orthography (a final ъ, ѣ, і, ѳ, ѵ) beside a word on a consonant without its ъ — «Иванъ Петров» — or both in one word, «Ѳедор». The message gives
  the old form («Иванъ Петровъ») and asks to check ѣ, і, ѳ, ѵ against the scan, which it does not guess; a name all in
  the new orthography, a part with a doubt («?»), a surname the book does not write and a civil book (ZGS005's) are quiet.
  On records JSON (`linters.hosted`) too. `verso dsllint --fix --hard-signs` writes the hard sign; a bare `--fix` does
  not, since a scribe may have written both forms.
