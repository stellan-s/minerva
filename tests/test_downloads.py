"""Nätfria regressionsprov för stora och återupptagna P1-hämtningar."""

from copy import deepcopy
import hashlib
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hamta_p1 as p1


PDF = b"%PDF-1.7\nminimal fixture\n%%EOF\n"
ITEM = {"id": "test", "task": "r9", "title": "Test", "url": "https://example.test/a.pdf",
        "source_url": "https://example.test/a.pdf", "path": "vard/a.pdf", "kind": "pdf",
        "publisher": "Test", "language": "sv", "license": "hlr", "estimated_bytes": 100,
        "large": False, "optional": False}
LIC = {"name": "Testvillkor", "url": "https://example.test/license", "attribution": "Test"}


class Response(BytesIO):
    def __init__(self, data, status=200, headers=None):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Length": str(len(data)), **(headers or {})}

    def geturl(self):
        return "https://mirror.test/a.pdf"


class Transport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, **kwargs):
        self.requests.append(request)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.item = deepcopy(ITEM)
        self.path = self.root / self.item["path"]
        self.path.parent.mkdir()
        self.disk = patch.object(p1.shutil, "disk_usage", return_value=shutil._ntuple_diskusage(
            10**13, 0, 10**13))
        self.disk.start()
        self.addCleanup(self.disk.stop)

    def downloader(self, *responses, **kwargs):
        transport = Transport(responses)
        return p1.Downloader(opener=transport, sleep=lambda _: None, **kwargs), transport

    def partial(self, data, validator='"one"', total=len(PDF)):
        part = self.path.with_name(self.path.name + ".part")
        part.write_bytes(data)
        p1.write_json(part.with_name(part.name + ".json"), {
            "url": self.item["url"], "validator": validator, "total": total,
        })
        return part

    def test_download_and_cached_repeat_do_not_hit_network(self):
        downloader, transport = self.downloader(Response(PDF))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)
        self.assertEqual(p1.status(self.item, self.root), "kontrollerad")
        self.assertEqual(downloader.download(self.item, self.root, LIC), "REDAN HÄMTAD")
        self.assertEqual(len(transport.requests), 1)
        meta = p1.read_json(self.path.with_name(self.path.name + ".minerva.json"))
        self.assertEqual(meta["license"], LIC)
        self.assertEqual(meta["sha256"], hashlib.sha256(PDF).hexdigest())

    def test_resume_appends_only_requested_bytes(self):
        self.partial(PDF[:10])
        downloader, transport = self.downloader(Response(PDF[10:], 206, {
            "Content-Range": f"bytes 10-{len(PDF)-1}/{len(PDF)}", "ETag": '"one"'}))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)
        self.assertEqual(transport.requests[0].get_header("Range"), "bytes=10-")
        self.assertEqual(transport.requests[0].get_header("If-range"), '"one"')

    def test_last_modified_resume_with_weak_etag(self):
        date = "Thu, 01 Jan 2026 12:00:00 GMT"
        self.partial(PDF[:10], date)
        downloader, _ = self.downloader(Response(PDF[10:], 206, {
            "Content-Range": f"bytes 10-{len(PDF)-1}/{len(PDF)}",
            "ETag": 'W/"weak"', "Last-Modified": date}))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_ignored_range_replaces_partial_instead_of_appending(self):
        self.partial(b"OLD")
        downloader, _ = self.downloader(Response(PDF))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_416_restarts_without_corrupting_partial(self):
        self.partial(b"OLD", total=100)
        downloader, transport = self.downloader(
            HTTPError(self.item["url"], 416, "Range not satisfiable", {}, None), Response(PDF))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)
        self.assertIsNone(transport.requests[1].get_header("Range"))

    def test_missing_validator_restarts_without_range(self):
        self.partial(b"OLD", None)
        downloader, transport = self.downloader(Response(PDF))
        downloader.download(self.item, self.root, LIC)
        self.assertIsNone(transport.requests[0].get_header("Range"))
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_interruption_when_restarting_cannot_relabel_old_partial(self):
        part = self.partial(b"OLD", total=100)
        self.path.write_bytes(PDF)
        downloader, _ = self.downloader(Response(PDF, headers={"ETag": '"new"'}), refresh=True)
        original_write = p1.write_json

        def interrupt_after_metadata(path, value):
            original_write(path, value)
            if path.name.endswith(".part.json"):
                raise KeyboardInterrupt()

        with patch.object(p1, "write_json", side_effect=interrupt_after_metadata):
            with self.assertRaises(KeyboardInterrupt):
                downloader.download(self.item, self.root, LIC)
        self.assertEqual(part.read_bytes(), b"")
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_wrong_range_preserves_partial(self):
        part = self.partial(PDF[:10])
        downloader, _ = self.downloader(Response(PDF[10:], 206, {
            "Content-Range": f"bytes 9-{len(PDF)-2}/{len(PDF)}"}))
        with self.assertRaisesRegex(ValueError, "fel byte"):
            downloader.download(self.item, self.root, LIC)
        self.assertEqual(part.read_bytes(), PDF[:10])
        self.assertFalse(self.path.exists())

    def test_changed_validator_rejects_append(self):
        part = self.partial(PDF[:10])
        downloader, _ = self.downloader(Response(PDF[10:], 206, {
            "Content-Range": f"bytes 10-{len(PDF)-1}/{len(PDF)}", "ETag": '"two"'}))
        with self.assertRaisesRegex(ValueError, "ändrats"):
            downloader.download(self.item, self.root, LIC)
        self.assertEqual(part.read_bytes(), PDF[:10])

    def test_publisher_checksum_failure_preserves_working_copy(self):
        self.path.write_bytes(PDF)
        self.item["checksum_url"] = "https://example.test/a.pdf.sha256"
        downloader, _ = self.downloader(Response(b"0" * 64), Response(PDF), refresh=True)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_publisher_checksum_is_verified(self):
        self.item["checksum_url"] = "https://example.test/a.pdf.sha256"
        sha = hashlib.sha256(PDF).hexdigest()
        downloader, _ = self.downloader(Response((sha + "  a.pdf\n").encode()), Response(PDF))
        downloader.download(self.item, self.root, LIC)
        meta = p1.read_json(self.path.with_name(self.path.name + ".minerva.json"))
        self.assertEqual(meta["publisher_sha256"], sha)

    def test_checksum_error_page_stops_before_payload_download(self):
        self.item["checksum_url"] = "https://example.test/a.pdf.sha256"
        downloader, transport = self.downloader(Response(b"<html>404</html>"))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            downloader.download(self.item, self.root, LIC)
        self.assertEqual(len(transport.requests), 1)
        self.assertFalse(self.path.exists())

    def test_existing_file_is_adopted_without_claiming_remote_origin(self):
        self.path.write_bytes(PDF)
        downloader, transport = self.downloader()
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(transport.requests, [])
        meta = p1.read_json(self.path.with_name(self.path.name + ".minerva.json"))
        self.assertEqual(meta["provenance"], "existing-local")

    def test_verify_detects_local_tampering(self):
        downloader, _ = self.downloader(Response(PDF), verify=True)
        downloader.download(self.item, self.root, LIC)
        meta_path = self.path.with_name(self.path.name + ".minerva.json")
        meta = p1.read_json(meta_path)
        meta["sha256"] = "0" * 64
        p1.write_json(meta_path, meta)
        with self.assertRaisesRegex(ValueError, "avviker"):
            downloader.download(self.item, self.root, LIC)

    def test_html_error_page_never_replaces_working_pdf(self):
        self.path.write_bytes(PDF)
        downloader, _ = self.downloader(Response(b"<html>login</html>"), refresh=True)
        with self.assertRaises(ValueError):
            downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)

    def test_disk_space_guard_before_writing_payload(self):
        downloader, _ = self.downloader(Response(PDF))
        with patch.object(p1.shutil, "disk_usage", return_value=shutil._ntuple_diskusage(1, 0, 0)):
            with self.assertRaisesRegex(ValueError, "diskutrymme"):
                downloader.download(self.item, self.root, LIC)
        self.assertFalse(self.path.with_name(self.path.name + ".part").exists())

    def test_server_declared_large_file_requires_opt_in(self):
        downloader, _ = self.downloader(Response(PDF, headers={"Content-Length": str(2 * p1.LARGE)}))
        with self.assertRaisesRegex(ValueError, "stor"):
            downloader.download(self.item, self.root, LIC)
        self.assertFalse(self.path.exists())

    def test_encoded_response_stops_before_payload_write(self):
        downloader, _ = self.downloader(Response(PDF, headers={"Content-Encoding": "gzip"}))
        with self.assertRaisesRegex(ValueError, "kodad"):
            downloader.download(self.item, self.root, LIC)
        self.assertFalse(self.path.exists())

    def test_short_response_is_not_promoted_and_keeps_partial(self):
        responses = [Response(PDF[:10], headers={"Content-Length": str(len(PDF)), "ETag": '"one"'})]
        responses += [URLError("offline"), URLError("offline")]
        downloader, _ = self.downloader(*responses)
        with self.assertRaises(RuntimeError):
            downloader.download(self.item, self.root, LIC)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.path.with_name(self.path.name + ".part").read_bytes(), PDF[:10])

    def test_complete_partial_does_not_redownload_large_file(self):
        self.partial(PDF)
        downloader, transport = self.downloader()
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(self.path.read_bytes(), PDF)
        self.assertEqual(transport.requests, [])

    def test_transient_network_failure_retries(self):
        downloader, transport = self.downloader(URLError("offline"), Response(PDF))
        downloader.download(self.item, self.root, LIC)
        self.assertEqual(len(transport.requests), 2)

    def test_symlink_cannot_escape_destination(self):
        other = self.root / "other"
        other.mkdir()
        (self.path.parent / "link").symlink_to(other)
        with self.assertRaises(ValueError):
            p1.local_path(self.path.parent, "link/a.pdf")

    def test_parent_path_is_rejected(self):
        with self.assertRaises(ValueError):
            p1.local_path(self.root, "../escape.pdf")

    def test_other_formats_reject_error_pages(self):
        for kind in ("zim", "geojson", "pbf", "zip"):
            self.path.write_bytes(b"<html>error</html>")
            with self.subTest(kind=kind), self.assertRaises((ValueError, zipfile.BadZipFile)):
                p1.validate_file(self.path, kind)

    def test_valid_geojson_zip_zim_and_pbf_headers(self):
        examples = {
            "geojson": b'{"type":"FeatureCollection","features":[]}',
            "zim": b"ZIM\x04" + b"\0" * 80,
            "pbf": struct.pack(">I", 11) + b"\x0a\x09OSMHeader",
        }
        for kind, data in examples.items():
            self.path.write_bytes(data)
            p1.validate_file(self.path, kind)
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("test.txt", "data")
        p1.validate_file(self.path, "zip")

    def test_catalog_covers_all_p1_tasks_and_50_articles(self):
        catalog = p1.load_catalog()
        tasks = {item["task"] for item in catalog["files"] + catalog["manual"]}
        self.assertEqual(tasks, {f"r{i}" for i in range(1, 89)} | {"r93", "r94", "r95"})
        self.assertEqual(sum(m["group"] == "1177" for m in catalog["manual"]), 50)
        self.assertEqual(len(catalog["files"]), 22)
        self.assertTrue(all("license" in m for m in catalog["manual"]))

    def test_export_is_offline_and_does_not_claim_missing_files_done(self):
        catalog = p1.load_catalog()
        p1.export_index(catalog, self.root)
        page = (self.root / "index.html").read_text()
        self.assertIn("saknas", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("<img", page)
        notices = (self.root / "KALLOR-OCH-LICENSER.md").read_text()
        self.assertIn("OpenStreetMap", notices)
        self.assertIn("1177", notices)

    def test_default_cli_neither_downloads_nor_writes(self):
        destination = self.root / "not-created"
        with patch.object(p1.Downloader, "open", side_effect=AssertionError("Unexpected network")):
            with redirect_stdout(StringIO()):
                result = p1.main(["--dest", str(destination)])
        self.assertEqual(result, 0)
        self.assertFalse(destination.exists())

    def test_verify_missing_file_returns_failure_without_network(self):
        with patch.object(p1.Downloader, "open", side_effect=AssertionError("Unexpected network")):
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                result = p1.main(["--dest", str(self.root), "--verify", "--id", "r9"])
        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
