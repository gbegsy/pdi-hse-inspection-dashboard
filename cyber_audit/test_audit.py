"""Run with python -m unittest -v in the application folder."""
import csv
import io
import unittest
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

import audit_core as core
from report import build_pdf


class AuditTests(unittest.TestCase):
    def test_bank(self):
        self.assertEqual((len(core.BY_ID),len(core.TOPICS),len(core.REQUESTS)), (79,23,7))
        self.assertEqual([sum(q["phase"]==stage for q in core.QUESTIONS) for stage in core.PHASES],[19,33,12,15])
        self.assertTrue(all(22<=q["page"]<=46 and q["id"] and q["guide"] for q in core.QUESTIONS))

    def test_evidence_and_closure(self):
        doc=core.fresh()
        a=doc["answers"]["D08"]
        self.assertEqual(core.stats(doc)["recorded"],0)
        a.update(rating="Non-conformity",note="Missing authorisation")
        self.assertFalse(core.complete(a))
        self.assertEqual(core.stats(doc)["ungraded"],1)
        a.update(grade="Major")
        self.assertEqual(core.action_status(a),"Add action")
        a.update(action="Review approval sample",owner="Lead",start="2026-06-01",due="2026-06-12",register_ref="demo",
                 outcome="Effective",proof="Observed",verifier="Reviewer",verified="2026-06-20",confirm=True)
        self.assertEqual(core.action_status(a,date(2026,6,15)),"Overdue")
        self.assertEqual(core.action_status(a,date(2026,6,20)),"Closed")
        core.edit(doc,"answers","D08","proof","")
        self.assertFalse(a["confirm"])
        self.assertFalse(core.closed(a))
        core.edit(doc,"answers","D08","rating","Not verified")
        self.assertFalse(a["grade"])
        self.assertTrue(core.needs_action(a))

    def test_drafts_and_exports(self):
        for demo in (True,False):
            d=core.fresh(demo)
            self.assertEqual(d,core.restore(core.dump(d)))
            self.assertTrue(build_pdf(d).startswith(b"%PDF"))
            rows=list(csv.reader(io.StringIO(core.csv_export(d).decode("utf-8-sig"))))
            self.assertEqual(len(rows),80)
            self.assertTrue(all(len(row)==len(rows[0]) for row in rows))
        a=core.fresh()
        del a["answers"]["P01"]
        with self.assertRaises(ValueError):
            core.restore(core.dump(a))
        with self.assertRaises(ValueError):
            core.restore(b"garbage")

    def test_example(self):
        s=core.stats(core.fresh(True))
        self.assertEqual([s[x] for x in ("recorded","major","minor","actions","open","overdue","closed")],[25,1,2,4,3,1,1])

    def test_blank_inspection(self):
        day = date(2026, 12, 18)
        first, second = core.new_inspection(day), core.new_inspection(day)
        self.assertRegex(first["meta"]["ref"], r"^INS-20261218-[0-9A-F]{8}$")
        self.assertNotEqual(first["meta"]["ref"], second["meta"]["ref"])
        self.assertEqual(first["meta"]["date"], "2026-12-18")
        self.assertFalse(first["example"])
        self.assertEqual(first, core.restore(core.dump(first)))
        first["answers"]["D08"]["note"] = "Independent sample"
        first["requests"]["R01"]["note"] = "Independent request"
        self.assertEqual(second["answers"], core.fresh()["answers"])
        self.assertEqual(second["requests"], core.fresh()["requests"])

    def test_session_switching(self):
        t = AppTest.from_file(str(Path(__file__).with_name('app.py')), default_timeout=20).run()
        t.button(key="new").click().run()
        ref = t.session_state["audit"]["meta"]["ref"]
        t.text_input(key="fld_1_meta__contractor").set_value("Sample contractor").run()
        t.button(key="nav_Start inspection").click().run()
        t.selectbox(key="fld_1_answers_P01_rating").set_value("Not verified").run()
        t.text_area(key="fld_1_answers_P01_note").set_value("Sample gap").run()
        t.button(key="new").click().run()
        self.assertNotEqual(t.session_state["audit"]["meta"]["ref"], ref)
        self.assertEqual(t.session_state["audit"]["answers"], core.fresh()["answers"])
        self.assertEqual(t.session_state["audit"]["meta"]["contractor"], "")
        self.assertEqual(t.selectbox(key="inspection_picker").value, 2)
        t.selectbox(key="inspection_picker").set_value(1).run()
        self.assertEqual(t.session_state["page"], "Audit checks")
        self.assertEqual(t.session_state["audit"]["meta"]["contractor"], "Sample contractor")
        self.assertEqual(t.text_area(key="fld_3_answers_P01_note").value, "Sample gap")
        self.assertEqual(core.stats(t.session_state["audit"])["actions"], 1)
        t.selectbox(key="inspection_picker").set_value(0).run()
        self.assertTrue(t.session_state["audit"]["example"])
        self.assertEqual(core.stats(t.session_state["audit"])["recorded"], 25)
        self.assertFalse(t.exception)

    def test_streamlit(self):
        t=AppTest.from_file(str(Path(__file__).with_name('app.py')),default_timeout=20).run()
        self.assertFalse(t.exception)
        for page in t.radio(key="page").options:
            t.radio(key="page").set_value(page).run()
            self.assertFalse(t.exception)
        t.button(key="new").click().run()
        self.assertEqual(t.session_state["page"],"Audit details")
        self.assertEqual(core.stats(t.session_state["audit"])["recorded"],0)
        t.radio(key="page").set_value("Audit checks").run()
        t.selectbox(key="fld_1_answers_P01_rating").set_value("Non-conformity").run()
        t.selectbox(key="fld_1_answers_P01_grade").set_value("Major").run()
        t.text_area(key="fld_1_answers_P01_note").set_value("Sample").run()
        self.assertFalse(t.exception)
        self.assertEqual(core.stats(t.session_state["audit"])["major"],1)
        t.button(key="follow_P01").click().run()
        t.text_input(key="fld_1_answers_P01_owner").set_value("Audit lead").run()
        self.assertEqual(t.session_state["audit"]["answers"]["P01"]["owner"],"Audit lead")
        t.button(key="goto_check").click().run()
        self.assertEqual(t.selectbox(key="fld_1_answers_P01_grade").value,"Major")
        for topic in core.TOPICS:
            t.selectbox(key="topic_choice").set_value(topic).run()
            self.assertFalse(t.exception)
            for q in core.QUESTIONS:
                if q["topic"]==topic:
                    self.assertIsNotNone(t.selectbox(key="fld_1_answers_"+q["id"]+"_rating"))


if __name__ == "__main__":
    unittest.main()

