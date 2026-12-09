# UAT run 2026-12-09-s14-3-uat-r1 (TC-S143-smoke)

Preconditions: PASS. fcb-freecad status pids 12314; healthz freecad_pid 12314; document_list 0 open; window pid=12314, window_id=39845977, title "FreeCAD 26.3.0".

## TC-S143-01: PASS
- query_capabilities: status OK, freecad_version 26.3.0
- document_create: OK, handle fcb-doc:a49jtbqGb11UUop4qrndcA
- feature_part_primitive BracketBlank: OK
- view_fit_viewport: OK
- query_mass_properties: OK, volume 8000 mm^3, is_valid true
- get_window_state query BracketBlank: returned_element_count 6 (>=1), labels: tree items "BracketBlank" (x2) plus ancestors; total_element_count 650; screenshot_file_path /repo/tests/uat/run/2026-12-09-s14-3-uat-r1/01-box-on-26.3.png
- verify_state: satisfied (matches 2)
- 01-box-on-26.3.png: 273590 bytes (> 10 kB). Host listing was briefly empty right after the call (mount sync lag), then showed the file.
- Cleanup: document_close OK; document_list "0 open document(s)."

## TC-S143-02: PASS
- document_create s143_close_probe: OK, fcb-doc:DvuCHhpDfjIn8yEzlRYbCg
- feature_part_primitive CloseProbe: OK
- verify_state CloseProbe: satisfied (matches 2)
- document_close: OK; document_list "0 open document(s)."
- get_window_state query CloseProbe: returned_element_count 0, total_element_count 331 (> 100); screenshot /repo/tests/uat/run/2026-12-09-s14-3-uat-r1/02-after-close.png
- verify_state frame label_contains Start: satisfied (frame "Start")
- 02-after-close.png size: 250755 bytes (> 10 kB)
- Cleanup: none needed.
Screenshot content not judged; lead reads it.
