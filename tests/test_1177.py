"""Kontrollera utskriftsflöde och riktiga PDF:er utan externa webbplatser."""

import asyncio
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hamta_1177 as printer
from hamta_p1 import supplementary_status


TITLE = "Minerva test article"
BLOCKS = [
    {"tag": "h1", "text": TITLE},
    {"tag": "h2", "text": "Expanded test section"},
    *[{"tag": "p", "text": line} for line in [
        "This is original fixture text for an offline printing test.",
        "The contents are deliberately unrelated to medical advice.",
        "An expanded section must survive the transition to print layout.",
        "Paragraphs should remain searchable and retain their original wording.",
        "A small embedded colour image verifies that images reach the PDF.",
        "The test also checks that a failed replacement preserves the old file.",
        "Only public example data appears in this local test document.",
        "Every expected paragraph is checked against extracted PDF text.",
        "The renderer must be able to open every page without network access.",
    ]],
]
STATE = {"title": TITLE, "blocks": BLOCKS,
         "language": "sv", "article_layout": True,
         "text": "\n".join(block["text"] for block in BLOCKS),
         "images": [{"id": "1", "url": "https://example.test/diagram.png", "vector": False,
                     "loaded": True, "width": 2, "height": 2, "alt": "Test diagram"}],
         "closed_sections": 0, "inline_vectors": 0, "embedded_objects": 0, "backgrounds": []}
ITEM = {"id": "r24", "title": TITLE, "path": "vard/1177/r24.pdf", "group": "1177",
        "urls": ["https://www.1177.se/example-test/"], "license": "1177"}


def make_pdf(path, *, image=True, blocks=BLOCKS):
    """Liten PDF-fixture med sökbar text och en egen 2x2-pixels testbild."""
    def literal(text):
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    lines = ["BT /F1 11 Tf 40 800 Td 18 TL"]
    for block in blocks:
        lines += [f"({literal(block['text'])}) Tj", "T*"]
    lines += ["ET"]
    if image:
        lines += ["q 120 0 0 70 40 450 cm /Im1 Do Q"]
    content = "\n".join(lines).encode("ascii")
    resources = b"/Font << /F1 4 0 R >>" + (b" /XObject << /Im1 6 0 R >>" if image else b"")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << "
        + resources + b" >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream",
    ]
    if image:
        pixels = bytes([220, 40, 40, 40, 180, 90, 40, 80, 220, 240, 210, 40])
        objects += [b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 "
                    b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 12 >>\nstream\n"
                    + pixels + b"\nendstream"]
    data = b"%PDF-1.4\n"
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    data += (f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class Body:
    async def inner_text(self):
        return STATE["text"]


class FakePage:
    def __init__(self, *, screen=None, printed=None, pdf_image=True, pdf_blocks=BLOCKS):
        self.screen = deepcopy(screen if screen is not None else STATE)
        self.printed = deepcopy(printed if printed is not None else self.screen)
        self.print_mode = False
        self.url = ITEM["urls"][0]
        self.pdf_image, self.pdf_blocks = pdf_image, pdf_blocks
        self.closed = False

    def set_default_timeout(self, _):
        pass

    async def goto(self, *args, **kwargs):
        return type("Response", (), {"status": 200})()

    def locator(self, _):
        return Body()

    async def wait_for_selector(self, *args, **kwargs):
        pass

    async def evaluate(self, expression, argument=None):
        if expression == printer.DOM:
            if argument["operation"] == "expand":
                return {"clicked": 0}
            if argument["operation"] == "snapshot":
                return deepcopy(self.printed if self.print_mode else self.screen)
            if argument["operation"] == "export-print":
                return '<div class="article-main-content__inner"><h1>Minerva test article</h1></div>'
            return {}
        if expression == "document.documentElement.scrollHeight":
            return 500
        return True

    async def wait_for_timeout(self, _):
        pass

    async def add_style_tag(self, **kwargs):
        pass

    async def set_content(self, html, **kwargs):
        self.html = html
        self.print_mode = False

    async def emulate_media(self, **kwargs):
        self.print_mode = True

    async def pdf(self, *, path, **kwargs):
        make_pdf(Path(path), image=self.pdf_image, blocks=self.pdf_blocks)

    async def close(self):
        self.closed = True


class Context:
    def __init__(self, page, fallback=None):
        self.page = page
        self.fallback = fallback
        self.created = 0

    async def new_page(self):
        self.created += 1
        return self.fallback if self.created > 1 and self.fallback else self.page


class TextTests(unittest.TestCase):
    def test_blurred_or_placeholder_images_are_rejected(self):
        for field in ("blurred", "low_resolution_placeholder"):
            value = deepcopy(STATE)
            value["images"][0][field] = True
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "oskärpefilter"):
                printer.check_snapshot(ITEM, value)

    def test_decoded_but_fully_clipped_image_is_rejected(self):
        value = deepcopy(STATE)
        value["images"][0]["visible_height"] = 0
        with self.assertRaisesRegex(ValueError, "synlig yta"):
            printer.check_snapshot(ITEM, value)

    def test_image_refresh_requires_download(self):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as result:
            printer.main(["--refresh-images"])
        self.assertEqual(result.exception.code, 2)

    def test_foreign_language_is_rejected_even_when_title_matches(self):
        value = deepcopy(STATE)
        for language in ("uk", "en", "", "fi"):
            with self.subTest(language=language), self.assertRaisesRegex(ValueError, "inte på svenska"):
                value["language"] = language
                printer.check_snapshot(ITEM, value)

    def test_swedish_locale_is_accepted(self):
        value = deepcopy(STATE)
        value["language"] = "sv-SE"
        printer.check_snapshot(ITEM, value)

    def test_index_page_is_rejected_even_when_title_matches(self):
        value = deepcopy(STATE)
        value["article_layout"] = False
        with self.assertRaisesRegex(ValueError, "översikt"):
            printer.check_snapshot(ITEM, value)

    def test_catalogue_uses_swedish_stomach_article_and_actual_anxiety_article(self):
        items = {item["id"]: item for item in printer.article_items(printer.load_catalog())}
        self.assertEqual(items["r68"]["urls"], [
            "https://www.1177.se/sjukdomar--besvar/mage-och-tarm/"
            "magsjuka-och-krakningar/magsjuka--diarre-och-krakningar/"])
        self.assertEqual(items["r73"]["urls"], [
            "https://www.1177.se/sjukdomar--besvar/psykiska-sjukdomar-och-besvar/"
            "angest/angest--starka-kanslor-av-oro/"])

    def test_normalisation_tolerates_wrapping_and_soft_hyphen(self):
        self.assertEqual(printer.normalise("Hjärt-lungräddning\n för vuxna"),
                         printer.normalise("HJÄRT\u00adLUNGRÄDDNING för vuxna"))

    def test_missing_paragraph_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "textavsnitt"):
            printer.check_text(STATE, TITLE)

    def test_empty_title_is_rejected(self):
        value = deepcopy(STATE)
        value["title"] = ""
        with self.assertRaisesRegex(ValueError, "rubrik"):
            printer.check_snapshot(ITEM, value)

    def test_broken_image_is_rejected(self):
        value = deepcopy(STATE)
        value["images"][0]["loaded"] = False
        with self.assertRaisesRegex(ValueError, "bilder"):
            printer.check_snapshot(ITEM, value)

    def test_collapsed_section_is_rejected(self):
        value = deepcopy(STATE)
        value["closed_sections"] = 1
        with self.assertRaisesRegex(ValueError, "fällas ut"):
            printer.check_snapshot(ITEM, value)

    def test_catalogue_contains_exactly_50_public_articles(self):
        items = printer.article_items(printer.load_catalog())
        self.assertEqual(len(items), 50)
        self.assertEqual({i["id"] for i in items}, {f"r{i}" for i in range(24, 74)})

    def test_regional_redirect_of_same_article_is_allowed(self):
        printer.check_document_url(
            "https://www.1177.se/olyckor--skador/example/",
            "https://www.1177.se/Stockholm/olyckor--skador/example/")

    def test_redirect_to_other_article_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "omdirigering"):
            printer.check_document_url(
                "https://www.1177.se/olyckor--skador/hlr-pa-barn/",
                "https://www.1177.se/olyckor--skador/hlr/")

    def test_redirect_to_login_or_http_is_rejected(self):
        for target in ("https://e-tjanster.1177.se/login/", "http://www.1177.se/example-test/"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                printer.check_document_url(ITEM['urls'][0], target)

    def test_list_does_not_import_playwright_or_write_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "absent"
            with redirect_stdout(StringIO()):
                self.assertEqual(printer.main(["--dest", str(target), "--limit", "1"]), 0)
            self.assertFalse(target.exists())


@unittest.skipUnless(all(shutil.which(x) for x in ("pdfinfo", "pdftotext", "pdfimages", "pdftoppm")),
                     "Poppler behövs för riktiga PDF-kontroller")
class PDFTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "test.pdf"

    def test_pdf_text_images_and_every_page_render(self):
        make_pdf(self.path)
        preview = self.root / "preview.png"
        result = printer.validate_pdf(self.path, STATE, preview=preview)
        self.assertEqual(result["coverage"], 1)
        self.assertEqual(result["pdf_raster_images"], 1)
        self.assertEqual(result["rendered_pages"], 1)
        self.assertTrue(preview.is_file())

    def test_pdf_missing_image_fails(self):
        make_pdf(self.path, image=False)
        with self.assertRaisesRegex(ValueError, "rasterbilder"):
            printer.validate_pdf(self.path, STATE)

    def test_pdf_missing_text_fails(self):
        make_pdf(self.path, blocks=BLOCKS[:-1])
        with self.assertRaisesRegex(ValueError, "textavsnitt"):
            printer.validate_pdf(self.path, STATE)

    def test_successful_flow_publishes_files_and_metadata(self):
        page = FakePage()
        result = asyncio.run(printer.print_article(Context(page), ITEM, self.root,
                                                  printer.load_catalog(), 1000))
        path = self.root / ITEM["path"]
        self.assertEqual(result["coverage"], 1)
        self.assertTrue(printer.complete(ITEM, path))
        self.assertTrue(path.with_suffix(".source.json").exists())
        self.assertTrue(path.with_suffix(".txt").exists())
        self.assertTrue(page.closed)

    def test_image_refresh_selection_uses_saved_article_content(self):
        path = self.root / "article.pdf"
        for source, expected in (({"images": []}, False), ({"images": STATE["images"]}, True),
                                 ({"inline_vectors": 1}, True), ({"backgrounds": ["test.png"]}, True)):
            with self.subTest(source=source):
                printer.write_json(path.with_suffix(".source.json"), source)
                self.assertEqual(printer.has_article_images(path), expected)

    def test_phone_folder_contains_only_verified_image_updates_with_readable_names(self):
        catalog = printer.load_catalog()
        for index, item in enumerate(catalog["manual"]):
            if item["id"] == ITEM["id"]:
                catalog["manual"][index] = deepcopy(ITEM)
        asyncio.run(printer.print_article(Context(FakePage()), ITEM, self.root, catalog, 1000))
        path = self.root / ITEM["path"]
        folder, count = printer.export_phone_image_copies(catalog, self.root)
        self.assertEqual(count, 1)
        target = folder / "r24-Minerva-test-article.pdf"
        self.assertEqual(target.read_bytes(), path.read_bytes())
        self.assertEqual(printer.export_phone_image_copies(catalog, self.root), (folder, 1))

    def test_old_image_version_is_not_exported_to_phone_folder(self):
        catalog = printer.load_catalog()
        for index, item in enumerate(catalog["manual"]):
            if item["id"] == ITEM["id"]:
                catalog["manual"][index] = deepcopy(ITEM)
        asyncio.run(printer.print_article(Context(FakePage()), ITEM, self.root, catalog, 1000))
        path = self.root / ITEM["path"]
        meta = printer.read_json(printer.metadata_path(path))
        meta.pop("image_quality_version")
        printer.write_json(printer.metadata_path(path), meta)
        folder, count = printer.export_phone_image_copies(catalog, self.root)
        self.assertEqual(count, 0)
        self.assertEqual(list(folder.glob("*.pdf")), [])

    def test_missing_bundle_files_are_not_cached_or_listed_as_checked(self):
        asyncio.run(printer.print_article(Context(FakePage()), ITEM, self.root,
                                          printer.load_catalog(), 1000))
        path = self.root / ITEM["path"]
        item = {**ITEM, "automation": "1177-browser-print"}
        for file in (path, path.with_suffix(".source.json"), path.with_suffix(".txt")):
            original = file.read_bytes()
            timestamps = file.stat()
            with self.subTest(file=file.name):
                file.unlink()
                self.assertFalse(printer.complete(ITEM, path))
                self.assertNotIn("tekniskt kontrollerad", supplementary_status(item, self.root))
            file.write_bytes(original)
            os.utime(file, ns=(timestamps.st_atime_ns, timestamps.st_mtime_ns))
        self.assertTrue(printer.complete(ITEM, path))

    def test_changed_bundle_files_are_detected_even_with_unchanged_size_and_mtime(self):
        asyncio.run(printer.print_article(Context(FakePage()), ITEM, self.root,
                                          printer.load_catalog(), 1000))
        path = self.root / ITEM["path"]
        item = {**ITEM, "automation": "1177-browser-print"}
        for file in (path, path.with_suffix(".source.json"), path.with_suffix(".txt")):
            original = file.read_bytes()
            timestamps = file.stat()
            with self.subTest(file=file.name):
                file.write_bytes(b"!" + original[1:])
                os.utime(file, ns=(timestamps.st_atime_ns, timestamps.st_mtime_ns))
                self.assertFalse(printer.complete(ITEM, path))
                self.assertNotIn("tekniskt kontrollerad", supplementary_status(item, self.root))
            file.write_bytes(original)
            os.utime(file, ns=(timestamps.st_atime_ns, timestamps.st_mtime_ns))
        self.assertTrue(printer.complete(ITEM, path))

    def test_invalid_metadata_does_not_crash_status(self):
        asyncio.run(printer.print_article(Context(FakePage()), ITEM, self.root,
                                          printer.load_catalog(), 1000))
        path = self.root / ITEM["path"]
        meta = printer.metadata_path(path)
        for value in ("{", "[]", '{"validation": []}'):
            with self.subTest(metadata=value):
                meta.write_text(value, encoding="utf-8")
                self.assertFalse(printer.complete(ITEM, path))
                self.assertNotIn("tekniskt kontrollerad", supplementary_status(
                    {**ITEM, "automation": "1177-browser-print"}, self.root))

    def test_print_css_cannot_hide_source_paragraph(self):
        printed = deepcopy(STATE)
        printed["text"] = TITLE
        self.assert_preserved(FakePage(printed=printed))

    def test_print_css_cannot_hide_source_image(self):
        printed = deepcopy(STATE)
        printed["images"] = []
        self.assert_preserved(FakePage(printed=printed))

    def test_failed_pdf_keeps_old_working_copy(self):
        self.assert_preserved(FakePage(pdf_image=False))

    def test_missing_image_retries_clean_layout_with_full_validation(self):
        original, clean = FakePage(pdf_image=False), FakePage()
        context = Context(original, fallback=clean)
        result = asyncio.run(printer.print_article(context, ITEM, self.root,
                                                  printer.load_catalog(), 1000))
        self.assertEqual(result["print_layout"], "clean-fallback")
        self.assertEqual(result["pdf_raster_images"], 1)
        self.assertEqual(result["coverage"], 1.0)
        self.assertEqual(context.created, 2)
        self.assertIn('lang="sv"', clean.html)
        self.assertTrue(original.closed and clean.closed)
        self.assertTrue(printer.complete(ITEM, self.root / ITEM["path"]))

    def test_clean_layout_cannot_publish_pdf_with_missing_text(self):
        original = FakePage(pdf_image=False)
        clean = FakePage(pdf_blocks=BLOCKS[:-1])
        path = self.root / ITEM["path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old working PDF")
        with self.assertRaisesRegex(ValueError, "textavsnitt"):
            asyncio.run(printer.print_article(Context(original, fallback=clean), ITEM,
                                             self.root, printer.load_catalog(), 1000))
        self.assertEqual(path.read_bytes(), b"old working PDF")
        self.assertTrue(original.closed and clean.closed)
        diagnostic = printer.read_json(path.with_suffix(".diagnostic.json"))
        self.assertIn("textavsnitt", diagnostic["fallback_error"])

    def test_clean_layout_is_not_used_when_css_backgrounds_would_be_lost(self):
        state = deepcopy(STATE)
        state["backgrounds"] = ["https://example.test/diagram.png"]
        context = Context(FakePage(screen=state, pdf_image=False))
        with self.assertRaisesRegex(ValueError, "bakgrundsbilder"):
            asyncio.run(printer.print_article(context, ITEM, self.root,
                                             printer.load_catalog(), 1000))
        self.assertEqual(context.created, 1)

    def test_responsive_image_can_change_resolution(self):
        printed = deepcopy(STATE)
        printed["images"][0]["url"] = "https://example.test/diagram-large.png"
        page = FakePage(printed=printed)
        result = asyncio.run(printer.print_article(Context(page), ITEM, self.root,
                                                  printer.load_catalog(), 1000))
        self.assertEqual(result["coverage"], 1)

    def assert_preserved(self, page):
        path = self.root / ITEM["path"]
        path.parent.mkdir(parents=True)
        old = b"Old working file must not be overwritten"
        path.write_bytes(old)
        with self.assertRaises(ValueError):
            asyncio.run(printer.print_article(Context(page), ITEM, self.root,
                                             printer.load_catalog(), 1000))
        self.assertEqual(path.read_bytes(), old)
        self.assertTrue(page.closed)


@unittest.skipUnless(shutil.which("node"), "Node behövs för DOM-hjälpens bildprov")
class ImageDOMTests(unittest.TestCase):
    def test_original_image_selection_and_loading(self):
        result = subprocess.run(["node", "--test", str(Path(__file__).with_name("test_1177_images.cjs"))],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
