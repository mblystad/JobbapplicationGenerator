import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from docx import Document
from google import genai

import generator


class JobApplicationTests(unittest.TestCase):
    def test_cli_demo_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "demo.docx"
            subprocess.run(
                [sys.executable, generator.__file__, "--demo", str(output)],
                cwd=folder, check=True, timeout=15,
                env={**os.environ, "GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""},
            )
            text = "\n".join(p.text for p in Document(output).paragraphs)
            self.assertIn("Søknad til Bibliotekassistent", text)
            self.assertIn("Kari Eksempel", text)
            self.assertIn("offline demonstrasjon", text)

    def test_pasted_listing_does_not_fetch_url(self):
        with (
            patch.object(generator, "job_url_entry", Mock(**{"get.return_value": "https://example.invalid"}), create=True),
            patch.object(generator, "job_text_entry", Mock(**{"get.return_value": "Analytiker\nAnalyser data."}), create=True),
            patch.object(generator.requests, "get") as fetch,
        ):
            listing = generator.scrape_job_description()
        self.assertEqual(listing["title"], "Analytiker")
        fetch.assert_not_called()

    def test_old_listing_shape_and_absent_label_value(self):
        response = Mock(content=b"""
            <h1>Analytiker</h1>
            <span>Frist</span>
            <section class="import-decoration"><p>Analyser data.</p></section>
        """)
        with (
            patch.object(generator, "job_url_entry", Mock(**{"get.return_value": "https://example.invalid"}), create=True),
            patch.object(generator, "job_text_entry", Mock(**{"get.return_value": ""}), create=True),
            patch.object(generator.requests, "get", return_value=response) as fetch,
        ):
            listing = generator.scrape_job_description()
        fetch.assert_called_once_with("https://example.invalid", timeout=15)
        self.assertEqual(listing["description"], "Analyser data.")
        self.assertEqual(listing["deadline"], "Ikke funnet")

    def test_missing_credentials_fail_with_setup_instruction(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(genai, "Client") as client:
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                generator.generate_google_ai_text("Fiktive data")
        client.assert_not_called()

    def test_sdk_receives_override_and_prompt_without_network(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-key", "GEMINI_MODEL": "test-model"}, clear=True),
            patch.object(genai, "Client", autospec=True) as client,
        ):
            api = client.return_value.__enter__.return_value
            api.models.generate_content.return_value = SimpleNamespace(text="Fiktivt utkast")
            self.assertEqual(generator.generate_google_ai_text("Fiktive data"), "Fiktivt utkast")
        self.assertEqual(client.call_args.kwargs["http_options"].timeout, 30_000)
        api.models.generate_content.assert_called_once_with(model="test-model", contents="Fiktive data")

    def test_prompt_includes_chosen_tone_and_requirements(self):
        listing = generator.manual_job_info("Analytiker\nAnalyser data.")
        listing["qualifications"] = ["Python"]
        self.assertIn("formell", generator.make_prompt(listing, "Kari har programmert", "Kari", "Formell"))
        self.assertIn("Python", generator.make_prompt(listing, "Syn CV", "Kari", "Uformell"))

    def test_gui_command_saves_with_mocked_provider_only_after_permission(self):
        with tempfile.TemporaryDirectory() as folder:
            cv = Path(folder) / "fictional-cv.txt"
            cv.write_text("Fiktiv erfaring", encoding="utf-8")
            output = Path(folder) / "draft.docx"
            values = {
                "cv_path_entry": str(cv),
                "navn_entry": "Kari Eksempel",
                "adresse_entry": "",
                "tlf_entry": "",
                "epost_entry": "",
                "tone_choice": "Formell",
                "uploaded_image_path": "",
            }
            fields = {name: Mock(**{"get.return_value": value}) for name, value in values.items()}
            messagebox = Mock()
            messagebox.askokcancel.side_effect = [False, True]
            filedialog = Mock(**{"asksaveasfilename.return_value": str(output)})
            with (
                patch.multiple(generator, create=True, messagebox=messagebox, filedialog=filedialog, **fields),
                patch.object(generator, "scrape_job_description", return_value=generator.manual_job_info("Analytiker")),
                patch.object(generator, "generate_google_ai_text", return_value="Simulert utkast") as model,
            ):
                generator.generate_and_save_application()
                model.assert_not_called()
                self.assertFalse(output.exists())
                generator.generate_and_save_application()
                model.assert_called_once()
            messagebox.showerror.assert_not_called()
            contents = "\n".join(p.text for p in Document(output).paragraphs)
            self.assertIn("Simulert utkast", contents)

    def test_utf8_cv_also_loads_with_uppercase_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Kari.TXT"
            path.write_text("Fiktiv erfaring", encoding="utf-8-sig")
            self.assertEqual(generator.load_cv_content(path), "Fiktiv erfaring")
