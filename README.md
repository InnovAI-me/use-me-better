# Use Me Better

**Behavioral Analytics and Adaptive Optimization for Performance, Reliability, and Cost Efficiency in AI Assistant Usage**

AI assistants answer *what* users ask, not *how* they ask. This repository detects twelve inefficient usage patterns in real AI-assistant conversations, estimates the wasted tokens and cost with an **Inefficiency Index**, and chooses one targeted recommendation per session.

It contains the analysis pipeline, tests, and the LaTeX paper.

## Repository layout

```
configs/config.json        thresholds, sampling settings, model prices (verify before use)
src/umb/                   pipeline package
  data.py                  WildChat loading and user-complete sampling
  domains.py               8-domain keyword classifier
  patterns.py              detectors P1-P12 and waste estimates
  pipeline.py              Inefficiency Index, recommendation choice, summary
  report.py                figures, LaTeX tables and result macros
  trends.py                Ecosystem Trend Watch: live GitHub trending-tool snapshots
scripts/                   numbered steps + labeling tools
tests/                     unit and end-to-end tests (synthetic + real data)
paper/                     LaTeX source; results are filled in automatically
docs/                      labeling guide, test report, framework proposal, preprint checklist
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make test            # 42 tests: synthetic-data unit tests + real-data/pipeline/artifact tests
make demo            # smoke-test on synthetic data (never report these numbers)
```

## Reproduce the pilot study

```bash
huggingface-cli login          # only if the dataset page asks you to accept terms
make sample                    # stream WildChat-1M, write data/wildchat_sample.jsonl
make analyze                   # results/conversations.csv, hits.csv, summary.json
make report                    # paper/figures/*.pdf, paper/generated/*.tex
make paper                     # paper/main.pdf with real numbers
```

`make all` runs sample → analyze → report → paper.

Before you report results:

1. Check the model prices in `configs/config.json` against the provider's pricing page and set `_checked_on`.
2. Confirm `summary.json` shows `"tokenizer": "tiktoken:cl100k_base"`, not the heuristic fallback.
3. Re-read `paper/sections/06_results.tex` and make the interpretation sentences match your numbers.

## Validate the detectors (RQ2)

```bash
python scripts/make_label_sheet.py --n 300 --out labels/sheet.csv
# two annotators fill copies independently: labels/annotator_a.csv, labels/annotator_b.csv
python scripts/evaluate_labels.py --a labels/annotator_a.csv --b labels/annotator_b.csv
```

See `docs/labeling_guide.md` for the rules annotators follow.

## Keep pace with a fast-moving tool ecosystem

P1-P12 and the Inefficiency Index are deliberately reproducible: the same input
conversations always produce the same hits. But *which tool is best right now*
for a given task domain changes weekly -- new coding assistants and agent
frameworks launch constantly. Baking a point-in-time "best tool" list into the
detectors would break that reproducibility. Instead, a separate, explicitly
time-stamped **Ecosystem Trend Watch** layer queries GitHub directly:

```bash
$env:GH_TOKEN = (gh auth token)   # optional, raises the API rate limit
make trends    # writes data/trending_tools.json (top starred, recently-active
               # repos per task domain; git-ignored, regenerate any time)
```

`recommend_trending_tool(domain, snapshot)` then picks the top entry for a
domain, to be surfaced alongside (never instead of) the Inefficiency Index
recommendation. See `src/umb/trends.py` for the rationale and
`paper/sections/04_framework.tex` ("Ecosystem Trend Watch") for how this is
described in the paper.

## Data and ethics

- Only public datasets are used: [WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M) (ODC-BY), with LMSYS-Chat-1M and DevGPT planned for the full study. Follow each dataset's license.
- No proprietary or employer data is used.
- Raw data and results are git-ignored; do not commit conversation text.

## Citation

See `CITATION.cff`.

## License

Code: MIT (see `LICENSE`). Paper text: all rights reserved by the author until publication.
