"""SafeSample: anonymised database snapshots that agents may safely touch.

Profiles a SQLite database for PII-shaped columns (by column name and
by sampled value shapes), then writes a scrubbed copy in which the
same original value always maps to the same masked value — so foreign
keys still join and uniqueness still holds. Emits a JSON manifest and
a Markdown proof note: what was masked, and an honest list of columns
that were NOT verified (no false certification of safety).

Deterministic: the same input and seed produce the same masked
output. Mapping is built in memory, so v0.1 targets development-scale
databases. Stdlib only; the input database is never modified.
"""
import argparse, hashlib, json, re, sqlite3, sys
from pathlib import Path as _Path

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[\d][\d\s().-]{6,}\d$")
_CARD_RE = re.compile(r"^(?:\d[ -]?){13,19}$")
_IBAN_RE = re.compile(r"^[A-Z]{2}\d{2}(?:[A-Z0-9]{4}){2,7}(?:[A-Z0-9]{1,3})?$")
_JWT_RE = re.compile(r"^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
_ENTROPY_RE = re.compile(r"^[A-Za-z0-9+/=_-]{24,}$")

_NAME_HINTS = ("first_name", "last_name", "fullname", "full_name", "name", "customer_name", "user_name", "username")
_EMAIL_HINTS = ("email", "e_mail", "mail")
_PHONE_HINTS = ("phone", "mobile", "tel")
_CARD_HINTS = ("card", "pan", "credit")
_IBAN_HINTS = ("iban", "bank_account", "account_number")
_SECRET_HINTS = ("secret", "token", "password", "passwd", "api_key", "apikey", "credential", "auth")
_ADDR_HINTS = ("address", "street", "postal", "zip")
_ID_HINTS_EXACT = {"id", "pk"}
_FIRST = ["Alex", "Sam", "Jordan", "Maya", "Leo", "Nora", "Eli", "Ivy", "Omar", "Ruth", "Theo", "June"]
_LAST = ["Example", "Sample", "Placeholder", "Demo", "Fixture", "Mock", "Testerman", "Faux", "Standin", "Proxy"]

def _hint_kind(col):
    c = col.lower()
    if any(h in c for h in _SECRET_HINTS): return "secret"
    if any(h in c for h in _EMAIL_HINTS): return "email"
    if any(h in c for h in _CARD_HINTS): return "card"
    if any(h in c for h in _IBAN_HINTS): return "iban"
    if any(h in c for h in _PHONE_HINTS): return "phone"
    if any(h in c for h in _ADDR_HINTS): return "address"
    if c in _ID_HINTS_EXACT or c.endswith("_id") or c.endswith("id") and len(c) > 2: return "id"
    if any(c == h or c.endswith("_" + h) or c.startswith(h + "_") for h in _NAME_HINTS): return "name"
    return None

def detect_kind(col, values):
    """Kind for a column from name hints first, then sampled value shapes.
    Strong shapes (email/JWT/card/IBAN) count even in innocuous columns."""
    hint = _hint_kind(col)
    if hint: return hint
    sample = [v for v in values if isinstance(v, str) and v][:50]
    if not sample: return None
    def frac(pred): return sum(1 for v in sample if pred(v)) / len(sample)
    if frac(lambda v: bool(_JWT_RE.match(v))) >= 0.5: return "secret"
    if frac(lambda v: bool(_EMAIL_RE.match(v))) >= 0.5: return "email"
    if frac(lambda v: bool(_CARD_RE.match(v)) and 13 <= len(re.sub(r"\D", "", v)) <= 19) >= 0.5: return "card"
    if frac(lambda v: bool(_IBAN_RE.match(v.replace(" ", "")))) >= 0.5: return "iban"
    if frac(lambda v: bool(_PHONE_RE.match(v))) >= 0.5: return "phone"
    return None

class Mapper:
    """Deterministic value→masked mapping, global so FK joins survive."""
    def __init__(self, seed="safesample-v1"):
        self.seed = seed; self.map = {}; self.used = {}
    def _h(self, kind, original):
        return hashlib.sha256(f"{self.seed}|{kind}|{original}".encode()).hexdigest()
    def mask(self, kind, value):
        if value is None: return None
        key = (kind, str(value))
        if key in self.map: return self.map[key]
        h = self._h(kind, str(value)); n = int(h[:8], 16)
        if kind == "email": out = f"user{n % 100000}@example.invalid"
        elif kind == "phone": out = f"+1-555-010-{n % 10000:04d}"
        elif kind == "card":
            digits = "".join(str(int(h[i:i+2], 16) % 10) for i in range(0, 32, 2))
            out = digits[:4] + "-" + digits[4:8] + "-" + digits[8:12] + "-" + digits[12:16]
        elif kind == "iban": out = "GB" + str(n % 100).zfill(2) + "".join("ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[int(h[i:i+2], 16) % 32] for i in range(0, 24, 2))
        elif kind == "name": out = _FIRST[n % len(_FIRST)] + " " + _LAST[(n // 97) % len(_LAST)]
        elif kind == "address": out = f"{100 + n % 900} Example Street"
        elif kind == "id":
            out = value
            if isinstance(value, int):
                out = 1_000_000 + (int(h[:12], 16) % 2_000_000_000)
            else:
                out = f"masked-{h[:12]}"
        else: out = f"redacted-{h[:8]}"  # secret / generic
        # keep uniqueness within a kind for non-id kinds by counter suffix if needed
        seen = self.used.setdefault(kind, set())
        base = out; i = 2
        while out in seen:  # address included: UNIQUE columns must not collapse
            if kind == "email": out = f"user{n % 100000}-{i}@example.invalid"
            elif kind == "address": out = f"{base} Unit {i}"
            elif kind == "id" and isinstance(value, int): out = base + i
            else: out = f"{base}-{i}"
            i += 1
        seen.add(out); self.map[key] = out
        return out

def _tables(con):
    return [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

def _columns(con, table):
    return [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]

def _pk_columns(con, table):
    """Primary-key columns in PK ordinal order (table_info pk field is
    the 1-based position within the key)."""
    cols = [(r[5], r[1]) for r in con.execute(f'PRAGMA table_info("{table}")') if r[5]]
    return [name for _pos, name in sorted(cols)]

def _fk_align(con, prof, keep):
    """Declared FK child columns adopt the referenced column's kind, so
    one original value maps to one masked value across the relationship
    (e.g. orders.contact_id TEXT REFERENCES users(email) must mask as
    email, not as id). Two passes settle chains."""
    for _ in range(2):
        for t in prof:
            try: fks = con.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
            except Exception: continue
            for fk in fks:  # (id, seq, table, from, to, on_update, on_delete, match)
                # Implicit referenced columns resolve by component position
                # (fk[1] = seq) within the parent primary key.
                pk_cols = _pk_columns(con, fk[2])
                parent_col = fk[4] or (pk_cols[fk[1]] if fk[1] is not None and fk[1] < len(pk_cols) else None)
                child, parent_table = fk[3], fk[2]
                if f"{t}.{child}" in keep: continue
                parent_kind = prof.get(parent_table, {}).get(parent_col) if parent_col else None
                if parent_kind: prof[t][child] = parent_kind
    return prof

def profile(con, keep=()):
    """{table: {column: kind-or-None}} using name hints + sampled values,
    with declared foreign-key columns aligned to their parent kind."""
    prof = {}
    for t in _tables(con):
        prof[t] = {}
        for c in _columns(con, t):
            if f"{t}.{c}" in keep: prof[t][c] = None; continue
            rows = con.execute(f'SELECT "{c}" FROM "{t}" WHERE "{c}" IS NOT NULL LIMIT 200').fetchall()
            prof[t][c] = detect_kind(c, [r[0] for r in rows])
    return _fk_align(con, prof, set(keep))

def scrub(src_path, out_path, seed="safesample-v1", keep=()):
    """Copy src→out, mask detected columns in the copy, verify, return manifest."""
    if _Path(src_path).resolve() == _Path(out_path).resolve():
        raise ValueError("output must differ from input (input is never modified)")
    # Snapshot via the backup API from one source connection: a plain
    # file copy misses committed WAL contents not yet checkpointed.
    out = sqlite3.connect(out_path)
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    try:
        src.backup(out)
        prof = profile(src, keep=set(keep))
    finally:
        src.close()
    mapper = Mapper(seed)
    masked_cols = {}
    try:
        out.execute("PRAGMA secure_delete=ON")  # zero freed cells instead of leaving originals behind
        out.execute("PRAGMA foreign_keys=OFF")
        for t, cols in prof.items():
            for c, kind in cols.items():
                if not kind: continue
                rows = out.execute(f'SELECT rowid, "{c}" FROM "{t}" WHERE "{c}" IS NOT NULL').fetchall()
                seen = set()
                for rowid, val in rows:
                    out.execute(f'UPDATE "{t}" SET "{c}"=? WHERE rowid=?', (mapper.mask(kind, val), rowid))
                    seen.add(str(val))
                masked_cols[f"{t}.{c}"] = {"kind": kind, "distinct_masked": len(seen)}
        out.commit()
        out.execute("VACUUM")  # rebuild the file so no freed page retains original values
        residual = verify(out_path, prof)
    finally:
        out.close()
    manifest = {"tool": "safesample", "version": "0.1.1", "seed": seed,
                "source": str(src_path), "output": str(out_path),
                "masked_columns": masked_cols, "keep_columns": sorted(keep),
                "verification": residual}
    return manifest

def verify(db_path, prof=None):
    """Re-scan a scrubbed DB: residual strong-shape values in unmasked
    columns, plus columns that were never verified (listed honestly)."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    findings, unverified = [], []
    try:
        prof = prof or profile(con)
        for t in _tables(con):
            for c in _columns(con, t):
                kind = prof.get(t, {}).get(c)
                vals = [r[0] for r in con.execute(f'SELECT "{c}" FROM "{t}" WHERE "{c}" IS NOT NULL LIMIT 500')]
                if kind:
                    bad = sum(1 for v in vals if isinstance(v, str) and (_EMAIL_RE.match(v) and "example.invalid" not in v or _JWT_RE.match(v)))
                    if bad: findings.append({"table": t, "column": c, "residual_shape_values": bad})
                else:
                    strs = [v for v in vals if isinstance(v, str) and v]
                    if strs:
                        strong = sum(1 for v in strs if _JWT_RE.match(v) or _EMAIL_RE.match(v))
                        if strong: findings.append({"table": t, "column": c, "residual_shape_values": strong})
                        else: unverified.append(f"{t}.{c}")
    finally:
        con.close()
    return {"findings": findings, "unverified_columns": sorted(unverified),
            "note": "Unverified columns held ordinary-looking text and were not certified PII-free."}

def proof_note(manifest):
    lines = ["# SafeSample proof note", "",
             f"Source: {manifest['source']}", f"Output: {manifest['output']}", f"Seed: {manifest['seed']}", "",
             "## Masked columns", ""]
    if manifest["masked_columns"]:
        for tc, info in sorted(manifest["masked_columns"].items()):
            lines.append(f"- {tc}: kind={info['kind']}, distinct values masked={info['distinct_masked']}")
    else:
        lines.append("- none detected")
    v = manifest["verification"]
    lines += ["", "## Verification", ""]
    lines.append(f"- Residual PII-shaped values in masked columns: {len(v['findings'])} finding(s)")
    for f in v["findings"]: lines.append(f"  - {f['table']}.{f['column']}: {f['residual_shape_values']} value(s)")
    lines.append(f"- Unverified columns (ordinary-looking text; NOT certified PII-free): {len(v['unverified_columns'])}")
    for c in v["unverified_columns"]: lines.append(f"  - {c}")
    lines += ["", "Deterministic masking: the same original value maps to the same masked value, so joins and uniqueness survive. "
              "This note reports residual risk honestly; it does not certify the snapshot safe for any particular use.", ""]
    return "\n".join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser(prog="safesample", description="Scrub a SQLite database into an agent-safe sample with a manifest and proof note.")
    ap.add_argument("src"); ap.add_argument("--out", required=True)
    ap.add_argument("--manifest"); ap.add_argument("--seed", default="safesample-v1")
    ap.add_argument("--keep-column", action="append", default=[], metavar="TABLE.COLUMN")
    args = ap.parse_args(argv)
    m = scrub(args.src, args.out, seed=args.seed, keep=set(args.keep_column))
    mp = args.manifest or (str(args.out) + ".manifest.json")
    _Path(mp).write_text(json.dumps(m, indent=1))
    _Path(str(mp) + ".md").write_text(proof_note(m))
    print(json.dumps({"output": m["output"], "manifest": mp,
                      "masked_columns": len(m["masked_columns"]),
                      "findings": len(m["verification"]["findings"]),
                      "unverified_columns": len(m["verification"]["unverified_columns"])}))
    return 0

if __name__ == "__main__": raise SystemExit(main())
