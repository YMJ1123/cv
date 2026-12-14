# Ming-Ju Yang · 楊明儒

[English portfolio](https://ymj1123.github.io/cv/) · [繁中作品集](https://ymj1123.github.io/cv/zh.html) · [English CV (PDF)](https://ymj1123.github.io/cv/cv/MingJu-Yang-CV-EN.pdf) · [中文履歷 (PDF)](https://ymj1123.github.io/cv/cv/MingJu-Yang-CV-ZH.pdf)

[The profile](data/profile.yaml) supplies both résumés and the portfolio and research pages in both languages. The build runs offline once the tools are installed.

## Build, preview and test

From the repository root, build everything with one command.

```sh
python3 scripts/build.py
```

Preview the standalone site at [localhost:8000](http://127.0.0.1:8000/) or [localhost:8000/zh.html](http://127.0.0.1:8000/zh.html).

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

Use Ctrl+C to stop the server. To rebuild and run the smoke test, use

```sh
python3 scripts/test_build.py
```

The test validates the profile and legacy YAML, checks the build exit code and verifies the build leaves the legacy files unchanged. It checks PDF text and links with Poppler, rejects phone numbers or call links in public output, checks HTML structure, verifies internal links, download bytes, canonical URLs, language alternates, JSON-LD, sitemap entries and 1200 × 630 social cards, and runs `node --check` on the site JavaScript.

## Public and private copies

The public CVs list email, LinkedIn and GitHub. Keep the contact fields in `data/profile.yaml` limited to those three. For a local application copy, store a phone number on one line in `.private/phone.txt` and run

```sh
python3 scripts/build.py --private
```

This writes only to `dist/private/` and leaves the public CVs and site unchanged. Git ignores both private directories. Preview and deploy only `site/`.

## First-time setup

Use Python 3.10 or later. The build uses PyYAML and Jinja2 for the pages, Pillow for responsive WebP files and indexed PNGs, and pikepdf for lossless PDF compression. In a fresh Python environment, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
```

The build also needs a recent Chrome or Chromium, Poppler (`pdfinfo`, `pdftotext`) and fonts with Traditional Chinese coverage. The test needs Node.js. On Debian or Ubuntu the relevant packages include `poppler-utils`, `fonts-noto-cjk`, `fonts-liberation` and `nodejs`.

The builder searches the system path and the Linux Playwright browser cache. If your browser is elsewhere, set `CHROME` to the executable path.

```sh
export CHROME=/absolute/path/to/chromium
python3 scripts/build.py
```

Chromium prints the same self-contained HTML that opens in a browser, using US Letter paper. The builder packs small PDF objects into compressed streams and verifies that Poppler extracts identical text and link destinations before and after compression. On Linux hosts that report no usable Chromium sandbox, the builder retries with `--no-sandbox` for the trusted local templates. These disable scripts and network access through a content security policy. Use the same browser and fonts for identical pagination. The tested setup uses Python 3.12, Chromium 160, Liberation Sans and Noto Sans CJK TC.

## Editing and publishing

[Publish portfolio](.github/workflows/pages.yml) runs on pushes to `main`. It rebuilds and tests both languages, then publishes only `site/` to GitHub Pages. A failed build or test stops the deployment. To publish again without a commit, run the workflow on `main` from the [Actions tab](https://github.com/YMJ1123/cv/actions/workflows/pages.yml).

| Path | Purpose |
| --- | --- |
| [data/profile.yaml](data/profile.yaml) | Edit names, dates, roles, publications, links, projects, skills and awards here. |
| [templates/cv.html](templates/cv.html) and [cv.css](templates/cv.css) | Single-column CV and print styles. Teaching starts on a new page. |
| [templates/base.html](templates/base.html), [metadata.html](templates/metadata.html) and [icons.html](templates/icons.html) | Navigation, social metadata, footer and inline icons. |
| [templates/site.html](templates/site.html) and [demos.html](templates/demos.html) | Homepage, portrait, demos and project list. |
| [templates/kmerformer.html](templates/kmerformer.html) and [share.html](templates/share.html) | Research page and social card layouts. |
| [site/assets/](site/assets/) | CSS, JavaScript, portrait, mark and illustrations. The build generates the four PNG social cards and smaller WebPs from the original `taipei.webp`. See the [illustration prompts](docs/illustrations.md). |
| [dist/](dist/) | Generated `MingJu-Yang-CV-EN` and `MingJu-Yang-CV-ZH` files in HTML and PDF. |
| [site/](site/) | Generated homepages, research pages, bilingual `404.html`, `robots.txt`, `sitemap.xml` and matching PDFs under `cv/`, alongside the assets. Deploy this directory as the site root. |

- Use `en` and `zh` for translated text. Share a plain string for identical text such as a product name or URL. Quote values containing YAML punctuation or use block mappings for longer passages.
- Use unique entry IDs. `current_role` selects the role in the header, `featured` sets the card order and each publication's `ref` points to its research entry. Each featured item needs a category, summary and matching `site/assets/<id>.webp` illustration.
- Use `YYYY-MM` dates or `present` for an open end. The profile retains the source dates for MISSMI, the master's program and ongoing projects. No ASRock start date or TechBio term was supplied. The KmerFormer manuscript is listed as submitted. Comments marked `[TODO]` identify missing metrics and stay out of public output.
- Run the smoke test after editing. Review the print layout and commit the refreshed public pages and PDFs along with source changes. The deployment workflow rebuilds them on the runner.

## Website content and sharing

- [About](https://ymj1123.github.io/cv/#about) uses `website.about` and `website.portrait`. The headshot is an optimized WebP. PDF résumés stay text-only.
- [KmerFormer](https://ymj1123.github.io/cv/kmerformer.html) and [研究介紹](https://ymj1123.github.io/cv/kmerformer-zh.html) use `website.case_study`. The `ref` selects a publication and its research entry. The pooling diagram uses illustrative weights. When the manuscript status changes, edit `publications` and check the lab’s public citation.
- [Demos](https://ymj1123.github.io/cv/#demos) reference CV projects by ID. Direct links use `#fireflies`, `#wishlist` or `#agents`. The first two run locally in [demos.js](site/assets/demos.js). The presentation opens YouTube on demand. New interactive demos need a corresponding panel in the template and a handler in the script.
- [More projects](https://ymj1123.github.io/cv/#projects) uses `website.project_index` for display order. Reference existing CV project IDs or add site-only entries to `website.more_projects`. Entries after the first four appear under the archive.
- The [skills](https://ymj1123.github.io/cv/#skills) and [awards](https://ymj1123.github.io/cv/#awards) sections share the CV’s `skills` and `awards` lists. The build creates a 180 × 180 touch icon from `mark.svg`.
- For a domain or path change, update `website.base_url` to the public HTTPS directory including its trailing slash. The build derives the canonical URLs, language alternates, structured data, preview images, 404 links, robots sitemap reference and [sitemap](https://ymj1123.github.io/cv/sitemap.xml) from this setting. The project-level robots file is available under that directory. Site-wide crawler rules belong at the host root.

## Original RenderCV and LaTeX versions

[rendercv.yaml](rendercv.yaml) and [main.tex](main.tex) were the migration sources for the shared profile. Their contact sections and the [legacy PDF](MingJu-Yang-CV.pdf) use the same three public contact methods. The bilingual build is independent of these historical versions.

For the original LaTeX workflow, import the repository into Overleaf, select XeLaTeX and compile `main.tex`. Locally, `xelatex main.tex` or `tectonic main.tex` produces `main.pdf`. Keep that output separate from the bilingual builds.
