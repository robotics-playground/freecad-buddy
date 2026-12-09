# Report: UAT run 2026-12-09-s14-3b-uat-r1

Full suite, FreeCAD 26.3.0 in `fcb-desktop`. Phases P1-P14 on the image of `4495be7b`; reruns RR1/RR2 on the image of `f7cce5d1` (selective rerun of the fixed cases and the D-1/D-2 cases, lead choice; product diff `4495be7b..f7cce5d1` is `usecases/sketches.py` datum guard and `usecases/features.py` profile hide). Runner R0 seed 2276065224 (drawn), R0b seed 331533412 (drawn). Case fixes and lead regrades: `lead-notes.md`.

| Scenario | Priority | Final verdict | Graded in |
|---|---|---|---|
| TC-01-01 | Critical | PASS | phase-P1.md |
| TC-01-02 | Critical | PASS | phase-P1.md |
| TC-01-03 | Critical | PASS | phase-RR1.md |
| TC-01-04 | Critical | PASS | phase-P1.md |
| TC-01-05 | High | PASS | phase-RR1.md |
| TC-01-06 | Critical | PASS | phase-P1.md |
| TC-01-07 | Critical | PASS | phase-P1.md |
| TC-01-08 | Critical | PASS | phase-P1.md |
| TC-01-09 | High | PASS | phase-P1.md |
| TC-01-10 | High | PASS | phase-P1.md |
| TC-01-11 | High | PASS | phase-RR1.md |
| TC-01-12 | High | PASS | phase-P1.md |
| TC-01-13 | Medium | PASS | phase-P1.md |
| TC-01-14 | High | PASS | phase-P1.md |
| TC-01-15 | Critical | PASS | phase-P1.md |
| TC-02-01 | Critical | PASS | phase-P2.md |
| TC-02-02 | Critical | PASS | phase-P2.md |
| TC-02-03 | Critical | PASS | phase-P2.md |
| TC-02-04 | Critical | PASS | phase-P2.md |
| TC-02-05 | Critical | PASS | phase-P2.md |
| TC-02-06 | Critical | PASS | phase-P2.md |
| TC-02-07 | High | PASS | phase-P2.md |
| TC-02-08 | High | PASS (lead regrade on tc-02-08-rr-diag-zoomout2.png after case fix) | phase-RR1.md + lead |
| TC-02-09 | Critical | PASS | phase-P2.md |
| TC-02-10 | High | PASS | phase-P2.md |
| TC-02-11 | High | PASS | phase-P2.md |
| TC-02-12 | High | PASS | phase-P2.md |
| TC-02-13 | Medium | NOT RUN (harness limit: no colour-emoji font in the image; U+1F527 draws as tofu, CJK fine) | phase-P2.md + lead |
| TC-02-14 | Medium | PASS | phase-P2.md |
| TC-02-15 | Critical | PASS | phase-P2.md |
| TC-02-16 | Critical | PASS | phase-P2.md |
| TC-02-17 | Critical | PASS | phase-P2.md |
| TC-02-18 | Critical | PASS | phase-P2.md |
| TC-03-01 | Critical | PASS | phase-P3b.md |
| TC-03-02 | Critical | PASS | phase-P3.md |
| TC-03-03 | High | PASS | phase-P3.md |
| TC-03-04 | Critical | PASS | phase-P3b.md |
| TC-03-05 | Critical | PASS | phase-P3.md |
| TC-03-06 | Critical | PASS | phase-P3.md |
| TC-03-07 | Critical | PASS | phase-P3.md |
| TC-03-08 | High | PASS | phase-P3.md |
| TC-03-09 | Critical | PASS | phase-P3b.md |
| TC-03-10 | High | PASS | phase-P3.md |
| TC-03-11 | High | PASS | phase-P3.md |
| TC-03-12 | Critical | PASS | phase-P3.md |
| TC-03-13 | Critical | PASS | phase-P3.md |
| TC-03-14 | High | PASS | phase-P3.md |
| TC-03-15 | High | PASS | phase-RR1.md |
| TC-03-16 | Critical | PASS | phase-P3.md |
| TC-03-17 | Critical | PASS | phase-P3b.md |
| TC-03-18 | Critical | PASS | phase-P3.md |
| TC-03-19 | Critical | PASS | phase-P3b.md |
| TC-03-20 | Critical | PASS | phase-P3.md |
| TC-03-21 | High | PASS | phase-P3.md |
| TC-04-01 | Critical | PASS | phase-P4.md |
| TC-04-02 | Critical | PASS | phase-P4.md |
| TC-04-03 | Critical | PASS | phase-P4.md |
| TC-04-04 | High | PASS | phase-P4.md |
| TC-04-05 | Critical | PASS | phase-RR1.md |
| TC-04-06 | Critical | PASS | phase-P4.md |
| TC-04-07 | Critical | PASS | phase-P4.md |
| TC-04-08 | High | PASS | phase-P4.md |
| TC-04-09 | Critical | PASS | phase-P4.md |
| TC-04-10 | Critical | PASS | phase-P4.md |
| TC-04-11 | Critical | PASS | phase-P4.md |
| TC-04-12 | Critical | PASS | phase-P4.md |
| TC-04-13 | Critical | PASS | phase-P4.md |
| TC-04-14 | Critical | PASS | phase-P4.md |
| TC-04-15 | High | PASS | phase-P4.md |
| TC-04-16 | Critical | PASS | phase-P4.md |
| TC-04-17 | Critical | PASS | phase-P4.md |
| TC-04-18 | High | PASS | phase-P4.md |
| TC-04-19 | High | PASS | phase-P4.md |
| TC-04-20 | Medium | PASS | phase-P4.md |
| TC-04-21 | Critical | PASS | phase-P4.md |
| TC-04-22 | Critical | PASS | phase-P4.md |
| TC-04-23 | Critical | PASS | phase-P4.md |
| TC-04-24 | Critical | PASS | phase-P4.md |
| TC-05-01 | Critical | PASS | phase-P5.md |
| TC-05-02 | Critical | PASS | phase-P5.md |
| TC-05-03 | Critical | PASS | phase-P5.md |
| TC-05-04 | High | PASS | phase-P5.md |
| TC-05-05 | Critical | PASS | phase-P5.md |
| TC-05-06 | Critical | PASS (conditional, not exercised) | phase-P5.md |
| TC-05-07 | Critical | PASS | phase-RR1.md |
| TC-05-08 | Critical | PASS (runner scope) | phase-P5.md |
| TC-05-09 | Critical | PASS | phase-RR1.md |
| TC-05-10 | Critical | PASS | phase-P5.md |
| TC-05-11 | Critical | PASS | phase-P5.md |
| TC-05-12 | Critical | PASS | phase-P5.md |
| TC-05-13 | High | PASS | phase-P5.md |
| TC-05-14 | High | PASS (runner scope) | phase-P5.md |
| TC-05-15 | Critical | PASS (runner scope) | phase-P5.md |
| TC-05-16 | Critical | PASS (lead regrade on tc-05-16-rr-after.png after Then fix) | phase-RR1.md + lead |
| TC-05-17 | Critical | PASS | phase-P5.md |
| TC-05-18 | Critical | PASS (degraded form; build-gated form not exercised) | phase-P5.md |
| TC-06-01 | Critical | PASS | phase-P6.md |
| TC-06-02 | Critical | PASS | phase-P6.md |
| TC-06-03 | Critical | PASS | phase-P6.md |
| TC-06-04 | High | PASS | phase-P6.md |
| TC-06-05 | High | PASS | phase-P6.md |
| TC-06-06 | Critical | PASS | phase-P6.md |
| TC-06-07 | High | PASS | phase-P6.md |
| TC-06-08 | High | PASS | phase-P6.md |
| TC-06-09 | Critical | PASS | phase-P6.md |
| TC-06-10 | Critical | PASS | phase-P6.md |
| TC-06-11 | Critical | BLOCKED (no host with render = none) | phase-P6.md |
| TC-06-12 | Medium | PASS (lead regrade: native grab, harness limit removed) | phase-RR1.md + lead |
| TC-07-01 | Critical | PASS | phase-P7.md |
| TC-07-02 | High | PASS | phase-P7.md |
| TC-07-03 | Critical | PASS | phase-P7.md |
| TC-07-04 | Critical | PASS | phase-P7.md |
| TC-07-05 | Critical | PASS | phase-P7.md |
| TC-07-06 | Critical | PASS | phase-P7.md |
| TC-07-07 | Critical | PASS | phase-P7.md |
| TC-07-08 | Critical | PASS | phase-P7.md |
| TC-07-09 | Critical | PASS | phase-P7.md |
| TC-07-10 | High | PASS | phase-P7.md |
| TC-07-11 | High | PASS | phase-P7.md |
| TC-07-12 | Medium | PASS | phase-P7.md |
| TC-07-13 | High | PASS | phase-P7.md |
| TC-07-14 | Medium | PASS | phase-P7.md |
| TC-07-15 | Medium | PASS | phase-P7.md |
| TC-07-16 | Critical | PASS | phase-RR1.md |
| TC-07-17 | Critical | PASS | phase-P7.md |
| TC-07-18 | Critical | PASS | phase-P7.md |
| TC-07-19 | Critical | PASS | phase-P7.md |
| TC-07-20 | Critical | PASS | phase-P7.md |
| TC-07-21 | Critical | PASS | phase-P7.md |
| TC-08-01 | Critical | PASS | phase-P8.md |
| TC-08-02 | Critical | PASS | phase-P8.md |
| TC-08-03 | Critical | PASS | phase-P8.md |
| TC-08-04 | High | PASS | phase-P8.md |
| TC-08-05 | Medium | PASS | phase-P8.md |
| TC-08-06 | Critical | PASS | phase-P8.md |
| TC-08-07 | Critical | PASS | phase-P8.md |
| TC-08-08 | Critical | PASS | phase-P8.md |
| TC-08-09 | Critical | PASS | phase-P8.md |
| TC-08-10 | Critical | PASS | phase-P8.md |
| TC-08-11 | Critical | PASS | phase-P8.md |
| TC-08-12 | High | PASS | phase-P8.md |
| TC-08-13 | Critical | PASS | phase-P8.md |
| TC-08-14 | Critical | PASS | phase-P8.md |
| TC-08-15 | Critical | PASS | phase-P8.md |
| TC-08-16 | Critical | PASS | phase-P8.md |
| TC-08-17 | Critical | PASS | phase-RR2.md |
| TC-08-18 | Critical | PASS | phase-P8.md |
| TC-08-19 | High | PASS | phase-RR2.md |
| TC-08-20 | High | PASS | phase-P8.md |
| TC-08-21 | Critical | NOT RUN (open-transaction Then) | phase-P8.md |
| TC-09-01 | Critical | PASS | phase-P9.md |
| TC-09-02 | Critical | PASS | phase-P9.md |
| TC-09-03 | Critical | PASS | phase-P9.md |
| TC-09-04 | Critical | PASS | phase-P9.md |
| TC-09-05 | Critical | PASS | phase-P9.md |
| TC-09-06 | High | PASS | phase-P9.md |
| TC-09-07 | High | PASS | phase-P9.md |
| TC-09-08 | High | PASS | phase-P9.md |
| TC-09-09 | Medium | PASS | phase-P9.md |
| TC-09-10 | Medium | PASS | phase-P9.md |
| TC-09-11 | High | PASS | phase-P9.md |
| TC-09-12 | Critical | PASS | phase-P9.md |
| TC-09-13 | Critical | PASS | phase-P9.md |
| TC-09-14 | Critical | PASS | phase-P9.md |
| TC-09-15 | Critical | PASS | phase-P9.md |
| TC-09-16 | Critical | PASS | phase-P9.md |
| TC-09-17 | Critical | PASS | phase-P9.md |
| TC-09-18 | Critical | PASS | phase-P9.md |
| TC-09-19 | High | PASS | phase-P9.md |
| TC-09-20 | Critical | PASS | phase-P9.md |
| TC-09-21 | High | PASS | phase-P9.md |
| TC-09-22 | Critical | PASS | phase-P9.md |
| TC-09-23 | Critical | PASS | phase-P9.md |
| TC-10-01 | Critical | PASS | phase-P10.md |
| TC-10-02 | High | PASS | phase-P10.md |
| TC-10-03 | Critical | PASS | phase-P10.md |
| TC-10-04 | High | PASS | phase-P10.md |
| TC-10-05 | High | PASS | phase-P10.md |
| TC-10-06 | High | PASS | phase-P10.md |
| TC-10-07 | Critical | PASS | phase-P10.md |
| TC-10-08 | Critical | PASS | phase-P10.md |
| TC-10-09 | Critical | PASS | phase-P10.md |
| TC-10-10 | Critical | PASS | phase-P10.md |
| TC-10-11 | High | PASS | phase-P10.md |
| TC-10-12 | Critical | FAIL (product defect D-5, routed to Story 14.4: proxy exit line logged twice) | phase-RR2.md + lead |
| TC-10-13 | Critical | PASS | phase-P10.md |
| TC-10-14 | High | PASS | phase-P10.md |
| TC-11-01 | Critical | PASS | phase-P11.md |
| TC-11-02 | Critical | PASS | phase-P11.md |
| TC-11-03 | Critical | PASS | phase-RR2.md |
| TC-11-04 | Critical | PASS | phase-RR2.md |
| TC-11-05 | Critical | PASS | phase-P11.md |
| TC-11-06 | Critical | PASS | phase-P11.md |
| TC-11-07 | High | PASS | phase-P11.md |
| TC-11-08 | Critical | PASS | phase-P11.md |
| TC-11-09 | High | PASS | phase-P11.md |
| TC-11-10 | Critical | PASS | phase-P11.md |
| TC-11-11 | Critical | PASS | phase-P11.md |
| TC-11-12 | Critical | PASS | phase-P11.md |
| TC-11-13 | Critical | PASS | phase-P11.md |
| TC-11-14 | Critical | PASS | phase-P11.md |
| TC-11-15 | Critical | PASS | phase-P11.md |
| TC-11-16 | High | PASS | phase-P11.md |
| TC-11-17 | Critical | PASS | phase-P11.md |
| TC-11-18 | Critical | PASS | phase-P11.md |
| TC-11-19 | Critical | PASS | phase-P11.md |
| TC-12-01 | Critical | PASS | phase-P12.md |
| TC-12-02 | Critical | PASS | phase-P12.md |
| TC-12-03 | Critical | PASS | phase-P12.md |
| TC-12-04 | Critical | PASS | phase-P12.md |
| TC-12-05 | Critical | PASS | phase-P12.md |
| TC-12-06 | Critical | PASS | phase-P12.md |
| TC-12-07 | High | PASS | phase-P12.md |
| TC-12-08 | High | PASS | phase-P12.md |
| TC-12-09 | High | FAIL (product defect D-3, routed to 14.4) | phase-P12.md + lead |
| TC-12-10 | Medium | PASS | phase-P12.md |
| TC-12-11 | Medium | PASS | phase-P12.md |
| TC-12-12 | Medium | PASS | phase-P12.md |
| TC-12-13 | Critical | PASS | phase-P12.md |
| TC-12-14 | Critical | PASS | phase-P12.md |
| TC-12-15 | Critical | PASS | phase-P12.md |
| TC-13-01 | Critical | PASS | phase-P13.md |
| TC-13-02 | Critical | PASS | phase-RR2.md |
| TC-13-03 | Critical | PASS (lead regrade: render added no *, toggle set it) | phase-RR2.md + lead |
| TC-13-04 | Critical | PASS | phase-P13.md |
| TC-13-05 | High | PASS | phase-P13.md |
| TC-13-06 | Critical | PASS | phase-P13.md |
| TC-13-07 | High | PASS | phase-P13.md |
| TC-13-08 | Critical | PASS | phase-P13.md |
| TC-13-09 | Critical | PASS (lead regrade: corrected Then, golden opens visible on 26.3) | phase-RR2.md + lead |
| TC-13-10 | Critical | PASS | phase-P13.md |
| TC-13-11 | Critical | PASS | phase-P13.md |
| TC-13-12 | Critical | PASS | phase-P13.md |
| TC-13-13 | High | PASS | phase-P13.md |
| TC-13-14 | Critical | PASS | phase-RR2.md |
| TC-13-15 | Critical | PASS | phase-P13.md |
| TC-13-16 | Critical | PASS | phase-P13.md |
| TC-13-17 | High | PASS | phase-P13.md |
| TC-13-18 | High | PASS | phase-P13.md |
| TC-14-01 | Critical | PASS | phase-P14.md |
| TC-14-02 | Critical | PASS | phase-P14.md |
| TC-14-03 | Critical | PASS | phase-P14.md |
| TC-14-04 | Critical | PASS | phase-P14.md |
| TC-14-05 | Critical | PASS | phase-P14.md |
| TC-14-06 | Critical | PASS | phase-P14.md |
| TC-14-07 | Critical | PASS | phase-P14.md |
| TC-14-08 | High | PASS | phase-P14.md |
| TC-14-09 | High | PASS | phase-P14.md |
| TC-14-10 | Critical | PASS | phase-P14.md |
| TC-14-11 | Critical | PASS | phase-P14.md |
| TC-14-12 | High | PASS | phase-P14.md |
| TC-14-13 | High | FAIL (test-case defect: box-10-20-30 never makes the width bind without an MDI scrollbar in the 1600x949 window; 640 px ratio 1.01 with scrollbar, 800 px ratio 0.95; needs a wide model) | phase-RR2.md + lead |
| TC-14-14 | High | PASS | phase-P14.md |
| TC-14-15 | High | PASS | phase-P14.md |
| TC-14-16 | Critical | PASS | phase-P14.md |
| TC-15-01 | Critical | PASS | phase-P14.md |
| TC-15-02 | Critical | PASS | phase-P14.md |
| TC-15-03 | High | PASS | phase-P14.md |
| TC-15-04 | Critical | PASS | phase-P14.md |
| TC-15-05 | Critical | PASS | phase-P14.md |
| TC-15-06 | Critical | PASS | phase-P14.md |
| TC-15-07 | High | PASS | phase-P14.md |
| TC-16-01 | Critical | PASS | phase-P12.md |
| TC-16-02 | Critical | PASS | phase-P12.md |
| TC-16-03 | Critical | PASS | phase-P12.md |
| TC-16-04 | Critical | FAIL (product defect D-4, routed to Story 14.9: tree expanded, selection moved, title * after a proven rollback) | phase-RR2.md + lead |
| TC-16-05 | High | NOT RUN (harness limit: absolute timing under Rosetta; median overhead 10.24 s vs 10 s, repeat 9.60 s) | phase-RR2.md + lead |
| TC-16-06 | High | PASS | phase-RR2.md |
| TC-16-07 | High | PASS | phase-P12.md |
| TC-17-01 | High | PASS | phase-P6.md |
| TC-18-01 | Critical | PASS | phase-P6.md |
| TC-18-02 | Critical | PASS | phase-P6.md |
| TC-18-03 | Critical | PASS | phase-RR2.md |
| TC-18-04 | High | PASS | phase-P6.md |
| TC-20-01 | High | PASS | phase-P10.md |
| TC-20-02 | High | PASS | phase-P10.md |
| TC-21-01 | Critical | PASS | phase-P10.md |
| TC-21-02 | Critical | PASS | phase-P10.md |
| TC-21-03 | High | PASS | phase-P10.md |
| TC-21-04 | High | PASS | phase-P10.md |
| TC-99-01 | Critical | FAIL as documented (expected, Gate 2) | phase-P6.md |
| TC-99-02 | Critical | FAIL as documented (expected, Gate 2) | phase-P6.md |
| TC-99-04 | Critical | FAIL as documented (expected, Gate 2) | phase-P6.md |
| TC-99-05 | Critical | FAIL as documented (expected, Gate 2) | phase-P6.md |
| TC-99-06 | Critical | FAIL as documented (expected, Gate 2) | phase-P6.md |
