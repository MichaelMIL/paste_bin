"""HTML for the single-page web UI.

The page itself is static: it embeds the current item list as JSON and talks
to the JSON API from JavaScript. Placeholders (__HOST__ etc.) are replaced by
render_index(); str.format / string.Template are avoided because the CSS and
JavaScript are full of braces and dollar signs.
"""

import html
import json

from . import config, storage

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>Paste Bin · __HOST__</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%235aa2ff' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='8' y='2' width='8' height='4' rx='1'/%3E%3Cpath d='M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2'/%3E%3Cpath d='M8 12h8M8 16h5'/%3E%3C/svg%3E">
<script>try{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script>
<style>
  :root {
    --bg: #0e1116; --panel: #151a22; --panel-2: #1c222d; --border: #262e3a; --border-strong: #35404f;
    --text: #e7eaf0; --muted: #8a94a6; --accent: #5aa2ff; --accent-ink: #0b1220;
    --danger: #ff6b6b; --ok: #3fd18a; --warn: #f5b84a;
    --shadow: 0 12px 40px rgba(0,0,0,.45);
    --radius: 12px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
    color-scheme: dark;
  }
  @media (prefers-color-scheme: light) {
    :root:not([data-theme="dark"]) {
      --bg: #f4f6f9; --panel: #ffffff; --panel-2: #f1f3f7; --border: #e2e6ee; --border-strong: #cfd6e2;
      --text: #171c26; --muted: #66708a; --accent: #2b6fe0; --accent-ink: #ffffff;
      --danger: #d9403f; --ok: #1f9d63; --warn: #b97a10;
      --shadow: 0 12px 40px rgba(20,30,60,.12);
      color-scheme: light;
    }
  }
  :root[data-theme="light"] {
    --bg: #f4f6f9; --panel: #ffffff; --panel-2: #f1f3f7; --border: #e2e6ee; --border-strong: #cfd6e2;
    --text: #171c26; --muted: #66708a; --accent: #2b6fe0; --accent-ink: #ffffff;
    --danger: #d9403f; --ok: #1f9d63; --warn: #b97a10;
    --shadow: 0 12px 40px rgba(20,30,60,.12);
    color-scheme: light;
  }

  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  html { -webkit-text-size-adjust: 100%; }
  body { margin: 0; background: var(--bg); color: var(--text);
         font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  header.top, main { max-width: 1040px; margin: 0 auto; padding-inline: 20px; }
  header.top { padding-block: 22px 16px; display: flex; align-items: center;
               justify-content: space-between; gap: 12px; }
  main { padding-block: 0 96px; }
  .brand { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .logo { width: 38px; height: 38px; border-radius: 10px; background: var(--accent);
          color: var(--accent-ink); display: grid; place-items: center; flex: none; }
  .logo svg { width: 22px; height: 22px; }
  h1 { font-size: 1.15rem; margin: 0; line-height: 1.2; }
  .sub { color: var(--muted); font-size: .85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mono { font-family: var(--mono); }
  h2 { font-size: .95rem; margin: 0; display: flex; align-items: center; gap: 8px; font-weight: 600; }
  h2 svg { width: 16px; height: 16px; color: var(--muted); }
  .muted { color: var(--muted); }
  .small { font-size: .8rem; }
  input:focus-visible, textarea:focus-visible, button:focus-visible, a:focus-visible, summary:focus-visible {
    outline: 2px solid var(--accent); outline-offset: 2px; }

  /* composer */
  .composer { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 16px; margin-bottom: 30px; }
  @media (max-width: 760px) { .composer { grid-template-columns: 1fr; } }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: var(--radius);
          display: flex; flex-direction: column; min-width: 0; }
  .card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px;
               padding: 10px 14px; border-bottom: 1px solid var(--border); }
  .title-in { flex: 1; max-width: 280px; background: var(--panel-2); border: 1px solid transparent;
              color: var(--text); border-radius: 8px; padding: 5px 10px; font: inherit; font-size: .85rem; min-width: 0; }
  .title-in:focus { outline: none; border-color: var(--accent); }
  textarea { flex: 1; min-height: 200px; resize: vertical; border: 0; background: transparent; color: var(--text);
             padding: 12px 14px; font: 13px/1.55 var(--mono); tab-size: 4; outline: none; width: 100%; }
  .card-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px;
               padding: 10px 14px; border-top: 1px solid var(--border); }
  kbd { font: 11px var(--mono); border: 1px solid var(--border-strong); border-bottom-width: 2px;
        border-radius: 4px; padding: 0 5px; color: var(--muted); }

  .btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 8px;
         border: 1px solid var(--border-strong); background: var(--panel-2); color: var(--text);
         font: inherit; font-size: .875rem; font-weight: 500; cursor: pointer; text-decoration: none; white-space: nowrap; }
  .btn:hover { border-color: var(--accent); }
  .btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
  .btn.primary:hover { filter: brightness(1.08); }
  .btn:disabled { opacity: .55; cursor: default; }
  .btn svg { width: 15px; height: 15px; }
  .btn[aria-pressed="true"] { border-color: var(--accent); color: var(--accent);
                              background: color-mix(in srgb, var(--accent) 12%, var(--panel-2)); }
  .btn.armed, .btn.armed:hover { background: var(--danger); border-color: var(--danger); color: #fff; }
  .btn.sm { padding: 5px 10px; font-size: .8rem; }

  .drop-card { position: relative; padding: 14px; justify-content: center; min-height: 200px;
               border-style: dashed; transition: border-color .15s, background .15s; cursor: pointer; }
  .drop-card.over, .drop-card:hover { border-color: var(--accent);
               background: color-mix(in srgb, var(--accent) 7%, var(--panel)); }
  .drop-card.over { border-style: solid; }
  .drop-inner { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 3px; padding: 8px; }
  .drop-inner svg { width: 34px; height: 34px; color: var(--accent); margin-bottom: 6px; }
  button.link { background: none; border: 0; padding: 0; color: var(--accent); font: inherit;
                cursor: pointer; text-decoration: underline; }
  .uploads { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; cursor: default; }
  .uploads:empty { display: none; }
  .up { background: var(--panel-2); border-radius: 8px; padding: 8px 10px; font-size: .8rem;
        display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 10px; }
  .up-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-family: var(--mono); }
  .up-status { color: var(--muted); white-space: nowrap; }
  .bar { grid-column: 1 / -1; height: 4px; background: var(--border); border-radius: 2px; overflow: hidden; }
  .fill { height: 100%; width: 0; background: var(--accent); transition: width .15s; }
  .up.done .fill { background: var(--ok); }
  .up.err .fill { background: var(--danger); width: 100%; }
  .up.err .up-status { color: var(--danger); }

  /* list */
  .list-head { display: flex; align-items: center; justify-content: space-between; gap: 10px;
               margin-bottom: 10px; flex-wrap: wrap; }
  .tools { display: flex; align-items: center; gap: 8px; flex: 1; justify-content: flex-end; flex-wrap: wrap; }
  .sel-all { display: flex; align-items: center; gap: 6px; font-size: .8rem; color: var(--muted);
             cursor: pointer; user-select: none; white-space: nowrap; }
  .sel-all input, .sel { width: 16px; height: 16px; margin: 0; accent-color: var(--accent); cursor: pointer; }
  .pill { background: var(--panel-2); border: 1px solid var(--border); color: var(--muted);
          border-radius: 999px; padding: 0 8px; font-size: .75rem; font-weight: 600; }
  .search { display: flex; align-items: center; gap: 8px; background: var(--panel); border: 1px solid var(--border);
            border-radius: 8px; padding: 6px 10px; min-width: 200px; flex: 1; max-width: 320px; }
  .search:focus-within { border-color: var(--accent); }
  .search svg { width: 15px; height: 15px; color: var(--muted); flex: none; }
  .search input { border: 0; background: transparent; color: var(--text); font: inherit; font-size: .875rem;
                  outline: none; width: 100%; min-width: 0; }

  .items { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
  .item { display: grid; grid-template-columns: auto auto minmax(0, 1fr) auto; gap: 12px; align-items: start;
          background: var(--panel); border: 1px solid var(--border); border-radius: var(--radius);
          padding: 12px 14px; transition: border-color .15s, background .15s; }
  .item:hover { border-color: var(--border-strong); }
  .item.selected { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 6%, var(--panel)); }
  .item.new { animation: pop .45s ease-out; }
  .item .sel { margin-top: 10px; }
  @keyframes pop { from { transform: translateY(-6px); opacity: 0; } }
  .ico { width: 36px; height: 36px; border-radius: 9px; display: grid; place-items: center;
         background: var(--panel-2); color: var(--muted); }
  .ico svg { width: 18px; height: 18px; }
  .ico.text { color: #8ab4ff; } .ico.image { color: #f0a35e; } .ico.archive { color: #d7a6ff; }
  .ico.code { color: #63d6a2; } .ico.media { color: #ff8fa3; } .ico.doc { color: #ffd166; } .ico.binary { color: #9aa9c0; }
  .body { min-width: 0; }
  .line1 { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
  .name { color: var(--text); font-weight: 600; text-decoration: none; word-break: break-all; }
  a.name:hover { color: var(--accent); }
  .meta { color: var(--muted); font-size: .8rem; white-space: nowrap; }
  .preview { margin: 6px 0 0; padding: 8px 10px; font: 12px/1.5 var(--mono); color: var(--muted);
             background: var(--panel-2); border-radius: 8px; max-height: 4.6em; overflow: hidden;
             white-space: pre-wrap; word-break: break-word; cursor: pointer; position: relative; }
  .preview::after { content: ""; position: absolute; inset: auto 0 0 0; height: 1.6em;
                    background: linear-gradient(transparent, var(--panel-2)); }
  .preview:hover { color: var(--text); }
  .acts { display: flex; gap: 2px; align-items: center; }
  .icon-btn { height: 32px; min-width: 32px; display: inline-flex; align-items: center; justify-content: center;
              gap: 6px; padding: 0; border-radius: 8px; border: 0; background: transparent; color: var(--muted);
              cursor: pointer; text-decoration: none; font: inherit; font-size: .8rem; font-weight: 600; }
  .icon-btn:hover { background: var(--panel-2); color: var(--text); }
  .icon-btn svg { width: 16px; height: 16px; }
  .icon-btn.danger:hover { color: var(--danger); }
  .icon-btn.armed, .icon-btn.armed:hover { background: var(--danger); color: #fff; padding: 0 10px; }
  .icon-btn:disabled { opacity: .5; cursor: default; }
  .item.trash-row { grid-template-columns: auto minmax(0, 1fr) auto; }
  @media (max-width: 600px) {
    .item { grid-template-columns: auto auto minmax(0, 1fr); }
    .item.trash-row { grid-template-columns: auto minmax(0, 1fr); }
    .acts { grid-column: 1 / -1; justify-content: flex-end; }
    .meta { white-space: normal; }
    .search { min-width: 0; max-width: none; }
    .sub { white-space: normal; }
  }
  .empty { text-align: center; color: var(--muted); padding: 44px 16px; border: 1px dashed var(--border);
           border-radius: var(--radius); margin: 0; }

  /* selection bar */
  .selbar { position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); z-index: 40;
            display: flex; align-items: center; gap: 10px; padding: 8px 8px 8px 14px; background: var(--panel);
            border: 1px solid var(--border-strong); border-radius: 12px; box-shadow: var(--shadow);
            font-size: .875rem; white-space: nowrap; max-width: calc(100vw - 32px); animation: toast-in .2s ease-out; }
  .selbar strong { font-weight: 600; }
  body.has-sel #toasts { bottom: 86px; }

  footer { margin-top: 36px; color: var(--muted); font-size: .8rem; }
  footer summary { cursor: pointer; user-select: none; }
  footer pre { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px;
               overflow: auto; font: 12px/1.7 var(--mono); color: var(--text); margin: 8px 0 0; }
  footer pre .c { color: var(--muted); }

  /* modal */
  dialog { border: 0; padding: 0; background: var(--panel); color: var(--text); border-radius: 14px;
           width: min(940px, calc(100vw - 32px)); max-height: calc(100vh - 48px); box-shadow: var(--shadow); }
  dialog::backdrop { background: rgba(0,0,0,.55); backdrop-filter: blur(2px); }
  .modal-head { display: flex; align-items: center; justify-content: space-between; gap: 12px;
                padding: 12px 16px; border-bottom: 1px solid var(--border); }
  .modal-head strong { word-break: break-all; }
  .modal-head .acts { flex: none; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
  .modal-body { overflow: auto; max-height: calc(100vh - 140px); }
  .modal-body img { display: block; max-width: 100%; margin: 0 auto; }
  .modal-body .loading { padding: 16px; color: var(--muted); margin: 0; }
  .modal-body .plain { margin: 0; padding: 16px; font: 13px/1.55 var(--mono); white-space: pre; }
  .wrap .plain { white-space: pre-wrap; word-break: break-word; }
  .modal-body .items { padding: 12px; }
  @media (max-width: 640px) { .modal-head .btn span { display: none; } .modal-head .btn { padding: 7px 9px; } }

  /* code view */
  .code { display: grid; grid-template-columns: max-content max-content; min-width: 100%;
          font: 13px/1.55 var(--mono); padding: 12px 0; }
  .wrap .code { grid-template-columns: max-content minmax(0, 1fr); }
  .code .n { text-align: right; padding: 0 12px 0 16px; color: var(--muted); user-select: none;
             border-right: 1px solid var(--border); }
  .code .t { padding: 0 16px; white-space: pre; min-height: 1.55em; }
  .wrap .code .t { white-space: pre-wrap; word-break: break-word; }

  /* markdown view */
  .md { padding: 16px 20px 24px; line-height: 1.6; max-width: 80ch; }
  .md > :first-child { margin-top: 0; }
  .md h1, .md h2, .md h3, .md h4, .md h5, .md h6 { margin: 1.3em 0 .5em; line-height: 1.25; }
  .md h1 { font-size: 1.55rem; } .md h2 { font-size: 1.3rem; } .md h3 { font-size: 1.1rem; } .md h4 { font-size: 1rem; }
  .md p, .md ul, .md ol, .md blockquote, .md pre { margin: 0 0 .9em; }
  .md ul, .md ol { padding-left: 1.6em; }
  .md li { margin: .15em 0; }
  .md code { font: .9em var(--mono); background: var(--panel-2); padding: .1em .35em; border-radius: 4px; }
  .md pre { background: var(--panel-2); padding: 12px 14px; border-radius: 8px; overflow: auto; font: 13px/1.5 var(--mono); }
  .md pre code { background: none; padding: 0; font: inherit; }
  .md blockquote { padding: .2em 1em; border-left: 3px solid var(--border-strong); color: var(--muted); }
  .md blockquote > :last-child { margin-bottom: 0; }
  .md a { color: var(--accent); }
  .md hr { border: 0; border-top: 1px solid var(--border); margin: 1.4em 0; }
  .md input[type=checkbox] { margin: 0 .4em 0 0; vertical-align: -1px; }

  /* toasts */
  #toasts { position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); display: flex;
            flex-direction: column; gap: 8px; z-index: 50; pointer-events: none; max-width: calc(100vw - 32px);
            transition: bottom .15s; }
  .toast { background: var(--text); color: var(--bg); padding: 9px 14px; border-radius: 10px; font-size: .875rem;
           font-weight: 500; box-shadow: var(--shadow); animation: toast-in .2s ease-out; display: flex; gap: 8px;
           align-items: center; transition: opacity .3s; pointer-events: auto; }
  .toast.error { background: var(--danger); color: #fff; }
  .toast.warn { background: var(--warn); color: #1b1400; }
  .toast svg { width: 15px; height: 15px; flex: none; }
  .toast button { background: transparent; border: 0; color: var(--accent); font: inherit; font-weight: 700;
                  cursor: pointer; padding: 0 2px; margin-left: 4px; }
  .toast.error button { color: #fff; text-decoration: underline; }
  @keyframes toast-in { from { transform: translateY(8px); opacity: 0; } }

  noscript form { border: 1px solid var(--border); border-radius: var(--radius); padding: 14px; margin-bottom: 12px; }
  noscript textarea { border: 1px solid var(--border); border-radius: 8px; min-height: 120px; }
</style>
</head>
<body>
<header class="top">
  <div class="brand">
    <div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M8 12h8M8 16h5"/></svg></div>
    <div style="min-width:0">
      <h1>Paste Bin</h1>
      <div class="sub">on <span class="mono">__HOST__</span> · <span id="stats"></span></div>
    </div>
  </div>
  <button id="themeBtn" class="icon-btn" title="Toggle light / dark" aria-label="Toggle theme"></button>
</header>

<main>
<noscript>
  <form method="post" action="/paste"><strong>Paste text</strong><br>
    <textarea name="text" required style="width:100%"></textarea><br>
    <button class="btn primary" type="submit">Save text</button></form>
  <form method="post" action="/upload" enctype="multipart/form-data"><strong>Upload files</strong><br>
    <input type="file" name="file" multiple required><br>
    <button class="btn primary" type="submit">Upload</button></form>
</noscript>

<section class="composer">
  <div class="card">
    <div class="card-head">
      <h2><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>Text</h2>
      <input id="title" class="title-in" placeholder="Title (optional, end with .md for Markdown)" maxlength="120" autocomplete="off">
    </div>
    <textarea id="text" placeholder="Paste or type text here…" spellcheck="false"></textarea>
    <div class="card-foot">
      <span id="textMeta" class="muted small"></span>
      <button id="saveBtn" class="btn primary">Save text</button>
    </div>
  </div>

  <div class="card drop-card" id="drop">
    <input type="file" id="fileIn" multiple hidden>
    <div class="drop-inner">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
      <strong>Drop files here</strong>
      <span class="muted small">or <button class="link" id="browseBtn" type="button">browse</button> · paste a screenshot with <kbd>⌘</kbd>/<kbd>Ctrl</kbd>+<kbd>V</kbd></span>
      <span class="muted small">up to __MAX__ per file</span>
    </div>
    <ul id="uploads" class="uploads"></ul>
  </div>
</section>

<section>
  <div class="list-head">
    <h2>Stored items <span id="count" class="pill"></span></h2>
    <div class="tools">
      <label class="sel-all" title="Select all shown"><input type="checkbox" id="selAll"> Select all</label>
      <button id="trashBtn" class="btn sm" type="button" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>Trash <span id="trashCount" class="pill"></span></button>
      <label class="search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <input id="q" placeholder="Filter items…  ( / )" autocomplete="off">
      </label>
    </div>
  </div>
  <ul id="items" class="items"></ul>
  <p id="empty" class="empty" hidden></p>
</section>

<footer>
  <details>
    <summary>Use from the command line</summary>
<pre><span class="c"># save text · with a title</span>
curl --data-binary @notes.txt http://__HOST__/paste
curl --data-binary @notes.txt "http://__HOST__/paste?title=my-notes"
<span class="c"># upload a file (streamed straight to disk)</span>
curl -T build.zip http://__HOST__/upload/
<span class="c"># list · fetch a paste · several items as one zip</span>
curl http://__HOST__/api/items
curl http://__HOST__/raw/ID
curl -OJ "http://__HOST__/zip?ids=ID1,ID2"
<span class="c"># trash · restore · empty the trash</span>
curl -X DELETE http://__HOST__/api/items/ID
curl -X POST http://__HOST__/api/items/ID/restore
curl -X DELETE http://__HOST__/api/trash</pre>
  </details>
</footer>
</main>

<div id="selbar" class="selbar" hidden>
  <span id="selInfo"></span>
  <a id="selZip" class="btn primary sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>Download zip</a>
  <button id="selDel" class="btn sm" type="button">Delete</button>
  <button id="selClear" class="icon-btn" type="button" title="Clear selection" aria-label="Clear selection"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
</div>

<dialog id="modal">
  <div class="modal-head">
    <div style="min-width:0"><strong id="mTitle"></strong><div id="mMeta" class="muted small"></div></div>
    <div class="acts">
      <button id="mWrap" class="btn sm" type="button" title="Toggle line wrapping" aria-pressed="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M3 12h13a3 3 0 0 1 0 6h-4M3 18h6"/><path d="m14 15-2 3 2 3"/></svg><span>Wrap</span></button>
      <button id="mMd" class="btn sm" type="button" title="Render as Markdown" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 15V9l3 3 3-3v6M16 9v6M14 13l2 2 2-2"/></svg><span>Markdown</span></button>
      <button id="mCopy" class="btn sm" type="button"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg><span>Copy</span></button>
      <a id="mDl" class="btn sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg><span>Download</span></a>
      <a id="mOpen" class="btn sm" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg><span>Open</span></a>
      <button id="mClose" class="icon-btn" type="button" title="Close" aria-label="Close"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
    </div>
  </div>
  <div class="modal-body" id="mBody"><div id="mView"></div><img id="mImg" alt="" hidden></div>
</dialog>

<dialog id="trashDlg">
  <div class="modal-head">
    <div><strong>Trash</strong><div class="muted small">Deleted items are removed permanently after __TRASH_H__ hours.</div></div>
    <div class="acts">
      <button id="tEmpty" class="btn sm" type="button">Empty trash</button>
      <button id="tClose" class="icon-btn" type="button" title="Close" aria-label="Close"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
    </div>
  </div>
  <div class="modal-body"><ul id="trashList" class="items"></ul><p id="trashEmpty" class="empty" style="margin:12px">Trash is empty.</p></div>
</dialog>
<div id="toasts" aria-live="polite"></div>

<script id="initial" type="application/json">__STATE__</script>
<script>
(() => {
"use strict";
const TRASH_TTL = __TRASH_TTL__;
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const enc = encodeURIComponent;
const svg = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const I = {
  text: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>'),
  file: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>'),
  doc: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>'),
  code: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="m10 13-2 2 2 2"/><path d="m14 17 2-2-2-2"/>'),
  image: svg('<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>'),
  archive: svg('<path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/>'),
  media: svg('<polygon points="5 3 19 12 5 21 5 3"/>'),
  binary: svg('<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>'),
  download: svg('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>'),
  copy: svg('<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'),
  link: svg('<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'),
  del: svg('<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'),
  purge: svg('<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="m10 11 4 6M14 11l-4 6"/>'),
  view: svg('<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>'),
  restore: svg('<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>'),
  sun: svg('<circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>'),
  moon: svg('<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>'),
  check: svg('<polyline points="20 6 9 17 4 12"/>'),
  x: svg('<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>'),
};

const init = JSON.parse($("#initial").textContent);
const state = { items: init.items, trash: init.trash, q: "", sel: new Set() };
const itemsEl = $("#items"), emptyEl = $("#empty"), countEl = $("#count"), statsEl = $("#stats");
const ta = $("#text"), titleIn = $("#title"), saveBtn = $("#saveBtn"), textMeta = $("#textMeta");
const drop = $("#drop"), fileIn = $("#fileIn"), uploadsEl = $("#uploads"), qIn = $("#q");
const selAll = $("#selAll"), selbar = $("#selbar"), selInfo = $("#selInfo"), selZip = $("#selZip"), selDel = $("#selDel");
const trashBtn = $("#trashBtn"), trashCount = $("#trashCount"), trashDlg = $("#trashDlg"),
      trashList = $("#trashList"), trashEmpty = $("#trashEmpty"), tEmpty = $("#tEmpty");
const modal = $("#modal"), mTitle = $("#mTitle"), mMeta = $("#mMeta"), mBody = $("#mBody"), mView = $("#mView"),
      mImg = $("#mImg"), mCopy = $("#mCopy"), mDl = $("#mDl"), mOpen = $("#mOpen"), mWrap = $("#mWrap"), mMd = $("#mMd");
let lastJson = "";
let pref = {};
try { pref = JSON.parse(localStorage.getItem("prefs") || "{}"); } catch {}
const savePref = () => { try { localStorage.setItem("prefs", JSON.stringify(pref)); } catch {} };

/* ---------- theme ---------- */
const root = document.documentElement;
const mq = matchMedia("(prefers-color-scheme: dark)");
const effectiveTheme = () => root.dataset.theme || (mq.matches ? "dark" : "light");
const paintTheme = () => { $("#themeBtn").innerHTML = effectiveTheme() === "dark" ? I.sun : I.moon; };
$("#themeBtn").addEventListener("click", () => {
  const next = effectiveTheme() === "dark" ? "light" : "dark";
  root.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch {}
  paintTheme();
});
mq.addEventListener("change", paintTheme);
paintTheme();

/* ---------- helpers ---------- */
function fmtSize(n) {
  if (n < 1024) return n + " B";
  const u = ["KB", "MB", "GB", "TB"]; let i = -1;
  do { n /= 1024; i++; } while (n >= 1024 && i < u.length - 1);
  return (n < 10 ? n.toFixed(1) : Math.round(n)) + " " + u[i];
}
function timeAgo(ts) {
  const d = Date.now() / 1000 - ts;
  if (d < 45) return "just now";
  if (d < 3600) return Math.round(d / 60) + " min ago";
  if (d < 86400) return Math.round(d / 3600) + " h ago";
  if (d < 172800) return "yesterday";
  if (d < 604800) return Math.round(d / 86400) + " days ago";
  const dt = new Date(ts * 1000), thisYear = dt.getFullYear() === new Date().getFullYear();
  return dt.toLocaleDateString(undefined, { month: "short", day: "numeric", year: thisYear ? undefined : "numeric" });
}
const fmtDur = s => s >= 3600 ? Math.ceil(s / 3600) + " h" : Math.max(1, Math.ceil(s / 60)) + " min";
const fullDate = ts => new Date(ts * 1000).toLocaleString();
const KINDS = {
  image: "png jpg jpeg gif webp svg bmp ico heic avif tiff",
  archive: "zip tar gz tgz bz2 xz 7z rar dmg iso",
  code: "py js ts tsx jsx json html css scss sh bash zsh yml yaml toml md c h cpp hpp rs go java kt swift rb php sql xml ini cfg ps1 bat",
  doc: "pdf doc docx xls xlsx ppt pptx txt csv rtf odt log",
  media: "mp4 mov mkv webm avi mp3 wav flac m4a ogg",
  binary: "bin img apk exe msi deb rpm hex elf",
};
function kindOf(name) {
  const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
  for (const k in KINDS) if (KINDS[k].split(" ").includes(ext)) return k;
  return "file";
}
const kindOfItem = it => it.type === "text" ? "text" : kindOf(it.name);
const hrefOf = it => it.type === "text" ? `/raw/${enc(it.id)}` : `/file/${enc(it.id)}/${enc(it.name)}`;
const labelOf = it => it.type === "text" ? (it.title || "Text paste") : it.name;
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

function toast(msg, kind = "", action = null) {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.innerHTML = (kind === "error" ? I.x : I.check) + esc(msg) +
    (action ? `<button type="button">${esc(action.label)}</button>` : "");
  const dismiss = () => { el.style.opacity = 0; setTimeout(() => el.remove(), 320); };
  if (action) el.querySelector("button").onclick = () => { action.run(); dismiss(); };
  $("#toasts").append(el);
  setTimeout(dismiss, action ? 7000 : 2600);
}

async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
  } catch {}
  // Plain http:// on the LAN is not a secure context, so fall back to execCommand.
  const t = document.createElement("textarea");
  t.value = text; t.setAttribute("readonly", "");
  t.style.cssText = "position:fixed;left:-9999px;top:0";
  document.body.append(t); t.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch {}
  t.remove();
  return ok;
}

async function api(url, opts = {}) {
  const r = await fetch(url, { ...opts, headers: { Accept: "application/json", ...(opts.headers || {}) } });
  let j = null;
  try { j = await r.json(); } catch {}
  if (!r.ok || !j || !j.ok) throw new Error((j && j.error) || r.statusText || "Request failed");
  return j;
}

/** Two-click confirmation for destructive buttons. Returns true on the confirming click. */
function confirmClick(btn, label) {
  if (btn.dataset.armed) {
    clearTimeout(+btn.dataset.t);
    delete btn.dataset.armed; btn.classList.remove("armed"); btn.innerHTML = btn.dataset.orig;
    return true;
  }
  btn.dataset.orig = btn.innerHTML; btn.dataset.armed = "1";
  btn.classList.add("armed"); btn.innerHTML = I.del + label;
  btn.dataset.t = setTimeout(() => {
    if (!btn.dataset.armed) return;
    delete btn.dataset.armed; btn.classList.remove("armed"); btn.innerHTML = btn.dataset.orig;
  }, 3000);
  return false;
}

/* ---------- list ---------- */
const btn = (act, title, cls = "") =>
  `<button class="icon-btn ${cls}" type="button" data-act="${act}" title="${title}" aria-label="${title}">${I[act]}</button>`;

function rowHTML(it) {
  const isText = it.type === "text";
  const kind = kindOfItem(it);
  const href = hrefOf(it);
  const meta = [
    fmtSize(it.size),
    isText && it.lines ? plural(it.lines, "line") : null,
    `<time datetime="${new Date(it.time * 1000).toISOString()}" title="${esc(fullDate(it.time))}">${timeAgo(it.time)}</time>`,
  ].filter(Boolean).join(" · ");
  const canView = isText || kind === "image";
  const nameAttrs = canView ? `data-act="view"` : `target="_blank" rel="noopener"`;
  const selected = state.sel.has(it.id);
  return `<li class="item${selected ? " selected" : ""}" data-id="${esc(it.id)}">
    <input type="checkbox" class="sel" data-act="sel" aria-label="Select" ${selected ? "checked" : ""}>
    <div class="ico ${kind}">${I[kind] || I.file}</div>
    <div class="body">
      <div class="line1"><a class="name" href="${href}" ${nameAttrs}>${esc(labelOf(it))}</a><span class="meta">${meta}</span></div>
      ${isText ? `<pre class="preview" data-act="view" title="Click to view">${esc(it.preview)}</pre>` : ""}
    </div>
    <div class="acts">
      ${isText ? btn("copy", "Copy text") : ""}
      ${btn("link", "Copy link")}
      ${canView ? btn("view", "Preview") : ""}
      <a class="icon-btn" href="${href}?dl=1" title="Download" aria-label="Download">${I.download}</a>
      ${btn("del", "Move to trash", "danger")}
    </div>
  </li>`;
}

function filtered() {
  const q = state.q.trim().toLowerCase();
  return q ? state.items.filter(it => `${it.title || ""} ${it.name} ${it.preview || ""}`.toLowerCase().includes(q)) : state.items;
}

function render() {
  const live = new Set(state.items.map(it => it.id));
  for (const id of state.sel) if (!live.has(id)) state.sel.delete(id);
  const list = filtered();
  itemsEl.innerHTML = list.map(rowHTML).join("");
  emptyEl.hidden = list.length > 0;
  emptyEl.textContent = state.items.length ? "No items match your filter." : "Nothing here yet. Paste some text or drop a file above.";
  countEl.textContent = state.items.length;
  const total = state.items.reduce((a, it) => a + (it.size || 0), 0);
  statsEl.textContent = `${plural(state.items.length, "item")} · ${fmtSize(total)}`;
  const shownSel = list.filter(it => state.sel.has(it.id)).length;
  selAll.checked = list.length > 0 && shownSel === list.length;
  selAll.indeterminate = shownSel > 0 && shownSel < list.length;
  selAll.parentElement.hidden = list.length === 0;
  renderSelbar();
  renderTrash();
  lastJson = JSON.stringify([state.items, state.trash]);
}

function renderSelbar() {
  const sel = state.items.filter(it => state.sel.has(it.id));
  document.body.classList.toggle("has-sel", sel.length > 0);
  selbar.hidden = sel.length === 0;
  if (!sel.length) return;
  const total = sel.reduce((a, it) => a + (it.size || 0), 0);
  selInfo.innerHTML = `<strong>${sel.length} selected</strong> · ${fmtSize(total)}`;
  selZip.href = "/zip?ids=" + sel.map(it => enc(it.id)).join(",");
}

function renderTrash() {
  trashBtn.hidden = state.trash.length === 0;
  trashCount.textContent = state.trash.length;
  trashEmpty.hidden = state.trash.length > 0;
  tEmpty.hidden = state.trash.length === 0;
  const now = Date.now() / 1000;
  trashList.innerHTML = state.trash.map(it => {
    const kind = kindOfItem(it);
    const left = Math.max(0, (it.deleted || now) + TRASH_TTL - now);
    return `<li class="item trash-row" data-id="${esc(it.id)}">
      <div class="ico ${kind}">${I[kind] || I.file}</div>
      <div class="body"><div class="line1"><span class="name">${esc(labelOf(it))}</span>
        <span class="meta">${fmtSize(it.size)} · deleted ${timeAgo(it.deleted || now)} · gone in ${fmtDur(left)}</span></div></div>
      <div class="acts"><button class="btn sm" type="button" data-act="restore">${I.restore}<span>Restore</span></button>
        ${btn("purge", "Delete forever", "danger")}</div>
    </li>`;
  }).join("");
}

function addItem(item) {
  state.items.unshift(item);
  render();
  const row = itemsEl.querySelector(`.item[data-id="${item.id}"]`);
  if (row) row.classList.add("new");
}

/* ---------- delete / restore ---------- */
async function deleteItems(items) {
  const done = [];
  for (const it of items) {
    try { await api(`/api/items/${enc(it.id)}`, { method: "DELETE" }); done.push(it); }
    catch (err) { toast(`Could not delete ${labelOf(it)}: ${err.message}`, "error"); }
  }
  if (!done.length) return;
  const ids = new Set(done.map(it => it.id));
  state.items = state.items.filter(it => !ids.has(it.id));
  const now = Date.now() / 1000;
  state.trash = [...done.map(it => ({ ...it, deleted: now })), ...state.trash];
  render();
  toast(done.length === 1 ? `Moved “${labelOf(done[0])}” to trash` : `Moved ${done.length} items to trash`,
        "", { label: "Undo", run: () => restoreItems(done) });
}
async function restoreItems(items) {
  const back = [];
  for (const it of items) {
    try { back.push((await api(`/api/items/${enc(it.id)}/restore`, { method: "POST" })).item); }
    catch (err) { toast(`Could not restore ${labelOf(it)}: ${err.message}`, "error"); }
  }
  if (!back.length) return;
  const ids = new Set(back.map(it => it.id));
  state.trash = state.trash.filter(it => !ids.has(it.id));
  state.items = [...back, ...state.items.filter(it => !ids.has(it.id))].sort((a, b) => b.time - a.time);
  render();
  toast(back.length === 1 ? `Restored “${labelOf(back[0])}”` : `Restored ${back.length} items`);
}
async function purgeItems(items) {
  const ids = new Set();
  for (const it of items) {
    try { await api(`/api/trash/${enc(it.id)}`, { method: "DELETE" }); ids.add(it.id); }
    catch (err) { toast(`Could not delete ${labelOf(it)}: ${err.message}`, "error"); }
  }
  state.trash = state.trash.filter(it => !ids.has(it.id));
  render();
  if (ids.size) toast(ids.size === 1 ? "Deleted permanently" : `${ids.size} items deleted permanently`);
}

itemsEl.addEventListener("click", async e => {
  const actEl = e.target.closest("[data-act]");
  if (!actEl) return;
  const row = e.target.closest(".item");
  const it = state.items.find(x => x.id === row?.dataset.id);
  if (!it) return;
  const act = actEl.dataset.act;

  if (act === "sel") {
    if (actEl.checked) state.sel.add(it.id); else state.sel.delete(it.id);
    row.classList.toggle("selected", actEl.checked);
    const list = filtered(), shown = list.filter(x => state.sel.has(x.id)).length;
    selAll.checked = list.length > 0 && shown === list.length;
    selAll.indeterminate = shown > 0 && shown < list.length;
    renderSelbar();
    return;
  }
  if (act === "view") {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;   // let modifier-clicks open the raw URL
    e.preventDefault();
    return openView(it);
  }
  if (act === "copy") {
    try {
      const r = await fetch(hrefOf(it));
      const ok = await copyText(await r.text());
      toast(ok ? "Text copied" : "Copy failed", ok ? "" : "error");
    } catch { toast("Copy failed", "error"); }
    return;
  }
  if (act === "link") {
    const ok = await copyText(location.origin + hrefOf(it));
    toast(ok ? "Link copied" : "Copy failed", ok ? "" : "error");
    return;
  }
  if (act === "del") {
    if (!confirmClick(actEl, "Delete?")) return;
    actEl.disabled = true;
    deleteItems([it]);
  }
});

selAll.addEventListener("change", () => {
  for (const it of filtered()) selAll.checked ? state.sel.add(it.id) : state.sel.delete(it.id);
  render();
});
$("#selClear").addEventListener("click", () => { state.sel.clear(); render(); });
selDel.addEventListener("click", () => {
  const sel = state.items.filter(it => state.sel.has(it.id));
  if (!sel.length || !confirmClick(selDel, `Delete ${sel.length}?`)) return;
  deleteItems(sel);
});

/* ---------- trash dialog ---------- */
trashBtn.addEventListener("click", () => { renderTrash(); trashDlg.showModal(); });
$("#tClose").addEventListener("click", () => trashDlg.close());
trashDlg.addEventListener("click", e => { if (e.target === trashDlg) trashDlg.close(); });
tEmpty.addEventListener("click", async () => {
  if (!confirmClick(tEmpty, "Empty trash?")) return;
  try {
    await api("/api/trash", { method: "DELETE" });
    state.trash = []; render(); toast("Trash emptied");
  } catch (err) { toast("Failed: " + err.message, "error"); }
});
trashList.addEventListener("click", e => {
  const actEl = e.target.closest("[data-act]");
  if (!actEl) return;
  const it = state.trash.find(x => x.id === e.target.closest(".item")?.dataset.id);
  if (!it) return;
  if (actEl.dataset.act === "restore") { actEl.disabled = true; restoreItems([it]); }
  if (actEl.dataset.act === "purge") { if (confirmClick(actEl, "Forever?")) { actEl.disabled = true; purgeItems([it]); } }
});

/* ---------- viewer ---------- */
const cur = { it: null, text: "" };
if (pref.wrap === undefined) pref.wrap = true;

function looksLikeMarkdown(it, text) {
  if (/\.(md|markdown)$/i.test(it.title || "")) return true;
  const head = text.slice(0, 4000);
  return /^#{1,3} \S/.test(head.trimStart()) && /(\*\*|\]\(|```|^\s*[-*] )/m.test(head);
}
function renderCode(text) {
  const lines = text.split("\n");
  if (lines.length > 10000) return `<pre class="plain">${esc(text)}</pre>`;
  let out = '<div class="code">';
  for (let i = 0; i < lines.length; i++) out += `<span class="n">${i + 1}</span><span class="t">${esc(lines[i])}</span>`;
  return out + "</div>";
}
function renderView() {
  if (!cur.it || cur.it.type !== "text") return;
  mBody.classList.toggle("wrap", !!pref.wrap);
  mWrap.setAttribute("aria-pressed", String(!!pref.wrap));
  const md = mMd.getAttribute("aria-pressed") === "true";
  mView.innerHTML = md ? `<div class="md">${markdown(cur.text)}</div>` : renderCode(cur.text);
}
async function openView(it) {
  const href = hrefOf(it), isText = it.type === "text";
  cur.it = it; cur.text = "";
  mTitle.textContent = labelOf(it);
  mMeta.textContent = `${fmtSize(it.size)}${isText && it.lines ? " · " + plural(it.lines, "line") : ""} · ${fullDate(it.time)}`;
  mDl.href = href + "?dl=1"; mOpen.href = href;
  mCopy.hidden = mWrap.hidden = mMd.hidden = !isText;
  mImg.hidden = true; mImg.removeAttribute("src");
  mView.hidden = false; mView.innerHTML = '<p class="loading">Loading…</p>';
  if (!modal.open) modal.showModal();
  if (!isText) { mView.hidden = true; mImg.hidden = false; mImg.src = href; return; }
  try {
    const r = await fetch(href);
    const text = await r.text();
    if (cur.it !== it) return;                       // user opened something else meanwhile
    cur.text = text;
    mMd.setAttribute("aria-pressed", String(looksLikeMarkdown(it, text)));
    renderView();
  } catch { mView.innerHTML = '<p class="loading">Failed to load.</p>'; }
}
mWrap.addEventListener("click", () => { pref.wrap = !pref.wrap; savePref(); renderView(); });
mMd.addEventListener("click", () => { mMd.setAttribute("aria-pressed", String(mMd.getAttribute("aria-pressed") !== "true")); renderView(); });
mCopy.addEventListener("click", async () => {
  const ok = await copyText(cur.text);
  toast(ok ? "Text copied" : "Copy failed", ok ? "" : "error");
});
$("#mClose").addEventListener("click", () => modal.close());
modal.addEventListener("click", e => { if (e.target === modal) modal.close(); });

/** Small, safe Markdown subset: headings, lists, task boxes, quotes, fences, hr, emphasis, code, links. */
function markdown(src) {
  const lines = src.replace(/\r\n?/g, "\n").split("\n");
  const out = []; let para = [], list = null, quote = [];
  const inline = s => esc(s)
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/__(.+?)__/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s.,;:!?)]|$)/g, "$1<em>$2</em>")
    .replace(/(^|[\s(])_([^_\s][^_]*?)_(?=[\s.,;:!?)]|$)/g, "$1<em>$2</em>")
    .replace(/~~(.+?)~~/g, "<del>$1</del>")
    .replace(/\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/(^|\s)(https?:\/\/[^\s<]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
  const flushPara = () => { if (para.length) { out.push(`<p>${inline(para.join("\n"))}</p>`); para = []; } };
  const flushList = () => { if (list) { out.push(`<${list.tag}>${list.items.map(i => `<li>${i}</li>`).join("")}</${list.tag}>`); list = null; } };
  const flushQuote = () => { if (quote.length) { out.push(`<blockquote>${markdown(quote.join("\n"))}</blockquote>`); quote = []; } };
  const flushAll = () => { flushPara(); flushList(); flushQuote(); };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    let m;
    if ((m = line.match(/^\s*(```|~~~)/))) {
      flushAll();
      const buf = [];
      for (i++; i < lines.length && !lines[i].trim().startsWith(m[1]); i++) buf.push(lines[i]);
      out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`);
      continue;
    }
    if ((m = line.match(/^(#{1,6})\s+(.+?)\s*#*\s*$/))) { flushAll(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flushAll(); out.push("<hr>"); continue; }
    if ((m = line.match(/^\s*>\s?(.*)$/))) { flushPara(); flushList(); quote.push(m[1]); continue; }
    if ((m = line.match(/^\s*([-*+]|\d+[.)])\s+(.*)$/))) {
      flushPara(); flushQuote();
      const tag = /\d/.test(m[1]) ? "ol" : "ul";
      if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] }; }
      let body = m[2], t;
      if ((t = body.match(/^\[([ xX])\]\s+(.*)$/)))
        body = `<input type="checkbox" disabled${t[1] !== " " ? " checked" : ""}>${inline(t[2])}`;
      else body = inline(body);
      list.items.push(body);
      continue;
    }
    if (!line.trim()) { flushAll(); continue; }
    if (list && /^\s{2,}/.test(line)) { list.items[list.items.length - 1] += " " + inline(line.trim()); continue; }
    if (quote.length) { quote.push(line); continue; }        // lazy continuation
    flushList();
    para.push(line);
  }
  flushAll();
  return out.join("\n");
}

/* ---------- save text ---------- */
function updateTextMeta() {
  const v = ta.value;
  if (!v) { textMeta.innerHTML = `<kbd>⌘</kbd>/<kbd>Ctrl</kbd> + <kbd>Enter</kbd> to save`; return; }
  textMeta.textContent = `${v.length.toLocaleString()} chars · ${plural(v.split("\n").length, "line")} · ${fmtSize(new Blob([v]).size)}`;
}
async function saveText() {
  if (!ta.value.trim()) { toast("Nothing to save", "warn"); ta.focus(); return; }
  saveBtn.disabled = true;
  try {
    const j = await api("/paste", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ text: ta.value, title: titleIn.value }),
    });
    addItem(j.item);
    ta.value = ""; titleIn.value = ""; updateTextMeta();
    toast("Text saved");
  } catch (err) {
    toast("Save failed: " + err.message, "error");
  } finally { saveBtn.disabled = false; }
}
saveBtn.addEventListener("click", saveText);
ta.addEventListener("input", updateTextMeta);
for (const el of [ta, titleIn]) el.addEventListener("keydown", e => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); saveText(); }
});
updateTextMeta();

/* ---------- uploads ---------- */
function stamp() {
  const d = new Date(), p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}
function uploadFiles(files) {
  for (const f of files) uploadOne(f);
}
function uploadOne(file) {
  let name = file.name || "file";
  if (/^image\.\w+$/i.test(name)) name = `paste-${stamp()}.${name.split(".").pop()}`;  // pasted screenshot
  const li = document.createElement("li");
  li.className = "up";
  li.innerHTML = `<span class="up-name" title="${esc(name)}">${esc(name)}</span><span class="up-status">0%</span><div class="bar"><div class="fill"></div></div>`;
  const status = li.querySelector(".up-status"), fill = li.querySelector(".fill");
  uploadsEl.prepend(li);

  const fail = msg => { li.classList.add("err"); status.textContent = msg; toast(`${name}: ${msg}`, "error"); setTimeout(() => li.remove(), 6000); };
  const xhr = new XMLHttpRequest();
  xhr.open("PUT", "/upload/" + enc(name));
  xhr.setRequestHeader("Accept", "application/json");
  xhr.upload.onprogress = e => {
    if (!e.lengthComputable) return;
    const p = e.loaded / e.total * 100;
    fill.style.width = p + "%";
    status.textContent = `${Math.round(p)}% · ${fmtSize(e.loaded)} / ${fmtSize(e.total)}`;
  };
  xhr.onload = () => {
    let j = null;
    try { j = JSON.parse(xhr.responseText); } catch {}
    if (xhr.status < 300 && j && j.ok) {
      li.classList.add("done"); fill.style.width = "100%"; status.textContent = "Done";
      addItem(j.item);
      toast(`Uploaded ${name}`);
      setTimeout(() => li.remove(), 2500);
    } else fail((j && j.error) || xhr.statusText || "Upload failed");
  };
  xhr.onerror = () => fail("Network error");
  xhr.onabort = () => fail("Cancelled");
  xhr.send(file);
}

drop.addEventListener("click", e => { if (!e.target.closest(".uploads")) fileIn.click(); });
$("#browseBtn").addEventListener("click", e => { e.stopPropagation(); fileIn.click(); });
fileIn.addEventListener("change", () => { uploadFiles(fileIn.files); fileIn.value = ""; });

const hasFiles = e => e.dataTransfer && Array.from(e.dataTransfer.types).includes("Files");
let dragDepth = 0;
document.addEventListener("dragenter", e => { if (hasFiles(e)) { dragDepth++; drop.classList.add("over"); } });
document.addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; drop.classList.remove("over"); } });
document.addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
document.addEventListener("drop", e => {
  if (!hasFiles(e)) return;
  e.preventDefault(); dragDepth = 0; drop.classList.remove("over");
  uploadFiles(e.dataTransfer.files);
});

document.addEventListener("paste", e => {
  const files = Array.from(e.clipboardData?.files || []);
  if (files.length) { e.preventDefault(); uploadFiles(files); return; }
  const inField = /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName);
  if (inField || modal.open || trashDlg.open) return;
  const text = e.clipboardData?.getData("text");
  if (!text) return;
  e.preventDefault();
  ta.value = ta.value ? ta.value.replace(/\n?$/, "\n") + text : text;
  updateTextMeta(); ta.focus();
  toast("Pasted into the editor. Press ⌘/Ctrl+Enter to save.");
});

/* ---------- search & keys ---------- */
qIn.addEventListener("input", () => { state.q = qIn.value; render(); });
document.addEventListener("keydown", e => {
  const inField = /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName);
  const dialogOpen = modal.open || trashDlg.open;
  if (e.key === "/" && !inField && !dialogOpen) { e.preventDefault(); qIn.focus(); }
  if (e.key === "Escape" && document.activeElement === qIn) { qIn.value = ""; state.q = ""; render(); qIn.blur(); }
  else if (e.key === "Escape" && !inField && !dialogOpen && state.sel.size) { state.sel.clear(); render(); }
});

/* ---------- live refresh (other devices posting to the same bin) ---------- */
async function refresh() {
  try {
    const r = await fetch("/api/all", { headers: { Accept: "application/json" }, cache: "no-store" });
    const j = await r.json();
    if (JSON.stringify([j.items, j.trash]) !== lastJson) { state.items = j.items; state.trash = j.trash; render(); }
  } catch {}
}
setInterval(() => { if (!document.hidden) refresh(); }, 10000);
setInterval(() => { if (!document.hidden) render(); }, 60000);   // keep "x min ago" fresh
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });

render();
})();
</script>
</body>
</html>
"""


def render_index(host):
    state = json.dumps({"items": storage.load_index(),
                        "trash": storage.load_trash()}).replace("</", "<\\/")
    return (PAGE.replace("__HOST__", html.escape(host))
                .replace("__MAX__", storage.human_size(config.MAX_UPLOAD))
                .replace("__TRASH_H__", str(config.TRASH_TTL // 3600))
                .replace("__TRASH_TTL__", str(config.TRASH_TTL))
                .replace("__STATE__", state))
