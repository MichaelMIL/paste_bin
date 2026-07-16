# Paste Bin

A tiny local paste-bin / file-drop server for your LAN. Paste text or upload
files to this PC from any device on your network (phone, laptop, another PC),
then list, download, or delete them from a simple web page.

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
│   ├── config.py          # paths, upload limit, defaults
│   ├── storage.py         # item storage: data/ folders + index.json
│   ├── pages.py           # HTML rendering for the web UI
│   └── handler.py         # HTTP routes and the server itself
├── tests/
│   └── test_pastebin.py   # unit + end-to-end tests
└── data/                  # stored items (created at runtime, gitignored)
```

## Usage

```bash
python3 -m pastebin              # start on port 8080, all interfaces
python3 -m pastebin -p 9000      # custom port
python3 -m pastebin -b 127.0.0.1 # this PC only (no LAN access)
python3 server.py                # same thing, via the launcher script
```

On startup it prints the local and network URLs, e.g.:

```
Paste bin running:
  local:   http://localhost:8080
  network: http://192.168.50.230:8080
  data dir: /home/michael/Desktop/paste_bin/data
```

Open the network URL from any device on the same network.

## Web UI

- **Paste text** — saved as a text item with an inline preview in the list.
- **Upload files** — multiple files at once supported.
- **Stored items** — every item shows size and date, with view/download
  links and a delete (✕) button.

## Command-line API

```bash
# paste text
curl -d "text=some note" http://<host>:8080/paste

# paste a whole file as text (raw body)
curl --data-binary @notes.txt http://<host>:8080/paste

# upload a file
curl -F "file=@photo.jpg" http://<host>:8080/upload

# upload several
curl -F "file=@a.pdf" -F "file=@b.zip" http://<host>:8080/upload
```

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Web UI: forms + list of stored items |
| `/paste` | POST | Save text (`text=` form field, or raw body) |
| `/upload` | POST | Upload file(s) (`multipart/form-data`) |
| `/raw/<id>` | GET | View a text paste (`?dl=1` to download) |
| `/file/<id>/<name>` | GET | View a file (`?dl=1` to download) |
| `/delete/<id>` | POST | Delete an item |

## Tests

```bash
python3 -m unittest discover tests
```

## Storage

Everything is stored under `data/` next to `server.py` — one folder per item
(named `<timestamp>-<random>`) containing the file or `paste.txt`, plus an
`index.json` catalog. Files are plain on disk, so you can also just grab them
from the folder directly. Deleting `data/` wipes everything.

## Limits & notes

- Upload limit: **500 MB** per request (uploads are buffered in memory while
  saving).
- **No authentication** — anyone on your network can view, upload, and delete.
  Fine for a trusted home LAN; use `-b 127.0.0.1` if you want it private to
  this PC. Don't expose it to the internet as-is.
- Filenames are sanitized on upload; text pastes are stored as UTF-8.
