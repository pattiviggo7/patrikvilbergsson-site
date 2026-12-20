"""Shared openpyxl helpers for the company model workbooks (row registry, headers, styles)."""
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

YEARS = [2026, 2027, 2028, 2029, 2030]
ALL = [2025] + YEARS
COL = {y: get_column_letter(3 + i) for i, y in enumerate(ALL)}  # 2025 -> C ... 2030 -> H
NAVY, GOLD = "101B2B", "C5A46D"
HEAD = PatternFill("solid", fgColor=NAVY)
SUB = PatternFill("solid", fgColor="E8E4DA")
WHITE = Font(color="FFFFFF", bold=True)
BOLD = Font(bold=True)
BLUE = Font(color="1F4E9E")
GREEN = Font(color="1E6B3A")
ITAL = Font(italic=True, color="555555")
CELLMAP = {}


def head(ws, r, vals, widths=None):
    for i, v in enumerate(vals, 1):
        c = ws.cell(r, i, v)
        c.font, c.fill = WHITE, HEAD
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def title(ws, text, note=None):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    if note:
        ws["A2"] = note
        ws["A2"].font = ITAL


class Sheet:
    """Row registry so formulas can refer to lines by name."""

    def __init__(self, ws, start):
        self.ws, self.r, self.rows = ws, start, {}

    def section(self, text):
        self.r += 1
        c = self.ws.cell(self.r, 1, text)
        c.font, c.fill = BOLD, SUB
        for j in range(2, 9):
            self.ws.cell(self.r, j).fill = SUB
        self.r += 1

    def line(self, name, label, kind, cells, fmt="#,##0;(#,##0)", bold=False):
        """cells: {year: formula or value}. kind goes in column B (Reported, Guidance, Assumption...)."""
        ws, r = self.ws, self.r
        ws.cell(r, 1, label).font = BOLD if bold else Font()
        ws.cell(r, 2, kind).font = ITAL
        for y, f in cells.items():
            c = ws.cell(r, ord(COL[y]) - 64, f)
            c.number_format = fmt
            if not (isinstance(f, str) and f.startswith("=")):
                c.font = BLUE
            elif "Inputs!" in f or "Series!" in f:
                c.font = GREEN
            if bold:
                c.font = Font(bold=True)
        self.rows[name] = r
        self.r += 1
        return r

    def single(self, name, label, kind, formula, fmt="#,##0.000"):
        ws, r = self.ws, self.r
        ws.cell(r, 1, label)
        ws.cell(r, 2, kind).font = ITAL
        c = ws.cell(r, 3, formula)
        c.number_format = fmt
        self.rows[name] = r
        self.r += 1
        return f"$C${r}"

    def ref(self, name, y, absolute=False):
        c = COL[y]
        return f"${c}${self.rows[name]}" if absolute else f"{c}{self.rows[name]}"


