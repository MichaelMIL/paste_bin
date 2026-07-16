"""HTML rendering for the web UI."""

import html
import time
import urllib.parse

from .storage import human_size, load_index

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paste Bin</title>
<style>
  :root {{ color-scheme: light dark; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: system-ui, sans-serif; max-width: 780px; margin: 0 auto;
         padding: 1.5rem 1rem; line-height: 1.5; }}
  h1 {{ font-size: 1.4rem; }}
  form {{ border: 1px solid color-mix(in srgb, currentColor 25%, transparent);
          border-radius: 8px; padding: 1rem; margin-bottom: 1rem; }}
  textarea {{ width: 100%; min-height: 7rem; font-family: ui-monospace, monospace;
              font-size: 0.9rem; padding: 0.5rem; }}
  input[type=file] {{ margin: 0.25rem 0 0.5rem; max-width: 100%; }}
  button {{ padding: 0.4rem 1.1rem; cursor: pointer; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 0.45rem 0.5rem;
            border-bottom: 1px solid color-mix(in srgb, currentColor 20%, transparent); }}
  td.name {{ word-break: break-all; }}
  .muted {{ opacity: 0.65; font-size: 0.85em; white-space: nowrap; }}
  .del button {{ padding: 0.15rem 0.6rem; }}
  a {{ color: #2f6fd6; }}
  pre.preview {{ margin: 0.3rem 0 0; padding: 0.4rem 0.5rem; font-size: 0.8rem;
                 max-height: 5.5rem; overflow: auto; white-space: pre-wrap;
                 word-break: break-word;
                 background: color-mix(in srgb, currentColor 8%, transparent);
                 border-radius: 5px; }}
</style>
</head>
<body>
<h1>&#128203; Paste Bin <span class="muted">on {host}</span></h1>

<form method="post" action="/paste">
  <strong>Paste text</strong><br>
  <textarea name="text" placeholder="Paste text here..." required></textarea><br>
  <button type="submit">Save text</button>
</form>

<form method="post" action="/upload" enctype="multipart/form-data">
  <strong>Upload files</strong><br>
  <input type="file" name="file" multiple required><br>
  <button type="submit">Upload</button>
</form>

<h2 style="font-size:1.1rem">Stored items ({count})</h2>
{table}
</body>
</html>
"""


def render_index(host):
    items = load_index()
    if not items:
        table = '<p class="muted">Nothing here yet.</p>'
    else:
        rows = []
        for it in items:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(it["time"]))
            qid = urllib.parse.quote(it["id"])
            if it["type"] == "text":
                preview = html.escape(it.get("preview", ""))
                name = (f'<a href="/raw/{qid}">text paste</a>'
                        f'<pre class="preview">{preview}</pre>')
                dl = f'<a href="/raw/{qid}?dl=1">download</a>'
            else:
                qname = urllib.parse.quote(it["name"])
                name = f'<a href="/file/{qid}/{qname}">{html.escape(it["name"])}</a>'
                dl = f'<a href="/file/{qid}/{qname}?dl=1">download</a>'
            rows.append(
                f"<tr><td class='name'>{name}</td>"
                f"<td class='muted'>{human_size(it['size'])}</td>"
                f"<td class='muted'>{when}</td>"
                f"<td>{dl}</td>"
                f"<td class='del'><form method='post' action='/delete/{qid}' "
                f"onsubmit=\"return confirm('Delete this item?')\">"
                f"<button>&#10005;</button></form></td></tr>"
            )
        table = ("<table><tr><th>Item</th><th>Size</th><th>Added</th>"
                 "<th></th><th></th></tr>" + "".join(rows) + "</table>")
    return PAGE.format(host=html.escape(host), count=len(items), table=table)
