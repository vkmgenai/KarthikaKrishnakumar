"""Render the professor-feedback completion plan as a readable Word document."""
from pathlib import Path
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "PROFESSOR_FEEDBACK_GAPS_AND_NEXT_STEPS.md"
OUTPUT = ROOT / "docs" / "AegisTrade_Professor_Feedback_Gaps_and_Next_Steps.docx"


def clean(text: str) -> str:
    return re.sub(r"\*\*(.*?)\*\*", r"\1", text).replace("`", "")


def add_table(document: Document, rows: list[list[str]]) -> None:
    width = max(len(row) for row in rows)
    table = document.add_table(rows=1, cols=width)
    table.style = "Light Shading Accent 1"
    for index, value in enumerate(rows[0]):
        table.rows[0].cells[index].text = clean(value)
    for row in rows[1:]:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = clean(value)
    for cell in table.rows[0].cells:
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.color.rgb = RGBColor(31, 78, 121)


def build() -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)
    styles = document.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(9.5)
    for name, size, colour in (
        ("Title", 22, RGBColor(17, 55, 92)),
        ("Heading 1", 16, RGBColor(17, 55, 92)),
        ("Heading 2", 12.5, RGBColor(31, 78, 121)),
        ("Heading 3", 10.5, RGBColor(46, 116, 181)),
    ):
        styles[name].font.name = "Aptos Display"
        styles[name].font.size = Pt(size)
        styles[name].font.color.rgb = colour

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    index = 0
    in_code = False
    code_lines: list[str] = []
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            if in_code:
                paragraph = document.add_paragraph()
                paragraph.style = "No Spacing"
                run = paragraph.add_run("\n".join(code_lines))
                run.font.name = "Aptos Mono"
                run.font.size = Pt(8)
                code_lines = []
                in_code = False
            else:
                in_code = True
            index += 1
            continue
        if in_code:
            code_lines.append(line)
            index += 1
            continue
        if line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].startswith("|"):
                values = [part.strip() for part in lines[index].strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", value) for value in values):
                    rows.append(values)
                index += 1
            if rows:
                add_table(document, rows)
            continue
        if line.startswith("# "):
            document.add_heading(clean(line[2:]), 0)
        elif line.startswith("## "):
            document.add_heading(clean(line[3:]), 1)
        elif line.startswith("### "):
            document.add_heading(clean(line[4:]), 2)
        elif re.match(r"^\d+\. ", line):
            document.add_paragraph(clean(re.sub(r"^\d+\. ", "", line)), style="List Number")
        elif line.startswith("- [ ] "):
            document.add_paragraph("☐ " + clean(line[6:]), style="List Bullet")
        elif line.startswith("- "):
            document.add_paragraph(clean(line[2:]), style="List Bullet")
        elif line.startswith("> "):
            paragraph = document.add_paragraph(clean(line[2:]))
            paragraph.style = "Quote"
        elif line.strip() == "":
            pass
        else:
            paragraph = document.add_paragraph(clean(line))
            if line.startswith("**Prepared:") or line.startswith("**Feedback source:") or line.startswith("**Purpose:"):
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        index += 1

    footer = document.sections[0].footer.paragraphs[0]
    footer.text = "AegisTrade AI · Professor feedback gap analysis · Simulation-only capstone"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in footer.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(89, 89, 89)
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
