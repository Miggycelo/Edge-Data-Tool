# Edge Data Tool

A browser-based tool for:

- converting Edge JSON exports to Excel and reviewing delay summaries;
- analyzing delay and missing-data instances in generated Excel files;
- plotting delays with selected event markers.

## Run it

No install, no build step. Open [web/index.html](web/index.html) directly in
a browser (double-click it, or right-click > Open with > your browser).
Everything runs locally in the page — your JSON/Excel files never leave your
machine.

The page has two tabs:

- **Convert JSON & Summaries** — select one or more Edge JSON export files to
  see per-file delay/missing-data stats, graph them (optionally with event
  markers from a separate event JSON file), and convert them to `.xlsx`.
- **Analyze Excel Delay Report** — open a converted `.xlsx` file to find delay
  instances and missing-data windows against a configurable threshold, with
  tables and an annotated graph.

Converted Excel files download to your browser's default Downloads folder.

## Expected Excel format

The delay analyzer expects an `.xlsx` or `.xls` workbook containing a
`Monitor` sheet with `record_time` and `received` columns. An optional
`Event` sheet can contain `record_time`, `type`, and `tag` columns.

## Project layout

- `web/` — the tool's source (`index.html`, `css/`, `js/`, vendored libraries
  in `libs/`). Edit this when changing the tool.
- `Edge Data Tool.html` — a single self-contained file bundling everything in
  `web/` (styles, scripts, and libraries all inlined). This is what you share.
- `legacy/` — the original Python/Tkinter desktop app this replaced, kept for
  reference. It's no longer maintained.

## Sharing it

Just send `Edge Data Tool.html` — that one file is the whole tool. No folder,
no install, works offline once they have it. Email it, put it on a USB drive,
drop it in a shared drive, whatever's convenient.

If you change anything under `web/`, regenerate that file by running (from
Git Bash):

```bash
web/build-standalone.sh
```

That overwrites `Edge Data Tool.html` at the project root with the latest
version of everything under `web/`.
