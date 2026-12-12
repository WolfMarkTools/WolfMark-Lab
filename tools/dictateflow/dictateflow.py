"""DictateFlow: format dictated notes into agent-ready templates.

Raw transcripts are thinking-aloud: filler, run-ons, steps buried in
prose. DictateFlow applies deterministic, transparent rules to turn a
transcript into one of three Markdown shapes a coding agent can
consume directly:

- bug:    summary, numbered steps to reproduce, expected vs actual
- ticket: title, context, acceptance-criteria checklist
- prompt: cleaned prose plus an explicit numbered ask list

Rules are intentionally simple and inspectable (sentence heuristics,
spoken step markers like "first… then… finally…", filler stripping).
No cloud LLM is involved, so output is reproducible and private.
Transcription itself is optional: if you pass an engine command, it
is run locally and its stdout stdout treated as the transcript;
without one, DictateFlow formats transcript text you supply.
Stdlib only.
"""
import argparse, re, shlex, shutil, subprocess, sys
from pathlib import Path

_FILLER_START = re.compile(r"^(um+|uh+|er+|like|you know|well|so|okay so|right)[,\s]+", re.I)
_STEP_MARK = re.compile(r"^(first|then|next|after that|finally|also|step\s*\d+)\b[,\s]*", re.I)
_EXPECTED_RE = re.compile(r"\b(should|expected|expect|supposed to)\b", re.I)
_ACTUAL_RE = re.compile(r"(\bbut\b|\binstead\b|\bdoesn'?t\b|\bdoes not\b|\bwon'?t\b|\bcrash\w*\b|\berror\b|\bnothing happens\b|\bdoes nothing\b|\bbroken\b)", re.I)

def clean_sentence(text):
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    while True:
        new = _FILLER_START.sub("", s)
        if new == s: break
        s = new
    s = s.strip(" ,;")
    if not s: return ""
    s = s[0].upper() + s[1:]
    if s[-1] not in ".!?": s += "."
    return s

def split_sentences(text):
    flat = re.sub(r"\s+", " ", str(text or "")).strip()
    if not flat: return []
    # Dictation runs steps together with commas: ", then tap pay, finally…"
    flat = re.sub(r",\s+(?=(?:first|then|next|after that|finally)\b)", ". ", flat, flags=re.I)
    parts = re.split(r"(?<=[.!?])\s+", flat)
    out = []
    for p in parts:
        if not p.strip(): continue
        # "It should X but instead Y" is two ideas wearing one sentence.
        if _EXPECTED_RE.search(p) and _ACTUAL_RE.search(p) and re.search(r"\s+but\s+", p):
            a, b = re.split(r"\s+but\s+", p, maxsplit=1)
            out.append(clean_sentence(a))
            out.append(clean_sentence("but " + b))
        else:
            out.append(clean_sentence(p))
    return [s for s in out if s]

def analyse(text):
    """[{kind: summary|step|expected|actual|detail, text}] in order."""
    out = []
    for raw in split_sentences(text):
        step = _STEP_MARK.sub("", raw)
        if step != raw:
            out.append({"kind": "step", "text": clean_sentence(step)}); continue
        if _EXPECTED_RE.search(raw):
            out.append({"kind": "expected", "text": raw}); continue
        if _ACTUAL_RE.search(raw):
            out.append({"kind": "actual", "text": raw}); continue
        out.append({"kind": "detail", "text": raw})
    if out and out[0]["kind"] in ("detail", "actual"):
        out[0] = {"kind": "summary", "text": out[0]["text"]}
    return out

def _by_kind(items, kind):
    return [i["text"] for i in items if i["kind"] == kind]

def format_bug(text):
    items = analyse(text)
    summary = (_by_kind(items, "summary") or ["Untitled bug report"])[0]
    steps = _by_kind(items, "step") or _by_kind(items, "detail")
    lines = ["# Bug report", "", f"**Summary:** {summary}", "", "## Steps to reproduce", ""]
    if steps:
        lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    else:
        lines.append("1. (Not described — confirm with the reporter.)")
    expected = _by_kind(items, "expected")
    actual = _by_kind(items, "actual")
    lines += ["", "## Expected behaviour", ""]
    lines += [f"- {t}" for t in expected] or ["(Not stated.)"]
    lines += ["", "## Actual behaviour", ""]
    lines += [f"- {t}" for t in actual] or ["(Not stated.)"]
    rest = [t for k, t in ((i["kind"], i["text"]) for i in items) if k == "detail" and t not in steps]
    if rest:
        lines += ["", "## Notes", ""] + [f"- {t}" for t in rest]
    lines.append("")
    return "\n".join(lines)

def format_ticket(text):
    items = analyse(text)
    summary = (_by_kind(items, "summary") or ["Untitled ticket"])[0].rstrip(".")
    steps = _by_kind(items, "step")
    context = _by_kind(items, "detail") + _by_kind(items, "actual")
    expected = _by_kind(items, "expected")
    checks = expected or steps
    lines = [f"# Ticket: {summary}", "", "## Context", ""]
    if steps:  # keep dictated flow visible even when expectations exist
        lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)] + [""]
    lines += [f"- {t}" for t in context] or (["- (No further context dictated.)"] if steps else ["- (No context dictated.)"])
    lines += ["", "## Acceptance criteria", ""]
    lines += [f"- [ ] {t}" for t in checks] or ["- [ ] Confirm acceptance criteria with the reporter."]
    lines.append("")
    return "\n".join(lines)

def format_prompt(text):
    items = analyse(text)
    body = [i["text"] for i in items if i["kind"] in ("summary", "detail", "expected", "actual")]
    steps = _by_kind(items, "step")
    lines = ["# Prompt for agent", ""]
    if body: lines += [" ".join(body), ""]
    lines += ["## Please", ""]
    if steps:
        lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    else:
        lines.append("1. Work on the above, then verify the result and report what changed.")
    lines.append("")
    return "\n".join(lines)

TEMPLATES = {"bug": format_bug, "ticket": format_ticket, "prompt": format_prompt}

def format_transcript(text, template="bug"):
    if template not in TEMPLATES: raise ValueError(f"unknown template {template!r}; choose from {sorted(TEMPLATES)}")
    return TEMPLATES[template](text)

def transcribe(engine_cmd, audio_path):
    """Run a local whisper-compatible engine; return its stdout transcript.
    engine_cmd is a shell-style prefix ending before the audio path is
    appended, e.g. 'whisper-cli -m model.bin -f'. Raises RuntimeError
    with a clear message when the binary is unavailable."""
    parts = shlex.split(engine_cmd)  # quoted paths with spaces stay intact
    if not parts: raise ValueError("empty engine command")
    if "/" in parts[0]:
        if not Path(parts[0]).exists():
            raise RuntimeError(f"transcription engine binary not found: {parts[0]} "
                               "(install a whisper-compatible engine or format transcript text instead)")
    elif shutil.which(parts[0]) is None:
        raise RuntimeError(f"transcription engine binary not found on PATH: {parts[0]} "
                           "(install a whisper-compatible engine or format transcript text instead)")
    try:
        p = subprocess.run(parts + [str(audio_path)], capture_output=True, text=True, timeout=600)
    except FileNotFoundError as e:
        raise RuntimeError(f"transcription engine binary not found: {parts[0]} ({e})") from e
    if p.returncode != 0:
        raise RuntimeError(f"transcription engine failed (exit {p.returncode}): {p.stderr[-300:]}")
    return p.stdout

def main(argv=None):
    ap = argparse.ArgumentParser(prog="dictateflow", description="Format dictated notes into agent-ready templates.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_f = sub.add_parser("format"); p_f.add_argument("template", choices=sorted(TEMPLATES)); p_f.add_argument("file", nargs="?", help="transcript text file (default stdin)")
    p_t = sub.add_parser("transcribe"); p_t.add_argument("audio"); p_t.add_argument("--template", default="bug", choices=sorted(TEMPLATES)); p_t.add_argument("--engine", required=True, help="local engine command prefix, e.g. 'whisper-cli -m model.bin -f'")
    args = ap.parse_args(argv)
    if args.cmd == "format":
        text = open(args.file).read() if args.file else sys.stdin.read()
        sys.stdout.write(format_transcript(text, args.template)); return 0
    try:
        text = transcribe(args.engine, args.audio)
    except RuntimeError as e:
        print(str(e), file=sys.stderr); return 2
    sys.stdout.write(format_transcript(text, args.template)); return 0

if __name__ == "__main__": raise SystemExit(main())
