# An agent of your own

**English** · [Русский](agent-api.ru.md)

A Verso server reads scans with a model of its own. You may also have them read by an agent you run yourself — Claude
Code, Codex, any program that can run a command and look at a picture. It reads with its own model, on your account with that
model's maker, and what it read comes to the server through `verso agent`. The result is the same either way: new records,
each with its window on the scan, its «?» where the reading is doubtful, and its other readings, all waiting for your proofreading.

An agent can do five things in one project:

- **upload a leaf it read**: new records, unread;
- **propose corrections** to the records there are: each waits in its record's card until you accept it or keep what stands;
- **read the leaf numbers** of an album whose frames have no pages yet: they wait on the album's page until you take them;
- **go through the people alike** and say of a pair whether they are one person or two, and why: it stands beside the pair until you answer;
- **make a book and upload its scans** to your Yandex Disk, if you allowed it.

It cannot change a record, mark one as read or delete one, nor mark an album itself or join two people, nor change or delete a book or a scan: the server has no way to ask for that.

The first section is for you, the others are for the agent. It is enough to give it this page and say what to read:

```text
Read docs/agent-api.md of verso-genealogy/verso. Then read leaf 12 of the births of 1901
from my Verso server, https://verso.example.org, and upload it.
```

## Connecting it

The server must let agents in, which its operator decides; anyone it invited can then connect one, to a project they own, and from a computer,
once they have accepted the server's terms of use. When the terms change, the agent is refused (`agent.terms`) until you have accepted them on the server's page: the same key
then goes on. A server that has no terms yet lets in its operators' agents alone. The agent needs Python 3.14 and `verso-core` alone, with no workspace; corrections need a version later than 0.1.97, people alike, books and scans one later than 0.1.103:

```sh
pip install verso-core
verso agent login --server https://verso.example.org --name "Claude Code"
```

1. The command opens a window on the page «Agents» in your browser and prints a code such as `ACD-347`, good for ten minutes.
2. The window shows the same code, says who asks and what it may do; you choose the
   project, whether the agent may make books and upload scans, whether it may send leaf numbers and whether it sees the history of records, and how long: 8 or 24 hours, 7, 30 or 90 days. Allow it only if you started it
   yourself and the codes are the same.
3. You press «Allow», and the command ends by itself: the agent has its key. It waits eight minutes; broken off or late, run it again, and it waits on for the same window. So too after a server that did not answer to the end of the wait: the connection is kept, though the exit is 1.

**With no window** — an agent in the cloud, in a sandbox, on another computer or over SSH, or you were not signed in to Verso — open the page «Agents» yourself, signed in, and type the code there.
The command that opened no window ends at once with `"waiting": true`: run `verso agent login` again once the agent is allowed, and it has its key. `--no-browser` asks for this way.
If the browser says the page of `127.0.0.1` does not open, the command was stopped, or runs where your browser cannot reach it: have it run again and type the code.
The window needs a version later than 0.1.103, and a server that knows it: with an older one the code is typed.

What is allowed in the window goes to the computer the browser is on, so a link somebody else sent you gives them nothing. A code you type does go to whoever showed it: type only your own agent's.

The key opens one project and is not renewed: when it ends, the agent connects anew. Whoever holds it is the agent, so give a machine
you do not trust a short one. `verso agent logout` ends it sooner, and so does
«Disconnect» on the page. It is kept in the keychain on macOS, elsewhere in `~/.config/verso/agent.json`, which only you can read. An
agent in the cloud connects by the code typed: only you need the browser. If its machine forgets the file between runs, give it a key you already have
in `VERSO_AGENT_TOKEN`, and the server's address in `VERSO_AGENT_SERVER`, as secrets of its environment.

**What it sees.** The project's records and scans; it passes them on to its own model. Comments, notes, the proofs from other sources
and logins are never shown to it. The history it sees only where you ticked «history»: what was in a field, what it became, in what order,
and whether a person or a program edited it — no names and no dates. What was erased from a field goes to its model then too. Verso cannot hold back what an agent does with the pictures it was given, so connect only one you
trust with them.

**What it uploaded** stands on the same page: how many records you have read, how many wait. «Remove what I did not touch…» takes out
the records of an upload you have not touched, the corrections you have not decided, the leaf numbers you have not taken or the answers about people alike you
have not answered yourself; «Remove the book…» a book the agent made, while it is empty. Scans that are up you delete yourself, on your Disk.

## A new book

If your person ticked «make books and upload scans» on connecting you (`books` is then among the `scopes` of `verso agent hello`; another key is
refused with `agent.no_books`), you can make the book their scans are of. A server may keep this off for everyone: `agent.books_off`.

```json
{"kind": "births", "year": 1903, "archive": "ГАВО", "fund": "556", "inventory": "14", "case": "77", "parish": "Маниловка"}
```

```sh
verso agent books --year 1903 --kind births                          # is it there already?
verso agent new-book book.json --dry-run
verso agent new-book book.json
```

- `kind` is `births`, `marriages`, `deaths`, `census` (a revision list) or `confessions`. All seven keys are needed; `church`, `part`, `district`, `volost`
  and `archive_suffix` may be added, for a revision list `prev_revision_year` and `female_previous_age`, and `locality` in a project of several.
- Ask your person what the book is, read what they said back to them in one list and wait for their yes. What the cover shows you may suggest, never decide: the
  archive and the shelfmark are what the book is found by.
- The rules are the page's own: a second book of the same shelfmark, year and kind is refused, and so is one without a parish.

The answer's `book` is the `REF` the other commands ask for. You cannot change a book, nor delete one: a book made amiss is taken away by your person, on the page
«Agents», while it is empty; then make it anew.

## The scans of a book

The same tick lets you put a folder of scans on your person's Yandex Disk, into the album of the book:

```sh
verso agent upload --book REF ~/scans/1903 --dry-run                 # the album, and what is in it already
verso agent upload --book REF ~/scans/1903
```

- The folder's own files go up, not those of the folders inside it: JPEG and PNG, up to 50 MB each and 2000 at once. A phone's HEIC is written as JPEG on the way, if
  `pip install "verso-core[heic]"` was run. Nothing in the folder is changed. Say the folder and the number of files to your person before you begin.
- The frames go straight to the Disk, into the folder «Verso» of its applications, by an address good for one file; you never have a key of the Disk. No file there is
  written over, renamed or deleted. The address is Yandex's, not the server's: if your program is let to named hosts alone, it must be let there too, and `next` names the host.
- One run begins no new frame after eight minutes (`--wait`) and exits with 3 while not all of it is up: run the same command again, and it goes on where it stopped.
- `left_out` names what was not taken: `why` is `kind`, `size`, `empty` or `name`; without it, the album holds another file of that name.
- `agent.no_disk` says the folder is not connected. Only your person can connect it: give them the link of the answer, where they press «Connect the folder», then go on.
- `agent.album_in_use` says the album has windows of records already or its marking is checked. New frames would move them: only your person adds frames there.
- The answer's `page` is the address of the album: give it to your person.

Once the scans are up, read the numbers of their leaves.

## The numbers of the leaves

A record is uploaded to a leaf by its number, so the server must know which frame of an album holds which leaves. Look at `leaves` first: where it
calls the leaves by their numbers already, by the names of the files, tell your person so and ask whether to read them at all. Where nobody has said it yet
(`leaves` calls them «кадр1», «кадр2» … and not by a number), read the numbers yourself, if your person ticked «send leaf numbers» on connecting
you (`marks` is then among the `scopes` of `verso agent hello`; another key is refused with `agent.no_marks`):

```sh
verso agent frames --book REF                                        # the frames of its album, in order
verso agent task --kind numbers                                      # how to read the number of one
verso agent frame --book REF --file 0007.jpg -o frame.jpg            # the whole frame, as it was shot
verso agent frame --book REF --file 0007.jpg --box 0,700,200,1000 -o corner.jpg
verso agent mark numbers.json --dry-run
verso agent mark numbers.json
```

```json
{"book": "REF", "album": "Маниловка 1901", "reader": "the model's name",
 "frames": [
  {"file": "0001.jpg", "kind": "none"},
  {"file": "0002.jpg", "number": "2", "sure": true},
  {"file": "0003.jpg", "number": "3", "sure": false},
  {"file": "0004.jpg", "number": "4", "sure": true, "turn": 90}]}
```

- `number` is the leaf's number as it is written on the frame: on a spread, the one on its right page. Read it off every frame anew. Never count on
  from the frame before: a leaf shot twice or left out shows only where the number and the count differ, and the server counts by itself.
- Where a frame shows two numbers, take the one of the leaf itself, not that of a slip pasted on it or of a sheet lying over it. Which it is cannot be told: `sure` is false.
- `sure` is true when every digit is clear. A frame whose number is not written or cannot be made out is left out of the file.
- `kind` is `spread` (two pages), `page` (one), or `none` for a frame that holds no leaf: a cover, a target, a blank. It is needed only where
  `frames` says it otherwise, and `none` takes no `number`.
- `turn` is by how many degrees the frame must be turned clockwise to stand upright: 0, 90, 180 or 270. `frame` gives it unturned, as it was shot.
- A frame with `decided` true was marked by your person: what you send of it is refused. An album whose marking they checked takes none.
- `stuck` in the answer of `frames` says why no marking of the album can be written yet: a window of a record lies across the fold of a spread. Read nothing; tell your person.
- At most 1000 frames in an upload. A later upload takes the place of the earlier one, frame by frame.

Nothing is marked by this. The numbers stand under the frames on the album's page, those that fit the count of their neighbours apart from those that do
not, and your person takes them, mends the doubtful ones and writes the marking. Say that the numbers are on the
server already, that nothing is marked until they take them, and give them the address `page` of the answer. `verso agent status SUBMISSION` counts
(`counts`) what became of the frames: `waiting`, `taken`, `changed` when they marked the frame themselves otherwise, `kept` when the album was finished without yours;
or `replaced`, `withdrawn`, `removed`: asked to send those last two again, run `mark` with the same file. Once the album is marked, `leaves` gives its leaves by their numbers.

## Reading a leaf

Every answer is JSON on stdout.

```sh
verso agent books                                                    # the books: ref, kind, year, album
verso agent leaves --book REF                                        # its leaves, and the boxes of the records there are
verso agent leaf --album "Маниловка 1901" --label 12 -o leaf.jpg     # the whole leaf
verso agent task --kind marking                                      # how to find the records on it
verso agent crop --album "Маниловка 1901" --label 12 --box 112,80,245,930 -o crop.jpg
verso agent task --book REF --label 12                               # how to read one record
verso agent people --book REF                                        # names from the years around
verso agent send leaf-12.json --dry-run
verso agent send leaf-12.json
```

1. **Choose a leaf** nobody has read. In `leaves`, `state` is `read` for one read as a whole, `queued` for one the server's own model is about
   to read and `failed` for one it could not; one that is `closed` cannot be uploaded; one that is `uploading` is being written now. `records` are the
   boxes that are taken.
2. **Find the records.** `task --kind marking` gives what the server asks its own model with: `prompt`, `line` and the `schema` of the
   answer. Look at `leaf.jpg` with them. A box it calls `continued` is the end of a record begun on the leaf before: do not upload it with this
   leaf. The task is made for a metric book; in a revision or confession list find the households yourself.
3. **Read each record from its crop**, never from the whole leaf: the crop is as large as the server's own model sees it. `task --book`
   gives the `prompt`, the `card` of the book, the `line` and the `schema` of the answer; for a record of another kind on the same leaf, ask with
   `--kind births`, `marriages` or `deaths`. `--angle` levels lines that slope.
4. **Doubt aloud.** A letter you cannot make out is a «?» in the text, and the field's path goes into `doubtful`; a name read
   in two ways has the likelier in its field and the others in `alternatives`. A guess that looks certain is the one mistake the
   person cannot see.
5. **Send** the leaf, with `--dry-run` first.

**A box** is `[top, left, bottom, right]` in thousandths of the leaf, as `leaf.jpg` gives it, everywhere but in `frame --box`, which is of the whole frame. It is of the record alone, all its
columns and lines: `crop` adds the margin itself.

## A leaf uploaded

```json
{"book": "REF", "album": "Маниловка 1901", "label": "12", "reader": "the model's name", "people": true,
 "records": [
  {"mark": {"number": "21", "kind": "birth", "gender": "male", "box_2d": [112, 80, 245, 930]},
   "answer": {
    "record": {"record_num": "21", "gender": "male", "b_day": "3", "b_month": "2", "k_day": "4", "k_month": "2", "age": null},
    "persons": [
     {"slot": "child", "number": null, "name": "Захаръ?", "patronymic": null, "surname": null, "status": null,
      "residence": null, "age": null, "relationship": null, "relationship_of": null}],
    "doubtful": ["persons[0].name"],
    "alternatives": [{"path": "persons[0].name", "readings": ["Захарія"]}]}}]}
```

- `mark` is a record of the marking's answer; only `box_2d` is required. Its `kind` is `birth`, `marriage` or `death`; in a revision or confession list
  leave it out.
- `answer` is the reading's answer, exactly by the `schema` of `task` for that kind: every key present, `null` where the source says nothing.
- Say what the source says, as it is written. The child's patronymic, a surname the book leaves out, a status every record of the book
  shares are the server's to derive.
- A record that runs on to the next leaf is read whole and uploaded with the leaf it begins on; its other half goes in `more`:
  `[{"label": "13", "box_2d": [40, 80, 120, 930]}]`, at most three.
- `people` is true when you read with the list of `people`: a name found there too is then marked for the person to check.
- At most 30 records and 1 MB in an upload.

The answer says what became of each record:

| `state` | What it means |
|---|---|
| `written` | it is in the book, unread; `ref` names it |
| `skipped` | a record stands in this place already |
| `other_kind` | the project has no book of this kind for the same case and year |
| `failed` | it was not written; its `problem` says why |
| `waiting` | it is still being written: ask `verso agent status SUBMISSION`, the `submission` of the answer |
| `would_write` | the answer of `--dry-run`: it would be written |

`unplaced` of a written record lists what no field took, most often a name the server's names table does not know. Look at that crop again.
If the letters are as you read them, leave it: the person sees your reading beside the field. Do not put a similar name in its place. If you misread
it, propose the right reading as below, since the leaf sent again is only `skipped`; when the answer is that nobody stands there in the record,
tell the person. `--dry-run` does not check the names.

## Corrections to the records there are

`verso agent records --book REF --label 12` gives the records of a leaf: `fields` is what each says, by the field's path, and
`shown` is what the page derives or fills in. For a second reading that is not swayed by the first, take them with `--blind`, read the
crops, and compare afterwards.

```json
{"proposals": [
  {"id": "father", "ref": "REF", "version": "VERSION", "why": "The crossbar of «ѳ» is clear at five times.",
   "set": [{"path": "father/patronymic.original", "was": "Ефимовъ", "value": "Филатовъ", "or": ["Филиповъ"]}]},
  {"id": "day", "ref": "REF", "version": "VERSION", "why": "The scribe crossed the day out.",
   "set": [{"path": "baptism.day", "was": "4", "clear": true}]}]}
```

```sh
verso agent propose corrections.json --dry-run
verso agent propose corrections.json
```

- A proposal is one question about one person of a record, or about the record's own fields. `id` is your name for it: small Latin letters,
  digits and hyphens, once in a file. Two proposals of one field in one file are both refused.
- In a household and in a list of relatives a path counts the lines: `members/2` is the household's second line, whatever number that member
  has — a revision list may go 1, 3, 4. The number is the field `members/2/number`, and `ref_member` names a member by it, not by the line. In a
  confession list it is not the scribe's: that one is not shown.
- `version` is the record's own, as `records` gave it beside `ref`. A line put in or taken out moves those after it, so a proposal at a numbered
  place (`members/3/…`, `relatives/1/…`, `godparent/2/…`) must say the version it was read at, and is `refused` when the record was changed since: take the record
  again with `records --ref REF`, and find the person anew. At any other path it may be left out.
- `was` is what stands in `fields` now, always as text (`"4"`, not `4`), and `""` where the record says nothing. For a field in `shown` it is `""`
  when the page derives the value, and the value itself when it is the book's default. When the record says something else by then, the proposal
  is `refused`, and the answer says what stands.
- `value` is your reading, written the way `fields` writes that field: a month is `february`; `clear: true` in its place takes the field out. `or` are the other readings of a text.
- `why` is one or two sentences for the person who will look at the same scan: what is seen, not how sure you are.
- Propose only what the scan shows.
- The number, the sex, the shelfmark, the leaf and the make-up of a family are not proposed: tell the person instead.
- At most 200 proposals in an upload.

A new proposal of a field takes the place of your earlier one that still waits. `verso agent withdraw SUBMISSION` takes back those of an
upload nobody decided yet, the leaf numbers nobody took or the answers about people alike nobody answered about, and `verso agent status SUBMISSION` says what became of each: `waiting`, `taken`, `kept` when the person left the field as it
was, `changed` when they wrote a third thing, `absent` when the record is gone; or `replaced`, `withdrawn`, `removed`.

## People alike

The server looks for people who may be one person written in several records, and its page «People» lists them in pairs under «Alike» for your person to answer.
Go through the pairs and say what you think of each. You need the right to propose corrections (`propose`, among the `scopes` of `verso agent hello`), and a server with
Verso App later than 0.54.0.

```sh
verso agent alike --limit 20                    # the pairs nobody answered about, the clearest first
verso agent alike --differ --limit 20           # those something speaks against
verso agent pair A B                            # two of them side by side, by the ids `alike` gives
verso agent propose answers.json --dry-run
verso agent propose answers.json
```

```json
{"reader": "the model's name", "pairs": [
  {"a": "A", "b": "B", "answer": "one", "why": "The same husband and the same village, and her age fits both records."},
  {"a": "A", "b": "C", "answer": "apart", "why": "One is married to Ѳедоръ, the other is the wife of Павелъ in the same year."}]}
```

- `alike` says of each pair who the two are, what agrees (`agree`) and what does not (`differ`), and `sent`: the answer an agent gave already. `total` is how many
  pairs the list has, `next` the `--offset` of the next portion. `--words` and `--place` narrow it.
- `pair` gives every mention of each: the record, the day, the role, the name as the record writes it, the age, the place, and whose they are (`whose`). `derived` names
  what the record does not say itself. Then what the mentions add up to: the name, `born`, `died`, the `family`. `same`, `sexes`, `one_record`, `against` say what stands in the way
  of their being one.
- Look at the family, the days, the ages and the places, and remember that namesakes are common in a village: a name alone proves nothing. Where a reading decides it, look
  at the scan: `records --ref REF` gives the record's leaf and its box, `crop` the picture.
- `answer` is `one` or `apart`. Where you cannot tell, send nothing about the pair and tell your person.
- `why` is one to three sentences for the person who will answer: what in the records speaks for it. It is shown beside the pair.
- At most 200 pairs in an upload. A pair that was answered already, or is not in the list, is `refused` alone, with the reason.

Your answer joins nobody and parts nobody. A new answer about a pair takes the place of the one that still waits; `verso agent withdraw SUBMISSION` ends the whole upload. `verso agent status SUBMISSION` says what became of each:
`waiting`, `taken` when the person answered the same, `changed` when they answered otherwise, `absent` when the pair is there no more; or `replaced`, `withdrawn`, `removed`. Right after a
change of the records the server reads its books again, and asks to come back in a few seconds: the command waits a little, and if it is refused with `agent.people_building` all the same, run it again.

## What a field held before

`verso agent history --ref REF` gives the edits of a record, the oldest first, when your person ticked «history» on connecting you (`history`
is then among the `scopes` of `verso agent hello`; another key is refused with `agent.no_history`):

```json
{"ref": "REF", "version": "VERSION", "history": [
  {"by": "program", "changes": [{"path": "father/surname.original", "was": "Примеровъ", "now": "Пробинъ"}]},
  {"by": "person", "changes": [{"path": "father/surname.original", "was": "Пробинъ", "now": "Примеровъ"}, {"path": "members/3", "people": "remove"}]}]}
```

- `by` is `person`, or `program`: a reading, an agent, the data brought in by a sync.
- `was` and `now` are what the field held, `null` for nothing; one that is left out is not known.
- `people` in their place is a line put in, taken out or moved (`add`, `insert`, `remove`, `move`; `revert` where that was taken back): from there on the numbers in
  the paths of that list count anew. A path is always the one of its time.
- `changes` is `null` where the history does not say which fields changed: the whole record put over at once, a place or a status renamed everywhere.
- A reading your person has already taken back is no reason to propose it again: look at the scan for something new.

## Sending again, and the limits

Every upload has a name, `submission`; `verso agent` makes it from the content. The same file sent again is therefore the same upload, and
a connection cut on the way writes nothing twice: just send it again. For the same reason it tries nothing again: to retry a `failed` record or a
`refused` proposal or pair, or to send again what was taken back, send a file with a change in it; the records already written are `skipped`. If you name an upload yourself (8 to 64 Latin
letters, digits, `.`, `_`, `-`), put no village, year or person into the name: it is part of an address.

A server limits how many records and new books a project takes in a day and how many corrections and answers about people alike may wait in it and how many pictures and
uploads your agents have in an hour, all together. `verso agent hello`
gives the numbers (`limits`), the project and the end of the key. A refusal that says when to try again is waited out by the command while
the wait is short.

| Exit | What it means |
|---|---|
| 0 | done |
| 1 | refused, by an ended key too; or a record of the leaf failed, a proposal or a pair was refused, or a scan of the folder was left out |
| 2 | the command line, a file that is no JSON, or no connection yet: `verso agent login` |
| 3 | not over yet: the code waits for its person, the leaf is still being written, or not all the scans are up |

A refusal is a line on stderr for each problem, its code first.

From Python the same is `verso.core.agent.AgentClient`; it needs the standard library alone. The subcommands are in
`verso agent --help`, the options of each in `verso agent send --help` and so on.
