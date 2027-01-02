"""Spara de 50 utvalda offentliga 1177-artiklarna som kontrollerade offline-PDF:er."""

import argparse
import asyncio
from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import urlparse

from hamta_p1 import (ROOT, digest, export_index, load_catalog, local_path,
                      print_bundle_complete, read_json, write_json)


DOM = (Path(__file__).parent / "print_1177.js").read_text(encoding="utf-8")
VERSION = 1
PRINT_CSS = """
@page { size: A4; margin: 15mm; }
@media print {
  html, body { min-width: 0 !important; -webkit-print-color-adjust: exact; }
  .main-wrapper, #async-pagetypes, main, .article-main-content,
  [data-minerva-article], [data-minerva-article] .row,
  [data-minerva-article] .columns {
    box-sizing: border-box !important;
    width: 100% !important; max-width: 100% !important; min-width: 0 !important;
    margin-left: 0 !important; margin-right: 0 !important;
    left: auto !important; right: auto !important; float: none !important;
  }
  [data-minerva-article] .columns { padding-left: 0 !important; padding-right: 0 !important; }
  [data-minerva-article] .c-share, [data-minerva-article] .anchor-nav,
  [data-minerva-article] .c-articleheader__language-toggles { display: none !important; }
  [data-minerva-article] { max-width: 100% !important; min-width: 0 !important; }
  [data-minerva-article] p, [data-minerva-article] li,
  [data-minerva-article] a, [data-minerva-article] span,
  [data-minerva-article] figcaption, [data-minerva-article] .c-articlefooter__content {
    white-space: normal !important; overflow-wrap: anywhere !important;
    word-break: normal !important; text-overflow: clip !important;
    overflow: visible !important; max-width: 100% !important;
  }
  [data-minerva-article] .c-articlefooter__content { break-inside: avoid; }
  [data-minerva-article] img { max-width: 100% !important; height: auto !important; }
  [data-minerva-article] img, [data-minerva-article] .c-image {
    filter: none !important; transition: none !important; animation: none !important;
  }
  [data-minerva-article] .c-image {
    position: static !important; display: block !important;
    height: auto !important; padding: 0 !important; overflow: visible !important;
  }
  [data-minerva-article] .c-image img {
    position: static !important; display: block !important;
    transform: none !important; width: auto !important; height: auto !important;
    max-height: 220mm !important;
  }
  [data-minerva-article] .c-imageblock {
    float: none !important; clear: both !important; display: block !important;
    width: 100% !important; margin: 1em 0 !important;
  }
  [data-minerva-article] .c-chapter, [data-minerva-article] .c-chapter-container,
  [data-minerva-article] .c-chapter-container-collection {
    break-inside: auto !important; page-break-inside: auto !important;
  }
  [data-minerva-article] figure { break-inside: avoid; }
  [data-minerva-article] h1, [data-minerva-article] h2,
  [data-minerva-article] h3 { break-after: avoid; }
  [data-minerva-article] p, [data-minerva-article] li { orphans: 3; widows: 3; }
  [data-minerva-source] { font-size: 9pt; border-top: 1px solid #888; margin-top: 1em; }
}
"""

CLEAN_PRINT_CSS = """
@page { size: A4; margin: 15mm; }
body { margin: 0; font: 11pt/1.45 Arial, sans-serif; color: #111; overflow-wrap: anywhere; }
* { box-sizing: border-box; }
h1 { font-size: 23pt; } h2 { font-size: 17pt; } h3 { font-size: 14pt; }
h1,h2,h3,h4 { break-after: avoid; }
p,li { orphans: 3; widows: 3; }
figure { margin: 1em 0; break-inside: avoid; }
img { display: block; width: auto; height: auto; max-width: 100%; max-height: 220mm; }
figcaption { font-size: 10pt; margin-top: .5em; }
a { color: #164a77; } table { width: 100%; border-collapse: collapse; }
td,th { padding: .3em; border: 1px solid #bbb; }
[data-minerva-source] { font-size: 9pt; border-top: 1px solid #888; margin-top: 1em; }
"""


class AccessBlocked(RuntimeError):
    pass


class MissingRasterImages(ValueError):
    pass


def canonical_article_path(url):
    parts = urlparse(url).path.strip("/").casefold().split("/")
    for category in ("olyckor--skador", "sjukdomar--besvar"):
        if category in parts:
            return tuple(parts[parts.index(category):])
    return tuple(parts)


def check_document_url(source, resolved):
    if (urlparse(resolved).scheme != "https" or urlparse(resolved).hostname != "www.1177.se"
            or canonical_article_path(source) != canonical_article_path(resolved)):
        raise ValueError("Oväntad omdirigering till annan artikel eller webbplats; kontrollera katalogens källänk")


def normalise(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def article_items(catalog):
    items = [item for item in catalog["manual"] if item["group"] == "1177"]
    if len(items) != 50 or len({i["id"] for i in items}) != 50:
        raise ValueError("Katalogen ska innehålla exakt 50 unika 1177-artiklar")
    for item in items:
        if (len(item["urls"]) != 1 or urlparse(item["urls"][0]).hostname != "www.1177.se"
                or not item["path"].endswith(".pdf")):
            raise ValueError(f"Ogiltig 1177-post: {item['id']}")
    return items


def check_snapshot(item, snapshot):
    language = snapshot.get("language", "").casefold().replace("_", "-")
    if language.split("-")[0] != "sv":
        raise ValueError(f"Artikeln är inte på svenska (sidans språk: {language or 'saknas'})")
    if snapshot.get("article_layout") is not True:
        raise ValueError("Sidan är inte en 1177-artikel; kontrollera att källänken inte går till en översikt")
    if snapshot["closed_sections"]:
        raise ValueError("Alla artikelavsnitt kunde inte fällas ut")
    title = normalise(snapshot["title"])
    expected = normalise(item["title"])
    words = {normalise(w) for w in re.findall(r"\w+", item["title"]) if len(w) >= 4}
    if not title or (expected not in title and title not in expected and not any(w in title for w in words)):
        raise ValueError(f"Oväntad artikelrubrik: {snapshot['title']}")
    body = normalise(snapshot["text"])
    if len(body) < 400 or not snapshot["blocks"]:
        raise ValueError("Artikeln är för kort eller tom; kontrollera blockering eller fellänk")
    if any(not img["loaded"] for img in snapshot["images"]):
        raise ValueError("Alla artikelbilder har inte laddats")
    if any(img.get("blurred") or img.get("low_resolution_placeholder") for img in snapshot["images"]):
        raise ValueError("En artikelbild har oskärpefilter eller är en lågupplöst förhandsbild")
    if any(img.get("visible_width", 1) <= 0 or img.get("visible_height", 1) <= 0
           for img in snapshot["images"]):
        raise ValueError("En laddad artikelbild saknar synlig yta i layouten")


def important_blocks(snapshot):
    # Korta rubriker kan vara viktiga; längre stycken/listor kontrolleras ordagrant.
    return {normalise(block["text"]): block["text"] for block in snapshot["blocks"]
            if block["tag"].startswith("h") or len(normalise(block["text"])) >= 25}


def check_text(snapshot, printed_text):
    printed = normalise(printed_text)
    if normalise(snapshot["title"]) not in printed:
        raise ValueError("Huvudrubriken saknas i utskriften")
    blocks = important_blocks(snapshot)
    missing = [original for key, original in blocks.items() if key not in printed]
    if missing:
        examples = "; ".join(repr(text[:160]) for text in missing[:3])
        raise ValueError(f"{len(missing)} textavsnitt saknas i utskriften, t.ex. {examples}")
    return {"checked_blocks": len(blocks), "missing_blocks": 0, "coverage": 1.0}


def poppler_tools():
    required = ("pdfinfo", "pdftotext", "pdfimages", "pdftoppm")
    missing = [name for name in required if not shutil.which(name)]
    if missing:
        raise RuntimeError("Poppler saknas: " + ", ".join(missing)
                           + ". På Mac: brew install poppler")


def command(args):
    result = subprocess.run(args, capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError(f"PDF-kontroll misslyckades ({args[0]}): "
                         + result.stderr.decode(errors="replace")[:500])
    return result.stdout.decode("utf-8", errors="replace")


def validate_pdf(path, snapshot, preview=None):
    raw_header = path.open("rb")
    with raw_header as stream:
        if not stream.read(8).startswith(b"%PDF-"):
            raise ValueError("Utskriften är inte PDF")
    info = command(["pdfinfo", str(path)])
    match = re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)
    if not match or int(match[1]) < 1:
        raise ValueError("PDF saknar sidor")
    text = command(["pdftotext", "-layout", str(path), "-"])
    text_check = check_text(snapshot, text)
    image_list = command(["pdfimages", "-list", str(path)])
    raster_count = sum(bool(re.match(r"\s*\d+\s+\d+\s+image\s", line))
                       for line in image_list.splitlines())
    expected_rasters = {img["url"] for img in snapshot["images"] if not img["vector"]}
    if raster_count < len(expected_rasters):
        raise MissingRasterImages(f"PDF innehåller för få rasterbilder: {raster_count} av minst {len(expected_rasters)}")
    with tempfile.TemporaryDirectory(prefix="minerva-1177-render-") as temp:
        prefix = Path(temp) / "sida"
        command(["pdftoppm", "-scale-to", "640", "-png", str(path), str(prefix)])
        pages = sorted(Path(temp).glob("sida-*.png"))
        if len(pages) != int(match[1]):
            raise ValueError("Alla PDF-sidor kunde inte renderas")
        if preview is not None:
            preview.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pages[0], preview)
    return {"pages": int(match[1]), "pdf_raster_images": raster_count,
            "source_raster_images": len(expected_rasters),
            "text_characters": len(text), "rendered_pages": int(match[1]), **text_check}


def metadata_path(path):
    return path.with_name(path.name + ".minerva.json")


def complete(item, path):
    return print_bundle_complete(item, path)


def has_article_images(path):
    source = read_json(path.with_suffix(".source.json"))
    return bool(source.get("images") or source.get("screen_images")
                or source.get("inline_vectors") or source.get("backgrounds"))


def export_phone_image_copies(catalog, destination):
    """Samla godkända nya bildversioner med läsbara namn, utan gamla PDF:er."""
    folder = local_path(destination, "vard/1177/nya-bildversioner")
    folder.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in article_items(catalog):
        source = local_path(destination, item["path"])
        if not complete(item, source):
            continue
        meta = read_json(metadata_path(source))
        if meta.get("image_quality_version") != 1 or not has_article_images(source):
            continue
        title = unicodedata.normalize("NFKD", meta["title"]).encode("ascii", "ignore").decode()
        name = item["id"] + "-" + re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-") + ".pdf"
        target = local_path(folder, name)
        if not target.is_file() or digest(target) != meta["sha256"]:
            temporary = target.with_suffix(".pdf.part")
            shutil.copyfile(source, temporary)
            if digest(temporary) != meta["sha256"]:
                raise ValueError(f"PDF ändrades under kopiering: {source}")
            temporary.replace(target)
        count += 1
    return folder, count


async def snapshot(page):
    return await page.evaluate(DOM, {"operation": "snapshot"})


async def ready_images(page, timeout=15000):
    for _ in range(max(1, timeout // 250)):
        state = await snapshot(page)
        if all(img["loaded"] for img in state["images"]):
            return state
        await page.wait_for_timeout(250)
    raise ValueError("Tidsgräns för laddning av artikelbilder")


async def check_backgrounds(page, state):
    if state.get("backgrounds"):
        ok = await page.evaluate("""async urls => (await Promise.all(urls.map(url =>
          new Promise(resolve => {
            const image = new Image();
            const timer = setTimeout(() => resolve(false), 15000);
            image.onload = () => { clearTimeout(timer); resolve(image.naturalWidth > 0); };
            image.onerror = () => { clearTimeout(timer); resolve(false); };
            image.src = url;
          })))).every(Boolean)""", state["backgrounds"])
        if not ok:
            raise ValueError("En bakgrundsbild i artikeln kunde inte laddas")


async def print_clean_copy(context, item, markup, source, timestamp, path, screen, timeout, preview):
    """Prova samma artikel i en separat sidvy utan webbplatsens layout eller JavaScript."""
    if not markup or not isinstance(markup, str):
        raise ValueError("Originalartikelns HTML saknas för reservlayouten")
    page = await context.new_page()
    page.set_default_timeout(timeout)
    try:
        html = (f'<!doctype html><html lang="sv"><head><meta charset="utf-8">'
                f'<base href="{escape(source, quote=True)}"><title>{escape(item["title"])}</title>'
                f'<style>{CLEAN_PRINT_CSS}</style></head><body><main>{markup}</main></body></html>')
        await page.set_content(html, wait_until="load", timeout=timeout)
        await page.emulate_media(media="print")
        clean = await ready_images(page)
        check_snapshot(item, clean)
        check_text(screen, clean["text"])
        if not {img["id"] for img in screen["images"]}.issubset({img["id"] for img in clean["images"]}):
            raise ValueError("Reservlayouten saknar en originalbild")
        await page.evaluate(DOM, {"operation": "stamp", "source": source, "timestamp": timestamp})
        await page.pdf(path=str(path), format="A4", print_background=True,
                       prefer_css_page_size=True, display_header_footer=False,
                       margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
        result = validate_pdf(path, screen, preview=preview)
        return {**result, "print_layout": "clean-fallback"}
    finally:
        await page.close()


async def print_article(context, item, destination, catalog, timeout):
    page = await context.new_page()
    page.set_default_timeout(timeout)
    path = local_path(destination, item["path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part.pdf")
    try:
        response = await page.goto(item["urls"][0], wait_until="domcontentloaded", timeout=timeout)
        if response is not None and response.status in (401, 403, 429):
            raise AccessBlocked(f"Åtkomst/rate limit: HTTP {response.status}. Körningen stoppas.")
        if response is None or response.status >= 400:
            raise ValueError(f"Webbplatsen svarade med HTTP {response.status if response else 'okänt'}")
        check_document_url(item["urls"][0], page.url)
        body = (await page.locator("body").inner_text()).casefold()
        if any(term in body for term in ("verify you are human", "bekräfta att du är människa",
                                         "checking your browser", "access denied")):
            raise AccessBlocked("Webbplatsen blockerade automatisk åtkomst; körningen stoppas")
        await page.wait_for_selector("main h1, [role=main] h1, article h1", timeout=timeout)
        for _ in range(8):
            result = await page.evaluate(DOM, {"operation": "expand"})
            if not result["clicked"]:
                break
            await page.wait_for_timeout(200)
        await page.evaluate(DOM, {"operation": "prepare"})
        # Scrollning utlöser även webbplatsens eventuella lazy loading.
        position = 0
        for _ in range(100):
            height = await page.evaluate("document.documentElement.scrollHeight")
            await page.evaluate("y => window.scrollTo(0,y)", position)
            await page.wait_for_timeout(100)
            if position >= height:
                break
            position += 800
        else:
            raise ValueError("Artikeln fortsatte växa; fullständigt innehåll kunde inte fastställas")
        await page.evaluate("window.scrollTo(0,0)")
        await page.evaluate("() => Promise.race([document.fonts.ready, new Promise((_, reject) => "
                            "setTimeout(() => reject(new Error('Typsnitt hann inte laddas')), 15000))])")
        original_images = await page.evaluate(DOM, {"operation": "original-images"})
        screen = await ready_images(page)
        screen["original_image_preparation"] = original_images
        check_snapshot(item, screen)
        await check_backgrounds(page, screen)
        await page.add_style_tag(content=PRINT_CSS)
        await page.emulate_media(media="print")
        printed = await ready_images(page)
        check_snapshot(item, printed)
        check_text(screen, printed["text"])
        await check_backgrounds(page, printed)
        screen_ids = {img["id"] for img in screen["images"]}
        if not screen_ids.issubset({img["id"] for img in printed["images"]}):
            raise ValueError("Utskriftslayouten döljer någon artikelbild")
        if printed["inline_vectors"] < screen["inline_vectors"]:
            raise ValueError("Utskriftslayouten döljer en vektorillustration")
        if not set(screen.get("backgrounds", [])).issubset(printed.get("backgrounds", [])):
            raise ValueError("Utskriftslayouten döljer en bakgrundsbild")
        # Responsiva bilder får byta upplösning i printläge, men samma DOM-bilder
        # ska finnas kvar. Kontrollera PDF:ens rasterbilder mot printversionen.
        screen["screen_images"] = screen["images"]
        screen["images"] = printed["images"]
        timestamp = datetime.now().astimezone().isoformat()
        await page.evaluate(DOM, {"operation": "stamp", "source": page.url, "timestamp": timestamp})
        # Reservlayouten stöder vanliga <img>, även externa SVG-filer. Inline-SVG
        # och CSS-bakgrunder får inte försvinna vid en förenklad sidvy.
        clean_markup = None
        if not screen["inline_vectors"] and not screen.get("backgrounds"):
            clean_markup = await page.evaluate(DOM, {"operation": "export-print"})
        await page.pdf(path=str(temporary), format="A4", print_background=True,
                       prefer_css_page_size=True, display_header_footer=False,
                       margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
        preview = path.parent / "forhandsvisningar" / (item["id"] + ".png")
        try:
            validation = {**validate_pdf(temporary, screen, preview=preview), "print_layout": "1177"}
        except MissingRasterImages as error:
            diagnostic = {"error": str(error), "screen": screen, "print": printed}
            diagnostic_path = path.with_suffix(".diagnostic.json")
            write_json(diagnostic_path, diagnostic)
            if clean_markup is None:
                raise ValueError(f"{error}. Reservlayouten kan inte användas med inline-SVG eller bakgrundsbilder") from error
            print("  Provar reservlayout med samma originaltext och originalbilder.", flush=True)
            try:
                validation = await print_clean_copy(context, item, clean_markup, page.url,
                                                    timestamp, temporary, screen, timeout, preview)
                validation["fallback_reason"] = str(error)
                diagnostic["fallback"] = validation
            except Exception as fallback_error:
                diagnostic["fallback_error"] = str(fallback_error)
                raise
            finally:
                write_json(diagnostic_path, diagnostic)
        source_text = path.with_suffix(".txt")
        source_snapshot = path.with_suffix(".source.json")
        # Publicera först efter teknisk kontroll; gamla färdiga PDF:er lämnas vid fel.
        temporary.replace(path)
        source_text.write_text(screen["text"], encoding="utf-8")
        write_json(source_snapshot, screen)
        write_json(metadata_path(path), {
            "id": item["id"], "title": screen["title"], "url": item["urls"][0],
            "resolved_url": page.url, "publisher": "1177", "language": "sv",
            "downloaded_at": timestamp, "size": path.stat().st_size,
            "mtime_ns": path.stat().st_mtime_ns, "sha256": digest(path),
            "source_snapshot_sha256": digest(source_snapshot),
            "source_text_sha256": digest(source_text),
            "license": catalog["licenses"][item["license"]],
            "automation": "1177-browser-print", "automation_version": VERSION,
            "image_quality_version": 1,
            "validation": validation, "embedded_objects_not_saved": screen["embedded_objects"],
            "review": "Tekniskt kontrollerad. Visuell granskning och telefonprov återstår.",
        })
        return validation
    finally:
        await page.close()


async def run_downloads(items, args, catalog):
    try:
        from playwright.async_api import async_playwright
    except ImportError as error:
        raise RuntimeError("Playwright saknas. Installera requirements-print.txt i en virtuell miljö; "
                           "se docs/1177.md.") from error
    results = []
    async with async_playwright() as playwright:
        options = {"headless": True, "chromium_sandbox": True}
        if args.channel == "chrome":
            options["channel"] = "chrome"
        try:
            browser = await playwright.chromium.launch(**options)
        except Exception as error:
            raise RuntimeError("Kunde inte starta webbläsaren. Kontrollera Chrome/Chromium "
                               "och läs docs/1177.md. " + str(error)[:500]) from error
        context = await browser.new_context(locale="sv-SE", viewport={"width": 1360, "height": 1000})

        async def route_request(route):
            request = route.request
            # PDF:erna ska innehålla text/bilder, inte hämta eller spela filmer/ljud.
            if (request.resource_type == "media"
                    or (request.resource_type == "document" and request.frame.parent_frame is not None)):
                await route.abort()
            else:
                await route.continue_()

        await context.route("**/*", route_request)
        consecutive_failures = 0
        try:
            for number, item in enumerate(items, 1):
                path = local_path(args.dest, item["path"])
                print(f"[{number}/{len(items)}] {item['id']} {item['title']}", flush=True)
                if (complete(item, path) and not args.refresh
                        and not (args.refresh_images and has_article_images(path))):
                    print("  REDAN UTSKRIVEN OCH KONTROLLERAD", flush=True)
                    results.append({"id": item["id"], "status": "cached"})
                    continue
                if shutil.disk_usage(args.dest).free < 2 * 1024**3:
                    raise ValueError("Mindre än 2 GiB ledigt; välj en annan --dest")
                try:
                    checked = await print_article(context, item, args.dest, catalog, args.timeout)
                    print(f"  SPARAD: {checked['pages']} sidor, {checked['checked_blocks']} textavsnitt, "
                          f"{checked['source_raster_images']} källbilder", flush=True)
                    results.append({"id": item["id"], "status": "checked", **checked})
                    consecutive_failures = 0
                except Exception as error:
                    print(f"  FEL: {error}", file=sys.stderr, flush=True)
                    results.append({"id": item["id"], "status": "failed", "error": str(error)})
                    consecutive_failures += 1
                    if isinstance(error, AccessBlocked) or consecutive_failures >= 3:
                        print("Stoppar före återstående artiklar. Se felrapporten och prova ett litet urval.",
                              file=sys.stderr, flush=True)
                        results.extend({"id": remaining["id"], "status": "not-attempted"}
                                       for remaining in items[number:])
                        break
                await asyncio.sleep(2)
        finally:
            await context.close()
            await browser.close()
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download", action="store_true", help="Skriv ut artiklar med text och bilder")
    mode.add_argument("--verify", action="store_true", help="Kontrollera befintliga PDF:er utan nätet")
    parser.add_argument("--dest", type=Path, default=ROOT / "data")
    parser.add_argument("--id", action="append", help="Begränsa till ett eller flera r24–r73")
    parser.add_argument("--limit", type=int, help="Prova de första N artiklarna")
    refresh = parser.add_mutually_exclusive_group()
    refresh.add_argument("--refresh", action="store_true", help="Skriv ut på nytt, bevara gammal fil tills kontroll klar")
    refresh.add_argument("--refresh-images", action="store_true", help="Skriv om färdiga artiklar med bilder; behåll textartiklar")
    parser.add_argument("--channel", choices=["chrome", "chromium"], default="chrome")
    parser.add_argument("--timeout", type=int, default=45000, help="Tidsgräns per sidladdning i millisekunder")
    args = parser.parse_args(argv)
    if args.refresh and not args.download:
        parser.error("--refresh kräver --download")
    if args.refresh_images and not args.download:
        parser.error("--refresh-images kräver --download")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit måste vara minst 1")
    catalog = load_catalog()
    items = article_items(catalog)
    if args.id and set(args.id) - {i["id"] for i in items}:
        parser.error("Okänt artikel-ID")
    items = [i for i in items if not args.id or i["id"] in args.id]
    if args.limit:
        items = items[:args.limit]
    if not args.download and not args.verify:
        for item in items:
            path = local_path(args.dest, item["path"])
            print(item["id"], item["title"], "·", "tekniskt kontrollerad" if complete(item, path) else "återstår")
        print("Ingen hämtning gjord. Använd --download; se docs/1177.md för installation.")
        return 0
    poppler_tools()
    results = []
    if args.download:
        args.dest.mkdir(parents=True, exist_ok=True)
        results = asyncio.run(run_downloads(items, args, catalog))
    else:
        for item in items:
            path = local_path(args.dest, item["path"])
            try:
                if not complete(item, path):
                    raise ValueError("Utskrift saknas, har ändrats eller har ofullständigt kontrollunderlag")
                source = path.with_suffix(".source.json")
                checked = validate_pdf(path, read_json(source))
                print(item["id"], "OK", flush=True)
                results.append({"id": item["id"], "status": "checked", **checked})
            except (OSError, ValueError, RuntimeError) as error:
                print(item["id"], "FEL:", error, file=sys.stderr, flush=True)
                results.append({"id": item["id"], "status": "failed", "error": str(error)})
    failed = sum(row["status"] == "failed" for row in results)
    not_attempted = sum(row["status"] == "not-attempted" for row in results)
    checked_count = sum(row["status"] in ("checked", "cached") for row in results)
    folder = args.dest / "vard" / "1177"
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "rapport.json", {"checked_at": datetime.now().astimezone().isoformat(),
               "selected": len(items), "failed": failed, "not_attempted": not_attempted,
               "checked": checked_count, "results": results})
    export_index(catalog, args.dest)
    if args.download:
        phone_folder, phone_count = export_phone_image_copies(catalog, args.dest)
        print(f"Nya bildversioner för telefonen: {phone_folder} ({phone_count} PDF:er)")
    print(f"{checked_count}/{len(items)} tekniskt kontrollerade. "
          f"Fel: {failed}. Ej körda: {not_attempted}.")
    print("Rapport:", folder / "rapport.json")
    return 1 if failed or not_attempted else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nAvbrutet. Färdiga kontrollerade artiklar hoppas över nästa gång.", file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"FEL: {error}", file=sys.stderr)
        sys.exit(1)
