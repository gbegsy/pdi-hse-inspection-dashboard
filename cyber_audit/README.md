# PDi contractor cyber security audit

A public Streamlit demonstration with 79 checks across 23 topics, seven evidence requests and a fictional contractor assessment. Use fictional information only. Keep real personal information, client evidence and operational details out of this demo.

## Explore the example

From Overview, select **Review D08 action**. Follow **Open check D08** to see the associated evidence and guide reference. Use **Report** for an A4 PDF, a CSV of all checks or an action register.

## Save a demo draft

Select **Start blank audit** to practise a review. Changes stay in the current session. Before refreshing or leaving, download a JSON draft using **Save draft to file**. Use **Open a saved audit** to resume a fictional demo. The application has no central audit database. Downloads are unencrypted.

## Run locally

Use Python 3.12. From the repository root, run `python -m pip install -r cyber_audit/requirements.txt` and `python -m streamlit run cyber_audit/app.py`. To run the checks from this directory, use `python -m unittest -v`.

The [HSE IACS Inspection Guide](https://www.hse.gov.uk/offshore/assets/docs/ed-cyber-security.pdf#page=17) links are indicative. This example does not assign a regulatory rating.
