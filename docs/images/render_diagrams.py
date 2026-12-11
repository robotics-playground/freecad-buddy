"""Write the README diagrams: architecture.svg and checked-change.svg.

Every coordinate is computed here; edit this script, never the SVG, then run:

    uv run python docs/images/render_diagrams.py
"""

import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

C = dict(
    accent="#1565C0",
    accent_soft="#E3F2FD",
    muted="#F2F4F7",
    ink="#37474F",
    border="#B0BEC5",
    subtle="#D8DDE5",
    text="#1F2933",
    text_muted="#5F6B7A",
    card="#FFFFFF",
)
FONT = "'Noto Sans', Arial, Helvetica, sans-serif"
MARGIN = 20
CHAR_WIDTH = 0.55  # estimated glyph width per point of font size (Noto Sans / Arial)


def text_width(text: str, size: float) -> float:
    return len(text) * size * CHAR_WIDTH


def esc(text: str) -> str:
    return text.replace("&", "&#38;").replace("<", "&#60;").replace(">", "&#62;")


class Svg:
    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.out: list[str] = [f'<rect width="{width}" height="{height}" fill="{C["card"]}"/>']

    def text(self, x, y, value, size=12.5, weight="normal", color=None, anchor="middle", style=""):
        fill = color or C["text_muted"]
        self.out.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{style}>'
            f"{esc(value)}</text>"
        )

    def box(self, x, y, w, h, kind, title, lines=()):
        fill, stroke, width, dash = {
            "ours": (C["accent_soft"], C["accent"], 2, ""),
            "ext": (C["muted"], C["ink"], 1.6, ""),
            "wait": (C["card"], C["border"], 1.6, ' stroke-dasharray="5 4"'),
            "exit": (C["muted"], C["subtle"], 1.6, ' stroke-dasharray="5 4"'),
        }[kind]
        self.out.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{width}"{dash}/>'
        )
        widest = max([text_width(title, 14.5)] + [text_width(line, 12.5) for line in lines])
        assert widest + 8 <= w, f"text does not fit in box {title!r}: {widest:.0f} > {w - 8:.0f}"
        block = 18 + 18 * len(lines)
        top = y + (h - block) / 2 + 14
        self.text(x + w / 2, top, title, size=14.5, weight="bold", color=C["text"])
        for index, line in enumerate(lines):
            self.text(x + w / 2, top + 20 + 18 * index, line)
        return dict(
            left=(x, y + h / 2),
            right=(x + w, y + h / 2),
            top=(x + w / 2, y),
            bottom=(x + w / 2, y + h),
            x=x,
            y=y,
            w=w,
            h=h,
        )

    def arrow(self, x1, y1, tx, ty, color=None):
        color = color or C["ink"]
        length = math.hypot(tx - x1, ty - y1)
        ux, uy = (tx - x1) / length, (ty - y1) / length
        bx, by = tx - ux * 12, ty - uy * 12
        px, py = -uy, ux
        self.out.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{color}" '
            'stroke-width="1.6"/>'
        )
        self.out.append(
            f'<polygon points="{tx:.1f},{ty:.1f} {bx + px * 5:.1f},{by + py * 5:.1f} '
            f'{bx - px * 5:.1f},{by - py * 5:.1f}" fill="{color}"/>'
        )

    def h_connector(self, start, end, intent="", protocol="", color=None):
        """A horizontal arrow: bold intent above the line, [PROTOCOL] below it."""
        (x1, y), (x2, _) = start, end
        run = abs(x2 - x1)
        for value, size in ((intent, 12), (protocol, 11.5)):
            if value:
                assert text_width(value, size) + 8 <= run, f"label too long for its run: {value!r}"
        self.arrow(x1, y, x2, y, color)
        middle = (x1 + x2) / 2
        if intent:
            self.text(middle, y - 8, intent, size=12, weight="bold", color=C["text"])
        if protocol:
            self.text(middle, y + 18, protocol, size=11.5)

    def v_connector(self, start, end, label, color=None):
        """A vertical arrow cut around a one-line label seated in the gap."""
        (x, y1), (_, y2) = start, end
        assert y2 - y1 >= 68, "a vertical connector needs 68px to carry a label"
        middle = (y1 + y2) / 2
        color = color or C["ink"]
        self.out.append(
            f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{middle - 16:.1f}" '
            f'stroke="{color}" '
            'stroke-width="1.6"/>'
        )
        self.text(
            x,
            middle + 4,
            label,
            size=12,
            weight="bold",
            color=C["text"],
            style=' font-style="italic"',
        )
        self.arrow(x, middle + 14, x, y2, color)

    def write(self, name: str, description: str) -> None:
        body = "\n  ".join(self.out)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" preserveAspectRatio="xMidYMid meet" '
            f'role="img" aria-label="{esc(description)}">\n  {body}\n</svg>\n'
        )
        (HERE / name).write_text(svg, encoding="utf-8")


def peers(count: int, size: float, span_start: float, span_end: float) -> list[float]:
    gap = (span_end - span_start - count * size) / (count - 1)
    return [span_start + index * (size + gap) for index in range(count)]


def architecture() -> None:
    svg = Svg(1240, 300)
    width, height, top = 190, 100, 30
    xs = peers(4, width, MARGIN, 1240 - MARGIN)
    agent = svg.box(
        xs[0], top, width, height, "ext", "AI agent", ["[MCP client]", "Claude Code or other"]
    )
    proxy = svg.box(
        xs[1], top, width, height, "ours", "MCP proxy", ["[Python process]", "started by the addon"]
    )
    addon = svg.box(
        xs[2],
        top,
        width,
        height,
        "ours",
        "Addon",
        ["[FreeCAD workbench]", "RPC listener, Qt thread"],
    )
    document = svg.box(
        xs[3], top, width, height, "ext", "FreeCAD document", ["[FreeCAD 26.3]", ".FCStd model"]
    )
    svg.h_connector(agent["right"], proxy["left"], "calls typed tools", "[MCP · HTTP :8765]")
    svg.h_connector(proxy["right"], addon["left"], "one call at a time", "[local RPC + token]")
    svg.h_connector(addon["right"], document["left"], "changes and checks", "[FreeCAD Python API]")

    bracket_y = top + height + 22
    left, right = addon["x"], document["x"] + document["w"]
    svg.out.append(
        f'<path d="M{left:.1f},{bracket_y - 6} V{bracket_y} H{right:.1f} V{bracket_y - 6}" '
        f'fill="none" stroke="{C["border"]}" stroke-width="1.6"/>'
    )
    svg.text((left + right) / 2, bracket_y + 18, "Inside the FreeCAD GUI process", size=11.5)

    svg.box(
        proxy["x"],
        200,
        430,
        76,
        "exit",
        "Headless host",
        ["[freecad-buddy serve --mode inline]", "same tools without the GUI, for CI and scripts"],
    )
    svg.write(
        "architecture.svg",
        "An AI agent calls typed MCP tools over HTTP on port 8765. The MCP proxy, a Python process "
        "started by the addon, forwards one call at a time over a token-checked local RPC channel "
        "to "
        "the addon inside the FreeCAD GUI process, which changes and checks the FreeCAD document. "
        "A "
        "headless host serves the same tools without the GUI.",
    )


def checked_change() -> None:
    svg = Svg(1240, 500)
    width, height = 170, 84
    xs = peers(6, width, MARGIN, 1240 - MARGIN)
    row1, row2, row3 = 30, 200, 370
    steps = [
        ("1 Gate", "fingerprint, approval"),
        ("2 Snapshot", "binary backup copy"),
        ("3 Operation", "in one transaction"),
        ("4 Recompute", "FreeCAD rebuilds"),
        ("5 Post-verify", "errors, validity, refs"),
    ]
    boxes = [
        svg.box(xs[i], row1, width, height, "ours", title, [line])
        for i, (title, line) in enumerate(steps)
    ]
    ok = svg.box(xs[5], row1, width, height, "ours", "OK", ["commit, one undo step"])
    for source, target in zip(boxes, boxes[1:] + [ok]):
        svg.h_connector(source["right"], target["left"], "pass" if target is ok else "")

    abort = svg.box(xs[4], row2, width, height - 14, "ours", "Abort", ["undo the transaction"])
    prove = svg.box(xs[3], row2, width, height - 14, "ours", "Prove", ["document = start?"])
    proven = svg.box(
        xs[2], row2, width, height - 14, "exit", "Refused, rolled back", ["proven in place"]
    )
    svg.v_connector(boxes[4]["bottom"], abort["top"], "fail")
    svg.h_connector(abort["left"], prove["right"])
    svg.h_connector(prove["left"], proven["right"], "yes")

    restore = svg.box(xs[3], row3, width, height - 14, "ours", "Restore", ["reopen the snapshot"])
    again = svg.box(xs[2], row3, width, height - 14, "ours", "Prove again", ["document = start?"])
    via = svg.box(
        xs[1], row3, width, height - 14, "exit", "Refused, rolled back", ["via the snapshot"]
    )
    svg.v_connector(prove["bottom"], restore["top"], "no")
    svg.h_connector(restore["left"], again["right"])
    svg.h_connector(again["left"], via["right"], "yes")

    svg.text(
        MARGIN,
        482,
        "document_batch runs steps 3 to 5 for each step inside one transaction; "
        "a failed step rolls the whole batch back.",
        size=12.5,
        anchor="start",
    )
    svg.write(
        "checked-change.svg",
        "Every sketch or feature call runs gate, snapshot, operation, recompute and post-verify. "
        "On "
        "pass it commits one undo step and returns OK. On fail it aborts and proves the document "
        "equals the start; if not proven it restores the snapshot and proves again. Either way the "
        "call is refused and rolled back.",
    )


if __name__ == "__main__":
    architecture()
    checked_change()
