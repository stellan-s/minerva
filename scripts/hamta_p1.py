"""Minervas P1-hämtare. Standardkörning visar planen utan nätanrop."""

import argparse
from datetime import datetime
import hashlib
import html
import http.client
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

from hamta_broschyrer import tls_context


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "p1.json"
RESERVE = 2 * 1024**3
LARGE = 1_000_000_000
CHUNK = 1024**2


def now():
    return datetime.now().astimezone().isoformat()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_json(path, value):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def local_path(destination, relative):
    root = destination.resolve()
    path = (root / relative).resolve()
    if path == root or not path.is_relative_to(root):
        raise ValueError(f"Sökvägen ligger utanför målmappen: {relative}")
    return path


def load_catalog(path=CATALOG):
    catalog = read_json(path)
    if catalog.get("schema_version") != 1:
        raise ValueError("Okänd katalogversion")
    ids, paths = set(), set()
    for item in catalog["files"] + catalog["manual"]:
        if item["id"] in ids or item["license"] not in catalog["licenses"]:
            raise ValueError(f"Dubbelt ID eller saknad licens: {item['id']}")
        ids.add(item["id"])
        if "path" in item:
            local_path(Path("/tmp/minerva-catalog-check"), item["path"])
            if item["path"] in paths:
                raise ValueError(f"Dubblerad fil: {item['path']}")
            paths.add(item["path"])
        for url in ([item["url"]] if "url" in item else item["urls"]):
            if urlparse(url).scheme != "https" or not urlparse(url).hostname:
                raise ValueError(f"Ogiltig källadress: {url}")
    return catalog


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def validate_file(path, kind):
    size = path.stat().st_size
    with path.open("rb") as stream:
        header = stream.read(1024)
        stream.seek(max(0, size - 4096))
        tail = stream.read()
    if kind == "pdf":
        if not header.startswith(b"%PDF-") or b"%%EOF" not in tail:
            raise ValueError("Ofullständig PDF eller HTML-felsida")
    elif kind == "zip":
        with zipfile.ZipFile(path) as archive:
            if not archive.infolist() or archive.testzip():
                raise ValueError("Tom eller skadad ZIP")
        # Extrahera inte okända arkivsökvägar automatiskt.
    elif kind == "geojson":
        with path.open(encoding="utf-8-sig") as stream:
            value = json.load(stream)
        if not isinstance(value, dict) or value.get("type") != "FeatureCollection":
            raise ValueError("Förväntade en GeoJSON FeatureCollection")
        if not isinstance(value.get("features"), list):
            raise ValueError("GeoJSON saknar objektlista")
    elif kind == "zim":
        if header[:4] != b"ZIM\x04":
            raise ValueError("Ogiltig ZIM-header")
    elif kind == "pbf":
        if size < 8:
            raise ValueError("Ofullständig OSM PBF")
        blob_header_size = struct.unpack(">I", header[:4])[0]
        if not 0 < blob_header_size <= 65536:
            raise ValueError("Ogiltig PBF-headerlängd")
        with path.open("rb") as stream:
            stream.seek(4)
            blob_header = stream.read(blob_header_size)
        if len(blob_header) != blob_header_size or b"OSMHeader" not in blob_header:
            raise ValueError("Filen saknar OSMHeader")
    else:
        raise ValueError(f"Okänd filtyp: {kind}")


def is_current(path, item, metadata):
    return (path.is_file() and metadata.get("url") == item["url"]
            and metadata.get("size") == path.stat().st_size
            and metadata.get("mtime_ns") == path.stat().st_mtime_ns
            and bool(metadata.get("sha256")))


class Downloader:
    def __init__(self, *, allow_large=False, verify=False, refresh=False,
                 opener=None, sleep=time.sleep):
        self.allow_large = allow_large
        self.verify = verify
        self.refresh = refresh
        self.context = tls_context()
        self.opener = opener or urlopen
        self.sleep = sleep

    def open(self, url, headers=None):
        request = Request(url, headers={
            "User-Agent": "Minerva/1.0 (personal offline library)",
            "Accept-Encoding": "identity", **(headers or {}),
        })
        return self.opener(request, timeout=60, context=self.context)

    def publisher_checksum(self, item):
        url = item.get("checksum_url")
        if not url:
            return None
        with self.open(url) as response:
            text = response.read(8193).decode("ascii")
        # Acceptera enbart ett entydigt SHA-256-värde, inte en felsida.
        values = set(re.findall(r"\b[0-9a-fA-F]{64}\b", text))
        if len(values) != 1:
            raise ValueError(f"Ingen entydig SHA-256 i {url}")
        return values.pop().lower()

    def record(self, path, item, license_info, sha, **extra):
        write_json(path.with_name(path.name + ".minerva.json"), {
            "id": item["id"], "title": item["title"], "url": item["url"],
            "source_url": item["source_url"], "publisher": item["publisher"],
            "language": item["language"], "license": license_info,
            "size": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns,
            "sha256": sha, "checked_at": now(),
            "validation": "format-and-integrity; visual-offline-review-required",
            **extra,
        })

    def download(self, item, destination, license_info):
        path = local_path(destination, item["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = read_json(path.with_name(path.name + ".minerva.json"))
        if is_current(path, item, meta) and not self.refresh:
            if self.verify:
                validate_file(path, item["kind"])
                if digest(path) != meta["sha256"]:
                    raise ValueError("Lokal kontrollsumma avviker; filen lämnas orörd")
            return "REDAN HÄMTAD"
        expected = self.publisher_checksum(item)
        if path.exists() and not self.refresh:
            if meta and meta.get("url") != item["url"]:
                raise ValueError("Befintlig fil hör till en annan källa; välj ett nytt filnamn")
            validate_file(path, item["kind"])
            sha = digest(path)
            if expected and sha != expected:
                raise ValueError("Befintlig fil avviker från utgivarens SHA-256; använd --refresh")
            self.record(path, item, license_info, sha,
                        provenance="existing-local", publisher_sha256=expected)
            return "LOKAL FIL KONTROLLERAD (ursprung ej verifierat via nätet)"

        last_error = None
        for attempt in range(3):
            try:
                return self.transfer(path, item, license_info, expected)
            except HTTPError as error:
                if error.code not in (408, 429, 500, 502, 503, 504):
                    raise
                last_error = error
            except (URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as error:
                last_error = error
            if attempt < 2:
                self.sleep(2**attempt)
        raise RuntimeError(f"Nätfel efter tre försök: {last_error}")

    def transfer(self, path, item, license_info, expected):
        part = path.with_name(path.name + ".part")
        resume_path = part.with_name(part.name + ".json")
        resume = read_json(resume_path)
        offset = part.stat().st_size if part.exists() else 0
        validator = resume.get("validator")
        if (offset > 0 and offset == resume.get("total")
                and resume.get("url") == item["url"]):
            validate_file(part, item["kind"])
            sha = digest(part)
            if expected and sha != expected:
                raise ValueError(f"Slutförd .part har fel SHA-256; ta bort {part} och kör igen")
            part.replace(path)
            resume_path.unlink(missing_ok=True)
            self.record(path, item, license_info, sha, provenance="resumed-complete",
                        publisher_sha256=expected, resolved_url=resume.get("resolved_url"),
                        downloaded_at=now())
            return f"SPARAD FRÅN SLUTFÖRD DELHÄMTNING ({offset:,} byte)"
        headers = {}
        if offset and resume.get("url") == item["url"] and validator:
            headers = {"Range": f"bytes={offset}-", "If-Range": validator}
        else:
            offset = 0
        try:
            response = self.open(item["url"], headers)
        except HTTPError as error:
            if error.code != 416 or not headers:
                raise
            # Slutförd eller ändrad fjärrfil: börja om utan att röra färdig kopia.
            offset = 0
            response = self.open(item["url"])
        with response:
            status = response.status
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("Servern skickade kodad data trots Accept-Encoding: identity")
            append = status == 206 and bool(headers) and offset > 0
            length = response.headers.get("Content-Length")
            total = int(length) if length is not None else None
            if status == 206:
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",
                                     response.headers.get("Content-Range", ""))
                if not match or not append:
                    raise ValueError("Oväntat eller ogiltigt Content-Range")
                start, end, total = map(int, match.groups())
                if start != offset or end < start or end >= total:
                    raise ValueError("Servern återupptog på fel byte")
                if length is not None and int(length) != end - start + 1:
                    raise ValueError("Content-Length stämmer inte med intervallet")
                remote_validator = response.headers.get(
                    "ETag" if validator.startswith('"') else "Last-Modified")
                if remote_validator and remote_validator != validator:
                    raise ValueError("Fjärrfilen har ändrats under hämtningen")
            elif status == 200:
                offset, append = 0, False
            else:
                raise ValueError(f"Oväntat HTTP-svar: {status}")
            if (total or item["estimated_bytes"]) >= LARGE and not self.allow_large:
                raise ValueError("Filen är stor; välj --include-large och en tillräcklig måldisk")
            remaining = max(0, (total or item["estimated_bytes"]) - offset)
            # En delvis hämtad fil återanvänds eller skrivs över på samma plats.
            reclaim = part.stat().st_size if part.exists() and not append else 0
            if shutil.disk_usage(path.parent).free + reclaim < remaining + RESERVE:
                raise ValueError(f"Otillräckligt diskutrymme för {remaining:,} byte plus 2 GiB marginal")
            etag = response.headers.get("ETag")
            new_validator = (etag if etag and not etag.startswith("W/")
                             else response.headers.get("Last-Modified"))
            count = offset
            progress_at = time.monotonic()
            with part.open("ab" if append else "wb") as stream:
                # Vid omstart måste den gamla delhämtningen trunkeras innan
                # metadata för en ny fjärrversion publiceras. Ett avbrott här
                # får inte märka gamla bytes med den nya filens validator.
                write_json(resume_path, {
                    "url": item["url"], "validator": new_validator,
                    "total": total, "resolved_url": response.geturl(),
                })
                while True:
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    if not self.allow_large and count + len(chunk) >= LARGE:
                        raise ValueError("Filen överstiger 1 GB; fortsätt med --include-large")
                    if shutil.disk_usage(path.parent).free < len(chunk) + RESERVE:
                        raise ValueError("Diskmarginalen på 2 GiB nåddes; .part finns kvar")
                    stream.write(chunk)
                    count += len(chunk)
                    if time.monotonic() - progress_at >= 10:
                        print(f"  {count / 1e6:,.1f} MB" +
                              (f" / {total / 1e6:,.1f} MB" if total else ""), flush=True)
                        progress_at = time.monotonic()
            if total is not None and count != total:
                raise ConnectionError(f"Ofullständig hämtning: {count} av {total} byte")
            validate_file(part, item["kind"])
            sha = digest(part)
            if expected and sha != expected:
                raise ValueError("Utgivarens SHA-256 stämmer inte; .part lämnas för kontroll")
            resolved_url = response.geturl()
        part.replace(path)
        resume_path.unlink(missing_ok=True)
        self.record(path, item, license_info, sha, provenance="downloaded",
                    publisher_sha256=expected, resolved_url=resolved_url, downloaded_at=now())
        return f"SPARAD ({count:,} byte)"


def status(item, destination):
    path = local_path(destination, item["path"])
    if path.is_file():
        metadata = read_json(path.with_name(path.name + ".minerva.json"))
        return "kontrollerad" if is_current(path, item, metadata) else "finns; ej verifierad"
    if path.with_name(path.name + ".part").exists():
        return "delvis hämtad"
    return "saknas"


def supplementary_status(item, destination):
    path = local_path(destination, item["path"])
    if not path.is_file():
        return "saknas"
    if (item.get("automation") == "1177-browser-print"
            and print_bundle_complete(item, path)):
        return "automatiskt utskriven och tekniskt kontrollerad; visuell granskning återstår"
    return "finns; öppningskontroll återstår"


def print_bundle_complete(item, path):
    """Kräv både PDF, söktext och kontrollunderlag innan en utskrift är klar."""
    try:
        meta = read_json(path.with_name(path.name + ".minerva.json"))
        if not (isinstance(meta, dict)
                and meta.get("automation") == "1177-browser-print"
                and meta.get("automation_version") == 1
                and meta.get("url") == item["urls"][0]
                and meta.get("size") == path.stat().st_size
                and meta.get("mtime_ns") == path.stat().st_mtime_ns
                and isinstance(meta.get("validation"), dict)
                and meta["validation"].get("coverage") == 1.0
                and meta["validation"].get("rendered_pages", 0) > 0):
            return False
        return all(meta.get(key) and digest(file) == meta[key] for file, key in (
            (path, "sha256"),
            (path.with_suffix(".source.json"), "source_snapshot_sha256"),
            (path.with_suffix(".txt"), "source_text_sha256"),
        ))
    except (OSError, ValueError, TypeError):
        return False


def export_index(catalog, destination):
    """Lokal katalog och ärlig arbetslista, utan externa bilder eller skript."""
    destination.mkdir(parents=True, exist_ok=True)
    esc = html.escape
    lines = ["<!doctype html><html lang='sv'><meta charset='utf-8'>",
             "<meta name='viewport' content='width=device-width,initial-scale=1'>",
             "<title>Minerva · P1-innehåll</title>",
             "<style>body{font:16px/1.5 system-ui;max-width:1000px;margin:2em auto;padding:0 1em}"
             "td,th{padding:.5em;border-bottom:1px solid #ccc;text-align:left;vertical-align:top}"
             "table{border-collapse:collapse;width:100%}code{overflow-wrap:anywhere}</style>",
             "<h1>Minerva · P1-innehåll</h1>",
             f"<p>Genererad {esc(now())}. Katalogdatum: {esc(catalog['catalog_date'])}.</p>",
             "<p>Filkontroll är inte ett offlineprov. Läs originalen, kontrollera utgåvan "
             "och prova telefoner och reservmedia. Källänkar kräver internet.</p>",
             "<h2>Filer</h2><table><tr><th>Material</th><th>Status</th><th>Källa och licens</th></tr>"]
    notices = ["# Minerva: källor och licenser", "", f"Genererad: {now()}",
               "Uppgifter om tredje parts material. Ingen gemensam licens för biblioteket.", ""]
    for item in catalog["files"]:
        state = status(item, destination)
        path = local_path(destination, item["path"])
        title = esc(item["title"])
        if path.is_file():
            title = f"<a href='{esc(item['path'], quote=True)}'>{title}</a>"
        lic = catalog["licenses"][item["license"]]
        license_link = (f"<a href='{esc(lic['url'], quote=True)}'>Villkor</a>"
                        if lic["url"] else "Villkor behöver kontrolleras hos utgivaren")
        lines.append(f"<tr><td>{title}<br><code>{esc(item['path'])}</code></td>"
                     f"<td>{esc(state)}</td><td><a href='{esc(item['source_url'], quote=True)}'>"
                     f"{esc(item['publisher'])}</a><br>{esc(lic['name'])}<br>{license_link}</td></tr>")
        notices.extend([f"## {item['title']}", f"Fil: {item['path']}",
                        f"Källa: {item['source_url']}", f"Utgivare: {item['publisher']}",
                        f"Språk: {item['language']}", f"Villkor: {lic['name']}",
                        f"Villkorskälla: {lic['url'] or item['source_url']}",
                        lic["attribution"], f"Status: {state}", ""])
    lines.append("</table><h2>1177-utskrifter och manuellt arbete</h2><p>"
                 "1177-artiklar kan skrivas ut med hamta_1177.py. Tekniskt kontrollerade "
                 "utskrifter behöver fortfarande visuell granskning och telefonprov. "
                 "Appar, inloggningar, kartbeställningar och egna dokument kräver egna steg.</p>")
    for item in catalog["manual"]:
        lines.append(f"<h3>{esc(item['id'])}: {esc(item['title'])}</h3>"
                     f"<p>{esc(item['instruction'])}</p>")
        for url in item["urls"]:
            lines.append(f"<p><a href='{esc(url, quote=True)}'>{esc(url)}</a></p>")
        if "path" in item:
            path = local_path(destination, item["path"])
            file_status = supplementary_status(item, destination)
            label = f"<code>{esc(item['path'])}</code>"
            if path.is_file():
                label = f"<a href='{esc(item['path'], quote=True)}'>{label}</a>"
            lines.append(f"<p>Fil: {label} · {esc(file_status)}</p>")
            preview = path.parent / "forhandsvisningar" / (item["id"] + ".png")
            if preview.is_file():
                relative_preview = preview.relative_to(destination.resolve())
                lines.append(f"<p><a href='{esc(relative_preview.as_posix(), quote=True)}'>Förhandsvisning</a></p>")
        lic = catalog["licenses"][item["license"]]
        notices.extend([f"## {item['title']}", f"Manuellt: {item['instruction']}",
                        *item["urls"], f"Villkor: {lic['name']}",
                        f"Villkorskälla: {lic['url'] or 'Kontrollera hos respektive utgivare'}",
                        lic["attribution"], ""])
    lines.append("</html>")
    (destination / "index.html").write_text("\n".join(lines), encoding="utf-8")
    (destination / "KALLOR-OCH-LICENSER.md").write_text("\n".join(notices), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Hämta valda originalfiler")
    parser.add_argument("--dest", type=Path, default=ROOT / "data", help="Målmapp, gärna extern disk")
    parser.add_argument("--group", action="append",
                        choices=["kunskap", "vard", "kartor", "beredskap"], help="Kan upprepas")
    parser.add_argument("--id", action="append", help="Hämta bara angivna katalog-ID:n")
    parser.add_argument("--include-large", action="store_true", help="Tillåt filer på minst 1 GB")
    parser.add_argument("--include-optional", action="store_true", help="Även lätt svenska och engelska")
    parser.add_argument("--refresh", action="store_true", help="Hämta på nytt; behåll gammal fil tills kontroll klar")
    parser.add_argument("--verify", action="store_true", help="Kontrollera lokala filer inkl. SHA-256; kan ta lång tid")
    parser.add_argument("--export-index", action="store_true", help="Skriv lokal katalog och källförteckning")
    args = parser.parse_args(argv)
    if args.refresh and not args.download:
        parser.error("--refresh kräver --download")
    catalog = load_catalog()
    known_ids = {item["id"] for item in catalog["files"]}
    if args.id and set(args.id) - known_ids:
        parser.error("Okänt direktfils-ID: " + ", ".join(sorted(set(args.id) - known_ids)))
    selected = [item for item in catalog["files"]
                if (not args.group or item["group"] in args.group)
                and (not args.id or item["id"] in args.id)]
    downloader = Downloader(allow_large=args.include_large, verify=args.verify, refresh=args.refresh)
    failures = 0
    for item in selected:
        current = status(item, args.dest)
        reason = ("tillval: --include-optional" if item["optional"] and not args.include_optional
                  else "stor fil: --include-large" if item["large"] and not args.include_large else None)
        print(f"{item['id']:18} {item['title']} · {current}" + (f" · {reason}" if reason else ""), flush=True)
        try:
            if args.download and not reason:
                print("  " + downloader.download(item, args.dest, catalog["licenses"][item["license"]]), flush=True)
            elif args.verify and not reason:
                path = local_path(args.dest, item["path"])
                if not path.is_file():
                    raise ValueError("Endast en .part finns; filen är inte färdig")
                validate_file(path, item["kind"])
                metadata = read_json(path.with_name(path.name + ".minerva.json"))
                if not is_current(path, item, metadata) or digest(path) != metadata["sha256"]:
                    raise ValueError("Ingen matchande lokal SHA-256-post; kör --download för kontroll")
                print("  FORMAT OCH LOKAL SHA-256 OK", flush=True)
        except (OSError, ValueError, RuntimeError, http.client.HTTPException, zipfile.BadZipFile) as error:
            failures += 1
            print(f"  FEL: {error}\n  Källa: {item['source_url']}", file=sys.stderr, flush=True)
    if args.download or args.export_index:
        export_index(catalog, args.dest)
        print(f"Lokal katalog: {args.dest / 'index.html'}", flush=True)
    manual = catalog["manual"]
    articles = sum(item.get("group") == "1177" for item in manual)
    print(f"{articles} 1177-artiklar kan automatiseras med hamta_1177.py. "
          f"{len(manual)-articles} övriga kompletterande uppgifter kräver egna steg. "
          "Alla ingår i den lokala katalogen (--export-index).")
    print(f"Fel: {failures}. En giltig fil behöver fortfarande öppnings- och offlineprov.")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nAvbrutet. Delhämtningar finns kvar för nästa körning.", file=sys.stderr)
        sys.exit(130)
