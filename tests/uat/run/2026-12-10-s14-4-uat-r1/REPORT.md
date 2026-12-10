# UAT r1, Story 14.4 (head cc947cda), FreeCAD 26.3 in fcb-desktop

| Item | Verdict |
|---|---|
| U1 prefs page | PASS |
| U2 menu-opened dialog, reads | PASS |
| U3 script-opened dialog (D-3) | PASS (structured detail of the 35 s TIMEOUT not visible, see notes) |
| U4 long script, timeout_s bounds | PASS |
| U5 TC-10-12 exit line once (D-5) | PASS |

## U1
Page "FreeCAD Buddy" shows "Queue limit 60 s" and "script_exec maximum timeout 600 s". Evidence u1-prefs-buddy.png. Dismissed with Cancel token; list_windows showed only main window.
Odd: background clicks on the tree item gave a stale screenshot; a foreground pixel click on the expand arrow was needed to show the page (foreground used for that tree click only).

## U2
Dialog up (list_windows showed Preferences). query_tree_summary OK 0.19 s; document_list OK 0.06 s. Evidence u2-menu-dialog.png (shows Preferences General page, painted). Dismissed by Cancel token (new list_windows not run right after; U3 start showed only a new dialog id). Log u2.log. Report View showed "Cannot find icon: preferences-freecad_buddy" (cosmetic).

## U3
(a) script_exec OK, value_repr 'scheduled', 0.13 s.
(c) query_tree_summary: TIMEOUT 35.11 s. Text-only reply: "TIMEOUT: listener read timed out. The call may still be running in FreeCAD. Do not re-send a mutation until a query_* read shows the document state." No `started:false` claim. Structured marshal_timeout / maybe_still_running fields NOT observable (tool returns no structuredContent). I did not time a separate document_list for this step: the next document_list (c2) returned bridge.busy in 5.1 s.
(d) document_list: TIMEOUT 5.07 s, detail.code bridge.busy, data.started false (c2 identical, 5.10 s).
Dialog dismissed by Cancel token (s0000000a:2142), after which list_windows showed only main window. Then document_list OK and query_capabilities OK (0.2 s each). Evidence u3-script-dialog.png (Preferences General page painted), u3-after.png (main window, doc tc1209m tab, no dialog). Full envelopes in u3.log, u3-after.log.

## U4
(a) OK, value_repr 'slept 45', 45.11 s. (b) timeout_s 601 INVALID_INPUT 0.08 s, "above the operator maximum of 600 s (ScriptExecMaxTimeout)". (c) timeout_s 0 INVALID_INPUT 0.06 s, "must be above 0". (d) timeout_s 600 OK 0.06 s. Log u4.log.

## U5
Killed pid 10123 after 7 s. In-flight script_exec returned WORKER_CRASHED ("listener connection dropped") after 6.59 s (inside 180 s). Port 8765: LISTEN gone within 2 s of kill. tools/list after: mcp HTTP code 000 (connection refused). Proxy log (u5-mcp-proxy.log): grep -c "the MCP proxy exits and frees port 8765" = 1; contains WARNING "listener connection dropped during script_exec". rpc-10123.json parses as JSON; then removed. Restart: pid 10472, healthz OK, tools/list 56. document_open golden OK; Show All Objects pressed via View > Visibility leaf token; view_fit_viewport OK (ratio 0.95). u5-after.png: window painted, title "* box-10-20-30", Box in tree, grey box drawn whole in isometric view framed, no modal. Not run: pre-kill open/frame/before screenshot (not in my brief).

## End state
FreeCAD pid 10472, document_list empty, no dialog or menu (end-state.png: empty Part Design window with Start tab and the in-page "Welcome to FreeCAD" first-run panel (not a dialog)). Container left running.
