import io
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image
from pypdf import PdfWriter
from app import app, APP_VERSION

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
