from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "AegisTrade_Recent_Viva_Questions.md"
OUTPUT = ROOT / "docs" / "AegisTrade_Recent_Viva_Questions.docx"


def add_runs_with_bold(paragraph, text: str) -> None:
    parts = text.split("**")
    for index, part in enumerate(parts):
        run = paragraph.add_run(part)
        run.bold = index % 2 == 1


def build() -> None:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    styles = document.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10.5)
    styles["Title"].font.name = "Aptos Display"
    styles["Title"].font.size = Pt(24)
    styles["Heading 1"].font.name = "Aptos Display"
    styles["Heading 1"].font.size = Pt(16)
    styles["Heading 2"].font.name = "Aptos Display"
    styles["Heading 2"].font.size = Pt(13)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("# "):
            p = document.add_paragraph(style="Title")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run(stripped[2:])
        elif stripped.startswith("## "):
            document.add_heading(stripped[3:], level=1)
        elif stripped.startswith("- "):
            p = document.add_paragraph(style="List Bullet")
            add_runs_with_bold(p, stripped[2:])
        elif stripped.startswith("`") and stripped.endswith("`"):
            p = document.add_paragraph()
            run = p.add_run(stripped[1:-1])
            run.font.name = "Aptos Mono"
            run.font.size = Pt(9.5)
        else:
            p = document.add_paragraph()
            add_runs_with_bold(p, stripped.replace("  ", ""))

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("AegisTrade AI · Viva quick-reference · Simulation only")
    document.save(OUTPUT)

    check = Document(OUTPUT)
    assert len(check.paragraphs) >= 45
    print(OUTPUT)


if __name__ == "__main__":
    build()
