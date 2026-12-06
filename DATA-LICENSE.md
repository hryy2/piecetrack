# Dataset and model licence

**The handwriting dataset, and the models trained on it, are released under
[Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).**

This covers:

- the character crops published in the `dataset-v1` and `dataset-v2` releases
- the collection sheets in `template/` and the contact sheets in `qa/`
- the trained checkpoints in `pt/runs/` (`.pt`, `.onnx`), which are derived from the dataset

The code is MIT — see `LICENSE`.

## Attribution

> Handwriting dataset from the PieceTrack project, by Ruoyang Hou,
> https://github.com/hryy2/piecetrack — CC BY 4.0

## Why this licence and not a more restrictive one

This project rejected four public Chinese handwriting datasets, and three of
them were rejected over licensing: two were non-commercial only, and one stated
no licence at all. A workshop computing real wages is commercial use, so
"it's a student project" does not get you around a non-commercial clause — and
a dataset with no licence stated is a dataset you cannot use, whatever the
author intended.

Having been stopped by exactly those two problems, it would be odd to reproduce
them. So: a licence that is stated, and that allows the commercial use that
blocked this project. Attribution is the only condition.

## What the dataset contains, and does not

It is **isolated character crops** — single Chinese characters, Latin letters,
digits and the symbols `×` and `+` — cut from printed collection sheets that
nineteen people filled in by hand. Each crop carries the character it shows and
an anonymous writer ID (A0, A1, …), which is there so that a train/test split
can hold out whole writers.

It contains **no names, no ledger content, and no business data**. The workshop's
rate card and the transcribed ledger pages are not part of it and are not
published; see the privacy section of the README.

The writer IDs are stable across releases so that the published splits stay
reproducible. They cannot be mapped back to a person from anything in this
repository.
