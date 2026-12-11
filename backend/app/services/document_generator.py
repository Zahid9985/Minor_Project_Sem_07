import hashlib
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.entities import (
    Course,
    GeneratedDocument,
    PaperBlueprint,
    PaperQuestion,
    PaperTemplate,
    Question,
    QuestionPaper,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _add_page_number_run(paragraph) -> None:
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)
    fld_char1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr_text = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fld_char2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld_char3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    r = paragraph.add_run()
    r.font.size = Pt(9)
    r._r.append(fld_char1)
    r._r.append(instr_text)
    r._r.append(fld_char2)
    r._r.append(fld_char3)

    run_of = paragraph.add_run(" of ")
    run_of.font.size = Pt(9)
    fld2_char1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr2_text = parse_xml(r'<w:instrText %s xml:space="preserve"> NUMPAGES </w:instrText>' % nsdecls("w"))
    fld2_char2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld2_char3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    r2 = paragraph.add_run()
    r2.font.size = Pt(9)
    r2._r.append(fld2_char1)
    r2._r.append(instr2_text)
    r2._r.append(fld2_char2)
    r2._r.append(fld2_char3)


def _set_cell_borders(cell, border_color: str = "CBD5E1") -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        edge = OxmlElement(f"w:{side}")
        edge.set(qn("w:val"), "single")
        edge.set(qn("w:sz"), "4")
        edge.set(qn("w:space"), "0")
        edge.set(qn("w:color"), border_color)
        tcBorders.append(edge)
    tcPr.append(tcBorders)


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, footer_text: str = "", show_page_numbers: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._footer_text = footer_text
        self._show_page_numbers = show_page_numbers

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_footer(num_pages)
            super().showPage()
        super().save()

    def draw_footer(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#475569"))
        y = 12 * mm
        if self._footer_text:
            self.drawString(18 * mm, y, self._footer_text)
        if self._show_page_numbers:
            self.drawRightString(A4[0] - 18 * mm, y, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


class DocumentGeneratorService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def _load_paper_context(self, paper_id: int) -> dict[str, Any]:
        paper = await self.db.get(QuestionPaper, paper_id)
        if paper is None:
            raise ValueError("Paper not found")
        course = await self.db.get(Course, paper.course_id)
        blueprint = await self.db.get(PaperBlueprint, paper.blueprint_id)
        template = (
            await self.db.get(PaperTemplate, paper.template_id)
            if paper.template_id
            else None
        )
        if template is None:
            res = await self.db.execute(
                select(PaperTemplate).order_by(PaperTemplate.is_default.desc(), PaperTemplate.id.asc()).limit(1)
            )
            template = res.scalar_one_or_none()

        rows = list(
            (
                await self.db.execute(
                    select(PaperQuestion)
                    .where(PaperQuestion.paper_id == paper_id)
                    .order_by(PaperQuestion.question_order)
                    .options(
                        selectinload(PaperQuestion.question).selectinload(Question.course_outcome),
                        selectinload(PaperQuestion.question).selectinload(Question.unit),
                    )
                )
            ).scalars()
        )
        sections: dict[str, list[PaperQuestion]] = {}
        for pq in rows:
            sections.setdefault(pq.section_name, []).append(pq)

        return {
            "paper": paper,
            "course": course,
            "blueprint": blueprint,
            "template": template,
            "items": rows,
            "sections": sections,
        }

    def _template_vars(self, ctx: dict[str, Any]) -> dict[str, str]:
        paper: QuestionPaper = ctx["paper"]
        course: Course = ctx["course"]
        blueprint: PaperBlueprint = ctx["blueprint"]
        template: PaperTemplate | None = ctx["template"]
        duration_mins = blueprint.duration_minutes if blueprint else (course.duration_minutes if course else 180)
        hours = duration_mins // 60
        mins = duration_mins % 60
        duration_str = f"{hours} Hours {mins} Mins" if mins else f"{hours} Hours"
        total_marks = blueprint.total_marks if blueprint else (course.total_marks if course else 70)
        return {
            "UNIVERSITY_NAME": template.university_name if template else "SYNAPSE INSTITUTE OF TECHNOLOGY",
            "UNIVERSITY_SUBTITLE": template.university_subtitle if template else "Autonomous University Examination Cell",
            "EXAM_NAME": (blueprint.exam_type if blueprint else None) or (template.exam_name if template else "END SEMESTER EXAMINATION"),
            "COURSE_CODE": course.course_code if course else "",
            "COURSE_NAME": course.course_name if course else "",
            "PROGRAMME": course.programme if course else "",
            "SEMESTER": f"Semester {course.semester}" if course else "",
            "ACADEMIC_YEAR": paper.academic_year,
            "DURATION": duration_str,
            "TOTAL_MARKS": str(total_marks),
            "HEADER_TEXT": template.header_text if template else "",
            "FOOTER_TEXT": template.footer_text if template else "Confidential — University Examination Cell",
        }

    def _replace_placeholders_in_docx(self, doc: Document, placeholders: dict[str, str]) -> None:
        for p in doc.paragraphs:
            for key, val in placeholders.items():
                token = f"{{{{{key}}}}}"
                if token in p.text:
                    for run in p.runs:
                        if token in run.text:
                            run.text = run.text.replace(token, val)
                    if token in p.text:
                        p.text = p.text.replace(token, val)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for key, val in placeholders.items():
                            token = f"{{{{{key}}}}}"
                            if token in p.text:
                                p.text = p.text.replace(token, val)

    def _build_docx_file(self, ctx: dict[str, Any], out_path: Path) -> None:
        template: PaperTemplate | None = ctx["template"]
        placeholders = self._template_vars(ctx)
        show_co_bloom = template.show_co_bloom if template else True
        show_page_numbers = template.show_page_numbers if template else True
        instructions = (
            template.instructions
            if template and template.instructions
            else [
                "Answer all sections as instructed.",
                "Figures to the right indicate full marks.",
                "Assume suitable data wherever necessary and state it clearly.",
            ]
        )

        # If a custom .docx template file was uploaded, load and fill placeholders
        if template and template.docx_template_path and Path(template.docx_template_path).exists():
            doc = Document(template.docx_template_path)
            self._replace_placeholders_in_docx(doc, placeholders)
        else:
            doc = Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.65)
                sec.bottom_margin = Inches(0.65)
                sec.left_margin = Inches(0.75)
                sec.right_margin = Inches(0.75)
                if placeholders["HEADER_TEXT"]:
                    hdr = sec.header.paragraphs[0]
                    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    r = hdr.add_run(placeholders["HEADER_TEXT"])
                    r.font.size = Pt(8.5)
                    r.font.color.rgb = RGBColor(100, 116, 139)

                ftr = sec.footer.paragraphs[0]
                ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r_ftr = ftr.add_run(placeholders["FOOTER_TEXT"] + ("   |   " if show_page_numbers else ""))
                r_ftr.font.size = Pt(8.5)
                r_ftr.font.color.rgb = RGBColor(100, 116, 139)
                if show_page_numbers:
                    _add_page_number_run(ftr)

            # Optional University Logo
            if template and template.logo_path and Path(template.logo_path).exists():
                p_logo = doc.add_paragraph()
                p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_logo.add_run().add_picture(template.logo_path, width=Inches(0.85))

            p_univ = doc.add_paragraph()
            p_univ.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_univ.paragraph_format.space_after = Pt(2)
            r_u = p_univ.add_run(placeholders["UNIVERSITY_NAME"].upper())
            r_u.bold = True
            r_u.font.size = Pt(15)

            if placeholders["UNIVERSITY_SUBTITLE"]:
                p_sub = doc.add_paragraph()
                p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_sub.paragraph_format.space_after = Pt(2)
                r_sub = p_sub.add_run(placeholders["UNIVERSITY_SUBTITLE"])
                r_sub.font.size = Pt(10)
                r_sub.font.color.rgb = RGBColor(71, 85, 105)

            p_exam = doc.add_paragraph()
            p_exam.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_exam.paragraph_format.space_after = Pt(8)
            r_e = p_exam.add_run(f"{placeholders['EXAM_NAME'].upper()} — {placeholders['ACADEMIC_YEAR']}")
            r_e.bold = True
            r_e.font.size = Pt(11.5)

            # Metadata Box Table
            meta_table = doc.add_table(rows=3, cols=2)
            meta_table.autofit = True
            meta_rows = [
                (f"Course Code: {placeholders['COURSE_CODE']}", f"Programme: {placeholders['PROGRAMME']}"),
                (f"Course Name: {placeholders['COURSE_NAME']}", f"Semester: {placeholders['SEMESTER']}"),
                (f"Duration: {placeholders['DURATION']}", f"Maximum Marks: {placeholders['TOTAL_MARKS']}"),
            ]
            for r_idx, (left_val, right_val) in enumerate(meta_rows):
                for c_idx, val in enumerate((left_val, right_val)):
                    cell = meta_table.rows[r_idx].cells[c_idx]
                    _set_cell_borders(cell)
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.space_after = Pt(3)
                    run = p.add_run(val)
                    run.font.size = Pt(10)
                    run.bold = True

            # Instructions
            p_inst_hdr = doc.add_paragraph()
            p_inst_hdr.paragraph_format.space_before = Pt(8)
            p_inst_hdr.paragraph_format.space_after = Pt(2)
            r_ih = p_inst_hdr.add_run("Instructions:")
            r_ih.bold = True
            r_ih.font.size = Pt(10)
            for idx, inst in enumerate(instructions, start=1):
                p_i = doc.add_paragraph()
                p_i.paragraph_format.left_indent = Inches(0.2)
                p_i.paragraph_format.space_after = Pt(1)
                r_i = p_i.add_run(f"{idx}. {inst}")
                r_i.font.size = Pt(9.5)

        # Sections & Questions
        sections: dict[str, list[PaperQuestion]] = ctx["sections"]
        blueprint: PaperBlueprint | None = ctx["blueprint"]
        sec_meta_map: dict[str, dict[str, Any]] = {}
        if blueprint and isinstance(blueprint.structure, dict):
            for s in blueprint.structure.get("sections", []):
                sec_meta_map[s.get("name", "")] = s

        for sec_name, items in sections.items():
            sec_meta = sec_meta_map.get(sec_name, {})
            sec_total = sum(i.marks for i in items)
            p_sec = doc.add_paragraph()
            p_sec.paragraph_format.space_before = Pt(10)
            p_sec.paragraph_format.space_after = Pt(4)
            r_sec = p_sec.add_run(f"{sec_name.upper()}   ({len(items)} × {sec_meta.get('marks_per_question', items[0].marks)} = {sec_total} Marks)")
            r_sec.bold = True
            r_sec.font.size = Pt(11)

            q_table = doc.add_table(rows=len(items), cols=3 if show_co_bloom else 2)
            q_table.autofit = True
            for row_idx, pq in enumerate(items):
                q = pq.question
                label = pq.custom_label or f"Q{pq.question_order}."
                c0 = q_table.rows[row_idx].cells[0]
                c0.width = Inches(5.1 if show_co_bloom else 6.0)
                p_q = c0.paragraphs[0]
                p_q.paragraph_format.space_before = Pt(2)
                p_q.paragraph_format.space_after = Pt(3)
                r_lbl = p_q.add_run(f"{label} ")
                r_lbl.bold = True
                r_lbl.font.size = Pt(10)
                r_txt = p_q.add_run(q.question_text)
                r_txt.font.size = Pt(10)
                if q.options:
                    for opt_i, opt in enumerate(q.options):
                        p_opt = c0.add_paragraph()
                        p_opt.paragraph_format.left_indent = Inches(0.25)
                        p_opt.paragraph_format.space_after = Pt(1)
                        ro = p_opt.add_run(f"({chr(97 + opt_i)}) {opt}")
                        ro.font.size = Pt(9.5)

                if show_co_bloom:
                    c_meta = q_table.rows[row_idx].cells[1]
                    c_meta.width = Inches(1.15)
                    pm = c_meta.paragraphs[0]
                    pm.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    co_code = q.course_outcome.co_code if q.course_outcome else "CO"
                    rm = pm.add_run(f"[{co_code} | {q.bloom_level.value[:3].upper()}]")
                    rm.font.size = Pt(8.5)
                    rm.font.color.rgb = RGBColor(71, 85, 105)

                c_marks = q_table.rows[row_idx].cells[2 if show_co_bloom else 1]
                c_marks.width = Inches(0.75)
                pm2 = c_marks.paragraphs[0]
                pm2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                rm2 = pm2.add_run(f"[{pq.marks}]")
                rm2.bold = True
                rm2.font.size = Pt(10)

        doc.save(str(out_path))

    def _build_pdf_file(self, ctx: dict[str, Any], out_path: Path) -> None:
        template: PaperTemplate | None = ctx["template"]
        placeholders = self._template_vars(ctx)
        show_co_bloom = template.show_co_bloom if template else True
        show_page_numbers = template.show_page_numbers if template else True
        instructions = (
            template.instructions
            if template and template.instructions
            else [
                "Answer all sections as instructed.",
                "Figures to the right indicate full marks.",
                "Assume suitable data wherever necessary and state it clearly.",
            ]
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "UnivTitle", parent=styles["Heading1"], alignment=1, fontSize=14, spaceAfter=2, fontName="Helvetica-Bold"
        )
        sub_style = ParagraphStyle(
            "UnivSub", parent=styles["Normal"], alignment=1, fontSize=9.5, textColor=colors.HexColor("#475569"), spaceAfter=2
        )
        exam_style = ParagraphStyle(
            "ExamName", parent=styles["Heading2"], alignment=1, fontSize=11, spaceAfter=8, fontName="Helvetica-Bold"
        )
        sec_style = ParagraphStyle(
            "SecHdr", parent=styles["Heading3"], fontSize=10.5, spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold", textColor=colors.HexColor("#0F172A")
        )
        q_style = ParagraphStyle("QText", parent=styles["Normal"], fontSize=9.8, leading=13.5)
        meta_tag_style = ParagraphStyle("MetaTag", parent=styles["Normal"], fontSize=8.2, alignment=1, textColor=colors.HexColor("#475569"))
        marks_style = ParagraphStyle("MarksCol", parent=styles["Normal"], fontSize=9.8, alignment=2, fontName="Helvetica-Bold")

        doc = SimpleDocTemplate(
            str(out_path),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=20 * mm,
        )
        story: list[Any] = []

        if template and template.logo_path and Path(template.logo_path).exists():
            try:
                img = RLImage(template.logo_path, width=20 * mm, height=20 * mm)
                img.hAlign = "CENTER"
                story.append(img)
                story.append(Spacer(1, 3))
            except Exception:
                pass

        story.append(Paragraph(placeholders["UNIVERSITY_NAME"].upper(), title_style))
        if placeholders["UNIVERSITY_SUBTITLE"]:
            story.append(Paragraph(placeholders["UNIVERSITY_SUBTITLE"], sub_style))
        story.append(Paragraph(f"{placeholders['EXAM_NAME'].upper()} — {placeholders['ACADEMIC_YEAR']}", exam_style))

        meta_data = [
            [f"Course Code: {placeholders['COURSE_CODE']}", f"Programme: {placeholders['PROGRAMME']}"],
            [f"Course Name: {placeholders['COURSE_NAME']}", f"Semester: {placeholders['SEMESTER']}"],
            [f"Duration: {placeholders['DURATION']}", f"Maximum Marks: {placeholders['TOTAL_MARKS']}"],
        ]
        meta_table = Table(meta_data, colWidths=[92 * mm, 82 * mm])
        meta_table.setStyle(
            TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.2),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ])
        )
        story.append(meta_table)
        story.append(Spacer(1, 6))
        story.append(Paragraph("<b>Instructions:</b>", ParagraphStyle("InstH", parent=styles["Normal"], fontSize=9.5, spaceAfter=2)))
        for idx, inst in enumerate(instructions, start=1):
            story.append(Paragraph(f"{idx}. {inst}", ParagraphStyle("Inst", parent=styles["Normal"], fontSize=9.0, leftIndent=10, spaceAfter=1)))

        story.append(Spacer(1, 4))
        story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#94A3B8")))

        sections: dict[str, list[PaperQuestion]] = ctx["sections"]
        blueprint: PaperBlueprint | None = ctx["blueprint"]
        sec_meta_map: dict[str, dict[str, Any]] = {}
        if blueprint and isinstance(blueprint.structure, dict):
            for s in blueprint.structure.get("sections", []):
                sec_meta_map[s.get("name", "")] = s

        for sec_name, items in sections.items():
            sec_meta = sec_meta_map.get(sec_name, {})
            sec_total = sum(i.marks for i in items)
            story.append(
                Paragraph(
                    f"{sec_name.upper()}  ({len(items)} × {sec_meta.get('marks_per_question', items[0].marks)} = {sec_total} Marks)",
                    sec_style,
                )
            )
            table_rows = []
            for pq in items:
                q = pq.question
                label = pq.custom_label or f"Q{pq.question_order}."
                text_html = f"<b>{label}</b> {q.question_text}"
                if q.options:
                    opts_html = "<br/>".join(f"&nbsp;&nbsp;({chr(97 + i)}) {opt}" for i, opt in enumerate(q.options))
                    text_html += f"<br/>{opts_html}"
                if show_co_bloom:
                    co_code = q.course_outcome.co_code if q.course_outcome else "CO"
                    table_rows.append([
                        Paragraph(text_html, q_style),
                        Paragraph(f"[{co_code} | {q.bloom_level.value[:3].upper()}]", meta_tag_style),
                        Paragraph(f"[{pq.marks}]", marks_style),
                    ])
                else:
                    table_rows.append([
                        Paragraph(text_html, q_style),
                        Paragraph(f"[{pq.marks}]", marks_style),
                    ])

            col_widths = [132 * mm, 26 * mm, 16 * mm] if show_co_bloom else [156 * mm, 18 * mm]
            qt = Table(table_rows, colWidths=col_widths)
            qt.setStyle(
                TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ])
            )
            story.append(qt)

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: NumberedCanvas(
                *args,
                footer_text=placeholders["FOOTER_TEXT"],
                show_page_numbers=show_page_numbers,
                **kwargs,
            ),
        )

    async def generate_documents(self, paper_id: int, performed_by: int) -> dict[str, Any]:
        ctx = await self._load_paper_context(paper_id)
        paper: QuestionPaper = ctx["paper"]
        course: Course = ctx["course"]

        out_dir = self.settings.storage_path / "papers"
        out_dir.mkdir(parents=True, exist_ok=True)
        code_slug = (course.course_code if course else f"COURSE_{paper.course_id}").replace(" ", "_")
        base_name = f"paper_{paper.id}_{code_slug}_v{paper.version}"
        docx_path = out_dir / f"{base_name}.docx"
        pdf_path = out_dir / f"{base_name}.pdf"

        self._build_docx_file(ctx, docx_path)
        self._build_pdf_file(ctx, pdf_path)

        docx_hash = _sha256_file(docx_path)
        pdf_hash = _sha256_file(pdf_path)

        paper.docx_path = str(docx_path)
        paper.pdf_path = str(pdf_path)
        paper.document_hash = pdf_hash

        self.db.add(
            GeneratedDocument(
                paper_id=paper.id,
                doc_type="docx",
                file_path=str(docx_path),
                file_hash=docx_hash,
                version=paper.version,
                generated_by=performed_by,
            )
        )
        self.db.add(
            GeneratedDocument(
                paper_id=paper.id,
                doc_type="pdf",
                file_path=str(pdf_path),
                file_hash=pdf_hash,
                version=paper.version,
                generated_by=performed_by,
            )
        )
        await self.db.commit()
        await self.db.refresh(paper)

        return {
            "paper_id": paper.id,
            "docx_path": str(docx_path),
            "pdf_path": str(pdf_path),
            "docx_hash": docx_hash,
            "pdf_hash": pdf_hash,
            "version": paper.version,
        }
