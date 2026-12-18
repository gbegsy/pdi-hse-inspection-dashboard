"""Run from the project folder with python -m streamlit run app.py."""
from datetime import date, timedelta
from html import escape
from pathlib import Path
import re
import streamlit as st

import audit_core as core
from report import build_pdf

st.set_page_config(page_title="Contractor cyber security | PDi", page_icon=":material/verified_user:",
                   layout="wide", initial_sidebar_state="auto")
ss = st.session_state
PAGES = ["Overview", "Audit details", "Evidence requests", "Audit checks", "Actions", "Report"]
if "audit" not in ss:
    ss.audit = core.fresh(example=True)
    ss.page = "Overview"
    ss.topic_idx = 0
    ss.epoch = 0
if "inspections" not in ss:
    # Keep any draft that was already open when this version was deployed.
    ss.inspections = [ss.audit]
    ss.active = 0
    ss.views = {}
doc = ss.audit
meta = doc["meta"]
ans = doc["answers"]
stats = core.stats(doc)
slug = re.sub("[^A-Za-z0-9_-]+", "_", meta["ref"]).strip("_")[:50] or "contractor"
filename = ("EXAMPLE_" if doc["example"] else "") + slug + "_cyber"


def h(x):
    return escape(str(x), quote=True)


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def heading(label, sub=""):
    html(f'<div class="pdi-subhead">{h(label)}</div>' +
         (f'<div class="pdi-small">{h(sub)}</div>' if sub else ""))


def tag(label, kind=""):
    return f'<span class="pdi-pill {kind}">{h(label)}</span>'


def fmt_date(value):
    return core.as_date(value).strftime("%d %b %Y") if value else "Date pending"


def table(heads, rows):
    if not rows:
        st.caption("No records match this view.")
        return
    head = "".join(f"<th>{h(x)}</th>" for x in heads)
    body = "".join("<tr>" + "".join(f"<td>{h(x)}</td>" for x in r) + "</tr>" for r in rows)
    html(f'<div class="pdi-table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def kpis(rows):
    cells = "".join(f'<div class="pdi-stat {kind}"><label>{h(label)}</label><strong>{h(val)}</strong>'
                    f'<small>{h(note)}</small></div>' for label, val, note, kind in rows)
    html(f'<div class="pdi-grid">{cells}</div>')


def progress(n, total):
    return f'<div class="pdi-track"><i style="width:{100*n/total:.2f}%"></i></div>'


def go(page, target=None):
    ss.page = page
    if page == "Audit checks" and target:
        ss.topic_idx = core.TOPICS.index(core.BY_ID[target]["topic"])
        ss.focus = target
        ss.pop("topic_choice", None)
        ss.pop("jump", None)
    if page == "Actions" and target:
        ss.action_key = target
        ss.act_filter = "All"


def nav(label, page, target=None, key=None, main=False):
    st.button(label, key=key or "nav_"+label, type="primary" if main else "secondary",
              on_click=go, args=(page, target), width="stretch")


def activate(index, default_page="Overview"):
    """Keep the current record and its position, and reset only transient controls."""
    ss.views[ss.active] = (ss.page, ss.topic_idx)
    ss.active = index
    ss.audit = ss.inspections[index]
    ss.page, ss.topic_idx = ss.views.get(index, (default_page, 0))
    ss.epoch += 1
    for key in ("focus", "topic_choice", "jump", "action_key", "act_filter", "problem", "created"):
        ss.pop(key, None)


def switch_inspection():
    index = ss.inspection_picker
    if index != ss.active:
        activate(index)


def load_audit(kind):
    if kind == "new":
        ss.inspections.append(core.new_inspection())
        activate(len(ss.inspections) - 1, "Audit details")
        ss.created = True
        return
    try:
        if kind == "import":
            src = ss.get(f"draft_file_{ss.epoch}")
            if src is None:
                raise ValueError("Choose a JSON draft first.")
            new = core.restore(src.getvalue())
        else:
            new = core.fresh(example=kind == "demo")
    except ValueError as exc:
        ss.problem = str(exc)
        return
    # Opening an identical file twice reuses its record. Different versions
    # remain separate even when they share an editable reference.
    if new not in ss.inspections:
        ss.inspections.append(new)
    activate(ss.inspections.index(new))
    ss.page = "Overview"


def inspection_bar():
    labels = []
    for number, record in enumerate(ss.inspections, start=1):
        m = record["meta"]
        ref = m["ref"].strip()[:50] or "Untitled"
        name = (m["contractor"].strip() or m["site"].strip())[:60]
        labels.append(f"{number}  ·  {ref}" + (f"  ·  {name}" if name else ""))
    picker, create = st.columns([3, 1.25], vertical_alignment="bottom")
    with picker:
        st.selectbox("Inspections in this session", range(len(labels)),
                     index=ss.active, format_func=labels.__getitem__,
                     key="inspection_picker", on_change=switch_inspection)
    with create:
        st.button("New inspection", key="new", on_click=load_audit, args=("new",),
                  icon=":material/add:", type="primary", width="stretch")
    if ss.page != "Audit details":
        ss.pop("created", None)
    elif ss.get("created", False):
        st.success("Inspection created with 79 blank checks. You can edit the reference and date below.")


def on_edit(area, item, name, wid, record_index):
    value = ss[wid]
    if name in core.DATE_FIELDS:
        value = value.isoformat() if value else ""
    # Field blur and a switch can arrive together. Edit the record that owned
    # the input, even if the active inspection has already changed.
    core.edit(ss.inspections[record_index], area, item, name, value)
    if area == "answers" and record_index == ss.active:
        if name == "rating":
            ss.pop(f"fld_{ss.epoch}_answers_{item}_grade", None)
        if name != "confirm":
            ss.pop(f"fld_{ss.epoch}_answers_{item}_confirm", None)


def field(label, area, item, name, *, opts=None, text=False, prompt="", disabled=False):
    row = doc[area] if area == "meta" else doc[area][item]
    val = row[name]
    # A switch must never let a widget from the last inspection populate this one.
    wid = f"fld_{ss.epoch}_{area}_{item}_{name}"
    args = dict(key=wid, disabled=disabled, on_change=on_edit, args=(area, item, name, wid, ss.active))
    if name in core.DATE_FIELDS:
        st.date_input(label, value=core.as_date(val), min_value=date(1900, 1, 1),
                      max_value=date(2100, 12, 31), format="DD/MM/YYYY", **args)
    elif opts:
        st.selectbox(label, opts, index=opts.index(val), format_func=lambda v: v or "Select…", **args)
    elif type(val) is bool:
        st.checkbox(label, value=val, **args)
    elif text:
        st.text_area(label, value=val, max_chars=4000, height=96, placeholder=prompt, **args)
    else:
        st.text_input(label, value=val, max_chars=4000, placeholder=prompt, **args)


def download(label, data, suffix, mime, key=None, main=False):
    st.download_button(label, data=data, file_name=filename+suffix, mime=mime,
                       key=key or "export_"+suffix, type="primary" if main else "secondary",
                       on_click="ignore", width="stretch")


def sidebar():
    with st.sidebar:
        html('<div class="pdi-brand"><div class="pdi-word">PDi</div><div><strong>Cyber security</strong>'
             '<br><small>Contractor assurance</small></div></div>')
        st.radio("Workspace", PAGES, key="page", label_visibility="collapsed")
        st.divider()
        html(f'<div class="pdi-row"><b>Audit progress</b><span class="pdi-small">{stats["recorded"]} / {stats["total"]}</span></div>'
             + progress(stats["recorded"], stats["total"]))
        download("Save draft to file", core.dump(doc), ".json", "application/json", key="draft")
        st.caption("This saves the selected inspection. Download each draft you want to keep before refreshing or closing the tab.")
        with st.expander("Open a saved audit"):
            st.caption("Upload only a fictional draft saved from this public demo.")
            st.file_uploader("Audit draft", type=["json"], key=f"draft_file_{ss.epoch}")
            st.button("Open draft", on_click=load_audit, args=("import",), width="stretch")
            st.button("Reload fictional example", on_click=load_audit, args=("demo",), width="stretch")
        if "problem" in ss:
            st.warning(ss.pop("problem"))
        st.markdown(f"[HSE inspection guide ↗]({core.GUIDE_URL}#page=17)")


def hero():
    title = "Contractor cyber security" if ss.page == "Overview" else ss.page
    items = [meta["ref"] or "New audit", meta["contractor"] or "Contractor pending",
             meta["site"] or "Site pending", fmt_date(meta["date"])]
    label = "Fictional example" if doc["example"] else "Demo draft"
    html(f'<div class="pdi-hero"><div class="pdi-hero-top"><div class="pdi-kicker">PDi &nbsp; / &nbsp; IACS assurance</div>'
         f'<span class="pdi-tag">{label}</span></div><div class="pdi-title">{h(title)}</div>'
         f'<div class="pdi-subtitle">{" &nbsp; / &nbsp; ".join(h(x) for x in items)}</div>'
         '<div class="demo-note"><b>Public demo</b> &nbsp;·&nbsp; Use fictional data only. Keep real audit evidence and personal details out of this app.</div></div>')


def overview():
    kpis([
        ("Checks recorded", f'{stats["recorded"]} / {stats["total"]}', f'{stats["remaining"]} still to complete', ""),
        ("Major findings", stats["major"], f'{stats["minor"]} minor and {stats["ungraded"]} ungraded', "flag" if stats["major"] else ""),
        ("Open actions", stats["open"], f'{stats["overdue"]} overdue', "flag" if stats["overdue"] else ""),
        ("Weak signals", stats["weak"], f'{stats["ofi"]} opportunities to improve', "")])
    left, right = st.columns([1, 1.05], gap="medium")
    with left:
        bars = []
        for phase in core.PHASES:
            s = core.stats(doc, [q["id"] for q in core.QUESTIONS if q["phase"] == phase])
            bars.append(f'<div class="pdi-stage"><strong>{phase}</strong>{progress(s["recorded"], s["total"])}'
                        f'<span class="number">{s["recorded"]} / {s["total"]}</span></div>')
        html('<div class="pdi-panel"><div class="pdi-subhead">Coverage by stage</div>'
             + "".join(bars) + '<div class="pdi-small">Coverage counts records with evidence or a reason for exclusion. It does not measure compliance.</div></div>')
        next_one = next((k for k, a in ans.items() if not core.complete(a)), None)
        if next_one:
            nav(f"Continue at {next_one}", "Audit checks", next_one, main=True)
        else:
            nav("Review the report", "Report", main=True)
    with right:
        open_ids = [i for i in core.action_keys(doc) if not core.closed(ans[i])]
        if open_ids:
            k = open_ids[0]
            q, a = core.BY_ID[k], ans[k]
            title = f'{k}  /  {q["topic"]}'
            severity = a["grade"] or a["rating"] or "Follow-up"
            status = core.action_status(a)
            html('<div class="pdi-panel"><div class="pdi-row"><div class="pdi-kicker">Priority follow-up</div>'
                 + tag(severity, "red" if severity == "Major" else "gold") + tag(status, "red" if core.overdue(a) else "gold")
                 + f'</div><div class="pdi-subhead" style="margin-top:12px">{h(title)}</div>'
                 + f'<div class="pdi-small">{h((a["note"] or q["question"])[:225])}</div>'
                 + '<div class="pdi-rule"></div>'
                 + f'<div class="pdi-small"><b>{h(a["owner"] or "Owner pending")}</b> &nbsp; / &nbsp; Target {fmt_date(a["due"])}</div></div>')
            nav(f"Review {k} action", "Actions", k)
        else:
            done = sum(core.request_done(r) for r in doc["requests"].values())
            html('<div class="pdi-panel"><div class="pdi-kicker">Pre-audit evidence</div>'
                 + f'<div class="pdi-subhead">{done} of {len(core.REQUESTS)} groups reviewed or excluded</div>'
                 + progress(done, len(core.REQUESTS)) + '<div class="pdi-small">Agree the contract scope and request records at least two weeks before the visit.</div></div>')
            nav("Review evidence requests", "Evidence requests")
    heading("Topic breakdown", "Choose a stage to inspect the recorded findings by topic.")
    stage = st.radio("Stage breakdown", ["All"]+core.PHASES, horizontal=True, label_visibility="collapsed")
    rows = []
    for topic in core.TOPICS:
        qs = [q for q in core.QUESTIONS if q["topic"] == topic]
        phase = qs[0]["phase"]
        if stage not in ("All", phase):
            continue
        s = core.stats(doc, [q["id"] for q in qs])
        rows.append([phase, topic, f'{s["recorded"]} / {s["total"]}', s["major"], s["minor"],
                     s["ungraded"], s["unverified"], s["ofi"], s["weak"], s["open"]])
    table(["Stage","Topic","Recorded","Major","Minor","Ungraded","Unverified","OFIs","Signals","Open"], rows)


def details():
    def meta_field(label, key, **kwargs):
        field(label, "meta", "", key, **kwargs)
    heading("Audit scope", "Agree the scope, sample and applicable requirements with the contractor and the audit sponsor.")
    a, b, c = st.columns(3)
    with a:
        meta_field("Audit reference", "ref")
        meta_field("Contractor", "contractor")
        meta_field("Lead auditor", "lead")
    with b:
        meta_field("Audit date", "date")
        meta_field("Site or asset", "site")
        meta_field("Audit sponsor", "sponsor")
    with c:
        meta_field("Register reference", "register_ref")
        meta_field("Contractor focal point", "focal")
        meta_field("Auditees or roles", "auditees")
    meta_field("Scope and agreed criteria", "scope", text=True, prompt="State the services, critical functions, sampling period and applicable clauses.")
    with st.expander("HSE scope review and framework references"):
        st.write("These seven Appendix 4 outcomes have no dedicated check in this audit. Agree whether they are relevant and record any additional scope above.")
        for code, page, label, text in core.SCOPE_EXTRAS:
            st.markdown(f"[{code} · {label}]({core.GUIDE_URL}#page={page})  —  {text}")
        st.caption("Indicative mapping to HSE’s Cyber Security for Industrial Automation and Control Systems Inspection Guide, revision 6, Appendix 4. Confirm the scope and finding categories against the applicable contract and current procedures.")
    evidence_col, checks_col = st.columns(2)
    with evidence_col:
        nav("Go to evidence requests", "Evidence requests")
    with checks_col:
        nav("Start inspection" if not stats["recorded"] else "Continue inspection", "Audit checks", main=True)


def evidence():
    done = sum(core.request_done(r) for r in doc["requests"].values())
    heading(f"{done} of {len(core.REQUESTS)} groups reviewed or excluded",
            "Request evidence at least two weeks before the audit. Use controlled document references. Keep credentials, drawings and raw logs out of the app.")
    if meta["date"]:
        st.caption("Suggested request date  /  " + (core.as_date(meta["date"]) - timedelta(days=14)).strftime("%d %b %Y"))
    for req in core.REQUESTS:
        key = req["id"]
        r = doc["requests"][key]
        with st.container(border=True):
            heading(key+"   /   "+req["topic"],req["request"])
            cols = st.columns([1.25,1,1])
            with cols[0]:
                field("Review status","requests",key,"status",opts=core.REQUEST_STATUS)
            with cols[1]:
                field("Requested on","requests",key,"sent")
            with cols[2]:
                field("Needed by","requests",key,"due")
            field("Reference or reason","requests",key,"note",prompt="Document ID, revision and date, or reason for absence")
            if r["status"] == "Unavailable":
                st.warning("Raise this with site management and record why the evidence was unavailable.")
            elif r["due"] and r["sent"] and r["due"] < r["sent"]:
                st.warning("The due date is earlier than the request date.")
            elif r["status"]=="Requested" and r["due"] and core.as_date(r["due"])<date.today():
                st.warning("This request is overdue.")
            elif r["status"] in ("Reviewed","Not applicable") and not core.request_done(r):
                st.caption("Add the exclusion reason." if r["status"]=="Not applicable" else "Record both dates and an evidence reference.")
    nav("Open audit checks","Audit checks",main=True)


def set_topic(i=None):
    ss.topic_idx = i if i is not None else core.TOPICS.index(ss.topic_choice)
    ss.pop("focus", None)
    if i is not None:
        ss.pop("topic_choice",None)


def checks():
    i = ss.topic_idx
    topic = core.TOPICS[i]
    qs = [q for q in core.QUESTIONS if q["topic"] == topic]
    focus = ss.get("focus")
    if focus:
        qs.sort(key=lambda q:q["id"]!=focus)
    phase = qs[0]["phase"]
    done = sum(core.complete(ans[q["id"]]) for q in qs)
    def label(t):
        stage = next(q["phase"] for q in core.QUESTIONS if q["topic"]==t)
        return f"{core.TOPICS.index(t)+1:02d}  /  {stage}  /  {t}"
    c1,c2,c3 = st.columns([1,4,1],vertical_alignment="bottom")
    with c1:
        st.button("Previous",disabled=i==0,on_click=set_topic,args=(i-1,),width="stretch")
    with c2:
        st.selectbox("Audit topic", core.TOPICS, index=i, key="topic_choice", format_func=label, on_change=set_topic)
    with c3:
        if i==len(core.TOPICS)-1:
            nav("Actions","Actions",key="end_checks",main=True)
        else:
            st.button("Next",on_click=set_topic,args=(i+1,),width="stretch",type="primary")
    html(f'<div class="pdi-row"><div class="pdi-kicker">{h(phase)} &nbsp; / &nbsp; {h(topic)}</div>'
         f'<span class="pdi-small">{done} of {len(qs)} recorded</span></div>'+progress(done,len(qs)))
    with st.expander("Find a check or review the rating guide"):
        selected = st.selectbox("Search by reference or question", list(core.BY_ID), index=None,
            format_func=lambda k:f'{k}   {core.BY_ID[k]["question"]}', key="jump")
        if selected:
            nav("Open selected check","Audit checks",selected,key="jump_btn")
        st.write("Conformity meets the criterion. Good practice exceeds it. An opportunity for improvement (OFI) meets the requirement and identifies a possible improvement.")
        st.write("Use a major non-conformity for serious risk and a minor one for an isolated or administrative lapse. Flag an emerging concern as a weak signal independently of the rating.")
        st.write("Explain exclusions. Use Not verified if evidence is missing and raise this with site management. Report any immediate and significant risk without delay.")
    for q in qs:
        key = q["id"]
        a = ans[key]
        with st.container(border=True):
            label = "Recorded" if core.complete(a) else core.record_issue(a)
            html(f'<div class="pdi-row"><span class="pdi-kicker">{key} &nbsp; / &nbsp; '
                 f'<a class="pdi-link" href="{core.GUIDE_URL}#page={q["page"]}" target="_blank" rel="noopener">HSE {q["guide"]} · p. {q["page"]} ↗</a></span>'
                 + tag(label,"" if core.complete(a) else "gold") + '</div>'
                 + f'<div class="pdi-subhead" style="margin-top:9px">{h(q["question"])}</div>'
                 + f'<div class="pdi-bullet">{h(q["evidence"])}</div>')
            c1,c2,c3 = st.columns([2,1,1],vertical_alignment="center")
            with c1:
                field("Rating","answers",key,"rating",opts=core.RATINGS)
            with c2:
                if a["rating"]=="Non-conformity":
                    field("Grade","answers",key,"grade",opts=core.GRADES)
                elif a["rating"]=="Not verified":
                    html(tag("Action required","gold"))
                else:
                    field("Raise action","answers",key,"follow")
            with c3:
                field("Weak signal","answers",key,"weak")
            field("Evidence or reason","answers",key,"note",text=True,
                  prompt="Cite a dated sample and finding, or explain the exclusion or evidence gap.")
            if a["rating"]=="Non-conformity" and a["grade"]=="Major":
                st.warning("Report any immediate and significant risk to site management without delay.")
            if a["rating"]=="Not verified":
                st.caption("Raise the evidence gap with site management. An action is required.")
            if core.needs_action(a):
                nav(f'{key} action  ·  {core.action_status(a)}',"Actions",key,key="follow_"+key)
    if i<len(core.TOPICS)-1:
        st.button("Next topic  /  "+core.TOPICS[i+1],on_click=set_topic,args=(i+1,),width="stretch",type="primary")
    else:
        nav("Review actions","Actions",main=True)


def actions():
    ids = core.action_keys(doc)
    if not ids:
        heading("No actions recorded", "Non-conformities and unverified items open an action. Other ratings can have a follow-up when agreed.")
        nav("Assess controls","Audit checks",main=True)
        return
    heading("Action register", "Select a finding below to assign the action and verify effectiveness. Enter action references manually.")
    rows=[]
    for k in ids:
        a = ans[k]
        rows.append([k,core.BY_ID[k]["topic"],a["grade"] or a["rating"] or "Pending",
                     a["owner"] or "Unassigned",fmt_date(a["due"]),core.action_status(a)])
    left,right=st.columns([1,3])
    with left:
        filter_by=st.selectbox("Show",["All","Open","Overdue","Major","Closed"],key="act_filter")
    def include(k):
        a=ans[k]
        return {"All":True,"Open":not core.closed(a),"Overdue":core.overdue(a),
                "Major":a["grade"]=="Major","Closed":core.closed(a)}[filter_by]
    options=[k for k in ids if include(k)]
    if not options:
        st.info("No actions match this filter.")
        return
    table(["ID","Topic","Finding","Owner","Target","Status"],[r for r in rows if r[0] in options])
    with right:
        if ss.get("action_key") not in options:
            ss.action_key=options[0]
        key=st.selectbox("Select action",options,key="action_key",
                         format_func=lambda k:k+"   /   "+core.BY_ID[k]["question"])
    a,q=ans[key],core.BY_ID[key]
    with st.container(border=True):
        html('<div class="pdi-row">'+tag(key+"   /   "+(a["grade"] or a["rating"] or "Pending"))+
             tag(core.action_status(a),"red" if core.overdue(a) else "")+'</div>')
        heading(q["question"],a["note"] or "Return to the assessment and add the finding.")
        nav("Open check "+key,"Audit checks",key,key="goto_check")
        field("Agreed action","answers",key,"action",text=True,prompt="Describe the correction, acceptance criterion and how it will be checked.")
        c1,c2=st.columns(2)
        with c1:
            field("Action owner","answers",key,"owner")
            field("Start date","answers",key,"start")
        with c2:
            field("Action reference","answers",key,"register_ref")
            field("Target date","answers",key,"due")
        st.divider()
        heading("Effectiveness review", "Any change to the finding or its action reopens the review.")
        c1,c2,c3=st.columns(3)
        with c1:
            field("Outcome","answers",key,"outcome",opts=core.OUTCOMES)
        with c2:
            field("Verified by","answers",key,"verifier")
        with c3:
            field("Verification date","answers",key,"verified")
        field("Verification evidence","answers",key,"proof",text=True,prompt="What did the follow-up sample demonstrate?")
        gaps=core.closure_issues(a)
        if gaps:
            st.caption(". ".join(gaps)+".")
        field("Confirm verified closure","answers",key,"confirm",disabled=bool(gaps))
        if core.closed(a):
            st.success("Verified closure recorded.")
    download("Download action register",core.csv_export(doc,True),"_actions.csv","text/csv",key="register")


def report_page():
    heading("Review and export", "This report reflects the current session. Save a JSON draft to continue the audit later.")
    counts=[("Checks remaining",stats["remaining"],"Rating or evidence needed",""),
        ("Unverified",stats["unverified"],"Evidence gaps","flag" if stats["unverified"] else ""),
        ("Action reviews", stats["open"],f'{stats["overdue"]} overdue',"flag" if stats["overdue"] else ""),
        ("Verified closures",stats["closed"],"With evidence","")]
    kpis(counts)
    missing = [k for k in ("ref","contractor","site","date","lead","scope") if not meta[k].strip()]
    if missing:
        st.caption("Audit details to complete   /   "+", ".join(missing))
    field("Lead auditor’s summary","meta","","summary",text=True,prompt="Summarise the main risks, good practice and agreed follow-up.")
    c1,c2,c3=st.columns(3)
    with c1:
        download("Audit report  ·  PDF",build_pdf(doc),".pdf","application/pdf",main=True)
    with c2:
        download("All checks  ·  CSV",core.csv_export(doc),"_checks.csv","text/csv")
    with c3:
        download("Action register  ·  CSV",core.csv_export(doc,True),"_actions.csv","text/csv")
    selected=st.radio("Review",["Findings","Weak signals","Incomplete","All checks"],horizontal=True)
    rows=[]
    for q in core.QUESTIONS:
        k=q["id"]
        a=ans[k]
        if selected=="Findings" and not (core.needs_action(a) or a["rating"] in ("OFI","Good practice")):
            continue
        if selected=="Weak signals" and not a["weak"]:
            continue
        if selected=="Incomplete" and core.complete(a):
            continue
        rows.append([k,q["topic"],a["rating"] or "Unrated",a["grade"] or "—",a["note"] or core.record_issue(a),core.action_status(a) or "—"])
    table(["ID","Topic","Rating","Grade","Evidence or reason","Action"],rows)
    st.caption("PDF and CSV exports contain references entered in this session. Store them only in the approved location.")


html("<style>"+Path(__file__).with_name("style.css").read_text(encoding="utf-8")+"</style>")
sidebar()
hero()
inspection_bar()
dict(zip(PAGES, (overview, details, evidence, checks, actions, report_page)))[ss.page]()

