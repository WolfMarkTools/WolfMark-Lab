---
name: dictateflow
description: Use when a developer dictates a bug report, ticket, or agent prompt aloud and the raw transcript needs structuring first; deterministic templates (steps, expected vs actual, acceptance checklist) with no cloud processing.
---

# DictateFlow

Turn thinking-aloud into a shape an agent can act on, before anyone has to re-dictate cleanly.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/dictateflow"
```

Python 3.10+ standard library only — no `pip install` needed. Transcription is optional and needs your own local whisper-compatible engine binary.

## Usage

```bash
python3 ~/wolfmark-lab/tools/dictateflow/dictateflow.py format bug notes.txt
python3 ~/wolfmark-lab/tools/dictateflow/dictateflow.py format ticket notes.txt
python3 ~/wolfmark-lab/tools/dictateflow/dictateflow.py format prompt notes.txt
python3 ~/wolfmark-lab/tools/dictateflow/dictateflow.py transcribe memo.wav --template bug --engine "whisper-cli -m model.bin -f"
```

```python
from dictateflow import format_transcript
print(format_transcript("the export button does nothing. first I open reports, then I click export. it should download a csv but instead nothing happens.", "bug"))
```

Speak with step markers ("first… then… finally…") and explicit expectations ("it should… but instead…") for the cleanest extraction.

## Worked example

Expected bug output: a summary line, numbered steps (`1. I open reports.` `2. I click export.`), an Expected section ("It should download a csv."), and an Actual section ("…but instead nothing happens."). Filler ("um", "so", "like") is stripped; output is deterministic — same input, same Markdown.

## Limits

- Heuristics misclassify unusual phrasing. Always review the formatted output before sending it onward.
- v0.1 has no GUI or hotkey and bundles no speech engine; `transcribe` errors clearly when the configured binary is missing.
- Long unpunctuated dictation stays one long sentence — pause between ideas when dictating steps.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/dictateflow -v
```
