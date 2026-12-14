"""Offline smoke tests. Run with python3 scripts/test_build.py."""
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DIST = ROOT / "dist"
RESEARCH = {"en": "kmerformer.html", "zh": "kmerformer-zh.html"}
LANGUAGES = {"en": ("index.html", "en"), "zh": ("zh.html", "zh-Hant")}


def check_public(text, path):
    private = r"\[TODO\]|\.private/|dist/private/|\b(telephone|homeAddress|streetAddress)\b"
    assert not re.search(private, text, re.I), path
    # The contact email itself contains digits. Check for separate phone numbers
    # and hidden call links without embedding a private number in the tests.
    text = re.sub(r"[\w.+-]+@[\w.-]+", "", text)
    phone = r"(?<!\d)(?:\+?886[ .-]?|0)9(?:[ .-]?\d){8}(?!\d)"
    assert not re.search(r"tel:|" + phone, text, re.I), f"Phone contact exposed in {path}"


def check_html(path, locale, root_path=None):
    source = path.read_text(encoding="utf-8")
    check_public(source, path)
    assert source.startswith("<!doctype html>"), path
    # Templates close void elements and quote all attributes. A strict XML
    # parse catches mismatched tags that a permissive HTML parser would repair.
    doc = ET.fromstring(source.removeprefix("<!doctype html>"))
    assert doc.tag == "html" and doc.get("lang") == locale, path
    assert doc.findtext("head/title") and len(doc.findall("body/main")) == 1, path
    assert len(doc.findall(".//h1")) == 1, path
    level = 0
    for heading in (e for e in doc.iter() if re.fullmatch(r"h[1-6]", e.tag)):
        assert int(heading.tag[1]) <= level + 1, f"Skipped heading level in {path}"
        level = int(heading.tag[1])
    assert all("alt" in img.attrib for img in doc.iter("img")), path
    ids = [node.get("id") for node in doc.iter() if "id" in node.attrib]
    assert len(ids) == len(set(ids)), f"Duplicate id in {path}"
    for node in doc.iter():
        for key in ("data-dialog", "commandfor", "aria-controls", "aria-labelledby", "for"):
            if key in node.attrib:
                assert node.get(key) in ids, f"Missing target in {node.attrib}"
        for key in ("src", "href"):
            if key not in node.attrib:
                continue
            url = urlsplit(node.get(key))
            if url.scheme:
                assert url.scheme in {"https", "mailto"}, url
            elif url.path:
                if url.path.startswith("/"):
                    assert root_path and url.path.startswith(root_path), url
                    target = SITE / url.path.removeprefix(root_path)
                else:
                    target = path.parent / url.path
                assert target.is_file() and target.stat().st_size, target
                if url.fragment:
                    assert f'id="{url.fragment}"' in target.read_text(encoding="utf-8"), url
            else:
                assert url.fragment in ids, f"Broken anchor in {node.attrib}"
    return doc


def check_profile_sections(doc, profile, lang):
    def localized(value):
        return value[lang] if isinstance(value, dict) else value

    skills = doc.find(".//section[@id='skills']")
    assert [(s.findtext("dt"), s.findtext("dd")) for s in skills.findall("dl/div")] == [
        (localized(s["label"]), localized(s["details"])) for s in profile["skills"]]
    awards = doc.findall(".//section[@id='awards']//article")
    assert len(awards) == len(profile["awards"])
    for article, award in zip(awards, profile["awards"]):
        assert article.findtext("h3") == localized(award["title"])
        assert localized(award["summary"]) in "".join(article.itertext())
        assert article.findtext("p[@class='period']")


def check_skyline(doc):
    hero = doc.find(".//img[@src='assets/taipei.webp']")
    assert hero.get("fetchpriority") == "high" and hero.get("sizes")
    widths = []
    for candidate in hero.get("srcset").split(","):
        name, descriptor = candidate.split()
        with Image.open(SITE / name) as image:
            assert image.format == "WEBP" and descriptor == f"{image.width}w"
            assert abs(image.height - image.width * int(hero.get("height")) / int(hero.get("width"))) < 1
            widths.append(image.width)
    assert widths == sorted(set(widths)) and widths[0] <= 580 and widths[-1] == int(hero.get("width"))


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


def check_sharing(doc, locale, page_url, base):
    head = doc.find("head")
    colors = {m.get("media"): m.get("content") for m in head.findall("meta[@name='theme-color']")}
    assert colors == {"(prefers-color-scheme: light)": "#fcfbf7", "(prefers-color-scheme: dark)": "#0c1929"}
    assert head.find("link[@rel='apple-touch-icon']").get("href").endswith("assets/apple-touch-icon.png")
    meta = {m.get("property") or m.get("name"): m.get("content") for m in head.iter("meta")}
    assert meta["og:site_name"] and meta["og:url"] == page_url
    assert meta["og:locale"] == ("en_US" if locale == "en" else "zh_TW")
    assert meta["og:locale:alternate"] == ("zh_TW" if locale == "en" else "en_US")
    assert meta["og:title"] == head.findtext("title") == meta["twitter:title"]
    assert meta["description"] == meta["og:description"] == meta["twitter:description"]
    assert meta["twitter:card"] == "summary_large_image"
    assert meta["og:image:alt"] and meta["twitter:image:alt"] == meta["og:image:alt"]
    assert (meta["og:image:width"], meta["og:image:height"]) == ("1200", "630")
    assert meta["og:image:type"] == "image/png"
    image = meta["og:image"]
    assert image.startswith(base + "assets/") and image == meta["twitter:image"]
    png = (SITE / image.removeprefix(base)).read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", png[16:24]) == (1200, 630)
    return meta


def check_metadata(doc, locale, canonical, urls, base, kind):
    head = doc.find("head")
    assert head.find("link[@rel='canonical']").get("href") == canonical
    alternates = {a.get("hreflang"): a.get("href") for a in head.findall("link[@rel='alternate']")}
    assert alternates == {**urls, "x-default": urls["en"]}
    meta = check_sharing(doc, locale, canonical, base)
    assert meta["og:type"] == ("profile" if kind == "ProfilePage" else "website")
    schema = json.loads(head.findtext("script[@type='application/ld+json']"))
    assert schema["@type"] == kind and schema["inLanguage"] == locale
    assert schema["url"] == canonical and schema["image"] == meta["og:image"]
    person = schema["mainEntity"] if kind == "ProfilePage" else schema["mainEntity"]["creator"]
    assert person["@type"] == "Person"
    assert meta["author"] in [person["name"], *person["alternateName"]]
    assert "telephone" not in person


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
    assert set(SITE.rglob("*.pdf")) == {SITE / "cv" / name for name in downloads}
    web = profile["website"]
    base = web["base_url"]
    home_urls = {"en": base, "zh-Hant": base + LANGUAGES["zh"][0]}
    case_urls = {LANGUAGES[key][1]: base + filename for key, filename in RESEARCH.items()}
    sitemap = ET.parse(SITE / "sitemap.xml")
    assert {loc.text for loc in sitemap.iterfind(".//{*}loc")} == set(home_urls.values()) | set(case_urls.values())
    robots = (SITE / "robots.txt").read_text(encoding="utf-8").splitlines()
    assert [line for line in robots if line] == ["User-agent: *", "Allow: /", f"Sitemap: {base}sitemap.xml"]
    missing = check_html(SITE / "404.html", "en", urlsplit(base).path)
    assert check_sharing(missing, "en", base + "404.html", base)["robots"] == "noindex"
    assert {a.get("hreflang"): a.get("href") for a in missing.iter("a")} == home_urls
    with Image.open(SITE / "assets/apple-touch-icon.png") as icon:
        assert icon.format == "PNG" and icon.size == (180, 180)
        assert icon.getcolors(maxcolors=1) is None, "Blank touch icon"
    scripts = set()
    for lang, (filename, locale) in LANGUAGES.items():
        stem = f"MingJu-Yang-CV-{lang.upper()}"
        cv = check_html(DIST / f"{stem}.html", locale)
        site = check_html(SITE / filename, locale)
        phrases = [profile["person"]["name"][lang], profile["contact"]["email"],
                   "ASRock", "KmerFormer", "Nucleotide Transformer v2", "1,535",
                   profile["publications"][0]["venue"], profile["publications"][0]["type"][lang]]
        for entry in profile["skills"] + profile["awards"]:
            label = entry.get("label") or entry["title"]
            phrases.append(label[lang] if isinstance(label, dict) else label)
        for doc in (cv, site):
            text = "".join(doc.itertext())
            for phrase in phrases:
                assert phrase in text, f"Missing {phrase} in {locale} HTML"
        assert {a.get("href") for a in cv.findall(".//header//a")} == contacts
        check_pdf(DIST / f"{stem}.pdf", phrases, contacts)
        case = check_html(SITE / RESEARCH[lang], locale)
        check_profile_sections(site, profile, lang)
        check_skyline(site)
        check_metadata(site, locale, home_urls[locale], home_urls, base, "ProfilePage")
        check_metadata(case, locale, case_urls[locale], case_urls, base, "WebPage")
        assert site.find(".//img[@src='" + web["portrait"] + "']") is not None
        assert len(site.findall(".//div[@class='catalog']/article")) == len(web["project_index"])
        assert len(site.findall(".//article[@class='demo']")) == len(web["demos"])
        assert set(profile["featured"]) - {web["case_study"]["ref"]} <= {
            n.get("data-dialog") for n in site.iter("button")}
        assert RESEARCH[lang] in {a.get("href") for a in site.iter("a")}
        assert {*RESEARCH.values(), web["case_study"]["source"]} <= {a.get("href") for a in case.iter("a")}
        for phrase in ("KmerFormer", "1,535", profile["publications"][0]["type"][lang]):
            assert phrase in "".join(case.itertext())
        assert set(p[0] for p in LANGUAGES.values()) <= {a.get("href") for a in site.iter("a")}
        links = [SITE / a.get("href") for a in site.findall(".//a[@download]")]
        assert {link.name for link in links} == downloads, filename
        for link in links:
            assert link.read_bytes() == (DIST / link.name).read_bytes(), link
        for doc in (site, case):
            assert {a.get("href") for a in doc.findall(".//footer//a")} == contacts | {"#top"}
            assert doc.find("body/header//nav") is not None
            for tag in doc.iter("script"):
                if tag.get("type") == "application/ld+json":
                    check_public(json.dumps(json.loads(tag.text), ensure_ascii=False), filename)
                else:
                    assert tag.get("src") and not tag.text, "Keep JavaScript in external files"
                    scripts.add(SITE / tag.get("src"))
    assert scripts, "No site script found"
    for path in SITE.rglob("*"):
        assert not path.is_symlink() and path.name not in {".private", "private"}, path
        if path.is_file() and path.suffix in {".js", ".svg", ".css", ".xml", ".txt"}:
            check_public(path.read_text(encoding="utf-8"), path)
    for script in scripts:
        subprocess.run(["node", "--check", str(script)], check=True)
    print("Passed YAML, build, PDF, HTML, SEO, social card, download and JavaScript checks.")


if __name__ == "__main__":
    test_build()
