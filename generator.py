import argparse
import os
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from docx import Document
from docx.shared import Inches
from pypdf import PdfReader
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
LOGO_PATH = Path(__file__).resolve().with_name("logo.png")


def generate_google_ai_text(prompt):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Sett miljøvariabelen GEMINI_API_KEY før du genererer en søknad.")
    from google import genai
    from google.genai import types

    model = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    try:
        with genai.Client(
            api_key=api_key, vertexai=False, http_options=types.HttpOptions(timeout=30_000)
        ) as client:
            draft = client.models.generate_content(model=model, contents=prompt).text
    except Exception as exc:
        raise RuntimeError(
            "Gemini svarte ikke. Sjekk API-nøkkelen, modellen, nettverket og API-kvoten."
        ) from exc
    if not draft or not draft.strip():
        raise RuntimeError("Gemini returnerte ikke søknadstekst. Prøv igjen eller juster teksten.")
    return draft


def manual_job_info(text, url=""):
    lines = text.strip().splitlines()
    if not lines:
        raise ValueError("Lim inn jobbannonsen eller skriv inn en gyldig URL.")
    return {
        "title": lines[0][:100],
        "deadline": "Ikke oppgitt",
        "employment_type": "Ikke oppgitt",
        "description": text.strip(),
        "responsibilities": [],
        "qualifications": [],
        "url": url,
    }


def listing_field(soup, label):
    heading = soup.find(["span", "dt"], string=lambda value: value and value.strip() == label)
    if heading:
        sibling = heading.find_next_sibling(["span", "dd"])
        if sibling:
            return sibling.get_text(" ", strip=True)
    return "Ikke funnet"


# Function to scrape job descriptions from Finn.no
def scrape_job_description():
    job_url = job_url_entry.get().strip()
    pasted_text = job_text_entry.get("1.0", "end").strip()
    if pasted_text:
        return manual_job_info(pasted_text, job_url)
    if not job_url.startswith(("https://", "http://")):
        raise ValueError("Skriv inn en HTTP(S)-URL eller lim inn jobbannonsen.")
    try:
        response = requests.get(job_url, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        # Extract job details
        job_title_tag = soup.find("h2", class_="t2") or soup.find("h1", class_="t3") or soup.find("h1", class_="")
        job_title = job_title_tag.get_text(strip=True) if job_title_tag else "Jobbtittel ikke funnet"

        frist = listing_field(soup, "Frist")
        ansettelsesform = listing_field(soup, "Ansettelsesform")

        description_section = soup.find('section', class_='import-decoration') or soup.find('div',
                                                                                            class_='import-decoration')
        job_description = "\n".join(
            [p.get_text(strip=True) for p in description_section.find_all('p')]) if description_section else ""

        job_responsibilities = []
        responsibilities_heading = soup.find("h3", string="Oppgaver") or soup.find("h3",
                                                                                   string="Arbeidsoppgaver") or soup.find(
            "strong", string="Hva går jobben ut på?")
        if responsibilities_heading:
            ul_tag = responsibilities_heading.find_next("ul")
            if ul_tag:
                job_responsibilities = [li.get_text(strip=True) for li in ul_tag.find_all("li")]

        qualifications = []
        qualifications_heading = soup.find("h3", string="Kvalifikasjoner") or soup.find("strong",
                                                                                        string="Vi ser etter deg som har ...")
        if qualifications_heading:
            ul_tag = qualifications_heading.find_next("ul")
            if ul_tag:
                qualifications = [li.get_text(strip=True) for li in ul_tag.find_all("li")]

        if not job_description:
            raise ValueError("Fant ingen annonsetekst. Lim inn teksten fra annonsen i tekstfeltet.")

        job_info = {
            "title": job_title,
            "deadline": frist,
            "employment_type": ansettelsesform,
            "description": job_description,
            "responsibilities": job_responsibilities,
            "qualifications": qualifications,
            "url": job_url  # Store the URL for later reference
        }
        return job_info

    except requests.RequestException as exc:
        raise ValueError("Kunne ikke lese URL-en. Lim inn teksten fra annonsen i tekstfeltet.") from exc


# Function to load CV content from the file path in the entry
def load_cv_content(file_path):
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        doc = Document(path)
        return "\n".join(para.text for para in doc.paragraphs)
    if suffix == ".txt":
        return path.read_text(encoding="utf-8-sig")
    raise ValueError("Velg en CV-fil i PDF-, DOCX- eller TXT-format.")


# Select and display CV file path in entry
def select_cv_file():
    file_path = filedialog.askopenfilename(
        filetypes=[("PDF filer", "*.pdf"), ("Word filer", "*.docx"), ("Tekstfiler", "*.txt")])
    if file_path:
        cv_path_entry.delete(0, ctk.END)
        cv_path_entry.insert(0, file_path)


# Function to upload an image file and display it
def upload_image():
    file_path = filedialog.askopenfilename(filetypes=[("Bilder", "*.jpg;*.jpeg;*.png")])
    if file_path:
        uploaded_image_path.set(file_path)

        # Load and resize the image to display in the GUI
        img = Image.open(file_path)
        img = img.resize((150, 150))  # Resize for display
        img_tk = ImageTk.PhotoImage(img)

        # Update the label with the new image
        image_label.configure(image=img_tk)
        image_label.image = img_tk  # Keep a reference to avoid garbage collection


def make_prompt(job_info, cv_content, user_name, tone):
    return (
        f"Skriv et norsk utkast til jobbsøknad med {tone.lower()} tone. "
        "Bruk bare erfaring som står i CV-en. Ikke finn på erfaring eller kvalifikasjoner.\n"
        f"Navn: {user_name}\n"
        f"Stilling: {job_info['title']}\n"
        f"Jobbeskrivelse: {job_info['description']}\n"
        f"Oppgaver: {'; '.join(job_info['responsibilities'])}\n"
        f"Kvalifikasjoner: {'; '.join(job_info['qualifications'])}\n"
        f"CV: {cv_content}"
    )


def build_document(job_info, application_text, contact, image_path=""):
    doc = Document()

    # Add image if available
    if image_path:
        doc.add_picture(image_path, width=Inches(1.5))

    # Personal info section
    today_date = datetime.now().strftime("%d.%m.%Y")
    personal_info = today_date + "\n\n" + "\n".join(contact)
    doc.add_paragraph(personal_info).alignment = 2

    # Add job application content
    doc.add_heading(f"Søknad til {job_info['title']}", level=1)
    doc.add_paragraph(application_text)

    # Page break and job info section
    doc.add_page_break()
    doc.add_heading("Jobbinformasjon", level=2)
    doc.add_paragraph(f"Tittel: {job_info['title']}")
    doc.add_paragraph(f"Frist: {job_info['deadline']}")
    doc.add_paragraph(f"Ansettelsesform: {job_info['employment_type']}")
    doc.add_heading("Jobbeskrivelse", level=2)
    doc.add_paragraph(job_info['description'])
    doc.add_heading("Ansvar", level=2)
    for responsibility in job_info['responsibilities']:
        doc.add_paragraph(f"- {responsibility}")
    doc.add_heading("Kvalifikasjoner", level=2)
    for qualification in job_info['qualifications']:
        doc.add_paragraph(f"- {qualification}")

    if job_info["url"]:
        doc.add_paragraph("For mer informasjon, besøk annonsen her:")
        doc.add_paragraph(job_info["url"])
    return doc


def generate_and_save_application():
    try:
        job_info = scrape_job_description()
        cv_content = load_cv_content(cv_path_entry.get())
        if not cv_content.strip():
            raise ValueError("CV-en inneholder ingen lesbar tekst. Prøv en DOCX- eller TXT-fil.")
        if not messagebox.askokcancel(
            "Send tekst til Gemini?",
            "CV-teksten, navnet og jobbannonsen sendes til Googles Gemini-tjeneste. "
            "Fortsett bare hvis du kan dele denne informasjonen.",
        ):
            return
        prompt = make_prompt(job_info, cv_content, navn_entry.get(), tone_choice.get())
        application_text = generate_google_ai_text(prompt)
        doc = build_document(
            job_info,
            application_text,
            [navn_entry.get(), adresse_entry.get(), tlf_entry.get(), epost_entry.get()],
            uploaded_image_path.get(),
        )
        save_path = filedialog.asksaveasfilename(
            defaultextension=".docx", initialfile="Søknad.docx",
            filetypes=[("Word filer", "*.docx")],
        )
        if save_path:
            doc.save(save_path)
            messagebox.showinfo("Suksess", "Jobbsøknad generert og lagret!")
    except (ValueError, RuntimeError) as exc:
        messagebox.showerror("Feil", str(exc))
    except Exception:
        messagebox.showerror("Feil", "Kunne ikke lese CV-en eller lagre Word-dokumentet. Sjekk filformatet og stien.")


def build_demo(output):
    job = manual_job_info("Bibliotekassistent\nSyntetisk annonse om arbeid med arrangementer.")
    draft = (
        "Dette er en offline demonstrasjon med oppdiktede data, ikke en Gemini-generert søknad. "
        "I den fiktive CV-en har Kari Eksempel erfaring med å planlegge bibliotekarrangementer."
    )
    build_document(job, draft, ["Kari Eksempel", "kari@example.invalid"]).save(output)


# Fields for personal information
def create_entry(parent, label_text):
    frame = ctk.CTkFrame(parent)
    frame.pack(pady=5)
    label = ctk.CTkLabel(frame, text=label_text)
    label.pack(side="left", padx=5)
    entry = ctk.CTkEntry(frame, width=200)
    entry.pack(side="right", padx=5)
    return entry


def launch_gui():
    global ctk, messagebox, filedialog, Image, ImageTk
    global job_url_entry, job_text_entry, cv_path_entry, image_label, uploaded_image_path
    global navn_entry, adresse_entry, tlf_entry, epost_entry, tone_choice
    import customtkinter as ctk
    from tkinter import messagebox, filedialog
    from PIL import Image, ImageTk

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    window = ctk.CTk()
    window.title("Jobbsøknad Generator")
    window.geometry("565x810")
    root = ctk.CTkScrollableFrame(window)
    root.pack(fill="both", expand=True)

    # Logo
    logo_image = ctk.CTkImage(dark_image=Image.open(LOGO_PATH).resize((300, 300)), size=(150, 150))
    logo_label = ctk.CTkLabel(root, image=logo_image, text="")
    logo_label.pack(pady=10)

    # Job announcement URL entry
    job_url_label = ctk.CTkLabel(root, text="Skriv inn URL til jobbannonsen:")
    job_url_label.pack(pady=(10, 0))
    job_url_entry = ctk.CTkEntry(root, width=300)
    job_url_entry.pack(pady=5)

    ctk.CTkLabel(root, text="Eller lim inn annonsen (tittel på første linje):").pack(pady=(10, 0))
    job_text_entry = ctk.CTkTextbox(root, width=380, height=90)
    job_text_entry.pack(pady=5)

    # CV file path entry and selection button
    cv_path_label = ctk.CTkLabel(root, text="CV-fil:")
    cv_path_label.pack(pady=(10, 0))
    cv_path_entry = ctk.CTkEntry(root, width=300)
    cv_path_entry.pack(pady=5)
    cv_select_button = ctk.CTkButton(root, text="Velg CV-fil", command=select_cv_file)
    cv_select_button.pack(pady=10)

    # Image preview label (will show selected image)
    image_label = ctk.CTkLabel(root, text="")
    image_label.pack(pady=5)

    # Image upload button
    image_button = ctk.CTkButton(root, text="Last opp bilde", command=upload_image)
    image_button.pack()


    navn_entry = create_entry(root, "Navn:")
    adresse_entry = create_entry(root, "Adresse:")
    tlf_entry = create_entry(root, "Telefon:")
    epost_entry = create_entry(root, "E-post:")

    # Tone selection dropdown
    tone_choice_label = ctk.CTkLabel(root, text="Velg tonetilnærming:")
    tone_choice_label.pack(pady=(20, 0))
    tone_choice = ctk.StringVar(value="Standard")
    tone_dropdown = ctk.CTkOptionMenu(root, variable=tone_choice, values=["Standard", "Formell", "Uformell"])
    tone_dropdown.pack(pady=5)

    # Generate application button
    generate_button = ctk.CTkButton(root, text="Generer søknad", command=generate_and_save_application)
    generate_button.pack(pady=20)

    # Variable to store image path
    uploaded_image_path = ctk.StringVar()
    window.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Generate a Norwegian job-application draft.")
    parser.add_argument("--demo", metavar="OUTPUT.docx", help="Create a synthetic Word document offline; omit to open the GUI.")
    args = parser.parse_args()
    if args.demo:
        build_demo(args.demo)
    else:
        launch_gui()


if __name__ == "__main__":
    main()
