"""Record structure, evidence rules, scenario and exports for the contractor audit."""
from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

BANK = json.loads(Path(__file__).with_name("audit_bank.json").read_text(encoding="utf-8"))
QUESTIONS = BANK["questions"]
REQUESTS = BANK["requests"]
PHASES = ["Plan", "Do", "Check", "Act"]
BY_ID = {q["id"]: q for q in QUESTIONS}
TOPICS = list(dict.fromkeys(q["topic"] for q in QUESTIONS))
GUIDE_URL = "https://www.hse.gov.uk/offshore/assets/docs/ed-cyber-security.pdf"
VERSION = "pdi-iacs-public-demo-1"
RATINGS = ["", "Conformity", "Non-conformity", "OFI", "Good practice", "Not applicable", "Not verified"]
REQUEST_STATUS = ["Not requested", "Requested", "Received", "Reviewed", "Unavailable", "Not applicable"]
GRADES = ["", "Major", "Minor"]
OUTCOMES = ["", "Pending", "Effective", "Not effective"]
AUTO_ACTION = {"Non-conformity", "Not verified"}
ACTION_FIELDS = ("action", "owner", "start", "due", "register_ref", "outcome", "proof", "verifier", "verified")
DATE_FIELDS = {"date", "sent", "due", "start", "verified"}
META_FIELDS = ("ref", "contractor", "site", "date", "lead", "sponsor", "focal", "auditees", "scope", "register_ref", "summary")
MAX_BYTES = 5_000_000
SCOPE_EXTRAS = [
    ("B1a", 28, "Policy review", "Which changes trigger a formal review of cyber policy?"),
    ("B2b", 30, "Device approval", "How are contractor devices authorised before use?"),
    ("B3a", 31, "Essential data", "Who owns the information needed for safe operation?"),
    ("B3b", 32, "Data transfers", "How is essential information protected during transfer?"),
    ("B3c", 33, "Stored data", "How are storage safeguards checked when a supplier holds information?"),
    ("B3d", 33, "Mobile data", "How is essential data on portable equipment protected?"),
    ("B5b", 37, "Resilient design", "How is a critical function maintained after a system failure?"),
]


def as_date(s):
    return date.fromisoformat(s) if s else None


def new_inspection(asof=None):
    """Start an independent inspection with an editable reference and UK date."""
    today = asof or datetime.now(ZoneInfo("Europe/London")).date()
    audit = fresh(asof=today)
    audit["meta"]["ref"] = f"INS-{today:%Y%m%d}-{uuid4().hex[:8].upper()}"
    return audit


def fresh(example=False, asof=None):
    today = asof or date.today()
    meta = dict.fromkeys(META_FIELDS, "")
    meta["date"] = today.isoformat()
    row = dict.fromkeys(("rating", "grade", "note", *ACTION_FIELDS), "")
    row.update(weak=False, follow=False, confirm=False)
    audit = dict(version=VERSION, example=example, meta=meta,
                 answers={q["id"]: row.copy() for q in QUESTIONS},
                 requests={r["id"]: dict(status="Not requested", sent="", due="", note="") for r in REQUESTS})
    if not example:
        return audit

    def day(offset):
        return (today + timedelta(days=offset)).isoformat()

    meta.update(ref="DEMO-026", contractor="Example Marine Services", site="Northbank Alpha",
                date=day(-16), lead="Assurance lead", sponsor="Operations manager",
                focal="Contract manager", auditees="Duty technician and service lead", register_ref="DEMO-AUD-26",
                scope="Sample supplier access, oversight and recovery arrangements for offshore control systems.",
                summary="One support session lacked the agreed advance approval. Site management was informed during the review. Confirm correction with a fresh sample of supplier sessions.")
    for n, (key, r) in enumerate(audit["requests"].items()):
        r.update(sent=day(-32), due=day(-18), status="Reviewed" if n < 5 else "Received" if n == 5 else "Requested",
                 note=f"Evidence index {key} checked with the contract team." if n < 5 else
                 "Exercise report still awaiting review." if n == 5 else "Training matrix requested from the vendor.")
    def put(qid, note, rating="Conformity", **kw):
        audit["answers"][qid].update(rating=rating, note=note, **kw)

    put("P01", "Policy CS-01 and minute 14 identify the accountable operations director.")
    put("P02", "The appointment record and shift interviews agree on the cyber lead’s responsibilities.")
    put("P03", "Leadership reviews took place. Two packs repeated an unresolved exception with no change to the commentary.", "OFI", weak=True)
    put("P04", "The supervisor explained how the latest briefing changed the handover to vendors.")
    put("P05", "Interface matrix IM-04 identifies the duties and deputies for both parties.")
    put("P06", "Each of the three reviews sampled followed risk method RM-04.")
    put("P08", "Hazard review HR-03 connects a loss of control to an impaired barrier and identifies the fallback.")
    put("P12", "Section 7 of the service contract sets out vendor access and reporting obligations.")
    put("P13", "The service list and focal point confirmed no subcontracting in the sampled scope.", "Not applicable")
    put("P14", "Exercise EX-04 confirmed the route for notifying the operator.")
    put("D01", "All eight support records identified individual users.")
    put("D03", "One leaver missed the agreed access removal deadline. The account was later disabled.",
        "Non-conformity", grade="Minor", action="Reconcile all departures against the access register and report exceptions.",
        owner="Service lead", start=day(-15), due=day(7), register_ref="DEMO-102", outcome="Pending")
    put("D04", "The review was on schedule. Supporting records took several days to retrieve on two occasions.",
        "OFI", weak=True, follow=True, action="Index the supporting records by service and date.",
        owner="Records lead", start=day(-15), due=day(12), register_ref="DEMO-103", outcome="Pending")
    put("D06", "The review confirmed second-factor checks for eight sampled users.")
    put("D08", "One supplier session on a critical service lacked the required prior authorisation. The auditor notified site management.",
        "Non-conformity", grade="Major", action="Confirm prior approval for each vendor session and independently verify a fresh sample of ten.",
        owner="OT manager", start=day(-16), due=day(-3), register_ref="DEMO-101", outcome="Pending")
    put("D10", "Duty and support teams provided matching session close-out records.")
    put("D31", "The last three scheduled backups completed within the required period.")
    put("C01", "An independent reviewer with recorded competence completed the previous assurance review.")
    put("C02", "Action 27 had an owner, dated completion evidence and an independent review.")
    put("C05", "Retention review LR-02 confirmed access is restricted to authorised roles.")
    put("C11", "Two controlled restoration records included test results and independent acceptance.", "Good practice")
    put("A02", "The last exercise followed the agreed escalation sequence.")
    put("A05", "The exercise register and attendance records matched the approved schedule.")
    put("A07", "One exercise action lacked a recorded follow-up review.", "Non-conformity", grade="Minor",
        action="Review the exercise action and confirm the change with the duty team.", owner="Exercise lead",
        start=day(-15), due=day(-4), register_ref="DEMO-104", outcome="Effective", proof="Repeat drill EX-06 verified the new response.",
        verifier="Independent reviewer", verified=day(-5), confirm=True)
    put("A14", "Review IR-07 considered workload and technical factors and tested the changes at a second site.", "Good practice")
    return audit


def record_issue(a):
    r = a["rating"]
    if not r:
        return "Choose a rating"
    if r == "Non-conformity" and not a["grade"]:
        return "Select Major or Minor"
    if not a["note"].strip():
        return {"Not applicable": "Explain the exclusion", "Not verified": "Explain the evidence gap"}.get(r, "Add evidence")
    return ""


def complete(a):
    return not record_issue(a)


def needs_action(a):
    # Preserve an existing action when a finding is reclassified.
    return a["rating"] in AUTO_ACTION or a["follow"] or any(a[k].strip() for k in ACTION_FIELDS)


def overdue(a, asof=None):
    return bool(needs_action(a) and a["due"] and as_date(a["due"]) < (asof or date.today()) and not closed(a, asof))


def closure_issues(a, asof=None):
    issues = []
    if not complete(a) or a["rating"] == "Not verified":
        issues.append("Resolve and evidence the assessment")
    if not all(a[k].strip() for k in ("action", "owner", "start", "due", "register_ref")):
        issues.append("Enter the action, owner, dates and Action reference")
    if a["start"] and a["due"] and a["due"] < a["start"]:
        issues.append("The target precedes the start")
    if a["outcome"] != "Effective":
        issues.append("Verify that the action is effective")
    if not all(a[k].strip() for k in ("proof", "verifier", "verified")):
        issues.append("Enter effectiveness evidence, verifier and date")
    if a["verified"] and (a["verified"] < a["start"] or as_date(a["verified"]) > (asof or date.today())):
        issues.append("Use a verification date from the start date through today")
    return issues


def closed(a, asof=None):
    return bool(a["confirm"] and not closure_issues(a, asof))


def action_status(a, asof=None):
    if not needs_action(a):
        return ""
    if closed(a, asof):
        return "Closed"
    if overdue(a, asof):
        return "Overdue"
    if not a["action"].strip():
        return "Add action"
    if not all(a[k].strip() for k in ("owner", "start", "due", "register_ref")) or a["due"] < a["start"]:
        return "Incomplete"
    return {"Not effective": "Not effective", "Effective": "Verify closure"}.get(a["outcome"], "Open")


def request_done(r):
    if r["status"] == "Not applicable":
        return bool(r["note"].strip())
    return bool(r["status"] == "Reviewed" and r["note"].strip() and r["sent"] and r["due"] >= r["sent"])


def stats(audit, ids=None, asof=None):
    rows = [audit["answers"][key] for key in (BY_ID if ids is None else ids)]
    n = sum(complete(a) for a in rows)
    nc = [a for a in rows if a["rating"] == "Non-conformity"]
    act = [a for a in rows if needs_action(a)]
    nclosed = sum(closed(a, asof) for a in act)
    ratings = [a["rating"] for a in rows]
    return dict(total=len(rows), recorded=n, remaining=len(rows)-n, nc=len(nc),
                major=sum(a["grade"] == "Major" for a in nc), minor=sum(a["grade"] == "Minor" for a in nc),
                ungraded=sum(not a["grade"] for a in nc), weak=sum(a["weak"] for a in rows),
                ofi=ratings.count("OFI"), good=ratings.count("Good practice"), excluded=ratings.count("Not applicable"),
                unverified=ratings.count("Not verified"), actions=len(act), closed=nclosed, open=len(act)-nclosed,
                overdue=sum(overdue(a, asof) for a in act))


def action_keys(audit):
    rows = audit["answers"]
    ids = [key for key in BY_ID if needs_action(rows[key])]
    return sorted(ids, key=lambda k: (closed(rows[k]), rows[k]["grade"] != "Major",
                                     not overdue(rows[k]), rows[k]["due"] or "9999-12-31", k))


def edit(audit, area, key, field, value):
    row = audit[area] if area == "meta" else audit[area][key]
    if row[field] == value:
        return
    if field == "confirm" and value and closure_issues(row):
        raise ValueError("Review closure evidence before confirming.")
    row[field] = value
    if area == "answers" and field != "confirm":
        row["confirm"] = False
        if field == "rating" and value != "Non-conformity":
            row["grade"] = ""


def dump(audit):
    return json.dumps(audit, ensure_ascii=False, indent=2).encode("utf-8")


def restore(raw):
    """Only accept data from this schema. Never evaluate user-provided content."""
    if len(raw) > MAX_BYTES:
        raise ValueError("Draft exceeds the 5 MB limit.")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError("Choose a valid JSON audit draft.") from exc
    template = fresh()
    if not isinstance(data, dict) or data.get("version") != VERSION or set(data) != set(template) or type(data.get("example")) is not bool:
        raise ValueError("Choose a fictional draft exported by this public demo.")
    for area in ("meta", "requests", "answers"):
        if not isinstance(data[area], dict) or set(data[area]) != set(template[area]):
            raise ValueError(f"The {area} section is incomplete.")
        rows = [(data[area], template[area])] if area == "meta" else [(v, template[area][k]) for k, v in data[area].items()]
        for row, example in rows:
            if not isinstance(row, dict) or set(row) != set(example):
                raise ValueError(f"Invalid fields in {area}.")
            for k, v in row.items():
                if isinstance(v, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in v):
                    raise ValueError("Invalid text in draft.")
                if type(v) is not type(example[k]) or (isinstance(v, str) and (len(v) > 4000 or any(ord(c)<32 and c not in '\n\r\t' for c in v))):
                    raise ValueError(f"Invalid value in {k}.")
                if k in DATE_FIELDS and v:
                    try:
                        d = as_date(v)
                        if not 1900 <= d.year <= 2100 or d.isoformat() != v:
                            raise ValueError()
                    except ValueError as exc:
                        raise ValueError(f"Invalid date in {k}.") from exc
            for k, options in (("status", REQUEST_STATUS), ("rating", RATINGS), ("grade", GRADES), ("outcome", OUTCOMES)):
                if k in row and row[k] not in options:
                    raise ValueError(f"Invalid selection in {k}.")
            if area == "answers" and row["rating"] != "Non-conformity" and row["grade"]:
                raise ValueError("Only non-conformities can carry a grade.")
    return data


def csv_export(audit, actions_only=False):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    def safe(s):
        s = str(s)
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
    writer.writerow(["Dataset", "Audit", "Contractor", "Site", "Date", "ID", "Stage", "Topic", "Question", "HSE outcome",
                     "Guide page", "Rating", "NC grade", "Weak signal", "Evidence or explanation", "Record status",
                     "Action status", "Action", "Owner", "Start", "Target", "Action ID", "Effectiveness", "Verification evidence",
                     "Verifier", "Verified on"])
    for qid in (action_keys(audit) if actions_only else BY_ID):
        q = BY_ID[qid]
        a = audit["answers"][qid]
        writer.writerow(map(safe, ["Fictional example" if audit["example"] else "Demo draft",
            *[audit["meta"][k] for k in ("ref", "contractor", "site", "date")],
            qid, q["phase"], q["topic"], q["question"], q["guide"], q["page"], a["rating"], a["grade"],
            "Yes" if a["weak"] else "No", a["note"], record_issue(a) or "Recorded", action_status(a),
            *[a[k] for k in ACTION_FIELDS]]))
    return out.getvalue().encode("utf-8-sig")

