# Ming-Ju Yang — CV

LaTeX CV migrated from [RenderCV](https://rendercv.com/) (`sb2nov`). Content source: `rendercv.yaml`.

**PDF:** [MingJu-Yang-CV.pdf](./MingJu-Yang-CV.pdf)

## Files
| File | Role |
|------|------|
| `main.tex` | Overleaf-ready LaTeX |
| `MingJu-Yang-CV.pdf` | Compiled PDF (2 pages, US Letter) |
| `rendercv.yaml` | Original RenderCV YAML (reference) |

## Overleaf sync
1. Overleaf → **New Project → Import from GitHub** → select `YMJ1123/cv`
2. Menu → **Compiler → XeLaTeX** (pdfLaTeX also works via `extarticle` 9pt)
3. Open `main.tex` and Recompile

Or: **Menu → Git** after linking the repo to pull/push updates.

## Local build
```bash
tectonic main.tex
# or: xelatex main.tex
cp main.pdf MingJu-Yang-CV.pdf
```

Last content date reflected in header: **Mar 2026**.
