- `member(source_number=)`: the number the scribe wrote beside a person. An исповедная роспись counts men and women
  apart, each straight through the whole roll; the member's own `number` stays its place in the household, which
  references and ids go by. The number is in the records JSON (`source_number`) and in no generated output.
- The interface schema's rule `number_series` on a household: a page of an исповедная роспись suggests the next number
  of a member's sex and marks one that does not follow (`household_hints.series_hint`, `series_gap`).
