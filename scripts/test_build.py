"""Offline smoke tests. Run with python3 scripts/test_build.py."""
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import yaml

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DIST = ROOT / "dist"
LANGUAGES = {"en": ("index.html", "en"), "zh": ("zh.html", "zh-Hant")}


def check_public(text, path):
    # The contact email itself contains digits. Check for separate phone numbers
    # and hidden call links without embedding a private number in the tests.
    text = re.sub(r"[\w.+-]+@[\w.-]+", "", text)
    phone = r"(?<!\d)(?:\+?886[ .-]?|0)9(?:[ .-]?\d){8}(?!\d)"
    assert not re.search(r"tel:|" + phone, text, re.I), f"Phone contact exposed in {path}"


def check_html(path, locale):
    source = path.read_text(encoding="utf-8")
    check_public(source, path)
    assert source.startswith("<!doctype html>"), path
    # Templates close void elements and quote all attributes. A strict XML
    # parse catches mismatched tags that a permissive HTML parser would repair.
    doc = ET.fromstring(source.removeprefix("<!doctype html>"))
    assert doc.tag == "html" and doc.get("lang") == locale, path
    assert doc.findtext("head/title") and doc.find("body/main") is not None, path
    assert len(doc.findall(".//h1")) == 1, path
    ids = [node.get("id") for node in doc.iter() if "id" in node.attrib]
    assert len(ids) == len(set(ids)), f"Duplicate id in {path}"
    for node in doc.iter():
        for key in ("data-dialog", "aria-controls", "aria-labelledby"):
            if key in node.attrib:
                assert node.get(key) in ids, f"Missing target in {node.attrib}"
        for key in ("src", "href"):
            if key not in node.attrib:
                continue
            url = urlsplit(node.get(key))
            if url.scheme:
                assert url.scheme in {"https", "mailto"}, url
            elif url.path:
                target = path.parent / url.path
                assert target.is_file() and target.stat().st_size, target
            else:
                assert url.fragment in ids, f"Broken anchor in {node.attrib}"
    return doc


def check_pdf(path, phrases, contacts):
    raw = path.read_bytes()
    assert len(raw) > 1024 and raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF"), path
    info = subprocess.check_output(["pdfinfo", str(path)], text=True)
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M)[1])
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    urls = subprocess.check_output(["pdfinfo", "-url", str(path)], text=True)
    check_public(text + "\n" + urls + info, path)
    assert contacts <= set(urls.split()), f"Missing contact link in {path}"
    contents = text.rstrip("\f").split("\f")
    assert pages == len(contents) and all(len(page.strip()) > 100 for page in contents), path
    assert "\ufffd" not in text, path
    for phrase in phrases:
        assert "".join(phrase.split()) in "".join(text.split()), f"{path} missing {phrase}"
    print(f"Verified {path.name} ({pages} pages, {len(raw):,} bytes)")


def test_build():
    profile = yaml.safe_load((ROOT / "data/profile.yaml").read_text(encoding="utf-8"))
    for key in ("experience", "education", "publications", "projects", "skills", "awards", "contact"):
        assert profile[key], key
    originals = {file: (ROOT / file).read_bytes() for file in ("rendercv.yaml", "main.tex")}
    assert yaml.safe_load(originals["rendercv.yaml"])["cv"]["name"]
    for file, data in originals.items():
        check_public(data.decode("utf-8"), file)
    contact = profile["contact"]
    contacts = {"mailto:" + contact["email"], contact["github"]["url"], contact["linkedin"]["url"]}
    check_pdf(ROOT / "MingJu-Yang-CV.pdf", [contact["email"]], contacts)
    subprocess.run([sys.executable, str(ROOT / "scripts/build.py")], cwd=ROOT, check=True)
    for file, data in originals.items():
        assert (ROOT / file).read_bytes() == data, f"Unexpected change to {file}"

    downloads = {f"MingJu-Yang-CV-{lang.upper()}.pdf" for lang in LANGUAGES}
    scripts = set()
    for lang, (filename, locale) in LANGUAGES.items():
        stem = f"MingJu-Yang-CV-{lang.upper()}"
        cv = check_html(DIST / f"{stem}.html", locale)
        site = check_html(SITE / filename, locale)
        phrases = [profile["person"]["name"][lang], profile["contact"]["email"],
                   "ASRock", "KmerFormer", "Nucleotide Transformer v2", "1,535",
                   profile["publications"][0]["venue"], profile["publications"][0]["type"][lang]]
        for doc in (cv, site):
            text = "".join(doc.itertext())
            for phrase in phrases:
                assert phrase in text, f"Missing {phrase} in {locale} HTML"
        assert {a.get("href") for a in cv.findall(".//header//a")} == contacts
        check_pdf(DIST / f"{stem}.pdf", phrases, contacts)
        assert set(profile["featured"]) <= {n.get("data-dialog") for n in site.iter("button")}
        assert set(p[0] for p in LANGUAGES.values()) <= {a.get("href") for a in site.iter("a")}
        links = [SITE / a.get("href") for a in site.findall(".//a[@download]")]
        assert {link.name for link in links} == downloads, filename
        for link in links:
            assert link.read_bytes() == (DIST / link.name).read_bytes(), link
        for tag in site.iter("script"):
            assert tag.get("src") and not tag.text, "Keep JavaScript in external files"
            scripts.add(SITE / tag.get("src"))
    assert scripts, "No site script found"
    for script in scripts:
        subprocess.run(["node", "--check", str(script)], check=True)
    print("Passed YAML, build, PDF, HTML, download and JavaScript checks.")


if __name__ == "__main__":
    test_build()
