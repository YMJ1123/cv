"""Build the two CVs and a standalone bilingual static site, entirely offline."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit

import pikepdf
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SITE = ROOT / "site"
PROFILE = ROOT / "data" / "profile.yaml"
PAGES = {"en": "index.html", "zh": "zh.html"}
STUDIES = {"en": "kmerformer.html", "zh": "kmerformer-zh.html"}
CV = {lang: f"MingJu-Yang-CV-{lang.upper()}" for lang in PAGES}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def localize(value, lang):
    """Resolve translated leaves, leaving shared names, dates and links intact."""
    if isinstance(value, list):
        return [localize(item, lang) for item in value]
    if isinstance(value, dict):
        if value.keys() & PAGES.keys():
            if value.keys() != PAGES.keys():
                raise ValueError(f"Expected exactly en and zh in {value!r}")
            return localize(value[lang], lang)
        return {key: localize(item, lang) for key, item in value.items()}
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected non-empty profile text, got {value!r}")
    return value


def period(entry, lang):
    def label(date):
        if date == "present":
            return "Present" if lang == "en" else "至今"
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", date):
            raise ValueError(f"Expected YYYY-MM, got {date!r}")
        year, month = date.split("-")
        return f"{MONTHS[int(month)-1]} {year}" if lang == "en" else f"{year}.{month}"

    if "date" in entry:
        return label(entry["date"])
    if entry.get("end") == "present" and "start" not in entry:
        return "Current role" if lang == "en" else "現職"
    return " – ".join(label(entry[key]) for key in ("start", "end") if key in entry)


def context(profile, lang):
    data = localize(profile, lang)
    entries = {}
    web = data["website"]
    sections = ("experience", "education", "research", "teaching", "projects", "awards")
    groups = [data[section] for section in sections] + [web["more_projects"]]
    for group in groups:
        for entry in group:
            key = entry["id"]
            if key in entries or not re.fullmatch(r"[a-z][a-z0-9-]*", key):
                raise ValueError(f"Invalid or duplicate entry id: {key}")
            entry["period"] = period(entry, lang)
            entries[key] = entry
    web["catalog"] = [entries[key] for key in web["project_index"]]
    for demo in web["demos"]:
        demo["work"] = entries[demo["ref"]]
    for pub in data["publications"]:
        pub["work"] = entries[pub["ref"]]
    data["featured"] = [entries[key] for key in data["featured"]]
    study = next(pub for pub in data["publications"] if pub["ref"] == web["case_study"]["ref"])
    return dict(**data, current=entries[profile["current_role"]], cv=CV, study=study,
                home=PAGES[lang], research_page=STUDIES[lang],
                names=profile["person"]["name"],
                lang=lang, locale="en" if lang == "en" else "zh-Hant",
                tr=lambda en, zh: en if lang == "en" else zh)


def find_chrome():
    if os.getenv("CHROME"):
        return os.environ["CHROME"]
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome", "chrome-headless-shell"):
        if binary := shutil.which(name):
            return binary
    cache = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH", Path.home() / ".cache/ms-playwright"))
    for pattern in ("chromium_headless_shell-*/*/chrome-headless-shell", "chromium-*/*/chrome"):
        if binaries := sorted(cache.glob(pattern)):
            return str(binaries[-1])
    raise FileNotFoundError("Set CHROME to the path of a Chromium or Chrome executable.")


def render(chrome, html, output, *options):
    cmd = [chrome, "--headless", "--disable-gpu", "--disable-background-networking",
           f"--user-data-dir={html.parent / 'browser'}", *options, html.as_uri()]
    result = subprocess.run(cmd, capture_output=True, timeout=60)
    # Some Linux hosts disable user namespaces for Playwright's headless shell.
    # Rendered templates are local, script-free and use CSP to block network access.
    if b"No usable sandbox!" in result.stderr or b"Running as root without" in result.stderr:
        result = subprocess.run([chrome, "--no-sandbox", *cmd[1:]], capture_output=True, timeout=60)
    if result.returncode or not output.is_file():
        raise RuntimeError(f"Chrome failed to render {html.name}: {result.stderr.decode()}")


def print_pdf(chrome, html):
    pdf = html.with_suffix(".pdf")
    render(chrome, html, pdf, "--no-pdf-header-footer", f"--print-to-pdf={pdf}")

    def contents():
        return (subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True),
                subprocess.check_output(["pdfinfo", "-url", str(pdf)], text=True))

    text, links = contents()
    if not text.strip() or "\ufffd" in text:
        raise ValueError(f"Invalid text layer: {pdf.name}")
    # Pack Chromium's many small CJK font objects without changing the glyphs.
    with pikepdf.open(pdf, allow_overwriting_input=True) as doc:
        for key in ("/CreationDate", "/ModDate"):
            if key in doc.docinfo:
                del doc.docinfo[key]
        doc.save(pdf, deterministic_id=True, recompress_flate=True,
                 object_stream_mode=pikepdf.ObjectStreamMode.generate)
    if contents() != (text, links):
        raise ValueError(f"Compression changed PDF text or links: {pdf.name}")


def page_urls(base, pages):
    return {key: urljoin(base, "" if path == "index.html" else path)
            for key, path in pages.items()}


def page_context(data, is_study):
    pages = STUDIES if is_study else PAGES
    lang, web = data["lang"], data["website"]
    person, role, names = data["person"], data["current"], data["names"]
    base = web["base_url"]
    if not base.startswith("https://") or not base.endswith("/"):
        raise ValueError("website.base_url must be an absolute HTTPS directory URL")
    urls = page_urls(base, pages)
    image = f"assets/{'kmerformer' if is_study else 'portfolio'}-{lang}.png"
    author = {
        "@type": "Person", "@id": base + "#person", "name": person["name"],
        "alternateName": [person["short_name"], names["zh" if lang == "en" else "en"]],
        "jobTitle": role["title"], "worksFor": {"@type": "Organization", "name": role["organization"]},
        "image": base + web["portrait"], "url": page_urls(base, PAGES)[lang],
        "sameAs": [data["contact"][key]["url"] for key in ("github", "linkedin")],
    }
    if is_study:
        work = data["study"]["work"]
        title = f"{work['title']} · {web['case_study']['topic']} · {person['name']}"
        description = web["case_study"]["description"]
        entity = {"@type": "CreativeWork", "name": work["title"], "description": work["subtitle"],
                  "creator": author}
    else:
        title = f"{person['name']} ({person['short_name']}) · {role['title']} · {role['organization']}"
        description = web["description"]
        entity = author
    schema = {
        "@context": "https://schema.org", "@type": "WebPage" if is_study else "ProfilePage",
        "name": title, "url": urls[lang], "inLanguage": data["locale"],
        "description": description, "mainEntity": entity, "image": base + image,
    }
    return dict(**data, pages=pages, urls=urls, is_study=is_study, title=title,
                page_url=urls[lang], og_type="website" if is_study else "profile",
                description=description, share=image, schema=schema)


def build_skyline(assets):
    assets.mkdir(parents=True)
    original = SITE / "assets/taipei.webp"
    sources = []
    with Image.open(original) as image:
        for width in (480, 840, 1200):
            target = assets / f"taipei-{width}.webp"
            height = round(image.height * width / image.width)
            image.resize((width, height), Image.Resampling.LANCZOS).save(target, quality=90, method=6)
            sources.append(f"assets/{target.name} {width}w")
        sources.append(f"assets/{original.name} {image.width}w")
    return ", ".join(sources)


def build_pages(chrome, env, stage, data, skyline):
    lang = data["lang"]
    site = stage / "site"
    for is_study, template in ((False, "site.html"), (True, "kmerformer.html")):
        page = page_context(data, is_study)
        target = site / page["pages"][lang]
        target.write_text(env.get_template(template).render(page, skyline=skyline), encoding="utf-8")
        if not is_study and lang == "en":
            # Pages can serve this file at arbitrary depths below the project root.
            root_path = urlsplit(data["website"]["base_url"]).path
            (site / "404.html").write_text(env.get_template("404.html").render(
                page, root_path=root_path), encoding="utf-8")
        preview = stage / "share.html"
        preview.write_text(env.get_template("share.html").render(
            page, assets=(SITE / "assets").as_uri()), encoding="utf-8")
        image = site / page["share"]
        render(chrome, preview, image, "--hide-scrollbars", "--window-size=1200,630",
               "--force-device-scale-factor=1", f"--screenshot={image}")
        # The illustrations and text use a limited palette. Keep PNG support
        # and the full card dimensions while reducing the transfer size.
        with Image.open(image) as card:
            palette = card.convert("RGB").quantize(colors=256)
        palette.save(image, optimize=True)


def build_site_files(chrome, env, stage, base):
    site = stage / "site"
    preview = stage / "touch-icon.html"
    preview.write_text(env.get_template("touch-icon.html").render(
        mark=(SITE / "assets/mark.svg").as_uri()), encoding="utf-8")
    icon = site / "assets/apple-touch-icon.png"
    render(chrome, preview, icon, "--hide-scrollbars", "--window-size=180,180",
           "--force-device-scale-factor=1", f"--screenshot={icon}")

    (site / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8")
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for pages in (PAGES, STUDIES):
        for url in page_urls(base, pages).values():
            ET.SubElement(ET.SubElement(root, "url"), "loc").text = url
    ET.indent(root)
    ET.ElementTree(root).write(site / "sitemap.xml", encoding="utf-8", xml_declaration=True)


def build(private=False):
    profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    if set(profile["contact"]) != {"email", "linkedin", "github"}:
        raise ValueError("Only email, LinkedIn and GitHub belong in the public profile.")
    phone = None
    output = DIST
    if private:
        phone = (ROOT / ".private/phone.txt").read_text(encoding="utf-8").strip()
        if not phone:
            raise ValueError("A private CV requires a phone number in .private/phone.txt")
        output = DIST / "private"
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
                      keep_trailing_newline=True)
    chrome = find_chrome()
    # Only replace generated files once both language builds have succeeded.
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        if not private:
            skyline = build_skyline(stage / "site/assets")
        for lang in PAGES:
            data = context(profile, lang)
            html = stage / f"{CV[lang]}.html"
            html.write_text(env.get_template("cv.html").render(data, private_phone=phone),
                            encoding="utf-8")
            print_pdf(chrome, html)
            if not private:
                build_pages(chrome, env, stage, data, skyline)
                (stage / "site/cv").mkdir(exist_ok=True)
                shutil.copyfile(html.with_suffix(".pdf"), stage / "site/cv" / f"{CV[lang]}.pdf")
        if not private:
            build_site_files(chrome, env, stage, profile["website"]["base_url"])

        output.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o755)
        for lang in PAGES:
            for suffix in ("pdf", "html"):
                name = f"{CV[lang]}.{suffix}"
                shutil.copyfile(stage / name, output / name)
            print(f"Built {output.relative_to(ROOT)}/{CV[lang]}.{{html,pdf}}")
        if not private:
            shutil.copytree(stage / "site", SITE, dirs_exist_ok=True)
            print("Built bilingual portfolio, research pages, social cards and sitemap.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true",
                        help="Build only local application CVs in dist/private/ with a phone number.")
    build(private=parser.parse_args().private)
