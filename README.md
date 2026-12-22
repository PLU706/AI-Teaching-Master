# AI Teaching Master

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

## Local use only

The development server listens only on loopback with debug off. Do not expose it publicly. Generation sends your inputs and extracted guidance to Google; use only material you are authorised to share.

## License

GPL-3.0. See [LICENSE](LICENSE).
