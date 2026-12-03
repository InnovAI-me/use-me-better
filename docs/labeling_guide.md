# Labeling guide

Two annotators label the same conversations **independently**, then compare. Agreement is reported as Cohen's kappa per pattern (target ≥ 0.7).

## Setup

1. Generate the sheet: `python scripts/make_label_sheet.py --n 300 --out labels/sheet.csv`
2. Each annotator saves a copy: `labels/annotator_a.csv`, `labels/annotator_b.csv`.
3. For each row, read the transcript, fill `domain`, and put `1` (present) or `0` (absent) in each pattern column. Use `notes` for doubts.
4. Do not look at the detector output while labeling.

## Domain (pick one)

coding · data_analysis · writing_editing · communication · research_learning · business · creative · translation · other

Choose by the user's **main goal**, not the topic. "Write an email about my Python course" is communication.

## Patterns

Mark a pattern present only if a reasonable expert would agree the user could have saved turns, tokens or a failed attempt with the recommended practice.

| ID | Present when… | Not present when… |
| --- | --- | --- |
| P1 | The user pastes substantially the same long material (a page or more) again in a later turn | Short quotes or a revised version with real changes |
| P2 | Three or more consecutive user turns report errors or say the answer is still wrong | One or two corrections; iterations that add new information each time |
| P3 | A very short first request leads to an answer that misses the intent, and the user corrects it within two turns | The short request was clear enough and the answer fit |
| P4 | The user pastes a long document or dataset but asks about a small part of it | The question genuinely needs the whole material |
| P5 | Requirements arrive one at a time over six or more turns and could have been stated up front | The user is legitimately exploring and changing direction |
| P6 | The same user asks for the same kind of output in a new conversation within a week | Different tasks that share a few words |
| P7 | A premium model handles a short, simple task (translation of a phrase, a quick fact, a format fix) | The task needed deep reasoning |
| P8 | The user asks for the whole output again after a small change, and most of it comes back unchanged | The user needed the full updated version for a real reason |
| P9 | The user pastes tables or web pages that the assistant could have read as a file or searched | The assistant had no such feature at the time |
| P10 | A factual question without asking for sources is later followed by "are you sure?" or a re-check | The user asked for sources, or never needed to verify |
| P11 | The assistant does multi-number arithmetic in plain text instead of running code | Simple one-step arithmetic |
| P12 | Four or more disconnected "explain X" questions on one subject | A focused follow-up chain on one concept |

## After labeling

```bash
python scripts/evaluate_labels.py --a labels/annotator_a.csv --b labels/annotator_b.csv
```

Discuss and resolve disagreements, record the final labels, and report kappa, precision, recall and F1 per pattern.
