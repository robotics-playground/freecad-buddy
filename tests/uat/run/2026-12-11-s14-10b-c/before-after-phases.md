| Phase | run1-timeline.jsonl | run2-timeline.jsonl | after1-timeline.jsonl | after2-timeline.jsonl |
| --- | --- | --- | --- | --- |
| gate fingerprint | 0.01 | 0.01 | 0.01 | 0.01 |
| snapshot | 2.45 | 2.57 | 2.96 | 3.48 |
| op recompute | 43.28 | 41.51 | 62.25 | 69.67 |
| post-verify | 0.08 | 0.08 | 0.13 | 0.10 |
| abortTransaction | 5.25 | 5.11 | 11.64 | 9.56 |
| recompute after abort | 49.53 | 52.15 | 69.80 | 74.12 |
| proof fingerprint 1 | 28.74 | 29.05 | 0.14 | 0.16 |
| proof fingerprint 2 | 26.62 | 25.97 | 36.06 | 38.34 |
| restore (close + open) | 7.90 | 10.55 | 17.76 | 10.63 |
| recompute after restore | 0.01 | 0.00 | 0.01 | 0.01 |
| total (gate start to audit) | 163.90 | 167.05 | 200.85 | 206.20 |
run1-timeline.jsonl proof fingerprint changed vs gate: [['clip_undercut', 'merge_slot', 'merge_slot_pattern', 'outer_channel', 'outer_channel_pattern'], []]
run2-timeline.jsonl proof fingerprint changed vs gate: [['clip_undercut', 'merge_slot', 'merge_slot_pattern', 'outer_channel', 'outer_channel_pattern'], []]
after1-timeline.jsonl proof fingerprint changed vs gate: [None, []]
after2-timeline.jsonl proof fingerprint changed vs gate: [None, []]
