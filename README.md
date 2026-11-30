# The Morning Patch

A personal daily newspaper that Claude researches, writes and publishes, and that you read and steer from a web page.

- **The page** (`index.html`) is a single-file Claude artifact. It shows each issue as a broadsheet front page with desk (section) pages. You can star a story or mark it "less like this", highlight passages, ask Claude to "dig" into a passage, keep a watchlist, play the puzzles, download the printed PDF and print single articles. You steer the newsroom from the **Editor's office**: the paper's name, who it's for, its desks with their topics and lengths, the weekdays each desk runs, the watchlist, standing notes and the puzzle settings.
- **The newsroom** (`generator.md`) is the prompt for a Claude scheduled task with no schedule. The page's **Generate** button fires it. Each run reads the Editor's office from the artifact's database, researches the news on the web, writes the issue as JSON, renders the PDFs and publishes everything back into the artifact.
- **The printing press** (`render_pdf.py`) turns an issue into a 1900s-style broadsheet PDF, using WeasyPrint. The output includes period fake ads, 1–3 pages of puzzles themed on the issue, and one "reprint" PDF per story with its cross-issue "red thread". It also builds the playable puzzle data used by the web page.

Nothing in this repository is tied to one person. The reader, the topics and the paper's name all live in the artifact's database and are set from the page.

**Setting this up for yourself, or as a Claude agent doing it for someone?** Follow **[SETUP.md](SETUP.md)**.

## Repository layout

| Path | What it is |
|---|---|
| `index.html` | The reader page: the only file the artifact serves, besides the issue files. It embeds the three sources below as `<script type="text/plain">` blocks. |
| `generator.md` | The newsroom prompt (the scheduled task's prompt). `{{SLUG}}` is replaced by the artifact's slug. |
| `render_pdf.py` | The PDF / puzzle / reprint renderer. The newsroom extracts it from `index.html` at run time, so the copy embedded in the page is the one that runs. |
| `friend.txt` | The "make your own copy" note the page offers for sharing. `{{NAME}}` is the paper's name. |
| `build.py` | Embeds `render_pdf.py`, `generator.md` and `friend.txt` into `index.html`. Run it after editing any of them. `--check` fails if the page is stale. |
| `examples/sample-edition.json` | A tiny, fully fictional issue for testing the page and the renderer. |
| `docs/ARCHITECTURE.md` | How the pieces talk to each other: capabilities, database documents, the issue format, the files in the artifact. |

## Working on it

```sh
python3 build.py --check                   # is index.html in sync with the sources?
python3 build.py                           # re-embed after editing render_pdf.py / generator.md / friend.txt

# renderer, against the sample issue
pip install weasyprint pymupdf
cp examples/sample-edition.json /tmp/ed.json
python3 render_pdf.py /tmp/ed.json --play                           # adds "play" (web puzzles) to the issue file
python3 render_pdf.py /tmp/ed.json /tmp/ed.pdf --name "The Sample Gazette" --dateline "Anytown · Example desk" --no 1
python3 render_pdf.py /tmp/ed.json --reprints /tmp/reprints --name "The Sample Gazette" --no 1

# the page, locally (no Claude features: data is kept in localStorage, Generate is hidden)
mkdir -p /tmp/site/editions && cp index.html /tmp/site/ && cp /tmp/ed.json /tmp/site/editions/2026-01-15.json
echo '{"editions":["2026-01-15"],"generated":{"2026-01-15":"2026-01-15T12:00:00Z"}}' > /tmp/site/editions/index.json
python3 -m http.server -d /tmp/site 8000   # open http://localhost:8000/
```

On first run, the renderer downloads its fonts (all under the SIL Open Font License) from `github.com/google/fonts` into `./fonts`. Use `--fonts DIR` to keep them somewhere else.

## License

Apache-2.0. See `LICENSE`.
