# ApertureRatio

ApertureRatio records synthetic paired optical measurements and issues reports for accepted fixture configurations. Use a persistent SQLite path across the bench's different shifts.

```sh
python3.11 -B -m aperture_ratio --archive shift.sqlite < fixtures/shift.ndjson
python3.11 -B -m unittest discover -s tests -v
python3.11 -B -m aperture_ratio.workload --capacity 48000 --max-frame
```

[Terminal operations](SPEC.md) describe the capture, allocation, issue and later audit contract. [Archive behavior](docs/ARCHIVE.md) covers original evidence and repeated issues.
