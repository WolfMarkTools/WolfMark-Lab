# DictateFlow

Formats dictated notes into agent-ready Markdown with deterministic templates. Raw transcripts are thinking-aloud — filler, run-ons, steps buried in prose. DictateFlow cleans the sentences and applies transparent heuristics (spoken step markers, "should/expected" vs "but/instead" sentences) to emit one of three shapes a coding agent can consume directly: a bug report (summary, numbered steps, expected vs actual), a ticket (context + acceptance checklist), or an agent prompt (cleaned prose + explicit numbered asks). No cloud LLM is involved, so formatting is reproducible and private. Transcription is optional: supply transcript text, or point DictateFlow at a local whisper-compatible engine binary.

## Install

No install step: Python 3.10+ standard library only, from a WolfMark-Lab checkout. For the optional `transcribe` command you need your own local whisper-compatible engine binary (for example a whisper.cpp CLI build) and model — DictateFlow does not bundle either.

## Usage

Format a transcript file (or stdin with `-` omitted file):

```bash
python3 tools/dictateflow/dictateflow.py format bug notes.txt
python3 tools/dictateflow/dictateflow.py format ticket notes.txt
python3 tools/dictateflow/dictateflow.py format prompt notes.txt
```

Transcribe locally, then format in one step (engine command prefix, audio path appended):

```bash
python3 tools/dictateflow/dictateflow.py transcribe memo.wav --template bug --engine "whisper-cli -m <model.bin> -f"
```

As a library:

```python
from dictateflow import format_transcript
print(format_transcript("the export button does nothing. first I open reports, then I click export. it should download a csv but instead nothing happens.", "bug"))
```

## Tests

```bash
python3 -m unittest discover -s tools/dictateflow -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- Formatting heuristics are deliberately simple. Step markers ("first/then/finally"), expected/actual cues ("should", "but", "instead"), and filler stripping will misclassify unusual phrasing — review the output before sending it to an agent.
- v0.1 is the formatter core plus optional local-engine invocation. There is no GUI app, global hotkey, or bundled speech engine; `transcribe` fails with a clear message when the configured binary is unavailable.
- Sentence splitting assumes one idea per sentence. Long unpunctuated dictation rambles will produce one long summary/detail sentence rather than fine-grained steps.
- Templates are deterministic by design: no cloud model sees your transcript, and the same input always yields the same output.
