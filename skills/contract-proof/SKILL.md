---
name: contract-proof
description: Use when writing or reviewing webhook receivers or API integrations and you need executable fixtures proving valid acceptance and invalid-signature/raw-body/replay rejection.
---

# Contract Proof

Generated integration code often re-serialises bodies before signature checks or skips replay protection; fixtures must catch that.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/contract-proof:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from contract_proof import generate_cases, run_cases, receiver
spec = {'provider': 'example', 'signature_header': 'X-Sig', 'source_url': 'https://example.invalid/docs', 'docs_version': '2026-01', 'sample_payload': {'id': 'evt_1'}}
gen = generate_cases(spec)
print(gen['status'], [c['name'] for c in gen['cases']])
```

## Worked example

```python
from contract_proof import sign, verify
s = sign(b'hello', 'test-secret')
print(verify(b'hello', s, 'test-secret'), verify(b'hell0', s, 'test-secret'))
```

Expected: without provenance the status is `unresolved` and no cases are generated — provider behaviour is never invented from memory.

## Limits

- v1 covers HMAC-SHA256 webhook signatures (hex/base64) with optional replay tolerance; composite schemes are spec-extension work.
- Use throwaway test secrets in fixtures; reference real secrets by env-var name only.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/contract-proof -v
```
