"""Small helper around python-docx used to build the weekly evidence reports
(Week16/17/18 *_Report.docx) with one consistent look.

Inline formatting in text: **bold**, `code`.
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ACCENT = RGBColor(0x1B, 0x5E, 0x9A)
MUTED = RGBColor(0x55, 0x5F, 0x6D)


def _shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_fill)
    tc_pr.append(shd)


def _add_field(run, instr):
    for kind, text in (('begin', None), (None, instr), ('separate', None), ('end', None)):
        if kind:
            el = OxmlElement('w:fldChar')
            el.set(qn('w:fldCharType'), kind)
        else:
            el = OxmlElement('w:instrText')
            el.set(qn('xml:space'), 'preserve')
            el.text = text
        run._r.append(el)


class Report:
    def __init__(self, header_text):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.orientation = WD_ORIENT.PORTRAIT
        for side in ('left_margin', 'right_margin'):
            setattr(sec, side, Cm(2.2))
        sec.top_margin = sec.bottom_margin = Cm(2.0)

        normal = self.doc.styles['Normal']
        normal.font.name = 'Calibri'
        normal.font.size = Pt(10.5)
        normal.element.rPr.rFonts.set(qn('w:eastAsia'), 'Calibri')
        normal.paragraph_format.space_after = Pt(5)
        normal.paragraph_format.line_spacing = 1.12
        for name, size in (('Heading 1', 15), ('Heading 2', 12.5), ('Heading 3', 11)):
            st = self.doc.styles[name]
            st.font.name = 'Calibri'
            st.font.size = Pt(size)
            st.font.bold = True
            st.font.color.rgb = ACCENT
            st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Calibri')
            st.paragraph_format.space_before = Pt(14 if name == 'Heading 1' else 9)
            st.paragraph_format.space_after = Pt(5)
            st.paragraph_format.keep_with_next = True

        hp = sec.header.paragraphs[0]
        hp.text = header_text
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for r in hp.runs:
            r.font.size = Pt(8.5)
            r.font.color.rgb = MUTED
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run('Page ')
        r.font.size = Pt(8.5)
        r2 = fp.add_run()
        r2.font.size = Pt(8.5)
        _add_field(r2, 'PAGE')

    # ---- text -------------------------------------------------------------------
    def _runs(self, par, text, size=None, color=None, bold=False):
        for part in re.split(r'(\*\*[^*]+\*\*|`[^`]+`)', text):
            if not part:
                continue
            if part.startswith('**') and part.endswith('**'):
                run = par.add_run(part[2:-2])
                run.bold = True
            elif part.startswith('`') and part.endswith('`'):
                run = par.add_run(part[1:-1])
                run.font.name = 'Consolas'
                run._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), 'Consolas')
                run.font.size = Pt((size or 10.5) - 1)
            else:
                run = par.add_run(part)
                run.bold = bold or None
            if size and not part.startswith('`'):
                run.font.size = Pt(size)
            if color:
                run.font.color.rgb = color
        return par

    def cover(self, lines):
        """lines: list of (text, size, bold, color?)"""
        for _ in range(5):
            self.doc.add_paragraph()
        for text, size, bold, *color in lines:
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(text)
            run.font.size = Pt(size)
            run.bold = bold
            run.font.color.rgb = color[0] if color else (ACCENT if bold else MUTED)
        self.page_break()

    def h1(self, text):
        self.doc.add_heading(text, level=1)

    def h2(self, text):
        self.doc.add_heading(text, level=2)

    def h3(self, text):
        self.doc.add_heading(text, level=3)

    def p(self, text, italic=False, size=None, color=None):
        par = self._runs(self.doc.add_paragraph(), text, size=size, color=color)
        if italic:
            for r in par.runs:
                r.italic = True
        return par

    def bullets(self, items, style='List Bullet'):
        for it in items:
            par = self.doc.add_paragraph(style=style)
            self._runs(par, it)
            par.paragraph_format.space_after = Pt(2)

    def numbered(self, items):
        self.bullets(items, style='List Number')

    def code(self, text, size=8.5):
        table = self.doc.add_table(rows=1, cols=1)
        cell = table.rows[0].cells[0]
        _shade(cell, 'F2F4F7')
        cell.paragraphs[0].text = ''
        lines = text.rstrip('\n').split('\n')
        for i, line in enumerate(lines):
            par = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.line_spacing = 1.0
            run = par.add_run(line if line else ' ')
            run.font.name = 'Consolas'
            run._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), 'Consolas')
            run.font.size = Pt(size)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def table(self, header, rows, widths=None, size=9, first_col_bold=False):
        t = self.doc.add_table(rows=1, cols=len(header))
        t.style = 'Table Grid'
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(header):
            c = t.rows[0].cells[i]
            _shade(c, '1B5E9A')
            c.paragraphs[0].text = ''
            run = c.paragraphs[0].add_run(h)
            run.bold = True
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, val in enumerate(row):
                par = cells[i].paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                self._runs(par, str(val), size=size, bold=first_col_bold and i == 0)
                if ri % 2 == 1:
                    _shade(cells[i], 'F5F8FC')
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def image(self, path, caption, width_cm=16.0):
        path = Path(path)
        if not path.exists():
            self.p(f'[missing image: {path.name}]', italic=True, color=RGBColor(0xC0, 0, 0))
            return
        self.doc.add_picture(str(path), width=Cm(width_cm))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cap.add_run(caption)
        run.italic = True
        run.font.size = Pt(9)
        run.font.color.rgb = MUTED

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(path))
