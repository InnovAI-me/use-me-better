PY ?= python

.PHONY: test demo sample analyze report paper paper-ieee-access all clean

test:
	$(PY) -m pytest -q tests

demo:
	$(PY) scripts/make_synthetic_demo.py --out data/synthetic_demo.jsonl
	$(PY) scripts/02_analyze.py --input data/synthetic_demo.jsonl --out results_demo
	@echo "Synthetic demo only -- do not report these numbers."

sample:
	$(PY) scripts/01_sample_wildchat.py --out data/wildchat_sample.jsonl

analyze:
	$(PY) scripts/02_analyze.py --input data/wildchat_sample.jsonl --out results

report:
	$(PY) scripts/03_report.py --results results --paper paper

trends:
	$(PY) scripts/04_refresh_trending_tools.py --out data/trending_tools.json

paper:
	cd paper && latexmk -g -pdf -interaction=nonstopmode main.tex

paper-ieee-access:
	cd paper && latexmk -g -pdf -interaction=nonstopmode main_ieee_access.tex

all: sample analyze report paper

clean:
	cd paper && latexmk -C && rm -f main.bbl
	rm -rf results_demo
