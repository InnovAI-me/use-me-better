# Data

This folder is git-ignored except for this file. `make sample` writes `wildchat_sample.jsonl` here.

Each line is one conversation:

```json
{"id": "...", "user": "<hashed IP>", "model": "gpt-4-0314", "timestamp": "2024-01-05T10:00:00",
 "language": "English", "turns": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}
```

Source: [allenai/WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M), ODC-BY license. Do not commit or redistribute conversation text.

## trending_tools.json (Ecosystem Trend Watch)

`python scripts/04_refresh_trending_tools.py` writes `trending_tools.json` here: a dated
snapshot of the top starred, recently-active GitHub repositories for each task domain
(see `src/umb/trends.py`). Unlike `wildchat_sample.jsonl`, this file is expected to
change every time it is regenerated -- it is a live advisory signal, not part of the
reproducible P1-P12 pipeline, so it is git-ignored and not checked in. Set
`GITHUB_TOKEN`/`GH_TOKEN` in the environment (e.g. `$env:GH_TOKEN = (gh auth token)`)
before running the script to use the authenticated (higher) GitHub API rate limit.
