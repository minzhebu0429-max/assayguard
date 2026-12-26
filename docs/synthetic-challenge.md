# Same table, different design: synthetic audit challenge

**What this adds:** existing unit tests check rules and worked examples illustrate individual issues. This reader-oriented challenge shows how identical measurement bytes can produce different structural decisions when study-design assertions change, and why neither rows nor the sum of per-endpoint candidate counts is independent n. It is a transparent self-authored regression exercise, not a held-out, externally preregistered or independent validation.

Plan [synthetic scenario plan](../examples/synthetic_challenge_plan.json) declared five fictional tables, seven scenarios, expected findings (including repeated codes), status, exit codes, all group summaries and provisional flags **before the runner was executed**. Frozen plan SHA-256: `d717da941b45aa2dcc7f2cfe20dbc3e954f72e03b76525e4c2b577de6c46f586`. Core pinned to commit `d24d065053e26f2f5cc578363af8fc799845cce6`, audit blob `b5ee1043179c4b706a3ab06dff32713598013d7f`. No external data, models, installations or network calls.

| Case | Assumption / change | Naive rows | Candidate n (control / treated) | Expected → observed | Findings observed |
|---|---|---:|---|---|---|
| A | confirmed; 3 technical repeats | 12 | 2 / 2 | pass → pass | none |
| B | identical A bytes, unit unconfirmed | 12 | 2 / 2 provisional | blocked → blocked | experimental_unit_unconfirmed |
| C | variable technical replication allowed | 8 | 2 / 2 | pass → pass | unequal_technical_repeats (warning) |
| D | identical C bytes, exactly 2 repeats planned | 8 | 2 / 2 provisional | blocked → blocked | same warning + unexpected_technical_repeats ×2 |
| E | both 24h and 48h readouts on same cultures | 16 | 2 / 2 **per endpoint** | pass → pass | none |
| F | two matched sets of treated/control cultures | 8 | 2 / 2, paired | pass → pass | none |
| G | one treated partner absent; both groups represented | 6 | 2 / 1 provisional | blocked → blocked | incomplete_or_ambiguous_pair |

**All seven predeclared outcomes matched**, including exact code multiplicity and group counts. A/B and C/D raw CSV SHA-256 each match within the pair. The row count is purely illustrative, not a comparison to another auditor.

For E, four unique culture IDs recur across two endpoints; do not sum per-endpoint counts or assume independent observations across time. For F, there are two matched sets, not four independent donor sets; the actual paired analysis remains outside the audit. A and C do not establish that the investigator's design assertion is true. A pass does not test instrument accuracy, assay validity, model choice, or statistical power. Count mismatches can be legitimate under a different explicit study design. Entirely absent samples and experiments require separate acquisition records. These intentionally selected scenarios cannot estimate real-world accuracy, false positive rates, or time saved.

## Reproduce

From the repository root, using Python 3.11+ and the pinned auditor bytes (standard library only):

```sh
python examples/reproduce_synthetic_challenge.py --audit-script skills/assayguard/scripts/audit.py
```

The runner rejects other core bytes instead of silently recalculating expectations. The [reproduce script](../examples/reproduce_synthetic_challenge.py) prints exact expected and observed results. A core hash mismatch means the script differs from the version for which the cases were declared; obtain the pinned core to reproduce instead of interpreting the mismatch as an audit failure. It writes only temporary synthetic inputs and prints the JSON. Exit 0 = all declared checks matched; exit 2 = at least one mismatched. No core changes.

## 中文摘要

这不是准确率榜单，而是一个可复现的研究场景自测：同一张数据表，只因实验单位是否确认、计划重复次数是否明确，审计结论就可能不同。七个预先设定的合成情境均符合声明的结果。16 条跨时点记录不等于 16 名独立样本；同一培养单位的两个时点不能累加候选 n。配对实验中，不同组别记录完整也不能替代配对完整性。实际实验设计必须由研究者确认；审计通过不代表统计或科学有效性。所有数据均为虚构，不评价真实场景正确率、误报率或节省时间。
