# Changelog

All notable changes to the MoClo Library Tool project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.30.1] - 2026-12-16
### Fixed
- **The assembly protocol names the enzyme you actually cut with.** Building a Level 2 plasmid on the
  Plasmid Assembly page said *BsaI* and *Level 0 → Level 1* throughout — the enzyme tile, the reaction
  mix's reagent row, the explanation beside it — when the reaction is a BpiI one. It did that for every
  Level 2 assembly in every library, because the page worked the enzyme out from a field on the backbone
  that nothing fills in: there is no box for it on the upload form, and the acceptors the tool ships with
  do not carry it either. The volumes and masses were right throughout, so there was nothing to notice.
  The page now shows what the server worked out from the backbone itself, which is what the plasmid's own
  page, the notebook table and the exported GenBank file have always shown.
- **A reaction saved to your dashboard keeps the right enzyme.** The wrong label was saved with it, so
  re-opening that reaction weeks later set the calculator up at Level 1 with BsaI and printed a BsaI
  protocol. Reactions saved from now on carry the enzyme and level the server determined. A reaction
  saved before this fix still holds the old label: check it against the plasmid's own page, which was
  always right.

## [1.30.0] - 2026-12-16
### Fixed
- **The reaction calculator doses dummies and end-linkers on the whole plasmid, not the fragment.**
  A MoClo dummy was calculated as 23 bp and an end-linker as 34 bp — the fusion sequence the enzyme
  releases — instead of the plasmid you actually pipette, so a reaction got about a hundred and
  ninetieth of the DNA it needed, and at an ordinary miniprep concentration the mix came out as
  volumes too small to pipette. The fillers now carry their real sizes, measured from the Addgene
  sequences of the MoClo toolkit (the seven dummies 4,368 bp, the end-linkers 3,317 to 3,323 bp),
  and libraries that already hold them have those sizes written in on startup. Nothing on the way
  to the calculator substitutes an insert length for a plasmid size any more: the assembly
  strategy, the saved reactions on the dashboard, the Level 2 layout and the concentration form all
  carry the plasmid size and whether it is the library's own number or an estimate. Plasmids
  assembled before this fix had the wrong number frozen into their record; it is worked out again
  when the plasmid is read, so their strategy and calculator show the right size without
  reassembling anything.
- **A size the library does not hold is asked for, not invented.** Where a part's plasmid size is
  unknown the calculator leaves the field empty and says "not on record" rather than filling in a
  guess or a zero, and it names the fragment it cannot size instead of asking to "fill in all
  fragments". A size under 1,000 bp now asks for confirmation before calculating, since a MoClo
  part that small is an insert, not the plasmid it is supplied in. An estimated size is marked
  *approx.* wherever it is shown.

## [1.29.0] - 2026-12-13
### Added
- **Keyboard shortcuts to move between the tools**, for a macropad or the keyboard: Ctrl+Shift+1 to
  Ctrl+Shift+9 open the suite's tools in the order of the icons in the top bar, Ctrl+Shift+0 the suite's front
  page (Control+Shift on a Mac). They work while typing too; each icon's tip shows its shortcut.

## [1.28.0] - 2026-12-12
### Changed
- **The suite's icons in place of typed symbols.** Buttons and marks that showed ✕, ×, +, ★, ↗,
  ▲▼, ◀▶, ✓, ✗, ℹ and the like show Trellis Tools' drawn glyphs: closing a dialog shows the cross,
  removing a part, guide or fragment the bin, moving a part the arrows, opening in a new tab the
  out-of-the-page arrow, and the compatibility, junction, upload and validity marks the tick or the
  cross. The help page shows the same icon as the button it names. On green, grey or red buttons and
  dots the glyphs are white, as the letters were. Arrows in text, the × of formulas, overhang
  notation and the drawn maps are unchanged.

## [1.27.0] - 2026-12-11
### Changed
- **The suite's administrator manages accounts, not the lab's work.** Inside the suite, being an
  administrator no longer gives any extra rights over the library: an administrator sees their own
  records, what is shared with them, and in each lab they are actually a member of exactly what
  their role there allows. They can no longer open, list, search, download, edit or delete another
  lab's parts, backbones, plasmids or constructs because they are an administrator, nor see the
  transcription units of someone who has left a lab they are not in. Creating accounts, setting
  passwords and making someone an administrator stay the administrator's (on the suite's
  dashboard; outside the suite, on the Users tab of the Admin page, which lists accounts only).
- **Curating the library is the lab admin's, for their own labs.** What only an administrator could
  do is now a lab admin's: the *MoClo library* tab of the dashboard (listing, editing and deleting
  parts, backbones and plasmids), marking a record as reference so that every lab sees it,
  re-scanning backbones' overhangs, refreshing parts' features, and choosing who else may edit a
  plasmid. A lab admin does this for the records of their own labs' members, and for records that
  belong to no lab (such as the MoClo toolkit, or the demo library a fresh install makes), which
  any lab admin may curate. Sharing a chair group's library with another is its lab admins' alone.
  The tab no longer lists transcription units, which stay their owner's.
- **What an administrator adds is no longer made public by itself.** A part or backbone an
  administrator adds belongs to their labs, like anyone's; a lab admin can mark it as reference.
  Records marked before stay as they are. The kits MoClo ships with, and the demo library's
  linkers and acceptors, are still seen by every lab, as before.
- Outside the suite, where there are no labs or lab admins, the administrator still curates the
  library on the Admin page, as before.

## [1.26.2] - 2026-12-08

### Changed
- **No Refresh button on Assembled Plasmids, Backbones or My Cassettes.** The lists keep themselves
  current instead: they reload, without a spinner, when the tab is shown again (someone else may have
  added or removed something meanwhile), and the search typed is kept. Refresh used to clear the search
  while leaving its words in the box, so the box and the list disagreed.

### Fixed
- **A plasmid renamed in its detail window kept its old name on its card** until the page was reloaded.
  Saving now updates the list behind the window too.
- **After a backbone was edited, the next upload was sent twice.** Saving an edit, or re-scanning the
  overhangs, set the whole page up again and added its listeners a second time; it now only reloads
  the list.

## [1.26.1] - 2026-12-04

### Fixed
- **The pre-mRNA screens fired on every ordinary construct.** Found by running them over the
  whole real library after 1.26.0 shipped, and by looking at the pages. Neither defect produced
  wrong output; both made the feature useless, which is worse, because a screen that warns about
  everything gets ignored.

  - **The leader was the whole promoter part.** 517 bp of the demo 35S, where a plant 5'UTR is
    50-150, so every working construct reported 6 to 13 "upstream ATGs" — all of them in promoter
    DNA upstream of the transcription start, which is never in the message. The leader is now
    capped at 200 bp, generous for a plant and far short of a promoter part, and the result says
    when the cap was applied. The demo transcription units now report 2.

  - **Every donor was paired with every acceptor in range.** 21 donors became 121 "pairs" on a
    Level 2 cassette, 5.8 apiece. A donor has one intron, not six. Each donor now keeps the
    acceptor giving the shortest intron, the one most likely to be used, with
    `other_acceptors_in_range` so the rest are not hidden, and the report is capped at ten with
    "Showing the 10 strongest of 20 candidate pairs". That cassette now reports 10.

- **The screen said there was no promoter when one was on the same page.** Only visible by
  looking at a cassette: the caveat read "no transcription start site and no non-coding part
  before the CDS" on a unit with a 35S promoter in it. Adjacent MoClo parts SHARE their 4 bp
  scar, so a promoter handing over an `AATG` overhang ends four bases PAST the ATG it hands
  over — the demo 35S runs 0-520 with the start codon at 517. Asking which part ends before the
  CDS therefore found no promoter at all. It now asks which part the CDS starts in, and the
  caveat names the part and its length.

- **A part's plasmid size named a record id instead of a plasmid.** The detail panel read "the
  plasmid you pipette — b4652738-3e3a-4637-9457-924038b21830". `plasmid_id` holds two different
  kinds of thing: a readable vector name for an uploaded part, and a FinalPlasmid's uuid for one
  this app assembled. The uuid is now resolved to that plasmid's name, a readable id is shown as
  it is, and an id that names nothing to a reader is not shown at all.


## [1.26.0] - 2026-12-04

### Added
- **The assembled transcription unit is screened for what the ribosome will actually meet.**
  Three checks run on every assembly and report through the `warnings` list the cassette and
  plasmid views already render. All three belong to assembly rather than to any part, because a
  4 bp fusion scar can CREATE each of these hazards: a codon or a splice site spanning a join
  exists in neither part alone and appears for the first time in the assembled sequence.

  - **Upstream ATGs.** Every ATG a scanning ribosome meets before the intended start codon,
    separated into four cases that need different answers: created by a fusion scar; opening a
    short reading frame that closes before the CDS; reading through out of frame; and in frame,
    which extends the protein's N terminus rather than competing with it. ATGs that are in the
    DNA but spliced out of the mature message are subtracted and reported apart — a screen that
    reports those as hazards cries wolf on a construct that is fine.

  - **Cryptic splice pairs.** Donor/acceptor pairs that could excise part of the coding sequence
    from the mature mRNA. The ones that matter remove a multiple of three: the protein stays in
    frame, runs near the right size and is antibody-positive while quietly missing a piece, so a
    western does not catch it. Deliberately tuned for few strong hits — a candidate must clear a
    GT donor consensus, a pyrimidine tract before its AG, plant intron spacing, and an AT-rich
    body, because plant intron recognition depends on it. Labelled `screen: 'consensus'` in its
    own output: a clean result means "nothing obvious", never "nothing".

  - **Start-codon context, calibrated.** Scored against real plant start codons and reported as
    a percentile, with a warning only when the context is weak — which is usually fixable by
    changing the leader rather than the coding sequence. The model keeps its own three refusals:
    no initiation rate or protein-yield number, no score at all for an ATG with fewer than 12 nt
    upstream (`None` with a reason, never a `0.0` that would read as neutral), and no window past
    +4, even though a longer one scores better by reading coding-versus-UTR base composition,
    which says nothing about initiation.

  Known limitation, reported in every result rather than hidden: the library has no 5'UTR or TSS
  part type, so the true transcript start is unknown. The leader is taken from the last
  non-coding part before the CDS, and each result names the assumption it used in `leader_from`.

### Attribution
- The plant translation-initiation matrix is **vendored** from
  [SpliceCraft](https://github.com/Binomica-Labs/SpliceCraft) by Sebastian Cocioba (Binomica
  Labs), MIT licensed, at `app/services/vendor/splicecraft_kozak_model.py` — unmodified apart
  from a header naming its origin, keeping its own copyright and permission notice, with the full
  licence in `LICENSES/MIT-SpliceCraft.txt`. MIT is compatible with this project's GPL-3.0, so
  the combined work ships under GPL-3.0 while that file keeps its own terms. It is data: three
  constants, no imports, no logic, trained on 2,526 genes from 7 plant species. The code that
  scores against it is ours. Regenerate it with SpliceCraft's own `scripts/calibrate_kozak.py`
  rather than editing it.


## [1.25.4] - 2026-12-04

### Fixed
- **A downloaded record is now its own sequence.** The GenBank export wrapped every part and
  cassette in synthetic Type IIS sites so the file would be "re-cloneable" — 7 bp each side for
  BsaI, 8 for BpiI. The effect was that the LOCUS length never matched the size the library
  reported: a 142 bp Level 0 guide module downloaded as a 156 bp file, and the sites themselves
  existed nowhere, invented at download time. Nothing is added to the sequence any more. The two
  sizes a MoClo record has are named in the annotations instead — `/part_size` (this sequence,
  the fragment the enzyme releases) and `/plasmid_size` (the whole plasmid you pipette) — so
  neither can be mistaken for the other. Re-uploading still works: the part parser falls back to
  the `/overhang_5prime`, `/overhang_3prime` and `/moclo_level` qualifiers, which both export
  paths already wrote, and a round-trip test pins it.

  This also removed the enzyme guess behind it. The wrapper chose BsaI unless the level was
  exactly `'1'`, so a record with no level recorded got a confident wrong answer — gNP184, the
  one part in the library with a NULL level, was exported wrapped in BsaI sites when its enzyme
  is BpiI. With nothing being wrapped there is no enzyme to guess.

- **A site that runs through a plasmid's origin is now found.** A plasmid has no first base, and
  the one a GenBank file starts at is an artefact of whoever made the file; the same construct
  from two sources routinely arrives at two rotations. Site finding read the sequence as a line,
  so a recognition site straddling position 0 was invisible and everything downstream of it
  failed. Measured by sweeping every rotation of two fixtures:

  - `released_fragment` released nothing at **22 of the 284 rotations** of a Level 1 construct.
  - `compute_slot_overhangs` found no slot at **81 of the 154 rotations** of a Level 1 acceptor
    — so a real pICH47742 could be refused as "not an acceptor" for no reason but how its file
    was rotated.

  `find_sites_circular` pads both ends of the sequence by a full cut window, because a Type IIS
  enzyme cuts to one side of its site and which side depends on the strand: a forward site near
  the end needs the bases after it, a reverse site near the start the bases before it. Padding
  one end fixed half of each number and looked like progress. Slot finding also pairs the last
  site with the first, and a dropout that runs through the origin is spliced as the contiguous
  backbone between the two cuts. Both sweeps now pass at every rotation, and both are tests.

### Changed
- **A digest's vector half is identified by what it carries, not by its length.** Where a stray
  site gives the digest more than one reading, the annotations decide: a fragment carrying an
  origin and a resistance marker is the backbone whatever its length, and one carrying lacZ-alpha
  or ccdB is the dropout. Size is the last resort rather than the first. The old rule — shortest
  release wins — is right most of the time and silently wrong the moment an insert outgrows its
  carrier, which is exactly how gNP184 came to be stored as a 5,811 bp "part" when the part was
  the 1,463 bp transcription unit inside it. New module `app/services/fragment_markers.py`,
  deliberately biased toward answering "unknown" and falling back, because a false marker would
  silently pick the wrong half of a digest.

- **`release_or_refuse` refuses by name instead of guessing**, for callers that rewrite a record
  rather than report on one. It raises `AmbiguousRelease` listing every candidate with its length
  and overhangs. The repair script was one `--apply` away from rewriting gNP184 to the wrong half
  of its own digest, and an error a person can act on is the whole difference.

### Attribution
Those last three rules are taken from [SpliceCraft](https://github.com/Binomica-Labs/SpliceCraft)
by Sebastian Cocioba (Binomica Labs), MIT licensed, concept DOI
[10.5281/zenodo.21960400](https://doi.org/10.5281/zenodo.21960400). No SpliceCraft code is used or
derived from — what was taken is the reasoning, including its bias toward missing a marker rather
than inventing one and its method of sweeping every rotation. The defects above were found in our
own code by applying it, and the implementations and tests are our own. See `NOTICE` and the
About page.


## [1.25.3] - 2026-12-03

### Fixed
- **One splice, instead of four.** Joining an insert to a digested backbone is a single
  operation, and the codebase had written it out four times. `_insert_cassette_at_slot` dropped
  the insert's own 4 bp fusion overhangs before splicing; `assemble_level1_guide_plasmid` did
  not, which is why every Level 1 guide plasmid the CRISPR designer made carried each scar twice
  and came out 8 bp too long (fixed in 1.25.2, but fixed *in place*, leaving the duplicate
  standing). A third copy sat in the simplified fallback branch, and a fourth — the arithmetic
  that swaps an array's Level 0 overhangs for its Level 2 pair — was duplicated across
  `plasmid_assembly.py` and `guide_designer.py`, which is how one of the two kept filing a guide
  array as a Coding part.

  There is now `splice_into_slot()`, which every path calls, and `released_level1_insert()` for
  the overhang swap. A test asserts the module contains exactly two overhang trims and that each
  one is inside its named primitive, so a fifth copy fails the suite rather than someone's
  sequencing run.

- **The CRISPR designer recorded plasmids built from cassettes that did not exist.** A Level 1
  guide plasmid stored `cassette_ids = ["guide-array-pos2"]`, an id matching no row, with the
  real breakdown only in `metadata.cassette_details`. The plasmid detail view coped; nothing else
  did. In particular the Plasmid Assembly page offers `Cassette.get_by_owner`, so a guide unit
  built by the designer could never be picked to build a Level 2 by hand — the designer's own
  internal Level 2 route was the only way to use it. The guide array is now registered as a real
  Cassette built from its Level 0 modules.

  A single-guide design still gets a nominal id, because `Cassette.create` requires at least two
  parts and a one-module array has one. That case now says so in `metadata.cassette_record`
  rather than leaving a reader to wonder.

- **Multigene plasmids did the same thing, and this one was not the designer's doing.** Chaining
  several cassettes for a single-slot acceptor builds a synthetic insert whose id is
  `id1+id2+id3` and which is never written to the database, and `assemble_plasmid` recorded
  *that* as the plasmid's cassettes. It now records the cassettes actually chosen, which resolve.

- **The Level 1 guide unit was named `<base>_L1_L1` and filed as Coding.** The designer names its
  plasmid `<base>_L1` and the part derived from it appended `_L1` again. The pair now reads
  `<base>_L1` (the plasmid you pipette) and `<base>_L1_unit` (the fragment BpiI releases). A
  tRNA-sgRNA array transcribes guide RNA and has no reading frame, so the unit is
  `NonCodingOther`, matching its own Level 0 modules; calling it Coding is the mislabel that
  sends a digest after the wrong enzyme.

- **The Plasmid Assembly page showed a size that disagreed with the simulation below it.** The
  browser computed its own `~N bp` by adding the backbone's whole length to the cassettes': it
  counted the stuffer the digest throws away and counted each fusion scar twice, reading 82-84 bp
  over for a single-cassette build, while the simulation result a few lines down the same page
  printed the right number. The page now displays the server's figure and shows a dash until the
  simulation has run, rather than inventing one.

- **Nothing on that page could set a cassette's orientation.** `Backbone.to_dict()` serves
  `cassette_slots`; two other endpoints rename it `slot_count`. The page read the list endpoint
  but asked for `slot_count`, so it was `undefined`: the slot counter read "1 / undefined",
  `for (i = 0; i < undefined)` drew no slots at all — taking the Forward/Reverse controls with
  them — and `length >= undefined` is false, so the guard against overfilling a one-slot acceptor
  never fired. One helper now answers under either name.

### Changed
- The simulation runs on its own once a backbone and its cassettes are chosen, debounced and
  keyed on the selection. Simulating writes nothing, so there was no reason to make someone ask
  for it, and while it had not been asked for the page had no size to show. Assembling stays a
  deliberate click: that one writes a named plasmid into a library everyone reads.


## [1.25.2] - 2026-12-03

### Fixed
- **A Level 1 guide plasmid from the CRISPR designer was 8 bp too long: each fusion scar was
  written twice.** Every 4 bp fusion scar exists once in a ligated product, and the retained
  acceptor backbone already carries both of them — the sequence before the excision window ends
  with the slot's 5' overhang, and the sequence after it begins with the 3'. The assembled guide
  array carries its own copies too, because a Level 0 module is stored as the fragment BsaI
  releases, overhangs included. The designer spliced the array in whole, so the junctions read
  `GGAGGGAG` and `CGCTCGCT`, and every Level 1 guide plasmid came out 8 bp longer than the real
  construct. This is the size discrepancy reported against the designer. The array's overhangs
  are now dropped on splicing, but only when they are in fact the scars the backbone retains: if
  they disagree, the insert does not belong in that slot, and trimming regardless would hide it.
  Array feature coordinates shift with the trim.

  Only this one path was affected. `_insert_cassette_at_slot`, which every other assembly goes
  through — including the designer's own Level 2 construct — has always inserted
  `cassette_seq[4:-4]`. That is why the Level 1 *unit part* was right while the Level 1
  *plasmid* was not, and why the two disagreed by exactly 8 bp.

### Changed
- **A part states its two sizes separately.** A part record holds the size of the DNA it
  describes and the size of the plasmid that DNA is supplied in, and the two are far apart: a
  141 bp guide module lives in a 1,979 bp vector. One unlabelled "Length" was read as whichever
  the reader expected, making a correct record look wrong by a factor of fourteen. The part
  detail view now shows `Part size` ("the fragment its enzyme releases") and `Plasmid size`
  ("the plasmid you pipette", naming it), and the API serves `part_size` and `plasmid_size`
  under those names. `length` and `size` are unchanged for existing callers.
- **An estimated plasmid size says that it is estimated.** With no recorded size and no linked
  plasmid, the size falls back to the insert plus a typical backbone. The reaction calculator
  still wants that estimate, but the screen no longer offers it as a measurement: the new
  `plasmid_size_recorded` flag is false, and the row reads "estimated — no source plasmid
  recorded for this part".
- **A repaired part says so at the top of its page.** The suite's parts repair rewrites a part
  that held a whole plasmid so that it holds the fragment its enzyme releases — after which the
  record looks entirely ordinary, while anything assembled from it beforehand was built from the
  old sequence and is not corrected. The repair writes a dated `PART REPAIRED` notice into the
  part's comments; the part page now shows it as a banner above everything else, saying what
  changed and what to re-check. Comments are folded away once they run past a couple of lines,
  which a multi-paragraph warning always does, so the notice is lifted out of them rather than
  left to be found.
- `create_parts` still described the stored part sequence as "the FULL assembled Level 0
  module", which 1.25.1 stopped doing. It now says the sequence is what BsaI releases, and why
  `size` deliberately remains the source plasmid's length.

## [1.25.1] - 2026-11-30

### Fixed
- **The Level 1 unit a Level 2 assembly uses is what BpiI releases, not the whole Level 1
  plasmid.** A finished plasmid is registered as a part so it can be used at the next level, and
  that part was given the plasmid's entire circular sequence. So a Level 1 unit carried its own
  pICH47xxx backbone — ori, marker and both BpiI recognition sites — into the Level 2 product,
  which came out several kb too long and still cut with BpiI. The part is now the fragment the
  next level's enzyme releases: the transcription unit between the two inward-facing sites,
  flanked by its two 4 bp fusion overhangs and nothing else. Its annotation is carried over in
  the insert's own coordinates, so what stayed on the backbone is left behind, and `size` is
  still the whole plasmid the unit is supplied in, which is what the reaction calculator needs.
  (The Guide Designer's Level 1 units were already cut this way; ordinary assemblies were not.)
- **A part cannot be stored describing DNA it does not carry.** A part's sequence must begin with
  its 5' overhang and end with its 3' — the assembly engine drops the shared scar by slicing
  `sequence[4:]`, and every compatibility check reads the declared overhangs and never the
  sequence. The rule was only applied to uploads, so the Level 1 unit above chained on GTAA..TAGT
  while its sequence ran GTGG..CAGA: four arbitrary bases of backbone were cut off and 6.7 kb
  spliced in at a junction nothing had checked. It is enforced on the way into the library now,
  whoever creates the part.
- **The Guide Designer's Level 0 guide modules are the fragment BsaI releases.** Found by the rule
  above. Each module part held the whole circular module plasmid (~2 kb of toolkit vector) and
  declared TGCA..AAAC — the overhangs the guide *oligos* are ordered with, not the module's array
  fusion sites, which are set by the position vector (GATT..AAAT for position 1, AAAT..AGTC for
  position 2, …). The stored module is now the released insert with that fragment's own overhangs,
  its annotation in the insert's coordinates, and the module plasmid's size for the reaction
  calculator — the same bases the array builder chains, which it already did correctly.
- **pAGM4673 can be uploaded as a backbone again.** The upload guards against filing a dummy or
  end-linker as a backbone, and judged it on the fusion overhangs alone — but a Level 2 acceptor's
  slot runs from the first position to the ring close, so pAGM4673 presents TGCC/GGGA, the same
  pair as end-linker 7. The commonest backbone in the kit was refused as "a MoClo filler", with no
  way through the page (`confirm_backbone` is an API-only escape hatch). What the two sites cut
  out tells them apart: a filler carries 23–34 bp between them, an acceptor a dropout of hundreds
  to thousands of bases.
- **A Level 1 part must be clean for BpiI.** The internal-site check was skipped for Level 1+
  parts because they were "expected to contain BpiI sites for Level 2 assembly". They are not: a
  released unit carries no recognition site, only its two fusion overhangs — the sites belong to
  the plasmid it is released from. BpiI is now checked for a Level 1 part (a stray BsaI inside one
  cannot touch a Level 2 reaction, so it is left alone); Level 0 parts are checked for both.

## [1.25.0] - 2026-11-29

### Security
- **What people write is no longer put into the page as markup.** Part, cassette, backbone and
  plasmid names, descriptions and comments, GenBank feature labels from uploaded files, backbone
  metadata (antibiotic, origins, freezer location, plasmid ID) and the text of server error
  messages were all interpolated straight into the page. Parts are shared between labs, so
  whoever wrote one chose what ran for everybody who looked at it. All of it is escaped now,
  and a test scans every script for the pattern.
- **A name is never pasted into a button's handler.** The card buttons built their own
  `onclick="deletePlasmid('…name…')"`. Escaping turns an apostrophe into `&#39;`, which the
  browser decodes *before* parsing the script in the attribute — so a backbone called
  "Mary's vector" broke its own buttons, and a crafted name ran as code rather than showing as
  text. The id and name travel on the card as data now, read by one listener per list.

### Fixed
- **A reaction that cannot be made is refused instead of written up as a recipe.** When the DNA
  came to more than the whole reaction volume, the water came out negative and was reported as
  a volume to pipette. It now says by how much the DNA overruns, or that the water is below what
  can be pipetted, and works out the smallest total volume that does work.
- **A part's size is the whole plasmid it is supplied in.** You pipette the plasmid, not the
  insert, so the reaction calculator needs the plasmid's length. A Level 1 guide unit stores only
  the released insert as its sequence, so with the size unset the calculator fell back to an
  "insert + 2500 bp" guess: a construct of 915 bp was reported as 3335. Sizes are filled in from
  the linked plasmid where a part never recorded one, including in the cassette snapshots the
  calculator actually reads.
- **Deleting a plasmid no longer takes the sizes of the parts cut from it.** Those parts point at
  the plasmid for their size, so deleting it left them with none. The size is written onto them
  first, and the warning now names the parts that depend on the plasmid before anything goes.
- **A backbone's cassette slots are shown instead of "Position: undefined undefined".** The
  detail view read a position and strand off each entry, but an entry is a *slot* — a pair of cut
  sites with the insert between them — so there was no single position to read. It now shows the
  slot's enzyme, both overhangs, both cut sites and where the cassette sits, and nothing in that
  block was styled at all before.
- **An assembled part records who made it by name.** Assembly stored the owner's id where every
  other path stores a username, so the part showed a bare UUID as its contributor — and the
  delete check compares against the username and, unlike the edit check, has no admin bypass, so
  the person who made the part was refused permission to delete it.
- **A part's MoClo level is saved when the part is created.** The level was read from the form and
  validated, then dropped, so a part uploaded as Level 1 came back with no level and was not
  offered where only Level 1 parts can be used.
- **A plasmid map asked for as linear comes back linear.** The image endpoint offered
  `format=circular|linear`, read the value and threw it away. An unknown format is now refused
  rather than quietly drawn as a circle.

### Changed
- **The backbone and plasmid cards are laid out.** The stylesheet was still addressing an older
  markup, so the title, the badges and the metadata sat flush against the card edge with no
  padding at all while the description alone carried an inset. Every band of the card now shares
  one inset, the metadata reads as an aligned label/value column instead of running together as
  `Created:21-11-2026`, and the cards in a row end level with each other.
- **A card shows a sample of a plasmid's features, not all of them.** One construct carries 29,
  which made that card half again as tall as its neighbours and buried the buttons under a wall
  of pills. The first eight are shown with a quiet "+21 more"; the full list is in the detail view.
- **Long annotation and long comments fold away.** A GenBank feature list and the assembly
  lineage — a couple of thousand characters of it — pushed everything else off the screen. Both
  are collapsed by default, with a count of what is hidden, and open where they are.
- **Buttons on a card sit in rows that mean something.** The way in on the left, the download
  formats grouped and quieter beneath as one choice rather than four actions, and deleting apart
  from both.
- **The badges say what a thing is for.** How many cassette slots a backbone has, its level and
  its resistance, how many parts are shown against how many exist, and a backbone with no slots
  found says so rather than showing "0 slots" as though it were a property of the vector.
- **"Fix Compatibility" is now "Re-scan Overhangs"**, is only shown to admins, since it calls an
  admin-only endpoint, and says what it will do and that nothing is deleted.

### Internal
- The container is built in stages, so the tests can use node to run the browser-side JavaScript
  under test while the image that serves the app carries no test tooling. `make test-docker` runs
  the whole suite that way.

## [1.24.2] - 2026-11-23

### Fixed
- **A part uploaded from a plasmid is drawn from its own features, not its backbone's.** A part
  keeps the whole source plasmid's annotation, so DEMO pNOS — 524 bp — carried its plasmid's SmR
  promoter at 654–759 and SmR at 759–1770. Those were the two the drawing picked, and at 524 bp to
  the canvas they landed past its right edge: the part looked blank. Anything annotated outside the
  part's own length is now left out.
- **A feature's type is recognised however the file writes it.** GenBank carries the type as its
  author typed it — `Promoter`, `Misc._feature`, `5'_UTR` — and only the exact lower-case spellings
  were matched, so a part's own promoter was passed over while its backbone's was drawn. Matching
  ignores case and punctuation now, in the drawing and on the type badges, and 5'/3' UTRs and
  primer-binding sites have colours of their own.

## [1.24.1] - 2026-11-23

### Fixed
- **A part's diagram shows its blocks again.** They were drawn, then faded in by an animation that
  set their opacity in the wrong place and never lifted it, so a part opened as its white labels on
  a white background. The diagram also stands still now, drawn as it is, when the animation library
  cannot be fetched.
- **A CRISPR guide module has a diagram at all.** Only CDS, promoter, terminator and intron features
  were ever drawn, and a guide module has none of them, so it said "No annotated parts". A part
  annotated with anything else is now drawn from what it has: the tRNA in purple, the sgRNA scaffold
  in teal, and the protospacer — the one piece that differs between guides — in orange. The 4 bp
  fusion sites are thin markers across the blocks they sit in, rather than blocks of their own, and
  pointing at any block names it with its position, for when the label does not fit inside it.
- **A guide module is drawn at a size it can be read at.** Its 200 bp of features inside a 2 kb part
  were a sliver at one end; when everything annotated sits within less than half the part, that
  stretch is drawn instead and the scale says so, as `278 bp (of 2035)`.
- **A feature's type badge is readable.** Types without a colour of their own — `misc_feature`,
  `tRNA`, `gRNA_Scaffold` — were white text on a transparent background. Every badge now has a
  background, and those three carry the colours their blocks are drawn in.

### Changed
- **The buttons above a part or a backbone sit in a row of their own**, below the title, all the same
  height, and wrap together when the window is narrow. They were spaced along the title line, where a
  long part name squeezed them to different widths and pushed them off the edge. Deleting sits apart
  from the rest.
- Stylesheets and scripts are fetched afresh when the tool is updated, instead of browsers holding on
  to old copies of them.

## [1.24.0] - 2026-11-21

### Changed
- **The protocol, the reaction calculator and the cycler steps follow the lab's MoClo Protocol SOP.**
  The reaction is now 10X rCutSmart Buffer (NEB) in place of 10x Buffer G (Thermo), 1 µL of T4 DNA Ligase
  at 400,000 U/mL (400 units, was 0.4 µL and 2 units), and 1 µL of enzyme at 20,000 U/mL (20 units, was
  10). The standard molar ratio is 1:3 acceptor vector to insert, so 40 fmol of vector and 120 fmol of each
  insert, where it was 2:1 and 80 fmol; the calculator's ratio box now opens on 3:1. The thermal cycling
  program is 37°C for 20 s, then 30 cycles of 37°C 5 min / 16°C 5 min, then 37°C 10 min, 50°C 5 min,
  80°C 5 min and a 12°C hold — about 5.5 hours, where the old program was 60 cycles of 37°C/22°C for
  about 20 hours and finished at 65°C. Difficult and multipart assemblies now say to transform the whole
  20 µL rather than 5–10 µL. The materials list carries the suppliers and enzyme concentrations, and the
  storage notes say MoClo components come from the -80°C glycerol stocks, with everything else at -20°C.
  Level 2's enzyme is written BbsI-HF/BpiI, the two being isoschizomers, because BbsI-HF is what the SOP
  stocks. The reaction mix shown after a plasmid assembly follows all of the same numbers.
- **The reaction calculator says when a volume is too small to pipette, instead of showing 0.**
  Below 0.2 µL (the bottom of a P2's range) a volume rounded to 0.00 or 0.0 and the mix still looked
  usable. Now any volume under 0.2 µL is an error and no mix is shown. If a reagent that scales with the
  reaction (buffer, ATP, enzyme, ligase) or the water is too small, the calculator asks for a larger
  reaction and gives the smallest volume that works (a 10 µL reaction asks for 20 µL, for its 0.1 µL of ATP).
  If a DNA volume is too small, it asks for the stock to be diluted and gives the concentration to dilute
  to, because the fmol of DNA, and so its volume, doesn't change with the reaction volume. The mix shown
  after a plasmid assembly gets the same check. The enzyme line now shows two decimals, so 0.75 µL is no
  longer shown as 0.8.

## [1.23.0] - 2026-11-19

### Changed
- **A .gb with more cloning sites than a part can have says so, and says which fragment is the part.**
  A MoClo part carries exactly one pair of Type IIS sites, one at each end. A file from outside often
  carries more — a whole plasmid exported as a part, or a part that was wrapped in sites twice — and the
  upload then failed with "Sequence must start with the 5' overhang", which said nothing about the real
  problem. The upload now counts the sites, says how many it found of each motif, says what the first pair
  actually releases against the overhangs the file declares, and asks the person to go back to their sequence
  and work out which stretch of it is the part before uploading only that. A file with one pair whose declared
  overhangs simply disagree with its sequence is told that instead. The message does not guess which fragment
  is the part: a guess would be read as the answer, and a part uploaded on a wrong guess stays wrong in the
  library. Parse messages also lost their "GenBank parsing error:" prefix, which suggested the file was
  malformed GenBank when it was not.

## [1.22.1] - 2026-11-13

### Fixed
- **The teaching demo could not see its own linkers and acceptors on a fresh install.** The demo library's four generated linkers and two generated acceptors were not marked as kits MoClo ships with, so the demo's accounts (which see their own chair group and the shipped kits) could not see them, and `demo/demo.sh load` stopped. They are now marked as shipped kits when they are made, and at every start for installs that already have them, once: an administrator who un-marks one is not overridden. On a fresh install, where `admin` owns the demo records, the bundled Plant MoClo kit parts were likewise marked by `admin` rather than by MoClo; they are now MoClo's marks too.

## [1.22.0] - 2026-11-08

### Changed
- **What someone who left kept to themselves opens to their lab.** When a person is archived on the suite's dashboard, their transcription units and saved constructs (until then theirs alone) are shown to the lab leads and lab admins of their labs, and to administrators: read-only, marked "from <name>, archived". Their parts, backbones and plasmids were already their chair group's.

## [1.21.0] - 2026-11-08

### Demo
- **The teaching demo sees only the demo's.** Someone in the suite's demo sees the demo's records and the kits MoClo ships with (the toolkit and the Plant kit): not another chair group's library shared with theirs, nor a part or backbone an administrator added or marked. Their Library sharing tab shows their own chair group only, and the demo's library is not shared out.

### Added
- **What an administrator adds is seen by every lab.** A part or backbone added by an administrator
  of the suite is marked reference (public) as it is added, like the built-in kits, instead of
  having to be marked by hand. It can still be un-marked, which takes it back to the
  administrator's chair group. Records added before this are left as they were.

### Changed
- **Sharing a chair group's library with another is the lab admin's.** It used to be any lab lead's
  of the chair group; now it is a lab admin's (a lab lead with the suite's `lab_admin` flag) and
  administrators', as for notebooks. MoClo now reads that flag from the suite.
- The help, About and Library sharing pages say who sees what: the chair group by default, the
  chair groups it shares with, and every lab for reference kits.

## [1.20.0] - 2026-11-06

### Changed
- **The library is each chair group's.** Inside Trellis Tools, a part, backbone or assembled plasmid
  belongs to the labs of whoever added it and is seen by their chair group (labs that work together, set
  by an administrator on the suite's dashboard). A lab in no chair group keeps its records to itself.
  Changing a record stays with its owner and administrators, as before. Lists, opening, compatibility,
  translation, downloads, maps, building a cassette and the CRISPR Designer's pickers all follow it.
  Outside the suite nothing changes: everyone sees everything.
- **Reference records are everyone's.** The built-in MoClo toolkit (contributor or owner `system`) always
  is; the bundled Plant MoClo kit (Addgene #1000000044) is marked reference once, when it is first found;
  an administrator marks or un-marks any part or backbone in the Admin page's new *Reference* column.

### Added
- **Chair groups share their library.** A new *Library sharing* tab (also *MoClo sharing* on the suite's
  dashboard) lets an administrator, or a lead of one of its labs, share a chair group's library with
  another chair group, which sees it read-only. Sharing is one way. `GET/POST/DELETE /api/library/sharing`
  and `PUT /api/library/reference`.
- Two tables in `moclo.db`, `library_reference` and `library_shares`, created on start. The Sequence
  Editor reads them for its MoClo card. Labs and chair groups are read from the suite's database
  (`SUITE_DATABASE_PATH`), never written; the suite mounts it from 2.36.0.

## [1.19.1] - 2026-11-05

### Changed
- The Plasmid Editor is now called the **Sequence Editor**. Every mention and link here follows the new
  name. Nothing else changes: the tool is at the same address, and records and links are untouched.

## [1.19.0] - 2026-10-31

### Added
- Every page's top bar now links to **all** the suite's tools, not a few: a row of them beside the tool's own
  name, the one you are on marked, names shown where there is room and icons alone when it is narrow. The list
  is the suite's own (`/tools.json`), so a tool added there appears here too; on its own, outside the suite,
  nothing is added.
- The bar is in two rows: the suite's on top — its tools, the dashboard, help, about and who is signed in —
  and this tool's own pages on the row under it, as the MoClo tool and Lab Stocks already read. A page with no
  pages of its own keeps a single row.

## [1.18.1] - 2026-10-31
- The pages no longer assume whose lab is running the suite: "the Gardiner Lab" and "the lab's own server"
  are now "your lab" and "your own server", so they read correctly wherever it is deployed.

### Fixed
- On the Cassettes page, a card cut off its **SVG** and delete buttons: a fourth export button (SnapGene) was
  added without widening the row, which does not wrap, and the card hides what overflows it. The buttons now
  wrap onto a second line, each keeping its whole label. The same row in a cassette's details is fixed too.

## [1.18.0] - 2026-10-30

### Added
- **About** and **Help** pages. *How to use the MoClo Library Tool* covers the levels, adding a part properly,
  annotating before upload, checking compatibility, planning an assembly, the reaction calculator, the CRISPR
  designer, saved constructs, and putting mistakes right. Both are linked from the top bar, and Help from the
  empty parts list.

## [1.17.0] - 2026-10-30

### Added
- A saved construct or plasmid on the dashboard links to what it is of: its title, and Open plasmid ↗ (or Open
  cassette ↗, for a transcription unit), open the plasmid or cassette itself in a tab of its own, not only its
  reactions. One whose plasmid has since been deleted says so. The cassettes page opens one given as
  ?view=<id>, as the plasmids page does.

### Changed
- Dates are written day-first, as in Europe: 30-10-2026, and 30-10-2026 16:40 on the 24-hour clock, for parts,
  cassettes, backbones, plasmids, saved items and accounts, instead of the browser's own (often American) way.
  Names made with a date in them (Cassette_2026-10-30) keep it as it was, so they sort.

## [1.16.0] - 2026-10-23

### Changed
- **Trellis Tools' look**: the header every module shares (Trellis Tools, then this module's icon and name,
  its tabs, the person and Log out), and the suite's palette - green for what you do, brown for structure,
  on warm paper-white - from static/trellis/trellis.css, copied in from the suite (design/sync.sh). Its info and feature
  boxes in MoClo's own moss olive; the protocol opens and closes on a quiet card.
- The protocol's Level 0, 1 and 2 diagrams in the suite's colours and font; part types coloured alike in
  the diagrams, the examples and the table; light text on its dark green table headers.
- Trellis Tools' small icons instead of emoji, on every page; its dashboard tabs name theirs ("glyph").
- The footer gives MoClo's real version (it said v0.1.0).

## [1.15.1] - 2026-10-23

### Changed
- The suite it runs in is called Trellis Tools, as its docs now say.

## [1.15.0] - 2026-10-23

### Added
- **Into the Lab Notebook.** In the suite, a part's window, a plasmid's and a cassette's have 📓 Add to
  notebook: the diagram or map, and what it shows (a part's type, level, overhangs, where it is kept
  and its features; a plasmid's backbone, method, enzyme and MoClo assembly strategy, with a column to
  tick off what was added; a cassette's parts in order, with their overhangs), go into a day's page
  of the Lab Notebook - today's, unless another day is chosen.
  NOTEBOOK_URL says where the notebook is; without it the button is not shown.

### Changed
- A plasmid's window shows its export options first, as one row of matching buttons (Download:
  GenBank, SnapGene, FASTA, Map PNG, Map SVG, then Add to notebook) instead of below the map and
  strategy, where the buttons wrapped unevenly.

## [1.14.1] - 2026-10-19

### Changed
- **Plasmid maps are drawn as the Plasmid Editor draws them**: the same feature arcs, colours and
  labels, and the unique cutters of the editor's default enzymes. A plasmid's window now shows its
  map (hover a feature or site to name it), and the map downloads as PNG (as before, with its
  cassettes) or SVG. New: `GET /api/plasmids/<id>/map.svg` (`?download=1` to save it).
- The v1.14.0 tag was made by mistake before the version number was raised; 1.14.1 is the
  same code with the right number.

## [1.13.1] - 2026-10-16

### Fixed
- **Copy buttons work over plain http.** Browsers allow the clipboard API only on secure pages
  (https, or localhost); elsewhere Copy (the admin page and the guide designer) now copies with the copy command instead, and says so
  when even that is blocked.

## [1.13.0] - 2026-10-14

### Added
- `SUITE_AUTH=proxy`: inside the Gardiner Lab tool suite, signing in to the suite
  signs in here, and signing out of it signs out here. The suite's proxy names the
  signed-in user in an `X-Suite-User` header; MoClo follows it on every request,
  and its Login and Logout pages send people to the suite's
  (`SUITE_LOGIN_URL`, `SUITE_LOGOUT_URL`). `POST /api/auth/login` is closed in
  this mode. Off unless set, so a standalone installation behaves as before. Only
  set it behind the suite's proxy, which strips the header from what browsers send.
- The suite's dashboard shows MoClo's tabs, listed in `/suite-manifest.json`:
  My parts, Saved constructs, and for administrators the library (parts,
  cassettes, backbones, plasmids). `?embed=1` shows a page without MoClo's own
  navigation, for those tabs. With `SUITE_AUTH=proxy`, the Dashboard and Admin
  links and pages go to the suite's dashboard (`SUITE_DASHBOARD_URL`), and
  accounts are managed only there: the Users admin section, `/api/admin/users`
  and changing your username or password under `/api/me/account` are closed.
- **SnapGene files.** Parts, backbones, cassettes and plasmids download as SnapGene
  `.dna` files as well as GenBank (a SnapGene button beside each GenBank one; the
  routes are the GenBank ones with `snapgene` in place of `genbank`). Uploading a
  part, a backbone, or files to re-parse also takes `.dna` files. SnapGene files
  are converted to and from GenBank at the edges, so the parsers and exporters are
  unchanged (`app/services/file_formats.py`, `app/services/snapgene.py`).

## [1.12.0] - 2026-10-12

### Added
- Settings for running inside the Gardiner Lab tool suite, all off unless set,
  so a standalone installation behaves exactly as before:
  - `SUITE_HOME_URL` shows a "Lab tools" link back to the suite's landing page.
  - `REGISTRATION_URL` sends the Register page and links to the suite's one
    registration page (which asks for the lab and its registration code), and
    closes `POST /api/auth/register`, so that page cannot be bypassed.
- `ADMIN_PASSWORD` sets the password of the `admin` account created on a new
  installation, instead of the published default `admin123`. A warning is logged
  at start-up while `admin` still has the default password.
- Release images are built for ARM servers as well as Intel, and the tests run
  before an image is published.

## [1.11.4] - 2026-09-30

### Changed
- Plasmid downloads are now available to any signed-in user who can see the
  plasmid. The GenBank, FASTA and circular-map exports (and the plasmid detail
  view) are no longer restricted to the plasmid's creator — matching the fact
  that the plasmid list is shared across the lab.

### Added
- Admin-managed plasmid sharing: admins can grant specific users edit access to
  a plasmid from the plasmid detail view (new "Manage Access" panel), backed by
  `GET/POST/DELETE /api/admin/plasmids/<id>/share`. The share list is stored on
  the plasmid metadata, so no database migration is required.
- Plasmid metadata editing: the owner, an admin, or a shared user can edit a
  plasmid's name and descriptive metadata (description, notes, reference,
  antibiotic, host strain, locations, sequenced, comments, contributor, donor
  organism, lab source) via `PUT /api/plasmids/<id>` and a new "Edit Metadata"
  form in the plasmid detail view. The sequence, owner, assembly provenance and
  the share list itself cannot be changed through this route.

## [1.11.3] - 2026-09-30

### Fixed
- CRISPR Designer: the Level 1 guide unit now assembles correctly into the
  Level 2 cassette. The Level 1 part that feeds Level 2 assembly previously
  stored the entire circular Level 1 plasmid as its sequence while declaring the
  canonical Level 2 position fusion overhangs. Because the plasmid's sequence
  ends were arbitrary backbone coordinates rather than those overhangs, Level 2
  chaining used the wrong 4 bp at the guide-unit junctions and produced a
  biologically invalid cassette. The Level 1 unit part now stores the fragment a
  BpiI digest actually releases — the transcription-unit body re-flanked with
  the position's Level 2 overhangs (`o5 + array_body[4:-4] + o3`) — so every
  Level 2 junction chains and the cassette/plasmid sequences are correct. The
  same fix is applied to the fallback path used when the Level 1 acceptor
  backbone is not uploaded.

## [1.11.2] - 2026-09-30

### Changed
- CRISPR Designer construct flow streamlined to need minimal input:
  - The Level 1 acceptor backbone is now auto-resolved from the acceptor chosen
    at the top of the page (the duplicate backbone picker was removed).
  - A construct always creates the full lineage — Level 0 guide-module parts,
    the Level 1 plasmid, the Level 2 cassette and (optionally) the Level 2
    plasmid — so every record can be traced back to its parts.
  - A single editable base name drives collision-safe unique names for every
    child record, with an optional per-record overrides section.
- Parts are now referred to by `name (plasmid_id)` in the construct layout,
  plasmid-assembly strategy and protocol, reading the plasmid id from the part
  metadata. Redundant ids (already in the name) and internal UUID record-link
  ids are suppressed.

### Added
- CRISPR Designer surfaces construct-creation problems in the UI: when a
  construct cannot be fully built, a prominent panel lists what failed and how
  to fix it (e.g. missing Level 2 acceptor, an unuploaded Level 1 acceptor
  backbone, two parts mapping to the same Level 2 position), and the response
  carries a `complete` flag separating problems from success messages.
- Restriction-site validation now reports BsmBI/Esp3I (`CGTCTC`) context so the
  user can judge relevance to their workflow: when a part is blocked for
  internal BsaI/BpiI sites, any BsmBI sites are noted as only relevant to
  BsmBI/Esp3I-based assembly (e.g. MoClo-YTK, Loop); and a part that is clean
  for traditional MoClo but carries BsmBI sites now uploads with a non-blocking
  notice instead of silently passing.

### Fixed
- MoClo dummy fillers for Level 2 positions 4–7 now carry their real kit plasmid
  ids (pICH54044, pICH54055, pICH54066, pICH54077) in both the seed manifest and
  the part metadata, matching positions 1–3 (pICH54011/54022/54033).

## [1.11.1] - 2026-10-01

### Fixed
- MoClo filler parts (dummy units and end-linkers) are now seeded on the normal
  application startup path. They were only seeded inside
  `initialize_with_seed_data` (used when a seed file is present), so a standard
  deployment never created them — which left the CRISPR Designer Level 2 build
  unable to auto-fill internal positions or close the array. `create_app` now
  calls `_ensure_moclo_fillers()` alongside the default-admin and demo-backbone
  seeding (idempotent).

## [1.11.0] - 2026-10-01

### Added
- CRISPR Designer (renamed from "Guide Designer"; now at `/crispr-designer`,
  with `/guide-designer` redirecting for old bookmarks) expanded into a full
  Level 2 construct builder:
  - Pick the Cas nuclease and selectable-marker Level 1 units from the library,
    plus optional extra units; the designer maps each to its Level 2 position,
    auto-fills internal gaps with dummy units and closes the array with the
    matching end-linker, then assembles the Level 2 plasmid into a chosen
    acceptor (e.g. pAGM4673).
  - Assemble the Level 1 guide plasmid into a selected Level 1 acceptor backbone,
    producing a real Level 1 plasmid and a `<name>_L1` unit used for Level 2.
  - Base-exact Level 1 construct: the promoter module, tRNA-sgRNA guide
    module(s) and end-linker are spliced on their real BsaI fusion overhangs, so
    the U6/U3 promoter and poly-T terminator are carried through as real GenBank
    features (from the parts that contain them) at true coordinates.
  - Hairpin melting temperature in the oligo readout, and a safety screen that
    flags any BsaI/BpiI site introduced by a guide or an oligo junction.
- Bundled MoClo filler parts (dummy units and end-linkers) seeded on startup
  (`app/data/moclo_fillers/`), role-tagged so the assembler and designer select
  them automatically.
- Detailed MoClo assembly strategy on every plasmid detail (promoter + all
  Level 0 parts with sizes, types and overhangs), with per-level (L0/L1/L2)
  "Calculate reaction" buttons and a "Send to reaction calculator" hand-off that
  pre-fills the protocol-page calculator using total plasmid sizes.
- Save constructs and plasmids to a new dashboard "Saved" tab (reaction mixes
  re-openable in the calculator), including a "View protocol" button that
  regenerates the full CRISPR Designer protocol read-only.
- Uploaded MoClo Level 1 acceptor vectors (Weber et al. 2011; Addgene MoClo
  Toolkit kit #1000000044) with full metadata (position, orientation,
  Carbenicillin/Ampicillin resistance), and referenced the Weber et al. 2011
  paper on the designer page.

### Fixed
- Reaction-mix fragment sizes now use the total plasmid size of each part (not
  the insert length), matching the fmol/ng calculation.
- Plasmid GenBank export: features are stored as GenBank-readable annotations
  rather than appended to the description; machine-readable provenance blocks are
  stripped from the exported `/comment`.
- Guide-designer plasmids now carry the full promoter + Level 0 part breakdown in
  their assembly information, like a manually assembled plasmid.

## [1.10.2] - 2026-10-01

### Added
- Insert-direction arrow on each part in the cassette assembly preview
  (▶ forward / ◀ reverse) so the orientation of each cassette in the final
  construct is visible at a glance.

### Fixed
- Assembly preview no longer labels a reverse-oriented part's junction as
  "incompatible". Junction compatibility is now judged orientation-aware: using
  the resolved chain orientations when the whole assembly resolves, and a
  pairwise either-orientation check otherwise (instead of forcing every part to
  forward, which falsely flagged valid reverse junctions).

## [1.10.1] - 2026-10-01

### Fixed
- Cassette assembly part picker now shows reverse-orientation partners. When the
  first selected part is a reverse-oriented cassette (e.g. a Position 1 reverse
  acceptor like pICH47802), the picker previously froze the anchor in forward
  orientation and only offered forward-matching parts, hiding valid partners.
  The picker now re-resolves the whole chain (allowing the anchor to flip), so
  compatible reverse-oriented parts are correctly offered and marked.

## [1.10.0] - 2026-09-30

### Added
- CRISPR Guide Designer page (`/guide-designer`). Enter one or more 20 bp guide
  sequences and auto-generate a full Golden Gate cloning strategy for the
  polycistronic tRNA-sgRNA system of the Hahn et al. (2020) plant genome-editing
  MoClo toolkit:
  - Level -1 oligos to order, each guide flanked by the toolkit fusion overhangs
    (TGCA / AAAC) and a BpiI site with an independent, hairpin-optimised 3 bp
    binding pad per end (hairpin free energy via `seqfold`).
  - Position-specific Level 0 acceptor modules, Pol III promoter, endlinker, and
    the Level 1 (into pICH47742 by default) and Level 2 assembly steps.
- "Generate Level 0 cassette part(s)" action that assembles the full Level 0
  module (the real toolkit acceptor vector with the guide spliced into the lacZ
  site) and saves each as a Part (level 0, unit gRNA). The part stores the
  complete assembled module sequence plus the MoClo cloning strategy and oligo
  annealing protocol (heat block to 100 C, then cool to room temperature).
- Bundled the toolkit Level 0 vector GenBank sequences (`app/data/toolkit_gb/`)
  so module assembly works offline. These files are from Hahn et al. 2020
  (Figshare, CC BY 4.0); attribution retained in `ATTRIBUTION.md`.
- `seqfold` dependency for nucleic-acid secondary-structure (hairpin) analysis.

### Changed
- Admin dashboard: the automatic-updates panel now states that Watchtower checks
  weekly (previously said hourly), matching the actual `--interval 604800`
  configuration.

## [1.9.0] - 2026-09-30

### Added
- Orientation-aware assembly. Level 1 transcription units cloned into a
  reverse-orientation position acceptor (for example pICH47802, "Position 1
  reverse") are now recognised as compatible and are reverse-complemented into
  the assembled construct. Compatibility is checked in both orientations, the
  first part is treated as a free anchor (either orientation), and each part's
  chosen orientation is recorded in the cassette's part metadata
  (`orientation`, plus the presented and stored overhangs).
- `overhang_source` field in the part upload response, indicating whether the
  4bp overhangs came from the GenBank `/overhang_*` qualifiers or were computed
  from restriction sites.

### Changed
- Part GenBank upload now prefers the `/overhang_5prime` and `/overhang_3prime`
  qualifiers as the authoritative overhangs, even when Type IIS sites are
  present. The previous site-based computation used only the first forward and
  first reverse site, so a construct with an internal recognition site (common
  in Level 1 cassettes) could get the wrong 4bp overhangs that never matched a
  neighbouring part. When several features carry overhang qualifiers, the
  whole-part feature (largest span) is used.
- `Part.find_compatible_before` / `find_compatible_after` now also match
  reverse-complement overhangs so reverse-orientation partners are found.

### Fixed
- Level 1 cassettes with an internal BpiI site (e.g. a gRNA construct) no longer
  get mis-read overhangs on upload, so they chain correctly into a Level 2
  assembly.

## [1.8.0] - 2026-09-02

### Added
- `ExpressionCassette` part type for Level 1 files. Bulk upload offers only
  "Expression cassette" or "Non-coding other" for a Level 1 or Level 2 row.
- Per-file part-type selector in bulk upload, pre-filled from the filename, with
  "All types" batch buttons.
- Coding-sequence check and translation for `Coding` and `ExpressionCassette`
  parts: `GET /api/parts/<id>/translation`, a Translation section in the part
  detail view, and a `coding_warning` in upload and edit responses.
- Level 1 and Level 2 constructs track which parts are coding: `coding_parts`
  per cassette, `has_coding` / `coding_parts` per transcription unit, and a
  `coding_units` summary. Cassette and plasmid detail views report them.
- Easy in-place updates: `docker-compose.watchtower.yml` for automatic updates,
  and an Admin dashboard panel with copy-paste commands for a one-shot host
  update or enabling Watchtower. `make update-auto`.

### Changed
- Introns are now recognised from a part's stored GenBank features, not only the
  `INTRON_ANNOTATIONS` comment, so a CDS with annotated introns splices and
  translates (verified on a 13-intron dCas9 part).
- Changing a part's type recomputes its translation and refreshes every cassette
  that uses it.

### Fixed
- `GET /api/cassettes/<id>/translation` returned 500 from a doubled auth decorator.
- Bulk backbone uploads use the existing `/api/backbones` endpoint and surface its
  `message` field in the results log.

## [1.7.0] - 2026-09-02

### Added
- Real Addgene Plant MoClo demo data (kit #1000000044) and a pre-assembled
  multigene Level 2 example built from three chained transcription units.
- `restriction_sites.compute_slot_overhangs` / `build_moclo_acceptor`: faithful
  Type IIS digest of an acceptor into per-slot excision window and fusion overhangs.
- Bulk upload: per-file category selector (Backbone / Level 0 / Level 1 / Level 2),
  pre-filled from an `L0` / `L1` / `L2` token in the filename.
- Backbone is now an upload category on the upload page; a bulk file with no level
  token is registered as an acceptor vector.
- `scripts/update.sh`: backup, health gate and automatic rollback on failed update.
- `tests/test_plasmid_assembly.py`.

### Changed
- Golden Gate at the cassette-to-backbone step is now biologically faithful: each
  4 bp scar is kept once and no Type IIS recognition site is left in the product.
- Part and cassette GenBank exports are wrapped in their Type IIS sites so an
  exported `.gb` re-imports as a genuine MoClo unit; the parser also falls back to
  `/overhang_*` and `/moclo_level` qualifiers when no sites are present.
- Bulk upload sends a per-file MoClo level, and renames each part file with the
  matching `_L0` / `_L1` / `_L2` token before parsing.
- Internal restriction-site check on upload is level-aware (skipped for Level 1+).

### Security
- `docker-compose.prod.yml` requires `SECRET_KEY`; the app refuses to start in
  production with the default key.

## [0.1.0] - 2024-01-XX

### Added
- Initial project structure and dependencies
- Docker configuration (Dockerfile, docker-compose.yml)
- Python project structure with Flask web framework
- Virtual environment setup scripts (setup.sh, setup.bat)
- Directory structure:
  - `/app` - Main application code
  - `/app/models` - Data models
  - `/app/api` - REST API endpoints
  - `/app/services` - Business logic services
  - `/app/static` - Static files (CSS, JS, images)
  - `/app/templates` - HTML templates
  - `/tests` - Test suite
- Dependencies:
  - Flask 3.0.0 - Web framework
  - Flask-CORS 4.0.0 - CORS support
  - bcrypt 4.1.2 - Password hashing
  - pytest 7.4.3 - Testing framework
  - pytest-cov 4.1.0 - Test coverage
  - hypothesis 6.92.2 - Property-based testing
  - Pillow 10.4.0 - Image processing
  - cairosvg 2.7.1 - SVG rendering
  - python-dotenv 1.0.0 - Environment variables
- Basic Flask application with health check endpoint
- Test configuration with pytest
- Basic unit tests for application setup
- Documentation:
  - README.md - Project overview
  - QUICKSTART.md - Quick start guide
  - CHANGELOG.md - This file
  - .env.example - Environment variables template
- Git configuration (.gitignore)

### Requirements Addressed
- 7.1: Docker containerization
- 7.2: HTTP port exposure for web access
- 7.6: All necessary dependencies included

## [Unreleased]

### Planned
- Database schema and models (Task 2)
- Core business logic services (Task 3)
- Authentication and authorization (Task 5)
- Visualization service (Task 6)
- Export service (Task 7)
- REST API endpoints (Task 9)
- Web interface (Task 10)
- Integration testing (Task 12)
