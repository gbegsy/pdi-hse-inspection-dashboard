# PDi contractor cyber security audit

A public Streamlit demonstration with 79 checks across 23 topics, seven evidence requests and a fictional contractor assessment. Use fictional information only. Keep real personal information, client evidence and operational details out of this demo.

## Explore the example

From Overview, select **Review D08 action**. Follow **Open check D08** to see the associated evidence and guide reference. Use **Report** for an A4 PDF, a CSV of all checks or an action register.

## Create an inspection

Select **New inspection** under the main heading. Each inspection starts with a new editable reference, today’s UK date, 79 blank checks and seven fresh evidence requests. Enter fictional details and choose **Start inspection** or **Go to evidence requests**.

Use **Inspections in this session** to move between records. Each retains its own answers, actions and progress while the tab stays open. The fictional example stays separate.

## Save and reopen drafts

Select each inspection you want to keep and use **Save draft to file** in the sidebar before refreshing or closing the tab. Each JSON download contains one inspection. Under **Open a saved audit**, choose a demo file and select **Open draft**. There is no central audit database. Downloads are unencrypted.

## Run locally

Use Python 3.12. From the repository root, run `python -m pip install -r cyber_audit/requirements.txt` and `python -m streamlit run cyber_audit/app.py`. To run the checks from this directory, use `python -m unittest -v`.

The [HSE IACS Inspection Guide](https://www.hse.gov.uk/offshore/assets/docs/ed-cyber-security.pdf#page=17) links are indicative. This example does not assign a regulatory rating.
