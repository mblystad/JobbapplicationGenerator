# Job Application Generator

A Norwegian desktop app for drafting job applications from a job listing and a locally selected CV. It saves an editable Word document; it does not submit applications. The GUI uses CustomTkinter and accepts text-based PDF, DOCX, and UTF-8 TXT CVs.

## Install and try without an account

Use Python 3.12. From the checkout directory:

```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe generator.py --demo demo.docx
```

```sh
# macOS / Linux
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python generator.py --demo demo.docx
```

Open `demo.docx` to see a sample using fictional data. This command exercises Word export without a display, API key, job site, or AI request. The sample text is fixed, not generated.

## Generate an AI-assisted draft in the desktop app

The desktop app also needs Tcl/Tk and a graphical session. To check Tcl/Tk, run `python -m tkinter` with the same interpreter. If it is missing on Debian/Ubuntu, install the matching Tk package for your Python (typically `python3-tk` for the distribution interpreter).

Set `GEMINI_API_KEY` in your shell to a key from [Google AI Studio](https://aistudio.google.com/apikey). Keep it out of source code and Git. Set the optional `GEMINI_MODEL` in the same shell if your account uses a different [Gemini model](https://aistudio.google.com/docs/models); the default is `gemini-3.8-flash`. Internet access and Gemini API availability and quota are required for generation.

```powershell
# Windows PowerShell; placeholders, not real keys
$env:GEMINI_API_KEY = "your-key"
.\.venv\Scripts\python.exe generator.py
```

```sh
# macOS / Linux; placeholders, not real keys
export GEMINI_API_KEY='your-key'
.venv/bin/python generator.py
```

1. Enter a job listing URL or paste the full listing, with the title on the first line. The pasted text takes priority and works even when the URL cannot be parsed.
2. Select a CV, optionally add a photo and contact information, and choose a tone. Scanned PDFs without text need to be converted to readable text separately.
3. Click **Generer søknad**, review the data-sharing prompt, then save the result as a Word file. Check all facts in the draft before using it.

**What leaves the computer:** Fetching a URL contacts that site. If you confirm the Gemini request, the CV text, entered name, and listing text are sent to Google. The app does not separately send the photo or the address, phone and email fields, but those details may already be in the CV itself. Use the offline demo to try the exporter without sharing data.

Run the no-network tests with `python -m unittest -v` using the virtual environment.

## Credits

Original idea and initial code by mblystad, developed further with ChatGPT/Copilot and open-source libraries. The original project README identifies the license as MIT.
