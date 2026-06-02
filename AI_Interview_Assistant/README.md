# AI Interview Preparation Assistant

A Flask-based AI interview preparation web application with resume parsing, Gemini-powered question generation, mock interviews, answer evaluation, and performance analytics.

## Features
- User registration, login, logout, and session management
- Resume upload for PDF and DOCX files
- Text extraction and resume skill parsing
- AI question generation via Gemini API
- Mock interview flow with timed answers
- AI answer evaluation and feedback
- Performance dashboards, strengths/weaknesses, and report export
- Dark mode and responsive Bootstrap UI

## Setup
1. Create a virtual environment:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and set your Gemini API details.
4. Run the app:
   ```bash
   python app.py
   ```
5. Open `http://127.0.0.1:5000` in your browser.

## Environment Variables
- `SECRET_KEY`: Flask secret key
- `GEMINI_API_KEY`: Gemini API key
- `GEMINI_API_URL`: Gemini API endpoint URL
- `DATABASE_URL`: SQLite connection string

## Notes
- Uploaded resumes are stored in `static/uploads`.
- PDF/DOCX parsing uses `pdfplumber` and `python-docx`.
- Report download uses `xhtml2pdf`.
