# S100-Mini Project Manual: sources

The PDF is published as a GitHub release for each issue: [Issue 0](https://github.com/lukeore/s100-mini/releases/download/manual-issue-0/S100-Mini_Project_Manual.pdf). It is built by CI and not committed.
This folder holds its sources:

| Path | Contents |
|---|---|
| `manual.json` | Title, issue, date, header and footer, PDF metadata |
| `src/` | The pages, one file per chapter, built in file-name order |
| `img/` | Renders, photos, schematic SVGs and `calib.json`, made by `tools/manual/build_images.py` |
| `kit/` | The [manual kit](https://github.com/lukeore/manual-kit), a git submodule: style, fonts and build scripts |
| `CLAUDE.md` | Style rules (from the kit) and notes for this manual |

## Build

```powershell
git submodule update --init                       # once, if the kit/ folder is empty
python -m pip install -r doc\manual\kit\requirements.txt
& "C:\Program Files\KiCad\10.0\bin\python.exe" tools\manual\build_images.py   # only if the boards changed
python doc\manual\kit\build_manual.py
python doc\manual\kit\preview.py --pages 1-5      # optional: PNGs in doc\manual\.cache\preview\
```

The build exits with an error if any page overflows. CI (`.github/workflows/manual.yml`) runs the same build with
Chrome on every pull request. A `manual-issue-N` tag also attaches the PDF to a GitHub release.

## Releasing an issue

The revision history page (`src/12-revisions.html`) lists the steps: add a row, set `issue` and `date` in
`manual.json`, rebuild, and commit. Then point the PDF links in this file and the main README at the new issue, and
push a `manual-issue-N` tag. CI builds the PDF and publishes the release. A local build writes the PDF here too, but
`.gitignore` keeps it out of git.

## Style changes

Make style changes in the kit repo, not here. Then update the submodule and rebuild. See `kit/README.md`.
