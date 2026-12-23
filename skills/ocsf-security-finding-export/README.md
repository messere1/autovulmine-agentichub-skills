# OCSF Security Finding Export

Exports security findings and patch-verification records into OCSF Detection Finding (`class_uid=2004`) JSON with a verifiable SHA-256 hash chain.

```bash
python scripts/export_ocsf.py --input examples/sample_findings.json
```
