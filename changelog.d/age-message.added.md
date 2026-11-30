- verso-ru, dsllint, `AGE002.fraction`: an age that only its fractions keep from being read — a sign apart from its
  number («20 ¾») or a slash («20 1/2», «1/2») — names the age to write: `groom_age='20 ¾'` → «write
  `groom_age='20¾'`» (params `kwarg`, `literal`, `fixed`), with a `replace_kwarg` quick fix where the literal is the
  plain quoted value. `verso.ru.linters.checks.ages.joined_fractions` gives the age, `fractions_of` the fixes of a
  source.
- verso-ru, `dsllint --fix` (`verso.ru.linters.fixes.fix_fractions`): writes each such age as it is read; the file is
  rewritten only when it parses to the same tree but for those ages. `FixResult.fractions` counts them.
