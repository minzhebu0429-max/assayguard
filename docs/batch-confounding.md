# Worked example: pooled controls hide batch imbalance

Consider a synthetic study designed to include both control and treatment in every batch. Three control samples were acquired in batch 1, and three treated samples in batch 2. Both groups look complete after pooling, but batch and treatment are confounded: no paired batch comparison exists. This is illustrative fictional data, not a real result.

```bash
python skills/assayguard/scripts/audit.py examples/batch-confounded.csv --spec examples/batch-design.json
```

The auditor should return exit code 2, with `missing_groups_in_experiment` for both batches and `missing_reference_in_experiment` for batch 2. It does not compute a p-value, adjust batch effects, or claim the study is invalid merely because a different design (e.g. randomized blocks) was intended. The investigator must confirm acquisition and design before analysis.

Use `require_groups_per_experiment` only when the experiment was actually planned that way. By default, the CLI pools group coverage across recorded experiments; not all studies have within-batch controls. A missing experiment or analyte that is entirely absent from the table remains undetectable without an external acquisition inventory.
