# Ming-Ju Yang · 楊明儒

[English portfolio](https://ymj1123.github.io/cv/) · [繁中作品集](https://ymj1123.github.io/cv/zh.html) · [English CV (PDF)](https://ymj1123.github.io/cv/cv/MingJu-Yang-CV-EN.pdf) · [中文履歷 (PDF)](https://ymj1123.github.io/cv/cv/MingJu-Yang-CV-ZH.pdf)

[The profile](data/profile.yaml) supplies both résumés and both portfolio pages. The build runs offline once the tools are installed.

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

The test validates the profile and legacy YAML, checks the build exit code and verifies the build leaves the legacy files unchanged. It checks PDF text and links with Poppler, rejects phone numbers or call links in public output, checks HTML structure, verifies internal links and download bytes, and runs `node --check` on the site JavaScript.

## Public and private copies

The public CVs list email, LinkedIn and GitHub. Keep the contact fields in `data/profile.yaml` limited to those three. For a local application copy, store a phone number on one line in `.private/phone.txt` and run

```sh
python3 scripts/build.py --private
```

This writes only to `dist/private/` and leaves the public CVs and site unchanged. Git ignores both private directories. Preview and deploy only `site/`.

## First-time setup

Use Python 3.10 or later with PyYAML and Jinja2. This machine already has them. In a fresh Python environment, run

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

Chromium prints the same self-contained HTML that opens in a browser, using US Letter paper. On Linux hosts that report no usable Chromium sandbox, the builder retries with `--no-sandbox` for the trusted local CV template. Its content security policy disables scripts and external resources. Use the same browser and fonts for identical pagination. The tested setup uses Python 3.12, Chromium 156, Liberation Sans and Noto Sans CJK TC.

## Editing and publishing

[Publish portfolio](.github/workflows/pages.yml) runs on pushes to `main`. It rebuilds and tests both languages, then publishes only `site/` to GitHub Pages. A failed build or test stops the deployment. To publish again without a commit, run the workflow on `main` from the [Actions tab](https://github.com/YMJ1123/cv/actions/workflows/pages.yml).

| Path | Purpose |
| --- | --- |
| [data/profile.yaml](data/profile.yaml) | Edit names, dates, roles, publications, links, projects, skills and awards here. |
| [templates/cv.html](templates/cv.html) and [cv.css](templates/cv.css) | Single-column CV and print styles. Teaching starts on a new page. |
| [templates/site.html](templates/site.html) and [icons.html](templates/icons.html) | Shared portfolio structure, interface labels and inline icons. |
| [site/assets/](site/assets/) | Hand-maintained CSS, JavaScript, mark and local illustrations. See the [illustration prompts](docs/illustrations.md). |
| [dist/](dist/) | Generated `MingJu-Yang-CV-EN` and `MingJu-Yang-CV-ZH` files in HTML and PDF. |
| [site/](site/) | Generated `index.html`, `zh.html` and matching PDFs under `cv/`, alongside the assets. Deploy this directory as the site root. |

- Use `en` and `zh` for translated text. Share a plain string for identical text such as a product name or URL. Quote values containing YAML punctuation or use block mappings for longer passages.
- Use unique entry IDs. `current_role` selects the role in the header, `featured` sets the card order and each publication's `ref` points to its research entry. Each featured item needs a category, summary and matching `site/assets/<id>.webp` illustration.
- Use `YYYY-MM` dates or `present` for an open end. The profile retains the source dates for MISSMI, the master's program and ongoing projects. No ASRock start date or TechBio term was supplied. The KmerFormer manuscript is listed as submitted. Comments marked `[TODO]` identify missing metrics and stay out of public output.
- Run the smoke test after editing. Review the print layout and commit the refreshed public pages and PDFs along with source changes. The deployment workflow rebuilds them on the runner.

## Original RenderCV and LaTeX versions

[rendercv.yaml](rendercv.yaml) and [main.tex](main.tex) were the migration sources for the shared profile. Their contact sections and the [legacy PDF](MingJu-Yang-CV.pdf) use the same three public contact methods. The bilingual build is independent of these historical versions.

For the original LaTeX workflow, import the repository into Overleaf, select XeLaTeX and compile `main.tex`. Locally, `xelatex main.tex` or `tectonic main.tex` produces `main.pdf`. Keep that output separate from the bilingual builds.
