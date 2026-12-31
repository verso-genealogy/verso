- **An agent of your own makes a book and uploads its scans**, where its person ticked it on connecting and the server allows it:
  `verso agent new-book FILE` makes the book by the page's own rules, `verso agent upload --book REF DIR` puts a folder of scans into the
  book's album on the person's Yandex Disk. The frames go straight to the Disk, by an address for one file; nothing there is written over,
  and an upload broken off goes on when the command is run again. A phone's HEIC is written as JPEG, by the extra `verso-core[heic]`.
- **`verso agent books --year YEAR --kind KIND`** lists the books of a year or a kind alone.
