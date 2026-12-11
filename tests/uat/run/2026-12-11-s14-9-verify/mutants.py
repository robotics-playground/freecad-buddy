"""Mutant table: id -> (file, old, new). Applied to a copy of the export."""
import pathlib, sys

F = "src/freecad_buddy/usecases/freeze.py"
T = "src/freecad_buddy/usecases/transaction.py"
G = "src/freecad_buddy/hosts/gui_addon/gui_session.py"
C = "src/freecad_buddy/hosts/tool_catalog.py"
Q = "src/freecad_buddy/usecases/queries.py"

MUTANTS = {
    "M1-toggle-matching": [(F,
        "if name not in errors and shim.is_frozen(document.getObject(name)) != frozen",
        "if name not in errors")],
    "M2-no-finally-restore": [(F,
        """    state = port.capture(document)
    try:
        port.select_only(document, names)
        port.run_command(TOGGLE_COMMAND)
    finally:
        try:""",
        """    state = port.capture(document)
    if True:
        port.select_only(document, names)
        port.run_command(TOGGLE_COMMAND)
    if True:
        try:""")],
    "M3-toggle-error": [(F,
        "if name not in errors and shim.is_frozen",
        "if shim.is_frozen")],
    "M4a-batch-step": [(C,
        """            table[spec.name] = fn
    return table""",
        """            table[spec.name] = fn
    table["feature_freeze"] = freeze.feature_freeze
    return table""")],
    "M4b-preview-op": [(C,
        """    table[batch.TOOL] = _preview_batch(table, _step_schemas())
    return table""",
        """    table[batch.TOOL] = _preview_batch(table, _step_schemas())
    table["feature_freeze"] = freeze.feature_freeze
    return table""")],
    "M5-restore-unproven": [(T,
        """        document = exc.document
        report["explanation"] = f"{report['explanation']}; {exc}\"""",
        """        document = exc.document
        _restore_gui(gui_state, document)
        report["explanation"] = f"{report['explanation']}; {exc}\"""")],
    "M6-clear-modified-always": [(G,
        "if modified and state.modified is False:",
        "if modified:")],
    "M7-status-raw-freezed": [(Q,
        "if getter is None or shim.is_frozen(obj):",
        "if getter is None:")],
    "M8-unfreeze-no-unverified": [(F,
        "registry.mark_unverified(handle, toggled, document)",
        "pass")],
}

def apply(root, mid):
    for rel, old, new in MUTANTS[mid]:
        p = pathlib.Path(root) / rel
        text = p.read_text()
        assert text.count(old) == 1, (mid, rel, text.count(old))
        p.write_text(text.replace(old, new))

if __name__ == "__main__":
    if sys.argv[1] == "list":
        print("\n".join(MUTANTS))
    else:
        apply(sys.argv[1], sys.argv[2])
