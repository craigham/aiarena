# Game Analyzer

Reads one match from a replay, the bot log, and lab frames, then reports two kinds of shortcoming.

1. **Distant siege.** A Siege Tank is sieged farther than siege range plus a small slack (15) from the current objective. Positions come from frames when they are present, otherwise from replay tracker positions. The objective is the best point the log or frames contain: `MOVE_EVT` when present, otherwise a frame order target or a visible enemy townhall / structure, otherwise an `ENC_EVT` location. A continuous siege by the same tank is one finding: tank, start, end, farthest distance, and the objective used. Per-sample detail is omitted. If no objective exists, the report says so instead of staying quiet.
2. **Inefficient fight.** Encounter windows come from `ENC_EVT`. Resource trade comes from the log. HP damage comes only from lab frames. The log and replay do not record HP, so a run without frames reports resource trade and leaves damage out.

## Run on one match

Replay parsing uses the existing Node replay reader:

```bash
cd replay && npm install
```

Then, from the repository root:

```bash
python3 analyzer/analyze_match.py \
  --match 2196 \
  --replay /path/to/2196.SC2Replay \
  --log /path/to/2196.log \
  --frames /path/to/frames.gz
```

The lab serves those files at `/test_lab/replay/{id}/file/`, `/test_lab/log/{id}/`, and `/test_lab/render/{id}/frames.gz`. Frames are optional. Without them the fight detector still uses encounter resource trade, and it does not invent damage numbers.

## Tests

```bash
cd analyzer && python3 -m unittest discover -s tests -v
```
