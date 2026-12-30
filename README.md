# AI Teaching Master

Current version: **v1.2.0**. See [CHANGELOG.md](CHANGELOG.md) for changes by version.

A local Flask app for generating lessons, practice questions, answers, and feedback with the Gemini API. You can supply guidance as text, an image, or a PDF.

## Quick start

Use Python 3.11 or newer. Clone the repository and create a virtual environment:

```sh
git clone https://github.com/PLU706/AI-Teaching-Master.git
cd AI-Teaching-Master
python -m venv .venv
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux:

```sh
cp .env.example .env
.venv/bin/python -m pip install -r requirements.txt
```

In your local `.env`, set `APP_PASSWORD` to a password you choose and `GEMINI_API_KEY` to your Gemini API key. Set `GEMINI_MODEL` to a model available to your account if the example default does not work. Never commit .env. A unique `FLASK_SECRET_KEY` is optional; without one, restarting signs you out.

Run `.venv\Scripts\python.exe app.py` on Windows, or `.venv/bin/python app.py` on macOS and Linux. Open [http://127.0.0.1:5000/login](http://127.0.0.1:5000/login) and use the password you chose.

If you maintained a checkout that previously tracked .env, back up your local settings securely before pulling this update, then restore them into the new ignored .env.

## Use the teaching workflow

1. Enter a topic, for example **Newton's laws of motion**.
2. Use the paper icon to add optional reference text, one PNG/JPEG/WebP image and/or one PDF. The uploaded image and PDF are sent as actual multimodal inputs, so the model can use diagrams, tables, and scanned pages (subject to model capability).
3. Select an education level (including pre-university/A-Level), difficulty, and 1–10 practice questions. Defaults are General / unspecified, Balanced, and five questions.
4. Generate a lesson and the selected number of practice questions. Ask a follow-up question, complete the practice questions, or submit answers for feedback. If question generation fails, retry the questions without regenerating the lesson. The active lesson retains its topic, settings and selected guidance for follow-up questions, retries and grading. The active settings are displayed below the controls; changing the controls affects only the next generated lesson. Invalid settings and incorrectly numbered question sets are rejected with a retryable error. Each answer allows up to 7,500 characters with a smaller per-answer allowance for larger sets to stay within the combined 40,000-character limit.
5. Review the generated content and assessment feedback before using it with learners. AI responses may be inaccurate; they are not an official mark scheme.

Reference limits: text up to 30,000 characters; image up to 5 MB and 30 megapixels; PDF up to 10 MB, 100 pages, unlocked; combined attachments up to 12 MB. Choose a Gemini model that accepts both image/PDF input and text if using these features. API requests may incur charges under your provider's terms. PDF/image filenames, text and bytes are not saved by this app. They are sent to Gemini with each relevant request. Do not upload sensitive student records or content you are not authorised to share.

## API compatibility

The existing form-based generation routes accept optional `level`, `difficulty`, and `question_count` fields. Omitted fields retain the default settings. Accepted levels are `general`, `primary`, `lower-secondary`, `upper-secondary`, `pre-university`, `undergraduate`, and `adult`; accepted difficulties are `balanced`, `foundation`, `standard`, and `advanced`. The question count must be an integer from 1 to 10. The question endpoint returns the familiar `questions` text plus a `question_items` array, and reports malformed model output as an HTTP 502 that may be retried. Questions are limited to 30,000 characters in total, answers to 40,000.

## Run tests

With dependencies installed, run `python -m unittest discover -s tests -v` in the activated virtual environment (or use the virtual environment's Python path above). The tests use mocked model responses, make no Gemini requests and require no API key.

## Local use only

The development server listens only on loopback with debug off. Do not expose it publicly. Generation sends your inputs and extracted guidance to Google; use only material you are authorised to share.

## License

GPL-3.0. See [LICENSE](LICENSE).
