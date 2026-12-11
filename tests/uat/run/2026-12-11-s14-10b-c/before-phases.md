| Phase | run1-timeline.jsonl | run2-timeline.jsonl |
| --- | --- | --- |
| gate fingerprint | 0.01 | 0.01 |
| snapshot | 2.45 | 2.57 |
| op recompute | 43.28 | 41.51 |
| post-verify | 0.08 | 0.08 |
| abortTransaction | 5.25 | 5.11 |
| recompute after abort | 49.53 | 52.15 |
| proof fingerprint 1 | 28.74 | 29.05 |
| proof fingerprint 2 | 26.62 | 25.97 |
| restore (close + open) | 7.90 | 10.55 |
| recompute after restore | 0.01 | 0.00 |
| total (gate start to audit) | 163.90 | 167.05 |
run1-timeline.jsonl proof fingerprint changed vs gate: [['clip_undercut', 'merge_slot', 'merge_slot_pattern', 'outer_channel', 'outer_channel_pattern'], []]
run2-timeline.jsonl proof fingerprint changed vs gate: [['clip_undercut', 'merge_slot', 'merge_slot_pattern', 'outer_channel', 'outer_channel_pattern'], []]
