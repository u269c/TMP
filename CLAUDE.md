# Notes for Claude agents

- To install this for a user (a new paper in their claude.ai account), follow `SETUP.md` step by step.
- `index.html` embeds `render_pdf.py`, `generator.md` and `friend.txt`. Edit the source files, never the embedded copies, then run `python3 build.py`. `python3 build.py --check` must pass before you commit or publish.
- Test against `examples/sample-edition.json`: copy it to /tmp first, since `--play` writes into the file.
- Never commit a user's issues (`editions/`), their database contents, or a real artifact slug or trigger id.
- When republishing a live install, always `list_files` first and pass the live `version` as `base_version`: a newsroom run may have published since you last looked.
