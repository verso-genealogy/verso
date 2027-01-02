- The interface schema marks a household member's `father_ref` `auto`: a page's «+ поле» no longer offers «отец (ссылка)»,
  which takes the technical name of a folded profile. A record that writes it still shows it, and no record or output
  changes.
- Three fields of a household member are named for what they hold: `hidden` is «нет в источнике» («not in the source»), was
  «скрыт»; `secondary_ref_member` is «вторая роль: к члену №» («second role: to member no.»), was «вторая ссылка №»;
  `spouse_member` is «супруг(а) №», was «супруг №». The remarks the page shows (`ui.finding.*`, `ui.advice.*`) name them so; the
  linters' own messages and every key stay.
