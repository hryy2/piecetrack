# PieceTrack

Reads handwritten piece-rate production records from a photograph and turns them into a payroll settlement, with a human checking the parts the model is unsure about.

The character recognition model is trained on handwriting I collected and labelled myself. On writers
the model had never seen it reads **92.5%** of Chinese characters and **86.7%** of Latin letters.

Reading whole pages is the harder half. End to end — photograph in, wages out — on five pages written
by people the model had never seen: **85.1% of cells correct, 5 of 5 pages row-aligned**, and 19% of
cells cleared for auto-approval with no error among them. The rest are flagged for a person to check.

On pages written the way the ledger is really kept — crossings-out, cramped rows, corrections — it
reads 69.1%, and **no confidence threshold is error-free there**. A page total is wrong until someone
has worked the review queue. What the system is good at is saying which fields to look at.

---

**If you only read one section:** [A fallback hides the thing it protects you
from](#a-fallback-hides-the-thing-it-protects-you-from) — three faults that ran for months without
raising an error, and what they had in common.

| | |
| --- | --- |
| How the data was collected and checked | [Collecting the data](#collecting-the-data) · [Checking it before training](#checking-the-data-before-training-it) |
| What the model scores and why that is the wrong number | [Evaluation](#evaluation) · [From accuracy to a product decision](#from-accuracy-to-a-product-decision) |
| Reading a real page | [Constrained input as an error-correcting code](#constrained-input-as-an-error-correcting-code) · [Which ledger is this?](#which-ledger-is-this-read-the-heading-dont-guess-the-contents) |
| What it refuses to do, and why | [Refusing to guess](#refusing-to-guess) · [Nothing that affects pay happens silently](#nothing-that-affects-pay-happens-silently) |
| What went wrong | [Six bugs, one shape](#six-bugs-one-shape) · [Constraints can manufacture certainty](#constraints-can-manufacture-certainty) · [Things that did not work](#things-that-did-not-work) |
| Where it stands | [Current status](#current-status) · [Running it](#running-it) |

---

## The problem

A relative runs a small sewing workshop. Every worker keeps a notebook and writes down what they made:

```
7.29号  黑色54套 + 咖色54套 + 灰色30套
7.30号  防潮垫 (80×190) 51个
8.01号  狗罩 26个+26个+16个
```

*(Illustrative lines in the workshop's own shorthand, not copied from a real notebook.)*

At the end of the month the owner reads every notebook, adds it up by hand, and copies the totals into his own ledger. It takes a long time and it is easy to get wrong — and a mistake here is somebody's wages.

### Why a general OCR does not solve it

Reading the characters is the easy part. Knowing what they mean is not:

| What is written | What it means | What a general OCR returns |
| --- | --- | --- |
| `(80×190) 51个` | **51** items, sized 80cm × 190cm. The `×` is a dimension, not multiplication | a row of numbers |
| `26个+26个+16个` | **68** items. Here the `+` really is addition | three separate numbers |
| `黑色54套 + 咖色54套` | **two** records, priced separately | one line of text |
| `毛垫` + `方` vs `毛垫` + `条` | two different rates — **the rate is the item and the second key together**, and for this product the second key is the unit, not a size | no pricing at all |

Both symbols appear in the same notebook, on the same page, meaning different things. That logic has to be written down as rules; no amount of recognition accuracy supplies it.

---

## Collecting the data

There is no public dataset of this handwriting, so I made one: **6,174 labelled character samples from 19 writers**.

The samples were written into a printed A4 template where **every cell carries a small grey label telling the writer which character to write**. Because the template fixes what belongs in each cell, locating the cell is enough to know the label — **nothing was annotated by hand afterwards**. Collecting the same volume as free handwriting would have meant tens of hours of labelling.

| | |
| --- | --- |
| Samples | 6,174 |
| Classes | 88 collected — 24 Chinese characters, 2 symbols (`×` `+`), 10 digits, 52 Latin letters. The two shipping models cover 41 and 52 of them; see [Evaluation](#evaluation) |
| Writers | 19 (16 wrote the Chinese page, 11 the English page) |
| Per Chinese character | 82 samples |
| Per Latin letter | 61–62 samples |
| Photographs | 125, taken on phone cameras under ordinary room lighting |

Writers were asked to use their normal hand, not to write neatly. Pens range from hard pencil to thick marker; one sheet changes pen halfway through. That unevenness is the point.

![Every sample of every Chinese character, one row per class](qa/qa_chinese.jpg)

### Two ways of finding the cells

Half the sheets came back printed from an earlier version of the template, so there are two extraction paths:

**`warp_cells.py` — sheets with corner markers.** Four black squares printed at the corners give four
points whose position on the page is known in advance. Four matching pairs are exactly what is needed
to compute the transform that flattens the photograph back into the original rectangle, taking out
camera angle and distance together. After that the cell coordinates are not inferred from the image at
all: `build_model.js` renders the template in a headless browser and reads each cell's geometry from
the page itself, so the grid is exact.

**`grid_cells.py` — sheets without them.** Morphological opening keeps only strokes that run a long way
horizontally or vertically, which discards the handwriting and leaves the printed rules. The grid is
then found by counting ink along each axis: a row of cells has vertical rules running its full height,
so the count of ink pixels along the y axis is high across a row and drops between rows, and the peaks
mark the rows. Horizontal rules do the same for columns. Rows are measured inside the first two columns
only — a row of two cells has a fifth of the ink of a row of ten, and disappears under any threshold
that suits the others.

All 125 photographs were extracted successfully.

---

## Checking the data before training it

Automatic cell extraction fails quietly. It does not raise an error — it hands you a crop labelled with the wrong character, and the model dutifully learns the wrong thing.

Two tools run over every new batch:

- **`contact_sheet.py`** lays every sample of a class in one row. A whole sheet shifted out of alignment is obvious at a glance.
- **`outliers.py`** scores each crop by its distance from its class's median image. A crop holding the wrong character ranks far above the rest.

They caught four real faults:

1. **An entire sheet labelled two cells to the left.** The column rebuilder assumed the first column it detected was column 0; on one photograph the leftmost two columns went undetected and the whole lattice slid over. Cells labelled 个 held 张, cells labelled 灰 held 绿. Nothing errored. Fixed by anchoring the grid on the measured extent of the printed rules instead of counting from the first column found.
2. **Characters clipped on page 2.** The crop margin was taken as a fraction of cell *height*; page 2 uses shorter cells, so a tenth of their height removed every descender. Now taken from cell width, which is near enough equal on both pages.
3. **A writer who lost their place.** Highest outlier at z = 5.2: a cell labelled `i` holding a correction written over a mistake, and the cell before it holding two letters. Both excluded, with the reason recorded in `exclude.txt`.
4. **Corner markers missed on five photographs.** Under certain lighting the threshold filled whole printed cells, and a cell is twice the size of a marker, so the size filter calibrated itself on cells and discarded the real markers. Separated by what is *inside* them — ink versus paper — measured against each sheet's own paper brightness.

Three of the four were heuristics tuned on one batch that broke on the next. Every new batch now re-runs the checks, and every change to the detection logic re-runs the old batch as a regression test.

---

## Evaluation

**The train/test split holds out whole writers.** Two cells of the same character on the same sheet are nearly the same image; a random split puts one in training and the other in test, and reports an accuracy that measures only whether the model memorised this handwriting. What the system actually has to do is read a worker it has never seen.

| | Train | Validation | Test |
| --- | --- | --- | --- |
| Chinese (36 classes) | 11 writers / 2,016 | 2 writers / 432 | **3 writers / 504** |
| Latin (52 classes) | 8 writers / 2,286 | 1 writer / 416 | **2 writers / 520** |

Test writers were chosen to span both template versions and both collection rounds, so the score is not flattered by all of them happening to be the same batch of paper.

| Model | Validation | Test (unseen writers) |
| --- | --- | --- |
| Chinese, 36 classes | 99.8% | **93.1%** |
| Chinese, 41 classes *(shipping)* | 99.5% | **92.5%** |
| Latin, 52 classes | 93.3% | **86.7%** |
| Latin, case-insensitive | — | **88.8%** |

The five extra Chinese classes are products the original template never collected. Putting four to ten
samples of each into the model cost 2.8 points across every other class — too few samples to hold a
class up, and enough to disturb what the rest share. Printing one more collection sheet and gathering
48 samples each recovered almost all of it. **Those five classes have samples from a single writer, so
their behaviour on an unfamiliar hand is unmeasured** — stated here because the headline number does
not show it.

The gap between 99.8% and 93.1% is the cost of meeting a new hand. Both sets are unseen data; the only difference is that the test set contains unseen *people*. A random split would have reported the first number.

Per-writer, Chinese: 91.7% / 95.8% / 92.4%. Reported separately because a single average hides the case this system fails in — one worker the model cannot read, whose pay is then wrong every month.

### Augmentation: the setting that looked obviously right was wrong

| Augmentation | seed 0 | seed 1 | seed 2 | mean |
| --- | --- | --- | --- | --- |
| Strong | 87.1% | 88.1% | 87.5% | **87.6%** |
| None | 90.9% | 92.5% | 92.9% | **92.1%** |
| Mild | 93.1% | — | — | **93.1%** (one seed) |

My first augmentation settings cost 4.5 points. Three seeds each way, and the two ranges do not
overlap — the worst run without augmentation beat the best run with it.

The diagnosis came from measuring the data rather than tuning. Upper-case letters in this collection
are only **1.4%** taller than lower-case, and the augmentation was resizing images by up to **±15%**.
It was scrambling the size of a letter ten times harder than size actually varies between cases — so
the one cue separating `C` from `c` was being destroyed on purpose. Thickening strokes with a 5×5
kernel on a 64×64 image does the same to thin pen strokes. Dialled back inside the range a different
hand would actually produce, augmentation helps again.

On the Latin task the same change was worth 9.2 points (77.5% → 86.7%).

### From accuracy to a product decision

Per-character accuracy is the wrong number to ship on. A record is six or so characters and every one
must be right, so the rate that matters is 0.931⁶ ≈ **65% of records fully correct**. So the question
is not how often the model is right, but **whether it knows when it is not**.

Measured on the 504 held-out characters — **cut from the printed collection template, not from
ledger pages**. Keep that in mind: the next section is about what happened when the same thresholds
met real paper.

| Confidence threshold | Characters passed without review | Accuracy of those | Errors let through |
| --- | --- | --- | --- |
| none | 100% | 93.1% | 35 |
| 0.70 | 68.3% | 99.4% | 2 |
| **0.80** | **56.2%** | **99.7%** | **1** |
| 0.90 | 36.9% | 100.0% | 0 |

At 0.80 the amount of checking a person has to do halves, and roughly one error in 290 gets past. The
zero above 0.90 is zero out of 168 characters — **too few to claim there are no errors**, only enough
to say they are rare. It is written here as 168 rather than 100% for that reason.

This settles the interface: not *which rows can be skipped* — requiring all six characters of a row to clear 0.80 would still send 97% of rows to a person — but **which characters within each row need a second look**. The reviewer sees the whole row with two or three characters highlighted.

**That threshold did not survive contact with real pages, and the reason was a bug in the confidence
itself.** An empty cell was reported with `confidence = 1.0` — including when the cell *had* writing
that the filters had dropped. On real pages this inverted the curve: cells above 0.999 confidence were
**100% wrong**. Two fixes — ink present but unreadable now scores 0.0, and confidence is scaled by how
much of a cell's ink the characters found actually cover — changed no prediction and made the ranking
honest again:

| Threshold | Cells passed | Accuracy of those |
| --- | --- | --- |
| 0.5 | 77% | 91.7% |
| 0.8 | 38% | 98.1% |
| **0.9** | **19%** | **100%** |

A confidence number that is never wrong about being confident is worth more than a higher average. The
number measured on clean template cells was not transferable; it had to be re-measured where the system
actually runs.

**And it has to be re-measured again on messier paper, where it is worse.** On pages written the way
the ledger is really kept, 0.9 passes 28% of cells at 92.0% — **no threshold reaches zero errors
there**. A handful of wrong readings still come back at full confidence. So the slider in the interface
chooses how much checking a person does; it does not promise that what passes is right.

---

## Reading whole pages

The section above measures isolated cells cut from a printed grid. A real ledger page has hand-drawn
rules, uneven spacing, crossings-out, and characters that touch the lines. This was listed as the
largest unknown in the project. It is now the part that works.

### Constrained input as an error-correcting code

A ledger contains no free text. A product is one of five; a dog cover's size is one of S/M/L/X; a price
is one of a dozen values on the workshop's rate card. So the model is never asked *what character is
this* — it is asked *which of these legal values is this*.

**The rate card is the single source of truth.** `e2e/rates.csv` — editable in Excel by the workshop —
generates every vocabulary: products, sizes, units, prices. Hand-typing a vocabulary went wrong three
times here. Once, a product whose characters were missing from the allowed character set could never be
read at all, and nothing reported it. There are now two startup checks: one asks whether the vocabulary
covers what the ledgers actually contain, the other whether the model has every character the
vocabulary needs.

**The size vocabulary is chosen by the product read on the same row.** A dog cover has letter sizes; a
mat has dimensions. Offering `["S","M","L","X"]` on every row meant `110×190` was snapped to `S` — not
because the model could not read it, but because **the only options offered could not possibly be
right**. Choosing the vocabulary per product took that column from 40% to 74%.

**Anything the table can supply is not worth recognising.** A decimal point is about ten pixels tall and
is removed as noise; loosening the filter lets every fragment of a subtracted table rule back in. But
given the rate card the digit strings `03 / 04 / 045 / 05 / 06 / 11 / 15 / 2 / 3 / 4 / 6` are mutually
distinct, so the dot carries no information and is restored by lookup. An assertion at startup fails
loudly if two prices ever collide once the dot is dropped.

Vocabularies are kept *narrow*, not *complete*. One unit was on the rate card but appeared not once in
24 pages of ledger; removing it gained **20 correct cells**, because every extra candidate is one more
thing a wrong reading can be attracted to.

Narrow is not the same as short, though, and the rate card is not only a price list. Asked whether a
product the workshop had stopped making could come off the card, I measured it: removing that one line
**cost 0.8 points**. Its price was a number that appears on old ledger pages, and deleting the line
deleted that number from the price vocabulary, so those cells could no longer be read. Dropping a
product from the *recognition* costs nothing and happens automatically; dropping its row from the rate
card is a different action with a different price.

The ledger also exists in English, and that path runs through the same vocabulary. The product codes
(`MAT`, `SNOW`, `DOG`) come from a column of the rate card rather than being written into the code,
and an English code is translated back to the Chinese product **at the point it is read** — everything
downstream, pricing included, only ever sees one language. Which language a page is in is decided by
reading a few product cells both ways and counting how many land on a real product; the two
recognisers' confidence scores are not comparable to each other, so counting is the only honest
comparison available.

### Refusing to guess

A size that appears on the ledger but is absent from the rate card is marked `seen`: it goes **into the
vocabulary**, so it is read correctly, but **not into the price table**, so no wage is computed and the
row goes to a person.

This matters more than it sounds. `110×190` and `110×200` differ by two characters. Without an explicit
entry the nearest-match step rewrites one as the other silently — and **changing a size silently
changes somebody's pay**.

The same principle runs through the rest:

- **The price written on the page never computes a wage.** It only cross-checks the rate card. Writing
  the price down is redundant, and the redundancy is the point: the first run against the real rate card
  flagged **21 rows** where page and card disagree. Whether those are an old price or a copying mistake
  is a question for the workshop, not something to resolve by picking one.
- A product whose characters the model lacks is dropped from the candidate list automatically.
- A date is left blank rather than invented when the month reads as `96`.
- The layout detector refuses rather than guesses, and says *which* kind of doubt it has — see below.

### Which ledger is this? Read the heading, don't guess the contents

The ledger comes in three layouts: a product sheet, the same sheet without the price column, and a
colour sheet where the product is written on the notebook's cover rather than in every row.

My first detector parsed the page once per layout and kept whichever parse read most like a ledger.
It worked, but it was answering a question it could not answer: when a parse reads badly, that might
mean the layout is wrong, or it might mean the handwriting is hard. On 24 template pages it decided 17
and asked about 7 — and **it accepted two pages from the old free-form notebooks as though they were
this format**, which is the worst outcome available: a page it cannot read, read anyway, producing a
table of plausible numbers.

The layout is written on the paper. The heading row says `MONTH DAY ITEM SIZE QTY PRICE`. Reading that
is handwriting recognition, not template matching — the workshop rules the sheets and copies the
headings by hand — but it is eight known words, and the Latin model was trained on handwriting.

Two details matter:

- **Compare the whole row at once, not cell by cell.** Asking "which word is this cell?" lets one badly
  read cell sink the page: `COLOR` came back as `EOR`, three edits from any word, and the nearest-match
  step correctly refused to fix it. Scored as a row against each layout's headings, no single cell has
  to be read correctly.
- **Divide by the longer of the two strings**, not by the heading's length. Capping it there makes
  extra letters free, so merging two columns into one costs nothing and a five-column reading of a
  six-column page wins.

And it reports two different kinds of doubt, because they have different answers:

| Match | Verdict | What the person is asked |
| --- | --- | --- |
| ≥ 0.40 | this layout | — |
| 0.18 – 0.40 | can't tell which ledger | "Which of these is it?" — a question they can answer |
| < 0.18 | not one of these sheets at all | "Copy it onto a template page first" |

Before, both cases got the same question. Someone holding an old free-form notebook was asked whether
it had five columns or six — a question with no right answer, where answering it anyway produced
nonsense.

On nine pages it is **right on eight, wrong on none, and asks about one**. On 21 pages from the old
notebooks it accepts **none**: the highest any of them scores is 0.208, against a 0.40 bar. Thirteen of
those were held back and only run after the thresholds were fixed, so they are not what the thresholds
were fitted to.

The remaining page is a reminder of what this does not fix: it is photographed at an angle, and its
left-hand rule slants 110px from top to bottom, so no single x describes it. Correcting perspective was
tried, measured, and reverted — it rescued that page and cost another one two rows, and losing two rows
quietly is worse than refusing a page loudly.

### Knowing when the photograph is too bad to read

Degrading the test photographs deliberately separates what matters from what does not:

| Harmless | Fatal |
| --- | --- |
| Rotation 20° → 74.0% | Blur σ1.5 → 61%, σ3 → 32% |
| JPEG quality 6 → 66.9% | Resolution ×0.33 → 52% |
| Shadow across the page → 71.4% | Underexposure ×0.35 → 39% |

So the instruction to a worker is *hold still and find some light*, *not* *line it up straight* — which
is what I would have guessed. All three fatal cases are measurable **before** recognition runs:
Laplacian variance for focus, 85th-percentile grey for exposure. The gate passes nothing that would
score below 65%, and every photograph it accepts scores at least 66.9%. It rejects a few usable
photographs on purpose: asking for a retake costs less than getting someone's wages wrong.

### Six bugs, one shape

Fixing these took the unseen-writer score from 36.5% to 79.5% in a day, with no change to the model.
**Every one was a parameter or a coordinate tuned against my own test pages**, which happened not to
break on my handwriting:

- A minimum-height filter written as a fraction of **row height**. Row height is writing plus
  whitespace, and how much whitespace is personal. On pages written small and sparse the threshold came
  out taller than most of the digits, and whole columns were discarded as noise.
- A crop window sized correctly but centred on the character, so it swallowed **the digit next door**.
  Training crops of "54" were labelled `5` and `4` — two copies of the same two-digit image with
  conflicting labels. Three rounds of fine-tuning failed against this before I looked at what the model
  was actually being shown.
- Table rules found with a full-width morphological kernel. **Photographed paper curves**: all 15 rules
  were on the page, but the top and bottom ones bowed by 20–30px, so only the five flat middle ones were
  detected — and the rest stayed behind masquerading as text. Found in eight segments and chained, they
  all appear.

The rule that came out of it: **any parameter written as a ratio deserves the question "does this
denominator vary between people?"**

I then made the same mistake twice more, in places I had not thought to look.

The curved-paper lesson was learned about *horizontal* rules only. The vertical ones curve just as
much — measured at 14–28px of sideways drift down a page, the same order as the 20–30px that had
broken the horizontal ones. Two separate pieces of code were still sweeping the full height in one
straight line. One of them was failing to find the rules at all, and falling back to splitting columns
at the widest gaps: **46% of template pages were taking that fallback, on paper with the rules clearly
drawn.** The other was failing to subtract them, which is worse than it sounds — an unsubtracted rule
does not stay a rule, it becomes a tall thin "character", and 48 of them on one page dragged the
page's median character height from 34px down to 28px. That median is what decides which ink counts as
writing, so rows, columns and characters all shifted together, and nothing reported anything.

Worse, that kernel was scaled by the height of the table — so the denser the ledger, the taller the
table, the longer the kernel. **The scaling ran in the wrong direction**: denser pages drift more, and
were getting a blunter tool. It is now scaled by the height of the writing on that page.

And the photo-quality gate turned out to be measuring the upload rather than the image the pipeline
reads. Laplacian variance moves with resolution: the same page scores 43.4 at 4000×3000 and 206.3 at
1600×1200, and the threshold had been calibrated at the smaller size. The gate was asking how many
megapixels the phone had. It now scales the image first, so a photograph is judged the way the
calibration judged one.

### A fallback hides the thing it protects you from

The three faults above have the same shape, and it is not the one I expected. Each was a place where,
faced with something uncertain, I had added a fallback or a threshold instead of finding the signal
that was actually on the paper. The fallback keeps the system running — and that is exactly why none
of them reported anything. Half the pages silently took the gap-splitting path; the table's width was
silently cut short by a missed rule; rules stayed in the image and were silently counted as writing.
Three faults, no errors raised, for months.

It is a tempting way to work because a threshold always produces a number and always looks like
progress. What it often means is that I had not worked out what to look at. The rules were drawn on
the paper the whole time; the column headings were printed on the page the whole time; the table's
edges were measurable from the horizontal rules the whole time.

I do not think the conclusion is "never add a fallback" — several here are load-bearing, and one I
tried to tighten cost a page a row and had to go back. It is that a fallback should be **visible**
when it fires, so "it still works" and "it works the way I think" stay distinguishable.

### Nothing that affects pay happens silently

A crossed-out row means the work was cancelled and is not paid. Detecting the crossing-out is a
hand-drawn line found among handwriting, so it will sometimes be wrong — and the original code
treated a detected crossing-out as settled and skipped review entirely. A false positive there is
somebody who did the work and quietly got less money, with nothing on screen to notice.

Voided rows now always go to a person. The cost of a false positive drops from a wrong wage to one
more row to glance at. The same reasoning put dates into review: a date is the field that decides
which pay period a row belongs to, so a month misread by one digit moves the work into a period where
nobody is looking for it. On three pages that change caught 22 wrong dates and missed none, at the
cost of five correct dates flagged.

A related one: a blank cell means "same as the row above", and filling it in used to copy the value
and leave the blank cell's confidence behind — and a blank reads as *certain*, because the model is
sure there is nothing there. So one uncertain date was copied down three rows and arrived as certainty.
A carried value is now no more confident than the cell it came from.

### Constraints can manufacture certainty

Months only run to 1–12, and the recogniser did not know that: a page with `11` in every row came back
with `19`, `17`, `61`, `5`. Restricting the allowed digits by position — a two-digit month starts with
`1` — took the errors on one page from seven to three.

But the probabilities are renormalised *after* the restriction. If the first digit is only allowed to
be `1`, it comes back at confidence 1.0 whatever is written on the paper. An invalid month like `96`
used to be caught by the date assembler and sent to a person; constrained, it becomes `10` — valid,
confident, and wrong. **The constraint replaced a visible failure with a convincing error.**

The fix is to read the cell a second time without the restriction. If the model's own first choice is
not a possible value, that disagreement is itself the evidence, and the confidence is capped low. Those
cells now go to review rather than passing as certain.

### Things that did not work

Reported because they cost real time and the negative results are the useful part.

**Synthetic data from handwriting fonts made the model worse.** Font-pretraining then fine-tuning on
real data scored 71.5% / 70.1% over two seeds, against 75.0% / 75.7% for real data alone. Fonts are
*designed to be well-formed*; a ledger is scrawled. And one font gives one glyph per character — style
variety, not writer variety.

**Fine-tuning on a single writer's handwriting did not transfer.** Three attempts, 66.1% against 79.5%
for the un-tuned model. Adding *classes the model had never seen* is a different matter and does work —
five characters collected on a supplementary sheet took the product column from 21/35 to 32/35.

**Whole-word decoding was worse, three times.** Forcing a cell into *k* pieces for each candidate word
of length *k* is the right idea: the piece count comes from the vocabulary instead of being guessed from
connected components. But a geometric mean is unfair to short words — "咖色" always loses to "咖" — and
splitting at ink valleys near even divisions produced 29px and 125px pieces for a three-character word.

**Four public Chinese handwriting datasets were unusable.** Three on licence grounds — non-commercial,
or no licence stated at all, and a workshop computing real wages is commercial use. The one properly
licensed contains digits only.

### Evaluation discipline

- **Writer-held-out everywhere**, including supplementary collection sheets, which inherit the writer ID
  of whoever wrote them and are checked against the split before use. Labelling them as a new writer
  would have leaked silently the next time the split changed, and leakage only ever makes a score look
  better.
- **Five pages written by family members are test-only, never training** — the project's only
  measurement of an unseen writer on a real page.
- **Two seeds before reporting any improvement.** Seed spread on the end-to-end score is about 1.1
  points; anything smaller is not a result.
- Pages written in a deliberately messy style — crossings-out, cramped rows — score 69.1% against the
  85.1% above. **How** someone writes matters as much as **who**.

---

## Current status

**Working:**
- Both extraction pipelines, on all 125 sheets
- Both trained models, reproducible from the committed checkpoints
- The evaluation and quality-control tooling
- Real-page segmentation, the rules layer, the rate table, the photo-quality gate
- The HTTP service and the web interface, wired together: a photograph uploaded in the browser is read
  by `e2e/api.py` and comes back as rows to review
- Recognition runs on **onnxruntime, 67MB** — the exported model needs no torch, so the service fits a
  free instance. The two backends were compared on 261 crops cut from real pages: no character differs
  and no field crosses the review threshold

**Not done:**
- **Not validated in production.** The ledger format is not in daily use at the workshop yet. Every
  page measured so far was written to order, which is not the same thing — and a page total is still
  wrong until a person has worked the review queue.
- Written prices disagree with the rate card on 21 rows. An old price or a copying mistake is a
  question for the workshop; the system refuses to price those rows until it is settled. *(The two
  missing sizes that were listed here turned out not to exist — a transcription slip, now corrected in
  the rate card.)*
- A page photographed at an angle is refused. Deskewing takes out rotation, not perspective.
- Case cannot be recovered from isolated cells, because writers fill the box whatever the case. It
  needs line context.

---

## Why train a model instead of calling a cloud API

For a product shipping tomorrow, benchmarking against a hosted document-understanding API would be the
right first move, and using it if it won. Two reasons this one is trained here anyway: the character
set is closed at 41 classes, so a small model runs offline on cheap hardware in a workshop with poor
connectivity; and building the pipeline end to end — collection, labelling, training, evaluation — was
the point.

That first reason only became true when the model was exported to ONNX. 292k parameters and 1.2MB of
weights had been dragging 1170MB of torch behind them, which does not fit on the cheap hardware the
sentence claims. Under onnxruntime the whole runtime is 67MB and starts in a tenth of a second.

The parts that would not change either way are the rules layer and the review workflow. Those have to be built regardless of what reads the characters.

---

## Layout

```
pt/bin/               the character model
  warp_cells.py       collection sheets with corner markers -> homography -> crops
  grid_cells.py       sheets without -> morphology + projection -> crops
  build_model.js      measures cell geometry from the rendered template
  dataset.py          writer-grouped splits, preprocessing, augmentation
  train.py            training and per-writer evaluation
  train_extended.py   adding classes the template never collected
  export_onnx.py      .pt -> .onnx, so the service needs no torch
  verify_onnx.py      both backends over real crops: same characters, same confidences
  contact_sheet.py    QC: every sample of a class in one row
  outliers.py         QC: crops far from their class median
pt/runs/              trained checkpoints and the result of every run

seg2/                 whole pages: deskew, find and subtract table rules, locate rows and columns
  grid.py             rules found in eight segments and chained — photographed paper curves
  cells.py            a character belongs whole to the cell its centre falls in

e2e/                  photograph -> records -> wages
  rates.csv           the rate card: single source of truth for every vocabulary
  paths.py            every path in the project, resolved relative to the repository
  pipeline.py         layout detection, cell reading, vocabulary constraints
  payroll.py          void rows, rate cross-check, what to send to a person
  quality.py          the photo-quality gate, before recognition runs
  api.py / adapter.py FastAPI service, in the shape the web interface expects

truth/                evaluation: per-column accuracy, robustness curves, risk-coverage,
                      vocabulary self-checks  (ground truth not published — see truth/README.md)
spec/                 the ledger format sheets, and the collection-sheet generator
demo/build_demo.py    runs the pipeline over three pages and freezes the result for the static demo
web/                  React + TypeScript interface, talking to the service
template/             the A4 collection template
qa/                   contact sheets for the collected data
```

## Running it

```bash
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate

# just run it — 70MB of dependencies, no torch, no GPU
pip install -r requirements.txt
uvicorn api:app --app-dir e2e --port 8077
curl -F "file=@page.jpg" "localhost:8077/api/scan?year=2026&periodMonth=7"

# the interface
cd web && npm ci && npm run dev

# what the configuration asks for, and whether the model can deliver it
python e2e/charcover.py
```

Training, exporting and evaluating need torch as well:

```bash
pip install -r pt/requirements.txt

python pt/bin/train.py --task zh --epochs 60 --mild --out pt/runs/zh.pt
python pt/bin/export_onnx.py          # and then verify_onnx.py, before trusting it
```

The 6,174 crops are not committed — they are 56MB of small images that nobody reads in a browser. They
are available from the `dataset-v2` release; unpack them to `pt/crops/`. The contact sheets in `qa/`
show the whole dataset at a glance.

## Privacy and the workshop's data

Real notebooks carry workers' names and wages. Nothing identifying a real person appears in this
repository: the interface uses invented names, and the collected handwriting is anonymous character
samples contributed by volunteers.

Two further things are the workshop's commercial data and are not published:

- **The real rate card.** The repository ships `e2e/rates.example.csv` with invented numbers and the
  same structure. The program reads `rates.csv` if it is there and the example otherwise, and says
  which one it used — so a clone runs, and the wages it computes are example wages.
- **The hand-transcribed ground truth** for the evaluation pages, which is a row-by-row record of what
  the workshop produced on which day. The evaluation *scripts* and all the numbers they produce are
  here; see `truth/README.md`.
