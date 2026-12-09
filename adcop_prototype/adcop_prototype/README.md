# ADCOP prototype

    pip install -r requirements.txt
    python -m uvicorn simulate:app --reload
    python chat.py          # play a learner in the terminal
    uvicorn server:app      # webhook for a WhatsApp provider (adapt parse() in server.py)

To reset administrator credentials, run `python reset_admin.py` from this
directory. Enter the displayed account number or username, optionally change
its username, then enter and confirm the new password in the terminal;
passwords must be at least 16 characters. Password input is visible by
default; `python reset_admin.py --hidden` hides typing where supported. Keep
the screen private and clear its scrollback afterward. The tool records the
reset in the audit table. No default administrator credentials are provided.
If the app uses a custom `ADCOP_DB` path, set the same value in the terminal
before running the recovery tool.

Run `python backup_db.py` to create a consistent, integrity-checked SQLite
backup under the database's local `backups` directory.

On Windows, the active SQLite database is stored in
`%LOCALAPPDATA%\ADCOP\adcop.sqlite3`, outside the OneDrive-synced project
folder. `ADCOP_DB` can override this location. Keep live databases out of cloud
sync folders; use consistent, stopped backups instead.

School accounts use the South African Department of Basic Education EMIS
masterlist. `emis_schools.csv` is loaded into the `schools` table at startup,
and users store a `school_id` so matching no longer depends on a typed school
name. The source masterlist is published at
https://www.education.gov.za/Programmes/EMIS/EMISDownloads.aspx.

The web app uses a grade-specific, multiple-choice Grades 4–9 protocol
diagnostic at `/protocol-assessment`. Learners can retake it after completing a
sitting; each completed sitting is stored and reported separately with its own
completion date. An unfinished sitting can be resumed. The legacy `/assessment`
route redirects to the protocol diagnostic. Learners can view their dated
report history, while linked educators and administrators can review completed
reports from `/educator/protocol-summary`.

The diagnostic uses a grade-specific topic crosswalk to the supplied 2023/24
multigrade mathematics Annual Teaching Plans for Grades 4–9. At sitting start,
the South African local date is mapped to a term and ATP week using the official
national school calendar; only question blocks scheduled by that point are
included. The sitting records the ATP topic and expected term/week for each
question. This estimates planned pacing and does not confirm what an individual
class has actually covered. The crosswalk is a draft and still requires review
by a mathematics specialist. Official school-term dates are currently
configured for 2026 only; the app reports an unavailable-calendar error rather
than guessing for another year. Calendar updates should be verified against
the [DBE school calendar](https://www.education.gov.za/SchoolCalendar.aspx).

Completed protocol reports include observed correct-response summaries,
strand-level evidence, teacher-coded response patterns, optional teaching
actions, follow-up note space and a cautious comparison when an earlier sitting
has the same grade and core prompts. Scores describe this draft assessment and
are not mastery probabilities; limited response evidence is marked
"Not yet established." Teacher notes are printable but are not stored, and
recommendations and rung markers do not establish causes or replace teacher
judgement.

Registration starts with a learner or educator choice. Educators can search the
official school masterlist by name or EMIS code, confirm the school and province,
and request access with a separate educator form. Requests remain pending until
an administrator approves them; the confirmation page explains how to check
approval status. Approved educators can view learner reports and protocol
summaries only for consented learners linked to the same official school.
Learners provide a grade and guardian/adult-authorisation confirmation and must
accept the consent notice before assessment. Accounts created before official
school linking can be assigned a school by an administrator.

Educators can generate an individually tailored PDF worksheet from each
consented learner's completed protocol report, either from the learner's report
or the educator report history. Learner accounts cannot download these
worksheets. Worksheets contain five new practice questions for up to three
sub-skills flagged for follow-up; if none are flagged, they provide a short
general review. Educators and administrators can also download a separate
answer-key version.
The worksheet generator uses the draft protocol question generator, so items
still require curriculum-specialist review and are not validated assessments.

The adaptive question bank contains 400 generated practice questions across
Grades 4–9 and the five CAPS mathematics strands. Each item is tagged with its
grade, strand, topic and draft difficulty. Existing legacy questions are
archived rather than deleted, preserving their recorded attempts. These bank
items are aligned to CAPS scope as a prototype, not expert-validated or
empirically calibrated; the separate protocol diagnostic has its own generated
items and still requires specialist review.

Files: adcop/graph.json (18-node draft graph), adcop/items.json (placeholder items),
adcop/engine.py (inference), adcop/bot.py (conversation + SQLite log).

NOT yet validated: curriculum graph edges, generated question-bank and protocol
items, slip/guess and prior parameters, consent text, and remediation
worksheets. Have a CAPS mathematics specialist review bank items and protocol
blueprint coverage before learner use. Diagnostic outputs are not grades or
placement recommendations.
