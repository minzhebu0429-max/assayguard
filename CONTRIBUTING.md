# Contributing

AssayGuard is for reproducible pre-analysis checks, not clinical decisions. Feedback from researchers, lab managers and analysts is particularly welcome.

## Useful issue reports
- What you expected the audit to detect, what it returned, and which version you used.
- A tiny, synthetic CSV with the same structural issue and (if relevant) a synthetic design specification.
- Whether the CLI or local web interface was used.

Do not upload real patient, participant, laboratory, sample, or proprietary research records. Use anonymous fictional IDs. Never paste credentials, protected protocol records or confidential data into issues.

## Changes
- Preserve original bytes and reports; avoid silent cleanup.
- Add a regression test reproducing the specific issue.
- Run `python -m unittest discover -s tests -v`.
- Document limits and do not describe candidate sample counts as guaranteed independence.
