# -*- coding: utf-8 -*-
"""Convert the course report Markdown into a formatted Word document."""
import re
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

PROJECT = Path(r"E:\Blockchain\audit_project")
SRC = PROJECT / "deliverables" / "可验证AI推理审计_报告.md"
DST = PROJECT / "deliverables" / "可验证AI推理审计_报告.docx"

doc = Document()
for s in doc.sections:
    s.page_width = Cm(21.0)
    s.page_height = Cm(29.7)
    s.left_margin = Cm(2.2)
    s.right_margin = Cm(2.2)
    s.top_margin = Cm(2.2)
    s.bottom_margin = Cm(2.2)

normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(10.5)
normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.line_spacing = 1.28

for name, size, color in [("Heading 1", 17, "1F4E79"), ("Heading 2", 13, "2E74B5"), ("Heading 3", 11.5, "1F4E79")]:
    st = doc.styles[name]
    st.font.name = "Calibri"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor.from_string(color)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    st.paragraph_format.space_before = Pt(12 if name == "Heading 1" else 8)
    st.paragraph_format.space_after = Pt(5)
    st.paragraph_format.keep_with_next = True


def add_runs(par, text, base_size=None, bold=False):
    parts = re.split(r"(\*\*.*?\*\*|`[^`]*`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            add_runs(par, part[2:-2], base_size=base_size, bold=True)
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
            r.font.size = Pt(9)
            if bold:
                r.bold = True
        else:
            r = par.add_run(part)
            if base_size:
                r.font.size = Pt(base_size)
            if bold:
                r.bold = True


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def add_table(rows):
    header = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    body = []
    for line in rows[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        body.append(cells[: len(header)])
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    hdr = table.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], "2E74B5")
    for ri, row in enumerate(body):
        cells = table.add_row().cells
        for ci, val in enumerate(row):
            cells[ci].text = ""
            p = cells[ci].paragraphs[0]
            add_runs(p, val, base_size=9)
            if ri % 2 == 1:
                shade(cells[ci], "EAF1FB")
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    doc.add_paragraph()


lines = SRC.read_text(encoding="utf-8").splitlines()
i = 0
while i < len(lines):
    line = lines[i].rstrip()
    if line.startswith("```"):
        code_lines = []
        i += 1
        while i < len(lines) and not lines[i].startswith("```"):
            code_lines.append(lines[i])
            i += 1
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5)
        pPr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "F2F2F2")
        pPr.append(shd)
        for j, cl in enumerate(code_lines):
            r = p.add_run(cl)
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
            r.font.size = Pt(8.5)
            if j < len(code_lines) - 1:
                r.add_break()
        i += 1
        continue
    if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
        rows = [line, lines[i + 1]]
        i += 2
        while i < len(lines) and lines[i].strip().startswith("|"):
            rows.append(lines[i].strip())
            i += 1
        add_table(rows)
        continue
    if not line.strip() or line.strip() == "---":
        i += 1
        continue
    # image line
    m = re.match(r"!\[(.*?)\]\((.*?)\)", line.strip())
    if m:
        alt, rel = m.group(1), m.group(2)
        img_path = (PROJECT / "deliverables" / rel).resolve()
        if img_path.exists():
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            run = p.add_run()
            run.add_picture(str(img_path), width=Cm(15.5))
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.keep_with_next = False
            cr = cap.add_run(alt)
            cr.italic = True
            cr.font.size = Pt(9)
            cr.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        else:
            print("MISSING IMAGE", img_path)
        i += 1
        continue
    if line.startswith("### "):
        p = doc.add_paragraph(style="Heading 3"); add_runs(p, line[4:].strip())
    elif line.startswith("## "):
        p = doc.add_paragraph(style="Heading 2"); add_runs(p, line[3:].strip())
    elif line.startswith("# "):
        p = doc.add_paragraph(style="Heading 1"); add_runs(p, line[2:].strip())
    elif line.startswith("> "):
        p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.5); add_runs(p, line[2:].strip())
    elif re.match(r"^\s*[-*] ", line):
        p = doc.add_paragraph(style="List Bullet"); add_runs(p, re.sub(r"^\s*[-*] ", "", line))
    elif re.match(r"^\s*\d+\. ", line):
        num = re.match(r"^\s*(\d+)\. ", line).group(1)
        p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.75); p.paragraph_format.first_line_indent = Cm(-0.5)
        p.add_run(num + ". "); add_runs(p, re.sub(r"^\s*\d+\. ", "", line))
    else:
        p = doc.add_paragraph(); add_runs(p, line.strip())
    i += 1

# Footer page number
footer = doc.sections[0].footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = fp.add_run()
fldChar = OxmlElement("w:fldChar"); fldChar.set(qn("w:fldCharType"), "begin")
instrText = OxmlElement("w:instrText"); instrText.set(qn("xml:space"), "preserve"); instrText.text = "PAGE"
fldChar2 = OxmlElement("w:fldChar"); fldChar2.set(qn("w:fldCharType"), "end")
run._r.append(fldChar); run._r.append(instrText); run._r.append(fldChar2)

doc.save(DST)
print("Saved", DST)
