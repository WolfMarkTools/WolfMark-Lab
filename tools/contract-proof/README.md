# Contract Proof

Webhook protocol fixtures with mandatory negative tests: generates valid-accept, bad-signature, tampered-raw-body, missing-signature and stale-replay cases from a provider spec (HMAC-SHA256 hex/base64 over the raw body, optional replay tolerance), with source/version provenance. Without provenance the contract is reported unresolved — behaviour is never invented.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from contract_proof import generate_cases
spec = {'signature_header':'X-Sig','source_url':'https://example.invalid/docs','docs_version':'2026-01'}
print(generate_cases(spec)['status'])
```

## Tests

```bash
python3 -m unittest discover -s tools/contract-proof -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
