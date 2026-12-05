- The library's code has no `reportOptionalMemberAccess` or `reportArgumentType` warning of pyright left: asserts
  where a `raise` or a `continue` above already rules out `None`, annotations as wide as what a function handles
  (`gender_from_relationship`, `fact_date`, `GeniProfile.about`), conditions pyright can narrow. No output moves.
