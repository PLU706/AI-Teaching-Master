import io
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image
from pypdf import PdfWriter
from app import app, APP_VERSION, QUESTION_LIMIT, ANSWERS_LIMIT

ROUTES = {
    "/generate_lesson": {"topic": "Motion"},
    "/generate_questions": {"topic": "Motion"},
    "/answer_question": {"topic": "Motion", "question": "What is force?"},
    "/grade_answers": {"topic": "Motion", "questions": "Q1. What is force?", "answers": "Q1. Push or pull"},
}


def image_bytes():
    f = io.BytesIO()
    Image.new("RGB", (10, 10), (255, 0, 0)).save(f, "PNG")
    return f.getvalue()


def pdf_bytes():
    f = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(f)
    return f.getvalue()


def numbered_questions(count):
    return "\n".join(f"Q{i}. Explain idea {i}." for i in range(1, count + 1))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.patches = [
            patch("app.PASSWORD", "test-only"),
            patch("app.GEMINI_API_KEY", "not-real"),
            patch("app.generate_content", return_value=SimpleNamespace(text="**OK**")),
        ]
        self.patches[0].start()
        self.patches[1].start()
        self.generate = self.patches[2].start()
        for item in self.patches:
            self.addCleanup(item.stop)

    def login(self):
        self.assertEqual(self.client.post("/login", data={"password": "test-only"}).status_code, 302)

    def test_authentication_required_on_each_generation_route(self):
        for path, fields in ROUTES.items():
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, data=fields).status_code, 401)
        self.generate.assert_not_called()
        self.login()
        self.assertEqual(self.client.get("/").status_code, 200)
        self.client.get("/logout")
        self.assertEqual(self.client.post("/generate_lesson", data={"topic": "Motion"}).status_code, 401)

    def test_version_is_visible_and_documents_are_current(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        version_text = ("v" + APP_VERSION).encode()
        self.assertIn(version_text, self.client.get("/login").data)
        self.login()
        self.assertIn(version_text, self.client.get("/").data)
        self.assertIn(version_text, (root / "README.md").read_bytes())
        self.assertIn(version_text, (root / "CHANGELOG.md").read_bytes())

    def test_file_guidance_reaches_all_four_routes(self):
        self.login()
        image = image_bytes()
        pdf = pdf_bytes()
        for path, fields in ROUTES.items():
            with self.subTest(path=path):
                self.generate.return_value = SimpleNamespace(text=numbered_questions(5) if path == "/generate_questions" else "**OK**")
                response = self.client.post(path, data={
                    **fields, "guidance_text": "Use the source",
                    "guidance_image": (io.BytesIO(image), "guide.png"),
                    "guidance_pdf": (io.BytesIO(pdf), "guide.pdf"),
                }, content_type="multipart/form-data")
                self.assertEqual(response.status_code, 200, response.json)
                parts = self.generate.call_args.args[0]
                self.assertIn("Use the source", parts[1])
                self.assertEqual(parts[3].inline_data.mime_type, "image/png")
                self.assertEqual(parts[3].inline_data.data, image)
                self.assertEqual(parts[5].inline_data.mime_type, "application/pdf")
                self.assertEqual(parts[5].inline_data.data, pdf)

    def test_default_settings_and_server_rendered_choices(self):
        self.login()
        page = self.client.get("/").get_data(as_text=True)
        for expected in ['id="levelInput"', 'id="difficultyInput"', 'id="questionCountInput"',
                         'value="general" selected', 'value="balanced" selected', 'value="5" selected',
                         'value="10"', 'id="activeSettings"']:
            self.assertIn(expected, page)
        self.generate.return_value = SimpleNamespace(text=numbered_questions(5))
        response = self.client.post("/generate_questions", data={"topic": "Motion"})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(len(response.json["question_items"]), 5)
        self.assertEqual(response.json["questions"], numbered_questions(5))
        prompt = self.generate.call_args.args[0][0]
        self.assertIn("exactly 5 open-ended questions", prompt)
        self.assertIn("Education level: General / unspecified.", prompt)
        self.assertIn("Difficulty: Balanced.", prompt)

    def test_custom_settings_reach_every_route(self):
        self.login()
        settings = {"level": "pre-university", "difficulty": "advanced", "question_count": "10"}
        for path, fields in ROUTES.items():
            with self.subTest(path=path):
                self.generate.return_value = SimpleNamespace(text=numbered_questions(10) if path == "/generate_questions" else "**OK**")
                response = self.client.post(path, data={**fields, **settings})
                self.assertEqual(response.status_code, 200, response.json)
                prompt = self.generate.call_args.args[0][0]
                for expected in ("Education level: Pre-university (including A-Level).", "Difficulty: Advanced.", "Planned practice question count: 10."):
                    self.assertIn(expected, prompt)
                if path == "/generate_questions":
                    self.assertIn("Q10.", prompt)
                    self.assertIn("exactly 10 open-ended questions", prompt)
                    self.assertEqual(response.json["question_items"][-1], "Explain idea 10.")
                    self.assertEqual(response.json["questions"], numbered_questions(10))
                if path == "/grade_answers":
                    self.assertIn("Grade only the questions supplied below", prompt)
                    self.assertIn(fields["questions"], prompt)
                    self.assertIn(fields["answers"], prompt)

    def test_invalid_settings_rejected_before_provider_on_every_route(self):
        self.login()
        invalid = [
            {"level": ""}, {"level": "<script>"}, {"difficulty": "impossible"},
            {"question_count": ""}, {"question_count": "0"}, {"question_count": "11"},
            {"question_count": "1.5"}, {"question_count": "-1"}, {"question_count": "1e1"},
            {"question_count": "01"}, {"question_count": "１０"},
        ]
        for path, fields in ROUTES.items():
            for setting in invalid:
                with self.subTest(path=path, setting=setting):
                    response = self.client.post(path, data={**fields, **setting})
                    self.assertEqual(response.status_code, 400, response.json)
                    self.assertIn("error", response.json)
        self.generate.assert_not_called()

    def test_question_numbering_missing_extra_reordered_blank_and_preamble(self):
        self.login()
        cases = [
            numbered_questions(9),
            numbered_questions(11),
            numbered_questions(10).replace("Q10.", "Q9."),
            numbered_questions(10).replace("Q3.", "Q4.").replace("Q2.", "Q3."),
            numbered_questions(10).replace("Q10. Explain idea 10.", "Q10. "),
            "Here are your questions:\n" + numbered_questions(10),
            numbered_questions(10) + "x" * QUESTION_LIMIT,
        ]
        for output in cases:
            with self.subTest(output=output[:100]):
                self.generate.return_value = SimpleNamespace(text=output)
                response = self.client.post("/generate_questions", data={"topic": "Motion", "question_count": "10"})
                self.assertEqual(response.status_code, 502, response.json)
                self.assertIn("Retry questions", response.json["error"])

    def test_single_question_multiline_bold_and_crlf(self):
        self.login()
        self.generate.return_value = SimpleNamespace(text="  **Q1.** Explain the idea.\r\n  Use an example. ")
        response = self.client.post("/generate_questions", data={"topic": "Motion", "question_count": "1"})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["question_items"], ["Explain the idea.\r\n  Use an example."])

    def test_grade_limits_for_large_sets_and_normalized_newlines(self):
        self.login()
        answers = "\n".join("Q" + str(i) + ": " + "x" * 3980 for i in range(1, 11))
        self.assertLess(len(answers), ANSWERS_LIMIT)
        fields = {"topic": "Motion", "question_count": "10", "questions": numbered_questions(10)}
        response = self.client.post("/grade_answers", data={**fields, "answers": answers.replace("\n", "\r\n")})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertIn(answers, self.generate.call_args.args[0][0])
        response = self.client.post("/grade_answers", data={**fields, "answers": "x" * (ANSWERS_LIMIT + 1)})
        self.assertEqual(response.status_code, 400, response.json)

    def test_invalid_pdf_and_image(self):
        self.login()
        for key, filename in [("guidance_pdf", "bad.pdf"), ("guidance_image", "bad.png")]:
            with self.subTest(key=key):
                response = self.client.post("/generate_lesson", data={"topic": "Motion", key: (io.BytesIO(b"invalid"), filename)})
                self.assertEqual(response.status_code, 400)
        self.generate.assert_not_called()

    def test_required_fields(self):
        self.login()
        for path in ROUTES:
            self.assertEqual(self.client.post(path, data={}).status_code, 400)
        self.generate.assert_not_called()

    def test_pdf_page_count(self):
        self.login()
        writer = PdfWriter()
        for i in range(101):
            writer.add_blank_page(width=100, height=100)
        f = io.BytesIO()
        writer.write(f)
        f.seek(0)
        response = self.client.post("/generate_lesson", data={"topic": "Motion", "guidance_pdf": (f, "many.pdf")})
        self.assertEqual(response.status_code, 400)
        self.assertIn("100 pages", response.json["error"])
        self.generate.assert_not_called()

    def test_missing_key(self):
        self.login()
        with patch("app.GEMINI_API_KEY", None):
            response = self.client.post("/generate_lesson", data={"topic": "Motion"})
            self.assertEqual(response.status_code, 503)
        self.generate.assert_not_called()

    def test_provider_errors_do_not_leak_secrets(self):
        self.login()
        self.generate.side_effect = RuntimeError("secret: never show this")
        response = self.client.post("/generate_lesson", data={"topic": "Motion"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("never show this", response.json["error"])

    def test_sanitized_markdown(self):
        self.login()
        self.generate.return_value = SimpleNamespace(text="**Safe** <script>alert(1)</script> <img src=x onerror=alert(1)> [bad](javascript:alert(1))")
        response = self.client.post("/generate_lesson", data={"topic": "Motion"})
        html = response.json["lesson"]
        self.assertIn("<strong>Safe</strong>", html)
        for forbidden in ["<script", "onerror", "javascript:"]:
            self.assertNotIn(forbidden, html)


if __name__ == "__main__":
    unittest.main()
