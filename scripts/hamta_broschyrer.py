"""Hämta myndighetens originalbroschyrer till Minervas lokala bibliotek."""

import html
from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime
import os
import re
import ssl
import sys
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.request import Request, urlopen


FOLDER = Path(__file__).resolve().parents[1] / "data" / "beredskap"
BASE = "https://www.mcf.se/sv/publikationer/"
SOURCES = [
    ("om-krisen-eller-kriget-kommer-sv.pdf",
     "https://rib.msb.se/filer/pdf/31582.pdf"),
    ("om-krisen-eller-kriget-kommer-latt-sv.pdf",
     BASE + "om-krisen-eller-kriget-kommer-pa-latt-svenska/"),
    ("in-case-of-crisis-or-war-en.pdf",
     BASE + "om-krisen-eller-kriget-kommer-pa-engelska/"),
    ("beredskap-for-foretag-sv.pdf",
     BASE + "beredskap-for-foretag--om-krisen-eller-kriget-kommer/"),
]
HOSTS = {"rib.msb.se", "rib.mcf.se", "www.mcf.se", "www.msb.se"}


def tls_context():
    context = ssl.create_default_context()
    # Python från python.org kan sakna sin separata CA-bunt på macOS.
    # Använd då systemets CA-bunt, men respektera uttryckliga SSL-inställningar.
    if (sys.platform == "darwin"
            and context.cert_store_stats()["x509_ca"] == 0
            and not os.environ.get("SSL_CERT_FILE")
            and not os.environ.get("SSL_CERT_DIR")):
        system_ca = Path("/etc/ssl/cert.pem")
        if system_ca.is_file():
            context.load_verify_locations(cafile=str(system_ca))
    return context


def fetch(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=60, context=tls_context()) as response:
        return response.read(), response.geturl()


def pdf_links(page, source):
    """Läs både vanliga länkar och PDF-adresser i data-attribut."""
    candidates = set()

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for name, value in attrs:
                if value and urlparse(value).path.lower().endswith(".pdf"):
                    candidates.add(value)

    page = html.unescape(page).replace(r"\/", "/")
    Links().feed(page)
    candidates.update(re.findall(
        r'''(?:https?://|/)[^\s"'<>\\]+\.pdf(?:\?[^\s"'<>\\]*)?''',
        page, re.IGNORECASE,
    ))
    links = {urldefrag(urljoin(source, link))[0] for link in candidates}
    return sorted(link for link in links
                  if urlparse(link).scheme == "https"
                  and urlparse(link).hostname in HOSTS)


def download(filename, source):
    data, url = fetch(source)
    if not data.startswith(b"%PDF-"):
        links = pdf_links(data.decode("utf-8"), url)
        if len(links) != 1:
            found = ", ".join(links) or "inga"
            raise ValueError(f"Kunde inte välja PDF från {source}. Träffar: {found}")
        data, url = fetch(links[0])

    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-4096:]:
        raise ValueError(f"Svaret är inte en fullständigt hämtad PDF: {url}")

    target = FOLDER / filename
    temporary = target.with_suffix(".pdf.part")
    temporary.write_bytes(data)
    temporary.replace(target)
    with (FOLDER / "kallor.txt").open("a", encoding="utf-8") as log:
        log.write(
            f"{filename}\nKälla: {source}\nPDF: {url}\n"
            f"Hämtad: {datetime.now().astimezone().isoformat()}\n"
            f"Storlek: {len(data)} byte\n\n"
        )
    print(f"Sparad: {target} ({len(data):,} byte)", flush=True)


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    errors = 0
    for filename, source in SOURCES:
        print(f"Hämtar {filename} ...", flush=True)
        try:
            download(filename, source)
        except Exception as error:
            errors += 1
            print(f"FEL: {error}", file=sys.stderr, flush=True)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
