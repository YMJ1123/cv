"""Build the two CVs and a standalone bilingual static site, entirely offline."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SITE = ROOT / "site"
PROFILE = ROOT / "data" / "profile.yaml"
PAGES = {"en": "index.html", "zh": "zh.html"}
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
        return "Current" if lang == "en" else "現職"
    return " – ".join(label(entry[key]) for key in ("start", "end") if key in entry)


def context(profile, lang):
    data = localize(profile, lang)
    entries = {}
    for section in ("experience", "education", "research", "teaching", "projects", "awards"):
        for entry in data[section]:
            key = entry["id"]
            if key in entries or not re.fullmatch(r"[a-z][a-z0-9-]*", key):
                raise ValueError(f"Invalid or duplicate entry id: {key}")
            entry["period"] = period(entry, lang)
            entries[key] = entry
    for pub in data["publications"]:
        pub["work"] = entries[pub["ref"]]
    data["featured"] = [entries[key] for key in data["featured"]]
    return dict(**data, current=entries[profile["current_role"]], cv=CV, pages=PAGES,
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


def print_pdf(chrome, html):
    pdf = html.with_suffix(".pdf")
    cmd = [chrome, "--headless", "--disable-gpu", "--disable-background-networking",
           f"--user-data-dir={html.parent / 'browser'}", "--no-pdf-header-footer",
           f"--print-to-pdf={pdf}", html.as_uri()]
    result = subprocess.run(cmd, capture_output=True, timeout=60)
    # Some Linux hosts disable user namespaces for Playwright's headless shell.
    # The print template is local, script-free, and blocks external assets via CSP.
    if b"No usable sandbox!" in result.stderr or b"Running as root without" in result.stderr:
        result = subprocess.run([chrome, "--no-sandbox", *cmd[1:]], capture_output=True, timeout=60)
    if result.returncode or not pdf.exists():
        raise RuntimeError(f"Chrome failed to print {html.name}: {result.stderr.decode()}")

    # Omit volatile Chromium timestamps without shifting the PDF's byte offsets.
    raw = pdf.read_bytes()
    header, sep, body = raw.partition(b"endobj")
    header = re.sub(rb"/(?:CreationDate|ModDate) \(D:[^)]*\)",
                    lambda match: b" " * len(match[0]), header)
    pdf.write_bytes(header + sep + body)
    if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
        raise ValueError(f"Incomplete PDF: {pdf.name}")
    subprocess.run(["pdfinfo", str(pdf)], stdout=subprocess.DEVNULL, check=True)
    text = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
    if not text.strip() or "\ufffd" in text:
        raise ValueError(f"Invalid text layer: {pdf.name}")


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
        for lang, filename in PAGES.items():
            data = context(profile, lang)
            html = stage / f"{CV[lang]}.html"
            html.write_text(env.get_template("cv.html").render(data, private_phone=phone),
                            encoding="utf-8")
            print_pdf(chrome, html)
            if not private:
                (stage / filename).write_text(env.get_template("site.html").render(data), encoding="utf-8")

        output.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o755)
        for lang, filename in PAGES.items():
            for suffix in ("pdf", "html"):
                name = f"{CV[lang]}.{suffix}"
                shutil.copyfile(stage / name, output / name)
            print(f"Built {output.relative_to(ROOT)}/{CV[lang]}.{{html,pdf}}")
            if private:
                continue
            (SITE / "cv").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stage / f"{CV[lang]}.pdf", SITE / "cv" / f"{CV[lang]}.pdf")
            shutil.copyfile(stage / filename, SITE / filename)
            print(f"Built site/{filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true",
                        help="Build only local application CVs in dist/private/ with a phone number.")
    build(private=parser.parse_args().private)
