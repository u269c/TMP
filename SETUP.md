# Setting up your own Morning Patch

This guide is written so a **Claude agent** can follow it end to end for a user in claude.ai, and so a person can follow along. Each step names the exact tool to call. A setup takes a few minutes. Each issue then takes one run of a scheduled task, usually 20–60 minutes.

## What you need

- A claude.ai account with **artifacts** (the `mcp__claude-artifacts__*` tools: `publish_files`, `declare_capabilities`, `db_whoami`, `db_get`, `db_str_replace`, `list_files`) and **scheduled tasks** (the `mcp__claude-code-remote__*` tools: `create_trigger`, `fire_trigger`, `list_triggers`). If they're deferred, load them with `ToolSearch` first.
- A copy of this repository in the workspace (`git clone https://github.com/u269c/TMP`).
- Nothing else. The newsroom installs its own Python packages (WeasyPrint, PyMuPDF) on each run.

## Step 1: Build the page

```sh
python3 build.py --check || python3 build.py
```

`index.html` must contain the current `render_pdf.py`, `generator.md` and `friend.txt`. Each newsroom run extracts the renderer from the published page, so a stale page means stale PDFs.

## Step 2: Publish the artifact

Create the starting issue index:

```sh
mkdir -p editions && echo '{"editions":[],"generated":{}}' > editions/index.json
```

Call `mcp__claude-artifacts__publish_files` **without** a slug (this creates a new artifact, private to the user):

- `title`: the paper's name, e.g. "The Morning Patch" (the user can rename it later)
- `icon`: `"Press"`
- `files`: `[{"as": "index.html", "path": "<abs path>/index.html"}, {"as": "editions/index.json", "path": "<abs path>/editions/index.json"}]`

Keep the returned **slug** (a UUID) and **url**.

## Step 3: Declare the capabilities

Call `mcp__claude-artifacts__declare_capabilities` on that slug with exactly:

```json
{
  "db": {},
  "user": {"scopes": ["profile"]},
  "sample": {},
  "mcp": {"servers": [{"server": "Claude Code Remote", "tools": ["fire_trigger"]}]},
  "downloads": {}
}
```

Here is what each one is for:

| Capability | Used for |
|---|---|
| `db` | The Editor's office, stars, highlights, digs and read state, synced across devices. Default rules (no custom rules needed): each user's documents live under `data/users/<their uid>/`. |
| `user` | Knowing who is reading, and whether they own the page. Only the owner sees the Generate button. |
| `sample` | "Dig": asks Claude about a highlighted passage, right from the page. |
| `mcp` → `fire_trigger` | The **Generate** button fires the newsroom scheduled task. |
| `downloads` | Saving PDFs (issues and single-article reprints). |

If a capability is refused, the page still works without it. Data falls back to localStorage, and the button or feature that needed it is hidden. Tell the user which feature is missing.

## Step 4: Set up the Editor's office (the user)

Ask the user to open the artifact link. Then: the **desk icon** in the top bar, then the **hat** (Editor's office). There they:

1. Name the paper and give its dateline (e.g. "Anytown · Security desk").
2. Write **who it's for**. This is the most important field: the newsroom writes for exactly this person.
3. Pick the language and time zone.
4. Add **desks**. For each one: a title and short name, a brief in their own words, topics, things to avoid, how many stories, the length (`brief` / `short` / `normal` / `opinionated`), whether it can stay quiet, and which weekdays it runs.
5. Optionally fill in the watchlist terms, standing notes to the editor, a story cap, and the puzzle count and kinds.

This saves `data/users/<uid>/office` in the database. **The newsroom refuses to run until this document exists**, so do this before the first Generate.

> An agent can't fill the office in for the user, because the page writes it as the user. If the user would rather tell you their desks in chat, gather them, and once they've saved the office once (even with just a name), update it with `db_get` / `db_write` on `data/users/<uid>/office`, keeping the shape described in `docs/ARCHITECTURE.md`. Get `<uid>` from `db_whoami` (it returns the owner's id).

## Step 5: Create the newsroom (scheduled task)

1. Take `generator.md` and replace every `{{SLUG}}` with the slug from step 2.
2. Call `mcp__claude-code-remote__create_trigger`:
   - `name`: `"<paper name> — Generate button (no schedule)"`
   - `prompt`: the text from 1
   - **no** `cron_expression` and **no** `run_once_at`. A task with neither never fires on its own: only the button (via `fire_trigger`) starts it. If the tool insists on a time, use `run_once_at` about ten years out.
   - `initiation`: `"human_request"`
   - leave `requires_local_device` unset (it runs in the cloud)
3. Keep the returned **trigger id** (`trig_…`). Tell the user which approval setting it got (`derived_state.permission_mode`). Runs with `auto` go ahead unattended. Otherwise, tell the user they can switch the task to "Automatically approve" in its settings, or every run will stop at its first approval.

This task **is** the Generate button. If it gets deleted, the button fails until you create a new one and do step 6 again.

Alternative: the Editor's office has a **Newsroom setup** row with a "copy setup prompt" button. Pasting that prompt into any Claude chat performs this same step.

## Step 6: Connect the button to the newsroom

Either:

- the user pastes the `trig_…` id into **Editor's office → Newsroom setup** (`placeholder="trig_…"`), or
- an agent writes it directly: `db_get` `data/users/<uid>/office`, then `db_str_replace` on field `trigger` (or `db_write` the whole document with `"trigger": "trig_…"` added if the field doesn't exist yet).

## Step 7: Make the first issue

The user reloads the page and presses **Generate** (top bar, owner only). A run:

1. reads the office and the brief (stars and "less like this")
2. works out the date and the coverage window (since the last issue, at most 14 days)
3. drops desks that don't run today, plans and researches each desk on the web, and writes `editions/<YYYY-MM-DD>.json`
4. extracts `render_pdf.py` from the page and renders `editions/<ID>.pdf`, the playable puzzles and the per-story reprints in `editions/<ID>/`
5. archives issues older than a year (keeping anything the reader starred, highlighted or dug into), then publishes with `publish_files` (mode patch)

After pressing Generate, the button stays locked for 12 hours, or until the run publishes. If a run publishes nothing, it unlocks after 45 minutes.

To run it from chat instead of the button: `mcp__claude-code-remote__fire_trigger` with the trigger id.

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Generate fails at once | The trigger in `office.trigger` no longer exists (deleted). Do steps 5 and 6 again. |
| Run finishes but nothing is published | The run's environment lacked the artifacts tools. Check the run's transcript. The prompt falls back to the `Artifact` / `ArtifactData` tools when they exist. |
| "Editor's office isn't set up" | Step 4 wasn't done, or was done by a different account than the owner. |
| No PDF, or no reprints | WeasyPrint failed to install or render in the run. The issue is published anyway, and the run's summary says what failed. |
| The page looks stale after editing the sources | Run `python3 build.py` and republish `index.html` with `publish_files` (slug + `base_version` from `list_files`, mode patch). Always republish against the live version: a newsroom run may have published in the meantime. |

## Updating an existing install

1. Edit the sources, then run `python3 build.py`.
2. `list_files` on the slug, to get the current `version`.
3. `publish_files` with `base_version` = that version, `files` = `[index.html]`, default mode (patch). The issues and their PDFs are kept.
4. If `generator.md` changed, also update the scheduled task's prompt: `update_trigger` with the new text, with `{{SLUG}}` filled in.
