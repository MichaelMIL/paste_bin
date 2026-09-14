# Paste Bin

A tiny self-hosted paste bin and file drop for your local network. Paste text
or upload files to this PC from any device on the LAN (phone, laptop, another
PC), then view, download, or delete them from a single web page.

Zero dependencies — Python 3 standard library only.

## Requirements

- Python 3.9+ (no packages to install)

## Project structure

```
paste_bin/
├── README.md
├── server.py              # convenience launcher (python3 server.py)
├── pastebin/              # the application package
│   ├── __init__.py        # package metadata
│   ├── __main__.py        # CLI entry point (python3 -m pastebin)
│   ├── config.py          # paths, limits, trash TTL, defaults
│   ├── storage.py         # per-item metadata, trash, streaming writes
│   ├── pages.py           # the single-page web UI (HTML, CSS, JS)
│   └── handler.py         # HTTP routes, JSON API, zip and range streaming
├── tests/
│   └── test_pastebin.py   # unit + end-to-end tests
└── data/                  # stored items (created at runtime, gitignored)
```

## Usage

```bash
python3 -m pastebin                # start on port 8080, all interfaces
python3 -m pastebin -p 9000        # custom port
python3 -m pastebin -b 127.0.0.1   # this PC only (no LAN access)
python3 -m pastebin -d /srv/pastes # custom data directory
python3 server.py                  # same thing, via the launcher script
```

On startup it prints the URLs to open from other devices, e.g.:

```
Paste bin running:
  local:    http://localhost:8080
  network:  http://192.168.50.230:8080
  data dir: /home/michael/paste_bin/data  (12 items, 0 in trash)
```

Macs also answer at `http://<computer-name>.local:8080` over mDNS.

## Web UI

- **Text editor** with an optional title. Save with the button or
  **⌘/Ctrl + Enter**. Pasting text while nothing is focused fills the editor.
- **Drop files** anywhere on the page, click the drop zone to browse, or paste
  a screenshot with **⌘/Ctrl + V**. Uploads stream straight to disk with a
  per-file progress bar (500 MB limit per file).
- **Item list** with type icons, size, line count, relative time, and a live
  preview of text pastes. Click a paste or image to open it in the viewer.
- **Viewer** with line numbers, a wrap toggle, and a Markdown toggle. Pastes
  titled `*.md` (or that look like Markdown) render as Markdown by default.
  The renderer is built in and escapes all HTML.
- **Per-item actions**: copy text, copy link, preview, download, delete.
  Delete is a two-click inline confirm, never a browser dialog. Copy works on
  plain `http://` LAN pages where the clipboard API is unavailable.
- **Trash**: deleting keeps items for 24 hours. Every delete toast has an
  Undo button; the Trash dialog restores, deletes forever, or empties it.
- **Selection**: checkboxes on each card and Select all. The selection bar
  downloads the chosen items as one zip (streamed, never buffered) or deletes
  them together.
- **Filter** box (press `/` to focus). The list refreshes automatically when
  another device adds or removes something.
- Light and dark themes following the system, with a manual toggle. Works
  without JavaScript via plain HTML forms.

## Command-line API

```bash
curl --data-binary @notes.txt http://HOST:8080/paste               # save text
curl --data-binary @notes.txt "http://HOST:8080/paste?title=notes"  # ...with a title
curl -d "text=some note" http://HOST:8080/paste                     # form-style
curl -T build.zip http://HOST:8080/upload/                          # upload a file (streamed)
curl -F "file=@a.pdf" -F "file=@b.zip" http://HOST:8080/upload      # multipart upload
curl http://HOST:8080/api/items                                     # list items (JSON)
curl http://HOST:8080/raw/ID                                        # fetch a text paste
curl -OJ "http://HOST:8080/file/ID/NAME?dl=1"                       # download a file
curl -OJ "http://HOST:8080/zip?ids=ID1,ID2"                         # several items as one zip
curl -X DELETE http://HOST:8080/api/items/ID                        # move an item to the trash
curl -X POST http://HOST:8080/api/items/ID/restore                  # restore it
curl http://HOST:8080/api/trash                                     # list the trash
curl -X DELETE http://HOST:8080/api/trash/ID                        # delete one item forever
curl -X DELETE http://HOST:8080/api/trash                           # empty the trash now
```

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Web UI |
| `/api/items`, `/api/trash`, `/api/all` | GET | Item lists as JSON |
| `/paste` | POST, PUT | Save text (`text=` and `title=` fields, or raw body; `?title=`) |
| `/upload/<name>` | PUT, POST | Upload one file, raw body streamed to disk |
| `/upload` | POST | Upload file(s) as `multipart/form-data` |
| `/raw/<id>` | GET, HEAD | A text paste (`?dl=1` to download) |
| `/file/<id>/<name>` | GET, HEAD | A file (`?dl=1` to download; supports `Range`) |
| `/zip?ids=a,b,c` | GET | Several items as one zip |
| `/api/items/<id>` | DELETE | Move an item to the trash |
| `/delete/<id>` | POST | Same, for plain HTML forms (redirects to `/`) |
| `/api/items/<id>/restore` | POST | Restore from the trash |
| `/api/trash/<id>` | DELETE | Delete a trashed item permanently |
| `/api/trash` | DELETE | Empty the trash |

Write endpoints return JSON when the request carries
`Accept: application/json`; otherwise they redirect back to `/` so plain HTML
forms work. File downloads honour HTTP range requests, so interrupted
downloads resume and video seeks work in the browser.

## Tests

```bash
python3 -m unittest discover tests
```

## Storage

Everything lives under `data/` (or the `-d` directory):

```
data/
  <id>/meta.json        # the item's metadata
  <id>/paste.txt        # a text paste
  <id>/<filename>       # an uploaded file
  .trash/<id>/          # deleted items, purged after 24 hours
```

Metadata sits next to each item, so the list scales without rewriting one
index file on every change. A `data/index.json` from an older version is
migrated automatically on first start and kept as `index.json.bak`; item
directories without a `meta.json` are reconstructed from their contents.
Files are plain on disk, so you can also grab them from the folder directly.
Back up or move the `data/` folder to migrate.

## Limits & notes

- Upload limit: **500 MB** per file (`MAX_UPLOAD` in `pastebin/config.py`).
  Uploads from the web UI and `curl -T` stream to disk; the multipart form
  path buffers in memory.
- Trash retention: **24 hours** (`TRASH_TTL`).
- **No authentication** — anyone on your network can view, upload, and delete.
  Fine for a trusted home LAN; use `-b 127.0.0.1` to keep it private to this
  PC. Don't expose it to the internet as-is.
- Uploaded HTML and SVG are served as plain text when viewed inline, so a
  stored file can't run scripts under the bin's origin.
- Filenames are sanitized on upload; text pastes are stored as UTF-8.
