# Architecture

```
            ┌──────────── claude.ai artifact (one slug) ────────────┐
 reader ──▶ │ index.html   editions/index.json   editions/<ID>.json │
            │              editions/<ID>.pdf     editions/<ID>/*    │
            │ database: data/users/<uid>/{office, brief, hl-…, …}   │
            │           state/run                                   │
            └──────┬─────────────────────────────────▲──────────────┘
     Generate      │ fire_trigger (mcp capability)   │ publish_files (patch)
                   ▼                                 │
            ┌─────────── scheduled task (no schedule) ─────────────┐
            │ prompt = generator.md with {{SLUG}}                  │
            │ reads office + brief → web research → issue JSON     │
            │ → render_pdf.py (extracted from index.html) → publish│
            └──────────────────────────────────────────────────────┘
```

## Files in the artifact

| Path | Written by | Notes |
|---|---|---|
| `index.html` | you (build.py → publish) | Also republished by a run, unchanged, when its only publishing tool sends the page along. |
| `editions/index.json` | newsroom | `{"editions": [IDs, oldest→newest], "generated": {"<ID>": "<ISO UTC>"}, "archived": {"<ID>": [kept keys]}}` |
| `editions/<ID>.json` | newsroom | One issue. ID is `YYYY-MM-DD`, or `YYYY-MM-DD-2`… for extra runs on the same day. |
| `editions/<ID>.pdf` | newsroom | The broadsheet. |
| `editions/<ID>/<key>.pdf` + `.json` | newsroom | Single-article reprints. `key` is `lead` or `<deskId>-<n>`. The `.json` sidecar describes the PDF's objects (xrefs, page dicts, word boxes, subset-font glyph maps), so the page can append the reader's highlights and a "From the Reader's Desk" appendix as an incremental PDF update, client-side, with no PDF library. |
| `editions/kept/<ID>.json` | newsroom | An archived issue (older than 365 days), trimmed to the stories the reader kept. |

## The issue format

`generator.md`, step 5, is the specification. In short:

```jsonc
{
  "date": "YYYY-MM-DD", "window": "…", "paper": {"name": "…", "dateline": "…"},
  "editor": "what the reader's steering changed",
  "lead": {"kicker", "severity", "tags", "title", "body", "why", "tech", "pull", "deep", "take"?, "sources": [{"label","url"}]},
  "take": [{"text": "…", "ref": "lead" | "<deskId>:<index>"}],
  "sections": [{"id", "title", "short", "dek", "plan": {"count","length","topics"}, "items": [item…], "quiet"}],
  "notes": {"written", "plan", "steering": […], "standing", "standingResult", "left": […], "budget"?},
  "ads": [{"head","body","small","size"?: "large","lines"?: […]}],
  "notices": [{"head","body"}],
  "puzzles": [{"kind": "sudoku|hexsudoku|crossword|tetromino|riddles|jumble|charades|cryptograms|ciphers", …}],
  "play": [ … ]            // added by `render_pdf.py --play`: ready-to-play puzzle data for the page
}
```

- `severity` is `critical | high | watch | info`.
- Paragraphs are separated by `\n\n`.
- **Cross-issue links**: `[[<EDITION_ID>|<key>|visible words]]` inside any text field. The page turns them into previews and into the "story thread" (the "red thread" in the reprints) by walking these links in both directions across all issues.

## Database documents

Each document lives under `data/users/<uid>/`. These are the artifact DB's default per-user rules, so there are no custom rules.

| Doc | Shape | Purpose |
|---|---|---|
| `office` | `{v, paper: {name, dateline, reader, lang, tz}, desks: [{id, title, short, dek, brief, topics[], avoid[], count, quiet, length, status: active\|paused\|archived, days: [0-6]}], watch: [{t}], notes, cap, puzzles: {count, kinds[]}, trigger: "trig_…", updated}` | The Editor's office. The newsroom reads it. `trigger` is what the Generate button fires. `days` is empty for every day (0 = Sunday). |
| `brief` | `{interesting: [{ed,k,title,sec,tags}], less: [...]}` | Stars and "less like this", rebuilt by the page for the newsroom. |
| `bm-<ed>_<k>` / `int-<ed>_<k>` / `less-<ed>_<k>` | `{ed, k, title, sec, severity, tags, at, …}` (bookmarks also keep a `snap` copy of the story) | Bookmark, star, less-like-this, one document per story. |
| `hl-<ed>` | `{items: {<id>: {k, q, at, t, sec}}}` | Highlights in an issue. `q` is the quoted text. |
| `notes-<ed>` | `{items: {<id>: {k, q, a, at, t, sec}}}` | Digs: the passage `q` and Claude's answer `a`. |
| `read-<ed>` | per-story read progress | Read state and unread counts. |
| `meta` | small UI state | e.g. the last "what's new" seen. |

There is also one shared document, `state/run`: `{firedAt}`. It holds the time of the last Generate, which drives the button lock (12 h, or 45 min if nothing was published).

Without the `db` capability (or when opened as a plain local file), all of these live in `localStorage` under `mp-*` keys instead.

## How the page uses Claude features

All of these go through `window.claude.use(<capability>)`, and the page degrades gracefully when one is missing:

- `db`: sync (as above).
- `user`: `isOwner()` gates Generate and the Editor's office write paths.
- `sample`: "Dig" sends the highlighted passage, the story and `office.paper.reader` to Claude, and streams the answer into a note.
- `mcp`: `callTool("Claude Code Remote", "fire_trigger", {trigger_id: office.trigger, text: <optional note to the editor>})`.
- `downloads`: saving issue PDFs and personalised reprints.

## The renderer (`render_pdf.py`)

- `EDITION.json OUT.pdf --name --dateline --no N [--fonts DIR]`: the broadsheet, via WeasyPrint. Every desk starts on a new page, the gaps are filled with the issue's fake ads and notices, and the puzzle pages come last.
- `EDITION.json --play`: writes `play` into the issue file. Pure Python, no dependencies.
- `EDITION.json --reprints DIR …`: one PDF per story, plus its sidecar. It reads every `editions/*.json` (and `editions/kept/`) found beside the issue file, to build the full story thread. It needs `pymupdf` for the sidecar.
- The puzzle grids, tilings and ciphers are generated here, and the issue only supplies the words. Sudoku has a unique solution. The crossword uses a free-form layout search. The tetromino tiler searches column-major with a node limit. If a puzzle can't be built, the renderer prints `puzzle skipped: <kind> <reason>` and the newsroom fixes the content once.
