from contextlib import closing, redirect_stdout
from io import StringIO
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import date
import re
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import simulate
from backup_db import create_backup
import reset_admin
from reset_admin import update_admin_credentials


class AdminRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = simulate.DB_PATH
        simulate.DB_PATH = str(Path(self.temp_dir.name) / "test.sqlite3")
        self.original_recovery_db_path = reset_admin.DB_PATH
        reset_admin.DB_PATH = simulate.DB_PATH
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            connection.executescript(
                """
                CREATE TABLE users(
                    id INTEGER PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    grade INTEGER,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE audit(
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER,
                    action TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                INSERT INTO users(
                    username, display_name, password_hash, role, created_at
                ) VALUES(
                    'existing_admin', 'Administrator', 'old-hash', 'admin', 'now'
                );
                """
            )

    def tearDown(self):
        simulate.DB_PATH = self.original_db_path
        reset_admin.DB_PATH = self.original_recovery_db_path
        self.temp_dir.cleanup()

    @staticmethod
    def worksheet_data():
        items = [{
            "id": "fraction_rung_2",
            "block_id": "fractions",
            "kind": "fractions",
            "rung": 2,
            "rung_grade": 5,
            "prompt": "Calculate 1/3 + 1/3.",
        }]
        results = {
            "blocks": [{
                "block_id": "fractions",
                "title": "Common fractions",
                "strand": "Numbers, Operations and Relationships",
                "correct": 1,
                "out_of": 4,
                "status": "Needs investigation",
                "lowest_broken_rung": 5,
                "items": ["fraction_rung_2"],
            }],
            "total_correct": 1,
            "total_core": 4,
            "supplementary_items": [],
            "items": {
                "fraction_rung_2": {
                    "status": "incorrect",
                    "error_code": "P",
                    "answer": "2/3",
                    "method": "",
                },
            },
        }
        reflections = {"Numbers, Operations and Relationships": "hard"}
        return items, results, reflections

    def create_worksheet_sitting(self):
        items, results, reflections = self.worksheet_data()
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            connection.execute(
                "ALTER TABLE users ADD COLUMN school_key TEXT NOT NULL DEFAULT ''"
            )
            connection.execute(
                "ALTER TABLE users ADD COLUMN school_name TEXT NOT NULL DEFAULT ''"
            )
            connection.execute(
                "ALTER TABLE users ADD COLUMN province TEXT NOT NULL DEFAULT ''"
            )
            connection.execute(
                "ALTER TABLE users ADD COLUMN school_id INTEGER"
            )
            connection.execute(
                "INSERT INTO users(id,username,display_name,password_hash,role,created_at) "
                "VALUES(2,'worksheet_learner','Worksheet Learner','hash','learner','now')"
            )
            connection.execute(
                """
                CREATE TABLE protocol_sittings(
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    grade INTEGER NOT NULL,
                    target_minutes INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    items_json TEXT NOT NULL,
                    answers_json TEXT,
                    results_json TEXT,
                    reflection_json TEXT
                )
                """
            )
            connection.execute(
                "INSERT INTO protocol_sittings VALUES(44,2,5,30,'completed','2026-12-06T08:00:00+00:00',"
                "'2026-12-06T08:20:00+00:00',?,?,?,?)",
                (
                    json.dumps(items),
                    "{}",
                    json.dumps(results),
                    json.dumps(reflections),
                ),
            )

    def test_protocol_worksheet_prioritizes_weak_topics_and_personalizes_strategies(self):
        items, results, reflections = self.worksheet_data()
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.execute(
            "CREATE TABLE sitting(grade INTEGER,items_json TEXT,results_json TEXT,reflection_json TEXT)"
        )
        connection.execute(
            "INSERT INTO sitting VALUES(5,?,?,?)",
            (
                json.dumps(items),
                json.dumps(results),
                json.dumps(reflections),
            ),
        )
        sitting = connection.execute("SELECT * FROM sitting").fetchone()
        sections, general_review = simulate.protocol_worksheet_sections(sitting)
        connection.close()

        self.assertFalse(general_review)
        self.assertEqual([section["title"] for section in sections], ["Common fractions"])
        self.assertEqual(len(sections[0]["questions"]), 5)
        strategies = " ".join(sections[0]["strategies"])
        self.assertIn("marked this strand as hard", strategies)
        self.assertIn("repeatable routine", strategies)
        self.assertIn("equivalent fractions", strategies)

    def test_mixed_ratio_percentage_worksheet_follows_the_missed_item(self):
        items, results, reflections = self.worksheet_data()
        items[0]["kind"] = "ratio_percent"
        items[0]["prompt"] = "Complete the equivalent ratio: 2:3 = 4:__."
        results["blocks"][0]["title"] = "Early ratio and percentage"
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.execute(
            "CREATE TABLE sitting(grade INTEGER,items_json TEXT,results_json TEXT,reflection_json TEXT)"
        )
        connection.execute(
            "INSERT INTO sitting VALUES(6,?,?,?)",
            (
                json.dumps(items),
                json.dumps(results),
                json.dumps(reflections),
            ),
        )
        sitting = connection.execute("SELECT * FROM sitting").fetchone()
        sections, _ = simulate.protocol_worksheet_sections(sitting)
        connection.close()

        self.assertIn("equivalent-ratio table", " ".join(sections[0]["strategies"]))
        self.assertTrue(
            all("ratio" in question["prompt"] for question in sections[0]["questions"])
        )

    def test_learner_can_download_only_their_worksheet_without_answer_key(self):
        self.create_worksheet_sitting()
        client = TestClient(simulate.app)
        with patch(
            "simulate.require_user",
            return_value={"id": 2, "role": "learner"},
        ):
            report = client.get("/protocol-report/44")
            worksheet = client.get("/protocol-report/44/worksheet.pdf")
            answer_key = client.get(
                "/protocol-report/44/worksheet.pdf?answer_key=true"
            )

        self.assertEqual(report.status_code, 200)
        self.assertIn(
            'href="/protocol-report/44/worksheet.pdf">Download practice worksheet (PDF)',
            report.text,
        )
        self.assertNotIn("Download worksheet with answer key", report.text)
        self.assertEqual(worksheet.status_code, 200)
        self.assertEqual(worksheet.headers["content-type"], "application/pdf")
        self.assertTrue(worksheet.content.startswith(b"%PDF-"))
        self.assertEqual(answer_key.status_code, 403)

        with patch(
            "simulate.require_user",
            return_value={"id": 3, "role": "learner"},
        ):
            other_learner = client.get("/protocol-report/44/worksheet.pdf")
        self.assertEqual(other_learner.status_code, 403)

    def test_teacher_protocol_report_summarizes_evidence_and_offers_teaching_actions(self):
        self.create_worksheet_sitting()
        second_item = {
            "id": "fraction_rung_3",
            "block_id": "fractions",
            "kind": "fractions",
            "rung": 3,
            "rung_grade": 5,
            "prompt": "Calculate 2/5 + 1/5.",
        }
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            items_json, results_json = connection.execute(
                "SELECT items_json,results_json FROM protocol_sittings WHERE id=44"
            ).fetchone()
            items = json.loads(items_json)
            items.append(second_item)
            results = json.loads(results_json)
            results["blocks"][0]["items"].append(second_item["id"])
            results["items"][second_item["id"]] = {
                "status": "incorrect",
                "error_code": None,
                "answer": "3/5",
                "method": "",
            }
            connection.execute(
                "UPDATE protocol_sittings SET items_json=?,results_json=? WHERE id=44",
                (json.dumps(items), json.dumps(results)),
            )
        client = TestClient(simulate.app)
        with (
            patch(
                "simulate.require_user",
                return_value={"id": 3, "role": "educator"},
            ),
            patch("simulate.same_school", return_value=True),
            patch("simulate.consent_ok", return_value=True),
        ):
            response = client.get("/protocol-report/44")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Observed core responses correct", response.text)
        self.assertIn("Observed evidence by curriculum strand", response.text)
        self.assertIn("Possible foundational knowledge to investigate", response.text)
        self.assertIn("Observed response patterns", response.text)
        self.assertIn("Procedural error</td><td>1", response.text)
        self.assertIn("Teaching options and follow-up", response.text)
        self.assertIn("equivalent fractions", response.text)
        self.assertIn("Teacher observations", response.text)
        self.assertIn("not saved by ADCOP", response.text)
        self.assertIn("does not prove a prerequisite gap", response.text)

    def test_protocol_core_signature_requires_same_core_prompts(self):
        first_form = simulate.protocol_assessment_items(5, 10)
        repeated_form = simulate.protocol_assessment_items(5, 20)
        changed_form = simulate.protocol_assessment_items(5, 20)
        changed_form[3]["prompt"] = "A changed question"

        self.assertEqual(
            simulate.protocol_core_signature(5, first_form),
            simulate.protocol_core_signature(5, repeated_form),
        )
        self.assertNotEqual(
            simulate.protocol_core_signature(5, first_form),
            simulate.protocol_core_signature(5, changed_form),
        )

    def test_teacher_report_marks_too_little_evidence_as_not_established(self):
        self.create_worksheet_sitting()
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            results = json.loads(
                connection.execute(
                    "SELECT results_json FROM protocol_sittings WHERE id=44"
                ).fetchone()[0]
            )
            results["blocks"][0]["correct"] = 0
            results["items"]["fraction_rung_2"].update(
                {"status": "not_attempted", "error_code": "N", "answer": ""}
            )
            connection.execute(
                "UPDATE protocol_sittings SET results_json=? WHERE id=44",
                (json.dumps(results),),
            )

        with (
            patch(
                "simulate.require_user",
                return_value={"id": 3, "role": "educator"},
            ),
            patch("simulate.same_school", return_value=True),
            patch("simulate.consent_ok", return_value=True),
        ):
            response = TestClient(simulate.app).get("/protocol-report/44")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Not yet established", response.text)
        self.assertIn("0/4 responses provide evidence", response.text)
        self.assertNotIn("Optional practice:", response.text)

    def test_teacher_report_compares_only_matching_prior_core_prompts(self):
        self.create_worksheet_sitting()
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            connection.execute(
                """
                INSERT INTO protocol_sittings(
                    user_id,grade,target_minutes,status,started_at,completed_at,
                    items_json,answers_json,results_json,reflection_json
                )
                SELECT user_id,grade,target_minutes,'completed',
                    '2026-12-05T08:00:00+00:00','2026-12-05T08:20:00+00:00',
                    items_json,answers_json,results_json,reflection_json
                FROM protocol_sittings WHERE id=44
                """
            )

        with (
            patch(
                "simulate.require_user",
                return_value={"id": 3, "role": "educator"},
            ),
            patch("simulate.same_school", return_value=True),
            patch("simulate.consent_ok", return_value=True),
        ):
            response = TestClient(simulate.app).get("/protocol-report/44")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Earlier comparable sitting", response.text)
        self.assertIn("Observed difference: +0 percentage points", response.text)
        self.assertIn("not proof of learning growth", response.text)

    def test_password_reset_hashes_password_and_audits_action(self):
        password = "correct horse battery staple 27"

        username = update_admin_credentials("EXISTING_ADMIN", password)

        self.assertEqual(username, "existing_admin")
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection:
            stored_hash, active = connection.execute(
                "SELECT password_hash, active FROM users WHERE username=?",
                (username,),
            ).fetchone()
            action = connection.execute(
                "SELECT action FROM audit WHERE user_id=1"
            ).fetchone()[0]
        self.assertNotEqual(stored_hash, password)
        self.assertTrue(simulate.verify_password(password, stored_hash))
        self.assertEqual(active, 1)
        self.assertEqual(action, "administrator_password_reset")

    def test_can_change_admin_username(self):
        username = update_admin_credentials(
            "existing_admin",
            "correct horse battery staple 27",
            "new_admin",
        )

        self.assertEqual(username, "new_admin")
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection:
            role = connection.execute(
                "SELECT role FROM users WHERE username=?",
                (username,),
            ).fetchone()[0]
        self.assertEqual(role, "admin")

    def test_login_accepts_original_case_after_admin_password_reset(self):
        password = "correct horse battery staple 27"
        update_admin_credentials(
            "existing_admin",
            password,
            "Adcop_Admin",
        )
        client = TestClient(simulate.app, follow_redirects=False)
        login_page = client.get("/login")
        csrf_token = re.search(
            r'name="csrf_token" value="([^"]+)"',
            login_page.text,
        ).group(1)

        response = client.post(
            "/login",
            data={
                "username": "Adcop_Admin",
                "password": password,
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/dashboard")

    def test_reset_cli_accepts_username_instead_of_number(self):
        password = "correct horse battery staple 27"
        output = StringIO()
        with patch(
            "builtins.input",
            side_effect=["existing_admin", "", password, password],
        ), redirect_stdout(output):
            reset_admin.main()

        self.assertIn("Your typing will be visible", output.getvalue())
        self.assertIn("Administrator credentials updated", output.getvalue())
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection:
            stored_hash = connection.execute(
                "SELECT password_hash FROM users WHERE username='existing_admin'"
            ).fetchone()[0]
        self.assertTrue(simulate.verify_password(password, stored_hash))

    def test_reset_cli_rejects_unknown_account_selection(self):
        with patch("builtins.input", return_value="unknown_admin"), redirect_stdout(
            StringIO()
        ):
            with self.assertRaisesRegex(
                SystemExit, "Choose a displayed number or an administrator username"
            ):
                reset_admin.main()

    def test_reset_refuses_non_admin_username(self):
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            connection.execute(
                """
                INSERT INTO users(
                    username, display_name, password_hash, role, created_at
                ) VALUES('learner_user', 'Learner', 'old-hash', 'learner', 'now')
                """
            )

        with self.assertRaisesRegex(ValueError, "non-administrator"):
            update_admin_credentials("learner_user", "correct horse battery staple 27")

    def test_creates_admin_only_when_none_exist(self):
        with closing(sqlite3.connect(simulate.DB_PATH)) as connection, connection:
            connection.execute("DELETE FROM users WHERE role='admin'")

        username = update_admin_credentials(
            "new_admin",
            "another correct horse battery staple 27",
        )

        with closing(sqlite3.connect(simulate.DB_PATH)) as connection:
            role = connection.execute(
                "SELECT role FROM users WHERE username=?",
                (username,),
            ).fetchone()[0]
        self.assertEqual(role, "admin")

    def test_password_must_be_at_least_sixteen_characters(self):
        with self.assertRaisesRegex(ValueError, "16 characters"):
            update_admin_credentials("existing_admin", "short-password")

    def test_backup_is_integrity_checked_and_contains_database_data(self):
        backup_path = create_backup(simulate.DB_PATH)

        with closing(sqlite3.connect(backup_path)) as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            account_count = connection.execute(
                "SELECT COUNT(*) FROM users"
            ).fetchone()[0]
        self.assertEqual(integrity, "ok")
        self.assertEqual(account_count, 1)

    def test_contacts_page_sends_messages_to_the_backend(self):
        client = TestClient(simulate.app)
        home_response = client.get("/")
        contact_response = client.get("/contacts")

        self.assertEqual(home_response.status_code, 200)
        self.assertIn('href="/contacts">Contact us</a>', home_response.text)
        self.assertEqual(contact_response.status_code, 200)
        self.assertIn("mailto:info@adcop.org", contact_response.text)
        self.assertIn(
            '<form id="contactForm" method="post" action="/contacts">',
            contact_response.text,
        )
        self.assertNotIn(
            "Submitting prepares a message in your default email app",
            contact_response.text,
        )
        form_markup = re.search(
            r'<form id="contactForm"[^>]*>(.*?)</form>',
            contact_response.text,
            re.DOTALL,
        ).group(1)
        self.assertIn('name="name"', form_markup)
        self.assertIn('name="email"', form_markup)
        self.assertIn('name="subject"', form_markup)
        self.assertIn('name="message"', form_markup)
        csrf_match = re.search(
            r'name="csrf_token" value="([^"]+)"',
            contact_response.text,
        )
        self.assertIsNotNone(csrf_match)
        contact_policy = contact_response.headers["content-security-policy"]
        self.assertIn("script-src 'none'", contact_policy)
        self.assertIn(
            "script-src 'none'",
            home_response.headers["content-security-policy"],
        )

        with patch("simulate.send_contact_email") as send_email:
            response = client.post(
                "/contacts",
                data={
                    "csrf_token": csrf_match.group(1),
                    "name": "Alex Example",
                    "email": "alex@example.org",
                    "subject": "General enquiry",
                    "message": "Please contact me.",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Your message has been sent to info@adcop.org", response.text)
        send_email.assert_called_once_with(
            "Alex Example",
            "alex@example.org",
            "",
            "",
            "",
            "General enquiry",
            "Please contact me.",
        )

    def test_contact_email_uses_configured_smtp_and_fixed_recipient(self):
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)
        with (
            patch.dict(
                "os.environ",
                {
                    "ADCOP_SMTP_HOST": "smtp.example.org",
                    "ADCOP_SMTP_PORT": "587",
                    "ADCOP_SMTP_SECURITY": "starttls",
                    "ADCOP_SMTP_FROM": "website@example.org",
                    "ADCOP_SMTP_USERNAME": "adc op",
                    "ADCOP_SMTP_PASSWORD": "smtp-secret",
                },
            ),
            patch("simulate.smtplib.SMTP", return_value=smtp),
        ):
            simulate.send_contact_email(
                "Alex Example",
                "alex@example.org",
                "",
                "",
                "",
                "General enquiry",
                "Please contact me.",
            )

        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("adc op", "smtp-secret")
        smtp.send_message.assert_called_once()
        sent_message = smtp.send_message.call_args.args[0]
        self.assertEqual(sent_message["To"], "info@adcop.org")
        self.assertEqual(sent_message["Reply-To"], "alex@example.org")
        self.assertEqual(sent_message["Subject"], "ADCOP contact: General enquiry")

    def test_header_uses_a_locally_served_logo_linked_to_home(self):
        client = TestClient(simulate.app)
        home_response = client.get("/")
        logo_response = client.get("/assets/adcop-logo.jpg")

        self.assertIn(
            '<a class="brand" href="/" aria-label="ADCOP home"><img '
            'src="/assets/adcop-logo.jpg" alt="ADCOP logo"></a>',
            home_response.text,
        )
        self.assertEqual(logo_response.status_code, 200)
        self.assertEqual(logo_response.headers["content-type"], "image/jpeg")
        self.assertTrue(logo_response.content)

    def test_how_it_works_button_displays_teacher_flow_without_cautions(self):
        client = TestClient(simulate.app)
        home_response = client.get("/")
        guide_response = client.get("/how-it-works")

        self.assertIn('href="/how-it-works">How it works</a>', home_response.text)
        self.assertEqual(guide_response.status_code, 200)
        self.assertEqual(
            guide_response.text.count('<article class="flow-step '),
            len(simulate.TEACHER_FLOW_LEVELS),
        )
        for level in simulate.TEACHER_FLOW_LEVELS:
            self.assertIn(level["title"], guide_response.text)
        self.assertIn("download your own PDF worksheet", guide_response.text)
        self.assertIn("strategies matched to the missed question", guide_response.text)
        self.assertIn("learners cannot access the answer key", guide_response.text)
        self.assertIn("how each mathematics strand felt: easy, okay or hard", guide_response.text)
        self.assertNotIn("Important cautions", guide_response.text)


class ProtocolATPCurriculumTests(unittest.TestCase):
    def test_assessment_page_previews_topics_for_the_assessment_date(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_db_path = simulate.DB_PATH
            simulate.DB_PATH = str(Path(temp_dir) / "assessment.sqlite3")
            try:
                with closing(sqlite3.connect(simulate.DB_PATH)) as connection:
                    connection.execute(
                        """
                        CREATE TABLE protocol_sittings(
                            id INTEGER PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            grade INTEGER NOT NULL,
                            target_minutes INTEGER NOT NULL,
                            status TEXT NOT NULL,
                            started_at TEXT NOT NULL,
                            completed_at TEXT,
                            items_json TEXT NOT NULL,
                            answers_json TEXT,
                            results_json TEXT,
                            reflection_json TEXT
                        )
                        """
                    )

                with (
                    patch(
                        "simulate.require_user",
                        return_value={"id": 2, "role": "learner", "grade": 4},
                    ),
                    patch("simulate.consent_ok", return_value=True),
                    patch(
                        "simulate.south_african_today",
                        return_value=date(2026, 1, 20),
                    ),
                ):
                    response = TestClient(simulate.app).get("/protocol-assessment")

                self.assertEqual(response.status_code, 200)
                self.assertIn("Term 1, Week 2", response.text)
                self.assertIn(
                    "Whole numbers: counting, ordering and place value",
                    response.text,
                )
                self.assertNotIn("Addition and subtraction with regrouping", response.text)
            finally:
                simulate.DB_PATH = original_db_path

    def test_assessment_items_follow_grade_and_assessment_week(self):
        early_items = simulate.protocol_assessment_items(
            4, 17, date(2026, 1, 20)
        )
        early_core = [
            item
            for item in early_items
            if not item["warmup"] and not item["challenge"]
        ]

        self.assertEqual(simulate.atp_position_for_date(4, date(2026, 1, 20)), (1, 2))
        self.assertEqual({item["block_id"] for item in early_core}, {"place_value"})
        self.assertEqual(len(early_core), 4)
        self.assertTrue(
            all(
                item["atp_reference"]
                == "Whole numbers: counting, ordering and place value"
                for item in early_items
            )
        )

        later_items = simulate.protocol_assessment_items(
            4, 17, date(2026, 2, 16)
        )
        later_core = [
            item
            for item in later_items
            if not item["warmup"] and not item["challenge"]
        ]
        self.assertEqual(
            {item["block_id"] for item in later_core},
            {"place_value", "add_subtract"},
        )

    def test_break_uses_last_completed_term_and_unknown_year_fails_explicitly(self):
        self.assertEqual(
            simulate.atp_position_for_date(4, date(2026, 4, 2)),
            (1, 10),
        )
        with self.assertRaisesRegex(ValueError, "No confirmed South African school calendar"):
            simulate.atp_position_for_date(4, date(2027, 1, 15))

    def test_grade_five_patterns_replace_content_not_in_supplied_atp(self):
        grade_five_blocks = {
            block[0] for block in simulate.PROTOCOL_BLUEPRINT[5]["blocks"]
        }
        self.assertIn("patterns", grade_five_blocks)
        self.assertNotIn("decimals", grade_five_blocks)

        items = simulate.protocol_assessment_items(
            5, 23, date(2026, 5, 25)
        )
        core_blocks = {
            item["block_id"]
            for item in items
            if not item["warmup"] and not item["challenge"]
        }
        self.assertIn("patterns", core_blocks)

    def test_data_questions_match_the_grade_specific_atp_content(self):
        grade_seven_items = simulate.protocol_assessment_items(
            7, 19, date(2026, 9, 10)
        )
        graph_items = [
            item for item in grade_seven_items if item["block_id"] == "data_handling"
        ]
        self.assertTrue(graph_items)
        self.assertTrue(
            all("line graph" in item["prompt"] for item in graph_items)
        )

        grade_six_items = simulate.protocol_assessment_items(
            6, 19, date(2026, 12, 1)
        )
        data_prompts = [
            item["prompt"]
            for item in grade_six_items
            if item["kind"] == "data"
        ]
        self.assertTrue(any("median" in prompt for prompt in data_prompts))
        self.assertTrue(any("mode" in prompt for prompt in data_prompts))
        self.assertFalse(any("mean" in prompt for prompt in data_prompts))

    def test_grade_eight_integer_block_uses_integer_questions(self):
        items = simulate.protocol_assessment_items(
            8, 29, date(2026, 2, 2)
        )
        integer_items = [
            item for item in items if item["block_id"] == "integers"
        ]

        self.assertEqual(len(integer_items), 4)
        self.assertTrue(all(item["kind"] == "integers" for item in integer_items))
        self.assertTrue(all("-" in item["prompt"] for item in integer_items))

    def test_all_supported_grades_have_atp_references_by_year_end(self):
        for grade in range(4, 10):
            with self.subTest(grade=grade):
                items = simulate.protocol_assessment_items(
                    grade, 37, date(2026, 12, 1)
                )
                self.assertTrue(
                    any(not item["warmup"] for item in items)
                )
                self.assertTrue(
                    all("atp_reference" in item for item in items)
                )

    def test_scoring_uses_the_number_of_topics_available_in_the_sitting(self):
        items = simulate.protocol_assessment_items(
            4, 31, date(2026, 1, 20)
        )
        form = {
            f"answer_{item['id']}": item["answer"]
            for item in items
        }

        _, results, _ = simulate.score_protocol_sitting(items, form, 4)

        self.assertEqual(len(results["blocks"]), 1)
        self.assertEqual(results["blocks"][0]["block_id"], "place_value")
        self.assertEqual(results["blocks"][0]["out_of"], 4)
        self.assertEqual(results["blocks"][0]["status"], "Secure evidence")


if __name__ == "__main__":
    unittest.main()
