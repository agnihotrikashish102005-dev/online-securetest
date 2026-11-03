from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from .models import Answer, Result, ViolationLog

NAVY = colors.HexColor("#0f2a43")
LIGHT = colors.HexColor("#e6f4f1")


def _fmt(dt):
    return timezone.localtime(dt).strftime("%d %b %Y, %H:%M:%S") if dt else "-"


def _p(text, style):
    return Paragraph(escape(str(text)), style)


def build_attempt_report(attempt) -> BytesIO:
    """Ek exam attempt ki PDF report (student ka naam, score, answers, violations)."""
    styles = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=styles["Title"], textColor=NAVY, fontSize=20, spaceAfter=2)
    sub = ParagraphStyle("S", parent=styles["Normal"], textColor=colors.grey, fontSize=9, alignment=1)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=NAVY, spaceBefore=12)
    cell = ParagraphStyle("C", parent=styles["Normal"], fontSize=8.5, leading=11)

    student = attempt.student
    exam = attempt.exam
    result = Result.objects.filter(attempt=attempt).first()
    answers = Answer.objects.filter(attempt=attempt).select_related("question").order_by("id")
    violations = ViolationLog.objects.filter(attempt=attempt).order_by("timestamp")
    full_name = student.get_full_name() or student.username

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Exam Report - Attempt {attempt.id}")
    story = [
        Paragraph("Online SecureTest", title),
        Paragraph("Official Examination Report", sub),
        Spacer(1, 8 * mm),
    ]

    info = [
        ["Candidate", full_name, "Exam", exam.title],
        ["Username", student.username, "Course", exam.course.title],
        ["Attempt ID", f"#{attempt.id}", "Status", attempt.status],
        ["Started", _fmt(attempt.start_time), "Ended", _fmt(attempt.end_time)],
    ]
    info_tbl = Table([[_p(c, cell) for c in row] for row in info],
                     colWidths=[24 * mm, 56 * mm, 24 * mm, 56 * mm])
    info_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT), ("BACKGROUND", (2, 0), (2, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story += [info_tbl, Paragraph("Result", h2)]

    if result:
        rows = [["Score", "Percentage", "Grade", "Rank", "Outcome"],
                [f"{result.total_score} / {result.max_score}", f"{result.percentage}%", result.grade,
                 f"#{result.rank}" if result.rank else "-", "PASSED" if result.is_passed else "FAILED"]]
    else:
        rows = [["Result"], ["Under review (subjective answers pending)"]]
    res_tbl = Table(rows)
    res_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story += [res_tbl, Paragraph("Integrity Summary", h2)]

    flag = "FLAGGED for review" if attempt.is_flagged else "No integrity flag"
    story.append(_p(
        f"Violation score: {attempt.current_violation_score} / {exam.max_violation_score}  |  "
        f"Warnings: {attempt.warning_count}  |  {flag}", cell))
    if attempt.auto_submit_reason:
        story.append(_p(f"Auto-submit reason: {attempt.auto_submit_reason}", cell))

    story.append(Paragraph("Answers", h2))
    if answers:
        rows = [["#", "Question", "Marks"]]
        for i, a in enumerate(answers, 1):
            got = "pending" if a.marks_awarded is None else a.marks_awarded
            text = a.question.question_text
            rows.append([str(i), _p(text[:140] + ("..." if len(text) > 140 else ""), cell),
                         f"{got} / {a.question.marks}"])
        a_tbl = Table(rows, colWidths=[10 * mm, 130 * mm, 30 * mm], repeatRows=1)
        a_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ]))
        story.append(a_tbl)
    else:
        story.append(_p("No answers were saved.", cell))

    story.append(Paragraph("Violation Log", h2))
    if violations:
        rows = [["Time", "Type", "Points", "Details"]]
        for v in violations:
            rows.append([_fmt(v.timestamp), _p(v.get_violation_type_display(), cell), f"+{v.severity_weight}",
                         _p(v.details or "-", cell)])
        v_tbl = Table(rows, colWidths=[40 * mm, 38 * mm, 16 * mm, 76 * mm], repeatRows=1)
        v_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fdf0f0")]),
        ]))
        story.append(v_tbl)
    else:
        story.append(_p("Perfect integrity record: no violations detected.", cell))

    story += [Spacer(1, 10 * mm),
              Paragraph(f"Generated on {_fmt(timezone.now())}", sub)]
    doc.build(story)
    buf.seek(0)
    return buf
