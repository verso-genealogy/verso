AGE002 says how an age with a fraction is written, and says it in Russian too: a fraction is one sign, ½, ¼, ¾, ⅓ or
⅔, with no space after its number («20¾», «5½ мес», a half alone «½»). Where only an age's fractions keep it from being
read («20 ¾», «20 1/2», «1/2»), the finding names the age to write, the editors offer it as a quick fix, and
`dsllint --fix` writes it. AGE001 is translated as well, and no longer says that a whole-year string doubles its unit
in the death document, which it has not done since the document's age went through `format_age`. A corpus's CSVs,
Terraform, records JSON and facts do not move; dsllint findings keep their codes, and only the text of AGE001 and
AGE002 changes — except that an age whose fraction is written apart or with a slash is now the variant
`AGE002.fraction`, with a parameter `fixed`.
