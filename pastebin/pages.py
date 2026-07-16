"""HTML rendering for the web UI."""

import html
import string
import time
import urllib.parse

from .storage import human_size, load_index

_ICONS = {
    "png": "🖼️", "jpg": "🖼️", "jpeg": "🖼️", "gif": "🖼️", "webp": "🖼️",
    "svg": "🖼️", "bmp": "🖼️", "ico": "🖼️",
    "mp4": "🎬", "mkv": "🎬", "webm": "🎬", "avi": "🎬", "mov": "🎬",
    "mp3": "🎵", "flac": "🎵", "wav": "🎵", "ogg": "🎵", "m4a": "🎵",
    "zip": "📦", "tar": "📦", "gz": "📦", "7z": "📦", "rar": "📦", "xz": "📦",
    "pdf": "📕", "doc": "📘", "docx": "📘", "xls": "📗", "xlsx": "📗",
    "ppt": "📙", "pptx": "📙", "torrent": "🧲",
    "py": "💻", "js": "💻", "ts": "💻", "c": "💻", "cpp": "💻", "sh": "💻",
    "go": "💻", "rs": "💻", "java": "💻", "html": "💻", "css": "💻",
    "json": "💻", "yml": "💻", "yaml": "💻",
    "txt": "📄", "md": "📄", "log": "📄", "csv": "📄",
}


def _icon(name):
    return _ICONS.get(name.rsplit(".", 1)[-1].lower(), "📄")


PAGE = string.Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paste Bin</title>
<style>
  :root {
    color-scheme: light dark;
    --accent: #6366f1;
    --accent2: #8b5cf6;
    --grad: linear-gradient(135deg, var(--accent), var(--accent2));
    --bg: #f4f5fb;
    --surface: #ffffff;
    --border: #e2e4f0;
    --text: #1c1e2e;
    --muted: #70738c;
    --shadow: 0 1px 3px rgb(20 20 43 / .06), 0 8px 24px rgb(20 20 43 / .06);
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #14151f;
      --surface: #1d1f2e;
      --border: #2e3147;
      --text: #e8e9f5;
      --muted: #a0a3bd;
      --shadow: 0 1px 3px rgb(0 0 0 / .4), 0 8px 24px rgb(0 0 0 / .35);
    }
  }
  * { box-sizing: border-box; margin: 0; }
  body {
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--text);
    max-width: 820px; margin: 0 auto; padding: 2rem 1rem 4rem;
    line-height: 1.55;
  }
  header { display: flex; align-items: baseline; gap: .7rem; margin-bottom: 1.6rem; }
  header h1 {
    font-size: 1.7rem; font-weight: 800; letter-spacing: -.02em;
    background: var(--grad); -webkit-background-clip: text;
    background-clip: text; color: transparent;
  }
  header .host { color: var(--muted); font-size: .85rem; }
  .card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 14px; padding: 1.1rem 1.2rem; margin-bottom: 1.1rem;
    box-shadow: var(--shadow);
  }
  .card h2 {
    font-size: .8rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .08em; color: var(--muted); margin-bottom: .6rem;
  }
  textarea {
    width: 100%; min-height: 7.5rem; resize: vertical;
    font-family: ui-monospace, "Cascadia Code", monospace; font-size: .88rem;
    background: var(--bg); color: var(--text);
    border: 1px solid var(--border); border-radius: 10px; padding: .7rem .8rem;
  }
  textarea:focus, input:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
  .btn {
    display: inline-block; border: 0; cursor: pointer; margin-top: .7rem;
    background: var(--grad); color: #fff; font-weight: 600; font-size: .9rem;
    padding: .5rem 1.4rem; border-radius: 10px;
    transition: transform .12s, box-shadow .12s;
  }
  .btn:hover { transform: translateY(-1px); box-shadow: 0 6px 16px rgb(99 102 241 / .35); }
  .btn:active { transform: none; }
  #drop {
    display: flex; flex-direction: column; align-items: center; gap: .35rem;
    border: 2px dashed var(--border); border-radius: 10px;
    padding: 1.8rem 1rem; text-align: center; color: var(--muted);
    cursor: pointer; transition: border-color .15s, background .15s;
  }
  #drop.over { border-color: var(--accent); background: rgb(99 102 241 / .08); }
  #drop input { display: none; }
  #drop .big { font-size: 2rem; line-height: 1; }
  #drop #droptext { font-size: .9rem; }
  .items { padding: .4rem .4rem; }
  .item {
    display: flex; align-items: center; gap: .8rem;
    padding: .65rem .8rem; border-radius: 10px;
  }
  .item + .item { border-top: 1px solid var(--border); border-radius: 0; }
  .item:hover { background: rgb(99 102 241 / .06); }
  .item .ico { font-size: 1.25rem; width: 1.6rem; text-align: center; flex: none; }
  .item .body { flex: 1; min-width: 0; }
  .item .body a { color: var(--text); font-weight: 600; text-decoration: none; word-break: break-all; }
  .item .body a:hover { color: var(--accent); }
  .item .meta { color: var(--muted); font-size: .78rem; }
  .item pre {
    margin-top: .25rem; padding: .4rem .6rem; font-size: .78rem;
    max-height: 5rem; overflow: auto; white-space: pre-wrap; word-break: break-word;
    background: var(--bg); border-radius: 8px; color: var(--muted);
  }
  .item .actions { display: flex; gap: .35rem; flex: none; }
  .abtn {
    border: 1px solid var(--border); background: transparent; color: var(--muted);
    border-radius: 8px; padding: .28rem .6rem; font-size: .78rem; cursor: pointer;
    text-decoration: none; transition: color .12s, border-color .12s;
  }
  .abtn:hover { color: var(--accent); border-color: var(--accent); }
  .abtn.danger:hover { color: #e5484d; border-color: #e5484d; }
  .empty { text-align: center; color: var(--muted); padding: 1.4rem; }
  .count {
    background: var(--grad); color: #fff; border-radius: 99px;
    font-size: .72rem; font-weight: 700; padding: .1rem .55rem; vertical-align: 2px;
  }
</style>
</head>
<body>
<header>
  <h1>📋 Paste Bin</h1>
  <span class="host">on $host</span>
</header>

<form class="card" method="post" action="/paste">
  <h2>Paste text</h2>
  <textarea name="text" placeholder="Paste text here…" required></textarea>
  <button class="btn" type="submit">Save text</button>
</form>

<form class="card" method="post" action="/upload" enctype="multipart/form-data"
      id="upform">
  <h2>Upload files</h2>
  <label id="drop">
    <span class="big">⬆️</span>
    <span id="droptext">Drop files here or click to browse — uploads instantly</span>
    <input type="file" name="file" multiple required>
  </label>
</form>

<div class="card items">
  <h2 style="padding:.4rem .6rem 0">Stored items <span class="count">$count</span></h2>
  $table
</div>

<script>
const drop = document.getElementById('drop');
const input = drop.querySelector('input');
const form = document.getElementById('upform');
input.addEventListener('change', () => { if (input.files.length) form.submit(); });
['dragenter','dragover'].forEach(e => drop.addEventListener(e, ev => {
  ev.preventDefault(); drop.classList.add('over');
}));
['dragleave','drop'].forEach(e => drop.addEventListener(e, ev => {
  ev.preventDefault(); drop.classList.remove('over');
}));
drop.addEventListener('drop', ev => {
  if (ev.dataTransfer.files.length) { input.files = ev.dataTransfer.files; form.submit(); }
});
async function copyPaste(id, btn) {
  const r = await fetch('/raw/' + id);
  const text = await r.text();
  try { await navigator.clipboard.writeText(text); }
  catch (e) {  // http:// LAN pages have no clipboard API — fall back
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove();
  }
  const old = btn.textContent; btn.textContent = '✓ copied';
  setTimeout(() => btn.textContent = old, 1200);
}
</script>
</body>
</html>
""")


def render_index(host):
    items = load_index()
    if not items:
        table = '<p class="empty">Nothing here yet — paste or drop something ☝️</p>'
    else:
        rows = []
        for it in items:
            when = time.strftime("%b %d, %H:%M", time.localtime(it["time"]))
            qid = urllib.parse.quote(it["id"])
            meta = f"{human_size(it['size'])} · {when}"
            if it["type"] == "text":
                preview = html.escape(it.get("preview", ""))
                body = (f'<a href="/raw/{qid}">Text paste</a>'
                        f'<div class="meta">{meta}</div>'
                        f'<pre>{preview}</pre>')
                actions = (
                    f'<button class="abtn" onclick="copyPaste(\'{qid}\', this)">'
                    f'copy</button>'
                    f'<a class="abtn" href="/raw/{qid}?dl=1">download</a>')
                icon = "📝"
            else:
                qname = urllib.parse.quote(it["name"])
                body = (f'<a href="/file/{qid}/{qname}">{html.escape(it["name"])}'
                        f'</a><div class="meta">{meta}</div>')
                actions = f'<a class="abtn" href="/file/{qid}/{qname}?dl=1">download</a>'
                icon = _icon(it["name"])
            rows.append(
                f'<div class="item"><span class="ico">{icon}</span>'
                f'<div class="body">{body}</div>'
                f'<div class="actions">{actions}'
                f'<form method="post" action="/delete/{qid}" '
                f'onsubmit="return confirm(\'Delete this item?\')">'
                f'<button class="abtn danger">✕</button></form></div></div>'
            )
        table = "".join(rows)
    return PAGE.substitute(host=html.escape(host), count=len(items), table=table)
