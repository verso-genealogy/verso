- verso-ru, dsllint: a param that names a role, a slot or a book is said in the language's words, its id kept as the
  param (`verso.ru.linters.words.Said`): ESC001's hosts join with «или» in Russian; CPL011's role, CSR001's and the
  CRD's member role («сын», «член двора» where it said `member`), BRD003–BRD006's and GND001's role («для отца»),
  VSR001's slot and book («статус поручителя 3 совпадает с умолчанием книги браков») are words of the catalog
  (`forms.role.*`, `forms.book.*`, `ui.enum.census_role.*`). In English VSR001 names a numbered slot by its role and
  number («surety 3», «godmother 2»), GND001 a dead person «the deceased», CSR001 a member with no role «household
  member», a census role is spelled as words («daughter-in-law»), and three hosts read «'a', 'b' or 'c'».
- verso-ru, dsllint: WSD003's `record_comment` asks for `side=` on each surety the comment names (it said «witness»
  in the Russian text).
