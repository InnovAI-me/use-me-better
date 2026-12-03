# Preprint checklist (TechRxiv + arXiv)

## Run the study
- [ ] `pip install -r requirements.txt` and `make test` pass
- [ ] `make sample` → `data/wildchat_sample.jsonl` (about 5,000 conversations)
- [ ] `make analyze` → check `results/summary.json` uses the tiktoken tokenizer
- [ ] Spot-check 100 domain labels by hand; note accuracy in Section 5.2
- [ ] Spot-check 10 flagged conversations per pattern; adjust thresholds in `configs/config.json` if clearly wrong, then re-run
- [ ] Verify model prices and record the date checked
- [ ] `make report` and `make paper`

## Edit the paper
- [ ] Re-read Section 6 and make each interpretation sentence match the generated numbers
- [ ] Confirm the abstract numbers match `summary.json`
- [ ] Decide on your affiliation line in `paper/main.tex`
- [ ] Replace `<your-username>` in `paper/main.tex` and `CITATION.cff`
- [ ] Verify every entry in `paper/references.bib` against the publisher page
- [ ] Novelty check: search Google Scholar and arXiv for "LLM usage inefficiency", "prompt coaching", "AI assistant usage analytics" and cite anything close

## Post
- [ ] Push the repository to GitHub and make it public
- [ ] Post `paper/main.pdf` to TechRxiv (cs / AI category)
- [ ] Post to arXiv (cs.HC, cross-list cs.AI); arrange an endorser if this is your first submission
- [ ] Add the DOI / arXiv ID to `README.md` and `CITATION.cff`

## Next: full IEEE Access version
- [ ] Label 300–500 conversations with a second annotator (`docs/labeling_guide.md`)
- [ ] Replay experiment on about 200 flagged sessions
- [ ] User study with 20–30 participants, informed consent
- [ ] Move `paper/sections/*.tex` into the official IEEE Access LaTeX template
