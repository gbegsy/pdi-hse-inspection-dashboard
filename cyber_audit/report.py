"""In-memory A4 contractor assurance report. User text is always escaped."""
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    LongTable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, TableStyle,
)

from audit_core import (
    QUESTIONS, REQUESTS, PHASES, GUIDE_URL, action_status, complete, needs_action,
    request_done, stats,
)


_FONT_DIR = Path(reportlab.__file__).resolve().parent / "fonts"
for _name, _file in (("AuditText", "Vera.ttf"), ("AuditBold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(_name, str(_FONT_DIR / _file)))
pdfmetrics.registerFontFamily("AuditText", normal="AuditText", bold="AuditBold")

NAVY, TEAL, INK, MUTED = "#123550", "#006E70", "#193246", "#4A6476"
RED, AMBER, LIGHT, LINE = "#962F23", "#894710", "#F0F6F8", "#C9DCE3"
W, H = A4
GUTTER = 36
BODY = W - 2 * GUTTER - 12


def _safe(value):
    text = str(value or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    return escape("".join(c for c in text if c.isprintable() or c == "\n")).replace("\n", "<br/>")


def _date(text):
    return date.fromisoformat(text).strftime("%d %b %Y") if text else "-"


def _p(markup, size=8.3, colour=INK, bold=False, heading=False, after=0, centre=False):
    style = ParagraphStyle(
        "audit", fontName="AuditBold" if bold else "AuditText", fontSize=size,
        textColor=HexColor(colour), leading=round(size * 1.36, 1), splitLongWords=1,
        keepWithNext=heading, spaceAfter=after, alignment=1 if centre else 0,
        allowWidows=1, allowOrphans=1,
    )
    return Paragraph(markup, style)


def _text(value, **kwargs):
    return _p(_safe(value) or "-", **kwargs)


def _head(value):
    return _text(value, size=12, colour=NAVY, bold=True, heading=True, after=6)


def _split_cell(cell, width):
    """Avoid an unsplittable table row, even after long pastes or imports."""
    while cell.wrap(width - 12, 1000000)[1] > 240:
        pieces = cell.split(width - 12, 235)
        if len(pieces) != 2:
            break
        yield pieces[0]
        cell = pieces[1]
    yield cell


def _table(headers, weights, rows, *, centred=(), padding=5):
    widths = [BODY * w / sum(weights) for w in weights]
    data = []
    styles = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if headers:
        data.append([_text(h, size=7.8, colour="#FFFFFF", bold=True, centre=i in centred)
                     for i, h in enumerate(headers)])
        styles.append(("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)))
    for r, row in enumerate(rows):
        pieces = [list(_split_cell(c, w)) for c, w in zip(row, widths)]
        start = len(data)
        for part in range(max(map(len, pieces))):
            data.append([group[part] if part < len(group) else "" for group in pieces])
        end = len(data) - 1
        if r % 2 == 0:
            styles.append(("BACKGROUND", (0, start), (-1, end), HexColor(LIGHT)))
        styles.append(("LINEBELOW", (0, end), (-1, end), 0.35, HexColor(LINE)))
    return LongTable(data, colWidths=widths, style=TableStyle(styles), repeatRows=int(bool(headers)),
                     splitByRow=1, splitInRow=0, hAlign="LEFT")


def _label(text):
    return _text(text, size=8.1, colour=TEAL, bold=True)


def _rating(a):
    r = a["rating"]
    if r == "Non-conformity":
        return (a["grade"] + " NC" if a["grade"] else "NC, ungraded"), RED
    if r in ("Not verified", "OFI"):
        return r, AMBER
    return (r or "Not rated"), (TEAL if r in ("Conformity", "Good practice") else MUTED)


def _pair(label, value):
    return "<b>" + _safe(label) + "</b>  " + (_safe(value) or "-")


def build_pdf(audit, asof=None):
    """Build the current record and its supporting evidence without writing to disk."""
    asof = asof or date.today()
    meta = audit["meta"]
    pairs = [(q, audit["answers"][q["id"]]) for q in QUESTIONS]
    actions = [(q, a, action_status(a, asof)) for q, a in pairs if needs_action(a)]
    demo = audit["example"]
    banner = "FICTIONAL EXAMPLE" if demo else "DEMO DRAFT"
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=GUTTER, rightMargin=GUTTER, topMargin=59,
        bottomMargin=53, title="Contractor cyber security audit", author="PDi",
        pageCompression=1,
    )

    def furniture(canvas, document):
        canvas.saveState()
        canvas.setFillColor(HexColor(NAVY))
        canvas.rect(0, H - 43, W, 43, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#34BDAD"))
        canvas.rect(0, H - 43, 8, 43, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#FFFFFF"))
        canvas.setFont("AuditBold", 10)
        canvas.drawString(42, H - 26, "PDi     /     Contractor assurance")
        canvas.setFont("AuditBold", 8.1)
        canvas.drawRightString(W - 42, H - 25, banner)
        canvas.setStrokeColor(HexColor(LINE))
        canvas.line(42, 41, W - 42, 41)
        canvas.setFillColor(HexColor(MUTED))
        canvas.setFont("AuditText", 8)
        canvas.drawString(42, 25, "PDi     /     Cyber security audit     /     " + _date(asof.isoformat()))
        canvas.drawRightString(W - 42, 25, "Page " + str(document.page))
        canvas.restoreState()

    def phase_totals(name, records):
        responses = [a for _, a in records]
        nc = [a for a in responses if a["rating"] == "Non-conformity"]
        numbers = [
            len(responses), sum(bool(complete(a)) for a in responses),
            sum(a["grade"] == "Major" for a in nc), sum(a["grade"] == "Minor" for a in nc),
            sum(not a["grade"] for a in nc), sum(a["rating"] == "OFI" for a in responses),
            sum(a["weak"] for a in responses),
        ]
        return [_label(name)] + [
            _text(str(n), bold=(name == "Total" or (i == 2 and n > 0)),
                  colour=RED if i == 2 and n else NAVY, centre=True)
            for i, n in enumerate(numbers)
        ]

    detail = [
        [_label("Contractor"), _text(meta["contractor"]), _label("Site / asset"), _text(meta["site"])],
        [_label("Audit ref."), _text(meta["ref"]), _label("Audit date"), _text(_date(meta["date"]))],
        [_label("Lead auditor"), _text(meta["lead"]), _label("Sponsor"), _text(meta["sponsor"])],
        [_label("Focal point"), _text(meta["focal"]), _label("Register ref."), _text(meta["register_ref"])],
    ]
    major = [(q, a) for q, a in pairs if a["rating"] == "Non-conformity" and a["grade"] == "Major"]
    counts = stats(audit, asof=asof)
    request_count = sum(request_done(r) for r in audit["requests"].values())
    cards = [
        ("Major NCs", counts["major"]), ("Not verified", counts["unverified"]),
        ("Open actions", counts["open"]), ("Overdue", counts["overdue"]),
    ]
    metrics = [[_p('<font size="14">' + str(n) + '</font><br/><br/>' + label,
                   size=8.1, colour=RED if n and i in (0, 3) else NAVY, bold=True, centre=True)
                for i, (label, n) in enumerate(cards)]]
    story = [
        _text("Contractor cyber security audit", size=21, colour=NAVY, bold=True, after=3),
        _text("Industrial automation and control systems (IACS)", size=10, colour=TEAL, after=13),
        _table(None, [17, 33, 17, 33], detail),
        Spacer(1, 8),
        _p(_pair("Auditees", meta["auditees"]), after=4),
        _p(_pair("Scope and criteria", meta["scope"]), after=12),
        _table(None, [1, 1, 1, 1], metrics, padding=9),
        Spacer(1, 12),
        _head("Findings by audit stage"),
        _table(["Stage", "Checks", "Complete", "Major", "Minor", "Ungraded", "OFIs", "Signals"],
               [14, 12, 14, 11, 11, 15, 11, 12],
               [phase_totals(p, [(q, a) for q, a in pairs if q["phase"] == p]) for p in PHASES]
               + [phase_totals("Total", pairs)], centred=range(1, 8)),
        Spacer(1, 6),
        _text(f"{counts['recorded']} of {counts['total']} records complete, including justified exclusions. "
              f"{request_count} of {len(REQUESTS)} evidence groups reviewed or excluded with reasons. "
              f"{counts['good']} examples of good practice recorded.", size=8.6, colour=NAVY, after=5),
        _text("Completion measures documentation. Non-conformities (NCs) are grouped by grade. "
              "Weak signals may accompany any rating. An OFI is an opportunity for improvement.",
              size=8.0, colour=MUTED, after=10),
    ]
    if major:
        story.append(_p(_pair("Major findings", ", ".join(q["id"] for q, _ in major)),
                        colour=RED, bold=True, after=4))
        for q, a in major[:2]:
            if a["note"] and len(a["note"]) < 200 and "\n" not in a["note"]:
                story.append(_p(_pair(q["id"] + "  " + q["topic"], a["note"]), after=4))
        story.append(Spacer(1, 8))
    story += [
        _head("Auditor's summary"),
        _text(meta["summary"] or "No summary recorded.", after=12),
        _head("Reporting basis"),
        _p('The HSE references are indicative links to <link color="' + TEAL + '" href="' +
           _safe(GUIDE_URL) + '">the IACS Inspection Guide, revision 6, Appendix 4</link>. '
           "The agreed contract criteria determine the scope. This report gives no overall regulatory score. "
           "This public demo uses fictional records. Enter register references manually.",
           size=8.1, colour=MUTED),
        PageBreak(),
        _head("Pre-audit evidence requests"),
    ]
    request_rows = []
    for req in REQUESTS:
        r = audit["requests"][req["id"]]
        request_rows.append([
            _p("<b>" + _safe(req["id"] + "  " + req["topic"]) + "</b><br/>" + _safe(req["request"])),
            _p("<b>" + _safe(r["status"]) + "</b><br/>Sent  " + _date(r["sent"]) + "<br/>Due   " + _date(r["due"]),
               colour=RED if r["status"] == "Unavailable" else NAVY),
            _text(r["note"]),
        ])
    story += [
        _table(["Requested evidence", "Status and dates", "Reference or reason"], [43, 23, 34], request_rows),
        Spacer(1, 15),
        _head("Actions and effectiveness"),
    ]
    if actions:
        action_rows = []
        for q, a, status in sorted(actions, key=lambda x: (x[1]["grade"] != "Major", x[2] == "Closed")):
            colour = RED if status in ("Overdue", "Not effective") else (TEAL if status == "Closed" else AMBER)
            action_rows.append([
                _p("<b>" + _safe(q["id"] + "  " + _rating(a)[0]) + "</b><br/>" + _safe(q["topic"]) +
                   "<br/><b>" + _safe(status) + "</b><br/><br/>" +
                   '<font color="' + INK + '">' + (_safe(a["note"]) or "Evidence pending.") + "</font>",
                   colour=colour),
                _p(_pair("Action", a["action"]) + "<br/>" + _pair("Owner", a["owner"]) +
                   "<br/>" + _pair("Start", _date(a["start"])) + "<br/>" + _pair("Target", _date(a["due"])) +
                   "<br/>" + _pair("Action ID", a["register_ref"])),
                _p(_pair("Outcome", a["outcome"]) + "<br/>" + _pair("Evidence", a["proof"]) +
                   "<br/>" + _pair("Verifier", a["verifier"]) + "<br/>" + _pair("Date", _date(a["verified"]))),
            ])
        story.append(_table(["Finding and status", "Action and responsibility", "Effectiveness review"],
                            [33, 34, 33], action_rows))
    else:
        story.append(_text("No actions recorded."))
    appendix = []
    for q, a in pairs:
        rating, colour = _rating(a)
        ref = '<link color="' + TEAL + '" href="' + _safe(GUIDE_URL) + '#page=' + str(q["page"]) + '">'
        ref += _safe(q["guide"]) + " p." + str(q["page"]) + "</link>"
        flags = (["Weak signal"] if a["weak"] else []) + (["Incomplete"] if not complete(a) else [])
        appendix.append([
            _p("<b>" + _safe(q["id"]) + "</b>  " + _safe(q["phase"]) + "<br/>" + ref, size=7.9),
            _p("<b>" + _safe(q["topic"]) + "</b><br/>" + _safe(q["question"]), size=8.1),
            _p("<b>" + _safe(rating) + "</b>" + "".join("<br/>" + f for f in flags), colour=colour, size=7.8),
            _text(a["note"], size=8.1),
        ])
    story += [
        PageBreak(),
        _head("Check record and supporting evidence"),
        _text("The check ID links each finding to its action. HSE references open the corresponding guide page.",
              size=8.1, colour=MUTED, after=8),
        _table(["ID and HSE", "Topic and question", "Assessment", "Evidence or reason for exclusion"],
               [14, 38, 17, 31], appendix, padding=4),
    ]
    doc.build(story, onFirstPage=furniture, onLaterPages=furniture)
    return buf.getvalue()
