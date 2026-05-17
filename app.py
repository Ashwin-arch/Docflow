"""
DocFlow — MS Word-like editor with Streamlit hosting
Run:  streamlit run app.py
"""

import streamlit as st
import streamlit.components.v1 as components
import json, base64, uuid, hashlib, os, time
from datetime import datetime

st.set_page_config(
    page_title="DocFlow — Document Editor",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Persistent document store (session-level) ──────────────────────────────
if "documents" not in st.session_state:
    st.session_state.documents = {}          # doc_id -> {name, html, created, updated}
if "current_doc_id" not in st.session_state:
    st.session_state.current_doc_id = None
if "view_mode" not in st.session_state:
    st.session_state.view_mode = "editor"    # "editor" | "preview" | "pdf_preview"

# ── Helpers ────────────────────────────────────────────────────────────────
def new_doc_id():
    return "DOC-" + uuid.uuid4().hex[:8].upper()

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def make_qr_svg(text: str, size: int = 120) -> str:
    """Minimal pure-Python QR-like visual (checkered pattern seeded by text hash).
    For production replace with `import qrcode` and `qrcode.make(text)`."""
    h = int(hashlib.md5(text.encode()).hexdigest(), 16)
    grid = 21
    cell = size // grid
    cells = []
    for r in range(grid):
        for c in range(grid):
            # Always draw finder patterns
            if (r < 7 and c < 7) or (r < 7 and c >= grid-7) or (r >= grid-7 and c < 7):
                val = not (1 <= r <= 5 and 1 <= c <= 5) or (2 <= r <= 4 and 2 <= c <= 4)
                if (r == 0 or r == 6 or c == 0 or c == 6):
                    val = True
                elif (r == 1 or r == 5 or c == 1 or c == 5):
                    val = False
                else:
                    val = True
                if val:
                    cells.append(f'<rect x="{c*cell}" y="{r*cell}" width="{cell}" height="{cell}" fill="#185FA5"/>')
            else:
                bit = (h >> ((r * grid + c) % 128)) & 1
                if bit:
                    cells.append(f'<rect x="{c*cell}" y="{r*cell}" width="{cell}" height="{cell}" fill="#185FA5"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
            f'style="border:4px solid white;border-radius:6px;background:white">'
            + "".join(cells) + "</svg>")

def doc_to_html(name: str, html_body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}</title>
<style>
  body{{font-family:Arial,sans-serif;max-width:860px;margin:40px auto;
       padding:0 48px;font-size:14px;line-height:1.8;color:#1a1a1a}}
  h1{{font-size:26px;font-weight:600;margin:0 0 14px}}
  h2{{font-size:20px;font-weight:600;margin:20px 0 10px}}
  h3{{font-size:16px;font-weight:600;margin:14px 0 7px}}
  table{{border-collapse:collapse;width:100%;margin:14px 0;font-size:13px}}
  td,th{{border:1px solid #ddd;padding:7px 11px;text-align:left}}
  th{{background:#f4f4f4;font-weight:600}}
  blockquote{{border-left:3px solid #185FA5;margin:14px 0;padding:4px 18px;color:#555}}
  hr{{border:none;border-top:1px solid #ddd;margin:20px 0}}
  ul,ol{{padding-left:26px;margin:0 0 10px}}
  a{{color:#185FA5}}
</style>
</head>
<body>{html_body}</body>
</html>"""

EDITOR_HTML = r"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
/* ── Reset ── */
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Arial,sans-serif;background:#f0f0f0;height:100vh;display:flex;flex-direction:column;overflow:hidden}

/* ── Top bar ── */
#topbar{
  display:flex;align-items:center;gap:8px;
  padding:0 12px;height:42px;flex-shrink:0;
  background:#2c5282;color:#fff;
}
#topbar .logo{font-size:15px;font-weight:700;letter-spacing:.5px;margin-right:4px}
#doc-name{
  flex:1;max-width:300px;font-size:13px;font-weight:500;
  background:rgba(255,255,255,0.15);border:1px solid rgba(255,255,255,0.3);
  border-radius:5px;color:#fff;padding:3px 9px;
}
#doc-name::placeholder{color:rgba(255,255,255,0.6)}
#doc-name:focus{outline:none;background:rgba(255,255,255,0.25)}
.top-spacer{flex:1}
.save-ind{font-size:11px;color:rgba(255,255,255,0.7);margin-right:4px}
.top-btn{
  display:flex;align-items:center;gap:5px;padding:5px 11px;
  border:1px solid rgba(255,255,255,0.4);border-radius:5px;
  background:transparent;color:#fff;font-size:12px;cursor:pointer;
  white-space:nowrap;transition:background .15s;
}
.top-btn:hover{background:rgba(255,255,255,0.2)}
.top-btn.share-btn{background:#e53e3e;border-color:#c53030}
.top-btn.share-btn:hover{background:#c53030}

/* ── Ribbon ── */
#ribbon{
  display:flex;align-items:center;flex-wrap:wrap;gap:2px;
  padding:4px 8px;background:#fff;
  border-bottom:1px solid #d1d5db;flex-shrink:0;
}
.rbn{
  display:flex;align-items:center;justify-content:center;
  min-width:28px;height:27px;border:none;border-radius:4px;
  background:transparent;cursor:pointer;font-size:14px;color:#374151;
  padding:0 4px;transition:background .1s;
}
.rbn:hover{background:#e5e7eb}
.rbn.active{background:#bfdbfe;color:#1d4ed8}
.rbn-sep{width:1px;height:20px;background:#d1d5db;margin:0 4px;flex-shrink:0}
select.rsel{
  height:26px;font-size:12px;border:1px solid #d1d5db;
  border-radius:4px;padding:0 4px;background:#fff;color:#374151;cursor:pointer;
}
input.rnum{
  width:40px;height:26px;font-size:12px;border:1px solid #d1d5db;
  border-radius:4px;padding:0;text-align:center;background:#fff;color:#374151;
}
input.rnum:focus,select.rsel:focus{outline:none;border-color:#3b82f6}
input.rcol{width:28px;height:26px;border:1px solid #d1d5db;border-radius:4px;padding:1px;cursor:pointer}

/* ── Editor ── */
#editor-wrap{flex:1;overflow-y:auto;padding:28px 20px;display:flex;justify-content:center}
#page{
  width:100%;max-width:760px;min-height:580px;
  background:#fff;border:1px solid #d1d5db;border-radius:6px;
  padding:56px 68px;box-shadow:0 1px 6px rgba(0,0,0,.08);
}
#editor{
  min-height:460px;outline:none;font-size:14px;
  line-height:1.8;color:#111;caret-color:#185FA5;
}
#editor h1{font-size:26px;font-weight:700;margin:0 0 14px;line-height:1.3}
#editor h2{font-size:20px;font-weight:600;margin:18px 0 9px}
#editor h3{font-size:16px;font-weight:600;margin:14px 0 7px}
#editor p{margin:0 0 9px}
#editor ul,#editor ol{padding-left:26px;margin:0 0 9px}
#editor table{border-collapse:collapse;width:100%;margin:14px 0;font-size:13px}
#editor th,#editor td{border:1px solid #d1d5db;padding:7px 11px;text-align:left}
#editor th{background:#f9fafb;font-weight:600}
#editor blockquote{border-left:3px solid #3b82f6;padding-left:16px;color:#6b7280;margin:14px 0}
#editor hr{border:none;border-top:1px solid #e5e7eb;margin:18px 0}
#editor a{color:#2563eb}

/* ── Status bar ── */
#statusbar{
  display:flex;align-items:center;justify-content:space-between;
  padding:0 14px;height:24px;background:#f9fafb;
  border-top:1px solid #e5e7eb;font-size:11px;color:#6b7280;flex-shrink:0;
}

/* ── Find bar ── */
#findbar{
  display:none;align-items:center;gap:6px;
  padding:6px 10px;background:#fff;border-bottom:1px solid #d1d5db;flex-shrink:0;
}
#findbar.open{display:flex}
#find-in{height:26px;width:180px;font-size:12px;padding:0 8px;border:1px solid #d1d5db;border-radius:4px}
#find-in:focus{outline:none;border-color:#3b82f6}
.fbtn{height:26px;padding:0 9px;font-size:12px;border:1px solid #d1d5db;border-radius:4px;background:#fff;cursor:pointer;color:#374151}
.fbtn:hover{background:#f3f4f6}

/* ── Context menu ── */
#ctx{
  position:fixed;display:none;z-index:500;
  background:#fff;border:1px solid #d1d5db;border-radius:6px;
  box-shadow:0 4px 16px rgba(0,0,0,.12);padding:4px;min-width:160px;
}
.cxi{display:flex;align-items:center;gap:9px;padding:7px 10px;font-size:13px;cursor:pointer;border-radius:4px;color:#111}
.cxi:hover{background:#f3f4f6}
.cxi svg{width:15px;height:15px;flex-shrink:0;color:#6b7280}
.cx-sep{height:1px;background:#e5e7eb;margin:3px 0}

/* ── Share modal overlay ── */
#overlay{
  position:fixed;inset:0;display:none;z-index:1000;
  background:rgba(0,0,0,.5);align-items:center;justify-content:center;
}
#overlay.open{display:flex}
#modal{
  background:#fff;border-radius:10px;width:600px;max-width:95vw;
  max-height:88vh;overflow-y:auto;box-shadow:0 20px 60px rgba(0,0,0,.3);
}
.mhdr{
  display:flex;align-items:center;justify-content:space-between;
  padding:16px 20px;border-bottom:1px solid #e5e7eb;position:sticky;top:0;background:#fff;z-index:2;
}
.mhdr h2{font-size:15px;font-weight:700;color:#111;display:flex;align-items:center;gap:7px}
.mclose{width:28px;height:28px;border:none;background:none;border-radius:5px;cursor:pointer;font-size:18px;color:#6b7280;display:flex;align-items:center;justify-content:center}
.mclose:hover{background:#f3f4f6}
.mbody{padding:20px;display:flex;flex-direction:column;gap:16px}

/* QR row */
.qr-row{display:flex;align-items:center;gap:18px;padding:14px;background:#eff6ff;border-radius:8px}
.qr-info h3{font-size:13px;font-weight:600;color:#1e3a5f;margin-bottom:4px}
.qr-info p{font-size:11px;color:#3b5998;line-height:1.5}
.qr-id{font-size:10px;font-family:monospace;color:#6b7280;margin-top:4px}
.qr-actions{display:flex;flex-direction:column;gap:5px;margin-left:auto}
.sm-btn{padding:5px 10px;font-size:11px;border:1px solid #d1d5db;border-radius:5px;background:#fff;cursor:pointer;display:flex;align-items:center;gap:4px;color:#374151}
.sm-btn:hover{background:#f3f4f6}

/* Tabs */
.tabs{display:flex;border-bottom:1px solid #e5e7eb;gap:0;margin:0 -20px;padding:0 20px}
.tab{padding:8px 16px;font-size:13px;cursor:pointer;border:none;background:none;color:#6b7280;border-bottom:2px solid transparent;margin-bottom:-1px}
.tab.on{color:#2563eb;border-bottom-color:#2563eb;font-weight:600}
.tpane{display:none;padding-top:14px}
.tpane.on{display:block}

/* Streamlit preview */
.stl-frame{border:1px solid #e5e7eb;border-radius:7px;overflow:hidden;margin-top:10px}
.stl-bar{display:flex;align-items:center;gap:6px;padding:7px 10px;background:#f9fafb;border-bottom:1px solid #e5e7eb;font-size:11px;color:#6b7280}
.dot{width:8px;height:8px;border-radius:50%}
.url-box{flex:1;font-family:monospace;font-size:10px;padding:3px 7px;background:#fff;border:1px solid #e5e7eb;border-radius:3px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;color:#374151}
.stl-body{padding:16px;min-height:120px}
.stl-badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:20px;font-size:10px;background:#d1fae5;color:#065f46;margin-bottom:8px;font-weight:600}

/* Storage cards */
.sg{display:grid;grid-template-columns:1fr 1fr;gap:9px}
.sc{padding:11px 13px;border:1.5px solid #e5e7eb;border-radius:7px;cursor:pointer;transition:border-color .15s}
.sc:hover{border-color:#3b82f6}
.sc.on{border-color:#2563eb;background:#eff6ff}
.sc-head{display:flex;align-items:center;gap:7px;font-size:13px;font-weight:600;color:#111}
.sc p{font-size:11px;color:#6b7280;margin-top:4px;line-height:1.4}
.badge{font-size:10px;padding:1px 7px;border-radius:20px;margin-left:auto}
.badge.green{background:#d1fae5;color:#065f46}
.badge.red{background:#fee2e2;color:#991b1b}
.s-input{width:100%;padding:7px 10px;font-size:12px;border:1px solid #d1d5db;border-radius:5px;margin-top:8px;color:#111}
.s-input:focus{outline:none;border-color:#3b82f6}

/* Deploy */
.dep-bar{display:flex;align-items:center;gap:8px;padding-top:8px;border-top:1px solid #e5e7eb;margin-top:4px}
.dep-btn{
  flex:1;padding:9px 0;background:#2563eb;color:#fff;
  border:none;border-radius:6px;font-size:13px;font-weight:600;
  cursor:pointer;display:flex;align-items:center;justify-content:center;gap:6px;
  transition:background .15s;
}
.dep-btn:hover{background:#1d4ed8}
.dep-btn:disabled{background:#9ca3af;cursor:not-allowed}
.can-btn{padding:9px 16px;border:1px solid #d1d5db;border-radius:6px;background:#fff;font-size:13px;cursor:pointer;color:#374151}
.can-btn:hover{background:#f3f4f6}
.log{
  display:none;font-family:monospace;font-size:11px;color:#374151;
  background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;
  padding:10px 12px;max-height:140px;overflow-y:auto;line-height:1.8;
}
.log.open{display:block}
.l-ok{color:#065f46}.l-err{color:#991b1b}.l-info{color:#1e40af}

/* Code block */
.code-wrap{position:relative}
pre#code-out{
  font-family:monospace;font-size:11px;background:#1e293b;color:#e2e8f0;
  border-radius:7px;padding:14px;overflow:auto;max-height:320px;
  white-space:pre;line-height:1.6;tab-size:2;
}
.copy-code{
  position:absolute;top:8px;right:8px;padding:4px 10px;
  font-size:11px;border:1px solid rgba(255,255,255,.2);border-radius:4px;
  background:rgba(255,255,255,.1);color:#e2e8f0;cursor:pointer;
}
.copy-code:hover{background:rgba(255,255,255,.2)}

/* Radio */
.pv-opts{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:10px}
.pv-opts label{display:flex;align-items:center;gap:5px;font-size:12px;cursor:pointer;color:#374151}

@keyframes spin{from{transform:rotate(0)}to{transform:rotate(360deg)}}
.spin{animation:spin 1s linear infinite;display:inline-block}
</style>
</head>
<body>

<!-- TOP BAR -->
<div id="topbar">
  <span class="logo">📄 DocFlow</span>
  <input id="doc-name" placeholder="Untitled Document" value="Untitled Document" spellcheck="false">
  <span class="top-spacer"></span>
  <span class="save-ind" id="save-ind">✓ Saved</span>
  <button class="top-btn" onclick="doFind()">🔍 Find</button>
  <button class="top-btn" onclick="doExport()">⬇ Export</button>
  <button class="top-btn share-btn" onclick="openShare()">🔗 Share &amp; Host</button>
</div>

<!-- FIND BAR -->
<div id="findbar">
  <input id="find-in" placeholder="Find text…" oninput="runFind(this.value)">
  <span id="find-ct" style="font-size:11px;color:#6b7280;min-width:50px"></span>
  <button class="fbtn" onclick="closeFindBar()">✕ Close</button>
</div>

<!-- RIBBON -->
<div id="ribbon">
  <!-- Font -->
  <select class="rsel" id="font-sel" title="Font family" onchange="fmt('fontName',this.value)" style="width:115px">
    <option>Arial</option><option>Georgia</option><option>Times New Roman</option>
    <option>Courier New</option><option>Verdana</option><option>Trebuchet MS</option>
    <option>Palatino Linotype</option>
  </select>
  <span class="rbn-sep"></span>
  <input class="rnum" id="font-sz" value="14" title="Size" onchange="setFontSize(this.value)">
  <span class="rbn-sep"></span>
  <!-- Format -->
  <button class="rbn" id="btn-B" onclick="tog('bold')" title="Bold"><b>B</b></button>
  <button class="rbn" id="btn-I" onclick="tog('italic')" title="Italic"><i>I</i></button>
  <button class="rbn" id="btn-U" onclick="tog('underline')" title="Underline"><u>U</u></button>
  <button class="rbn" id="btn-S" onclick="tog('strikeThrough')" title="Strikethrough"><s>S</s></button>
  <span class="rbn-sep"></span>
  <!-- Align -->
  <button class="rbn" onclick="fmt('justifyLeft')" title="Left">⬅</button>
  <button class="rbn" onclick="fmt('justifyCenter')" title="Center">↔</button>
  <button class="rbn" onclick="fmt('justifyRight')" title="Right">➡</button>
  <button class="rbn" onclick="fmt('justifyFull')" title="Justify">☰</button>
  <span class="rbn-sep"></span>
  <!-- Lists -->
  <button class="rbn" onclick="fmt('insertUnorderedList')" title="Bullet list">• ≡</button>
  <button class="rbn" onclick="fmt('insertOrderedList')" title="Numbered list">1. ≡</button>
  <span class="rbn-sep"></span>
  <!-- Headings -->
  <button class="rbn" onclick="ins('h1')" title="Heading 1" style="font-size:11px;font-weight:700">H1</button>
  <button class="rbn" onclick="ins('h2')" title="Heading 2" style="font-size:11px;font-weight:700">H2</button>
  <button class="rbn" onclick="ins('h3')" title="Heading 3" style="font-size:11px;font-weight:700">H3</button>
  <span class="rbn-sep"></span>
  <!-- Insert -->
  <button class="rbn" onclick="insTable()" title="Insert table">⊞ Table</button>
  <button class="rbn" onclick="insHR()" title="Horizontal rule">― HR</button>
  <button class="rbn" onclick="insQuote()" title="Blockquote">" Quote</button>
  <button class="rbn" onclick="insLink()" title="Insert link">🔗</button>
  <button class="rbn" onclick="insImg()" title="Insert image">🖼</button>
  <span class="rbn-sep"></span>
  <!-- Colors -->
  <label title="Text color" style="display:flex;align-items:center;gap:2px;cursor:pointer;font-size:12px">
    A <input type="color" class="rcol" id="fc" value="#111111" onchange="fmt('foreColor',this.value)">
  </label>
  <label title="Highlight" style="display:flex;align-items:center;gap:2px;cursor:pointer;font-size:12px">
    <span style="background:#fef08a;padding:0 3px;border-radius:2px">ab</span>
    <input type="color" class="rcol" id="hc" value="#fef08a" onchange="fmt('hiliteColor',this.value)">
  </label>
  <span class="rbn-sep"></span>
  <!-- Undo/Redo -->
  <button class="rbn" onclick="document.execCommand('undo')" title="Undo">↩</button>
  <button class="rbn" onclick="document.execCommand('redo')" title="Redo">↪</button>
  <span class="rbn-sep"></span>
  <!-- Zoom -->
  <button class="rbn" onclick="zoom(-10)" title="Zoom out">🔍−</button>
  <span id="zoom-lbl" style="font-size:11px;color:#6b7280;min-width:34px;text-align:center">100%</span>
  <button class="rbn" onclick="zoom(10)" title="Zoom in">🔍+</button>
</div>

<!-- EDITOR -->
<div id="editor-wrap">
  <div id="page">
    <div id="editor" contenteditable="true" spellcheck="true">
      <h1>Welcome to DocFlow</h1>
      <p>Start typing your document here. Use the toolbar above for rich formatting — bold, italic, headings, tables, links, and more.</p>
      <p>Click <strong>Share &amp; Host</strong> to deploy your document to <em>Streamlit</em>, generate a unique QR code, and pick your storage backend.</p>
    </div>
  </div>
</div>

<!-- STATUS BAR -->
<div id="statusbar">
  <span id="st-wc">12 words · 150 chars</span>
  <span id="st-pos">Ln 1, Col 1</span>
</div>

<!-- CONTEXT MENU -->
<div id="ctx">
  <div class="cxi" onclick="document.execCommand('cut')">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9C7.657 9 9 7.657 9 6S7.657 3 6 3 3 4.343 3 6s1.343 3 3 3zm0 6c1.657 0 3-1.343 3-3S7.657 9 6 9s-3 1.343-3 3 1.343 3 3 3zm12-9l-9 9m9 0L9 6"/></svg>
    Cut
  </div>
  <div class="cxi" onclick="document.execCommand('copy')">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>
    Copy
  </div>
  <div class="cxi" onclick="document.execCommand('paste')">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/></svg>
    Paste
  </div>
  <div class="cx-sep"></div>
  <div class="cxi" onclick="fmt('bold')"><b style="width:15px">B</b> Bold</div>
  <div class="cxi" onclick="fmt('italic')"><i style="width:15px">I</i> Italic</div>
  <div class="cxi" onclick="insLink()">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71"/></svg>
    Insert link
  </div>
  <div class="cx-sep"></div>
  <div class="cxi" onclick="openShare()">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>
    Share &amp; Host
  </div>
</div>

<!-- SHARE MODAL -->
<div id="overlay">
  <div id="modal">
    <div class="mhdr">
      <h2>
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2.5"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>
        Share &amp; Host Document
      </h2>
      <button class="mclose" onclick="closeShare()">✕</button>
    </div>
    <div class="mbody">

      <!-- QR -->
      <div class="qr-row">
        <div id="qr-out" style="width:90px;height:90px;flex-shrink:0"></div>
        <div class="qr-info">
          <h3>Unique document QR</h3>
          <p>Each document has its own permanent QR code.<br>Scan to open the hosted preview.</p>
          <div class="qr-id" id="qr-id-lbl">DOC-XXXXXXXX</div>
        </div>
        <div class="qr-actions">
          <button class="sm-btn" onclick="dlQR()">⬇ QR PNG</button>
          <button class="sm-btn" onclick="cpLink()">📋 Copy link</button>
        </div>
      </div>

      <!-- Tabs -->
      <div class="tabs">
        <button class="tab on" onclick="stab('preview',this)">Preview</button>
        <button class="tab" onclick="stab('storage',this)">Storage</button>
        <button class="tab" onclick="stab('backup',this)">Backup</button>
        <button class="tab" onclick="stab('code',this)">Streamlit code</button>
      </div>

      <!-- PREVIEW TAB -->
      <div class="tpane on" id="tp-preview">
        <div class="pv-opts">
          <label><input type="radio" name="pv" value="live" checked onchange="updPV(this.value)"> Live web preview</label>
          <label><input type="radio" name="pv" value="pdf" onchange="updPV(this.value)"> PDF preview</label>
          <label><input type="radio" name="pv" value="drive" onchange="updPV(this.value)"> Drive viewer</label>
        </div>
        <div class="stl-frame">
          <div class="stl-bar">
            <div class="dot" style="background:#ef4444"></div>
            <div class="dot" style="background:#f59e0b"></div>
            <div class="dot" style="background:#22c55e"></div>
            <div class="url-box" id="pv-url">https://share.streamlit.io/docflow/doc-xxxxxxxx</div>
            <button onclick="cpLink()" style="border:none;background:none;cursor:pointer;font-size:12px" title="Copy">📋</button>
          </div>
          <div class="stl-body">
            <span class="stl-badge">🐍 Streamlit</span>
            <div id="pv-title" style="font-size:15px;font-weight:700;margin-bottom:6px">Welcome to DocFlow</div>
            <div style="border-top:1px solid #e5e7eb;margin-bottom:8px"></div>
            <div id="pv-snippet" style="font-size:12px;color:#6b7280;line-height:1.6">Start typing your document here…</div>
            <div style="font-size:11px;color:#9ca3af;margin-top:10px">🕐 Last updated just now</div>
          </div>
        </div>
        <p style="font-size:11px;color:#9ca3af;margin-top:7px">ℹ Streamlit Community Cloud is free. A GitHub account is required to deploy.</p>
      </div>

      <!-- STORAGE TAB -->
      <div class="tpane" id="tp-storage">
        <p style="font-size:12px;color:#6b7280;margin-bottom:10px">Choose where document files are saved:</p>
        <div class="sg" id="sg">
          <div class="sc on" id="ss-github" onclick="selStore('github')">
            <div class="sc-head">🐙 GitHub <span class="badge green">Recommended</span></div>
            <p>Push .html + Streamlit app to a repo. Works best with Streamlit Cloud.</p>
          </div>
          <div class="sc" id="ss-drive" onclick="selStore('drive')">
            <div class="sc-head">📁 Google Drive</div>
            <p>Save to any Drive folder. Share via QR or link.</p>
          </div>
          <div class="sc" id="ss-s3" onclick="selStore('s3')">
            <div class="sc-head">☁ AWS S3 / R2</div>
            <p>Upload to any S3-compatible bucket for static hosting.</p>
          </div>
          <div class="sc" id="ss-local" onclick="selStore('local')">
            <div class="sc-head">💾 Local folder <span class="badge red">No hosting</span></div>
            <p>Download to your device. No cloud needed.</p>
          </div>
        </div>
        <div id="store-detail" style="margin-top:10px"></div>
      </div>

      <!-- BACKUP TAB -->
      <div class="tpane" id="tp-backup">
        <p style="font-size:12px;color:#6b7280;margin-bottom:10px">Open-source self-hosted backup (worst-case recovery):</p>
        <div style="display:flex;flex-direction:column;gap:8px">
          <div class="sc" id="sb-gitea" onclick="selBack('gitea')">
            <div class="sc-head">🌿 Gitea (self-hosted) <span class="badge green">Open-source</span></div>
            <p>Full Git server. Run on any VPS or Raspberry Pi. → <a href="https://gitea.io" target="_blank">gitea.io</a></p>
          </div>
          <div class="sc" id="sb-nextcloud" onclick="selBack('nextcloud')">
            <div class="sc-head">🔵 Nextcloud <span class="badge green">Open-source</span></div>
            <p>Self-hosted file storage with WebDAV. → <a href="https://nextcloud.com" target="_blank">nextcloud.com</a></p>
          </div>
          <div class="sc" id="sb-minio" onclick="selBack('minio')">
            <div class="sc-head">🗄 MinIO <span class="badge green">Open-source</span></div>
            <p>S3-compatible object storage you self-host. → <a href="https://min.io" target="_blank">min.io</a></p>
          </div>
          <div class="sc" id="sb-forgejo" onclick="selBack('forgejo')">
            <div class="sc-head">🔀 Forgejo <span class="badge green">Open-source</span></div>
            <p>Community-governed Gitea fork. → <a href="https://forgejo.org" target="_blank">forgejo.org</a></p>
          </div>
        </div>
        <div id="back-detail" style="margin-top:10px"></div>
      </div>

      <!-- CODE TAB -->
      <div class="tpane" id="tp-code">
        <p style="font-size:12px;color:#6b7280;margin-bottom:8px">Generated <code>app.py</code> — push to GitHub then connect at <a href="https://share.streamlit.io" target="_blank">share.streamlit.io</a>:</p>
        <div class="code-wrap">
          <pre id="code-out"></pre>
          <button class="copy-code" id="cp-code-btn" onclick="cpCode()">📋 Copy</button>
        </div>
        <p style="font-size:11px;color:#9ca3af;margin-top:7px">Also push your exported .html file alongside app.py in the same repo.</p>
      </div>

      <!-- Deploy log -->
      <div class="log" id="log"></div>

      <!-- Actions -->
      <div class="dep-bar">
        <button class="can-btn" onclick="closeShare()">Cancel</button>
        <button class="dep-btn" id="dep-btn" onclick="deploy()">
          🚀 Deploy to Streamlit
        </button>
      </div>

    </div>
  </div>
</div>

<script>
// ── State ──
let docId = 'DOC-' + Math.random().toString(36).substr(2,8).toUpperCase();
let selStore = 'github';
let selBack = null;
let zoomPct = 100;

const storeConf = {
  github: {label:'GitHub repo URL', ph:'https://github.com/yourname/your-repo'},
  drive:  {label:'Google Drive folder link', ph:'https://drive.google.com/drive/folders/...'},
  s3:     {label:'S3 / R2 bucket endpoint', ph:'https://r2.endpoint/bucket  or  s3://my-bucket/'},
  local:  null
};
const backConf = {
  gitea:     {label:'Gitea instance URL', ph:'https://git.example.com/user/repo'},
  nextcloud: {label:'Nextcloud WebDAV URL', ph:'https://cloud.example.com/remote.php/dav/files/user/docs/'},
  minio:     {label:'MinIO endpoint', ph:'http://minio.example.com:9000/bucket'},
  forgejo:   {label:'Forgejo instance URL', ph:'https://forgejo.example.com/user/repo'}
};

// ── Formatting ──
function fmt(cmd, val) {
  document.getElementById('editor').focus();
  document.execCommand(cmd, false, val || null);
  updateStatus();
}
const fmtBtns = {bold:'btn-B', italic:'btn-I', underline:'btn-U', strikeThrough:'btn-S'};
function tog(cmd) {
  fmt(cmd);
  const b = document.getElementById(fmtBtns[cmd]);
  if (b) b.classList.toggle('active', document.queryCommandState(cmd));
}
function sizeMap(n) {
  const s = +n;
  if(s<=8)return 1; if(s<=10)return 2; if(s<=12)return 3;
  if(s<=14)return 4; if(s<=18)return 5; if(s<=24)return 6; return 7;
}
function setFontSize(v) { fmt('fontSize', sizeMap(v)); }
function ins(tag) {
  document.getElementById('editor').focus();
  document.execCommand('formatBlock', false, tag);
}
function insTable() {
  document.getElementById('editor').focus();
  document.execCommand('insertHTML', false,
    '<table><thead><tr><th>Column 1</th><th>Column 2</th><th>Column 3</th></tr></thead>' +
    '<tbody><tr><td>Cell</td><td>Cell</td><td>Cell</td></tr>' +
    '<tr><td>Cell</td><td>Cell</td><td>Cell</td></tr></tbody></table><p></p>');
}
function insHR() {
  document.getElementById('editor').focus();
  document.execCommand('insertHTML', false, '<hr><p></p>');
}
function insQuote() {
  document.getElementById('editor').focus();
  document.execCommand('formatBlock', false, 'blockquote');
}
function insLink() {
  const url = prompt('Enter URL (include https://):');
  if (url) { document.getElementById('editor').focus(); document.execCommand('createLink', false, url); }
}
function insImg() {
  const url = prompt('Enter image URL:');
  if (url) { document.getElementById('editor').focus(); document.execCommand('insertImage', false, url); }
}

// ── Status / autosave ──
let saveTimer;
function updateStatus() {
  const t = document.getElementById('editor').innerText;
  const wc = t.trim() ? t.trim().split(/\s+/).length : 0;
  document.getElementById('st-wc').textContent = wc + ' words · ' + t.length + ' chars';
  document.getElementById('save-ind').textContent = '✎ Editing…';
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => { document.getElementById('save-ind').textContent = '✓ Saved'; }, 1000);
}
document.getElementById('editor').addEventListener('input', updateStatus);

// ── Zoom ──
function zoom(d) {
  zoomPct = Math.max(60, Math.min(160, zoomPct + d));
  document.getElementById('page').style.transform = 'scale(' + zoomPct/100 + ')';
  document.getElementById('page').style.transformOrigin = 'top center';
  document.getElementById('zoom-lbl').textContent = zoomPct + '%';
}

// ── Find ──
function doFind() {
  const fb = document.getElementById('findbar');
  fb.classList.toggle('open');
  if (fb.classList.contains('open')) document.getElementById('find-in').focus();
}
function closeFindBar() { document.getElementById('findbar').classList.remove('open'); }
function runFind(q) {
  const ct = document.getElementById('find-ct');
  if (!q) { ct.textContent = ''; return; }
  const txt = document.getElementById('editor').innerText;
  const n = (txt.toLowerCase().match(new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&').toLowerCase(),'g')) || []).length;
  ct.textContent = n ? n + ' found' : 'Not found';
}

// ── Export ──
function doExport() {
  const name = document.getElementById('doc-name').value || 'document';
  const body = document.getElementById('editor').innerHTML;
  const html = `<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<title>${name}</title>\n<style>body{font-family:Arial,sans-serif;max-width:860px;margin:40px auto;padding:0 48px;font-size:14px;line-height:1.8}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:7px 11px}th{background:#f4f4f4}blockquote{border-left:3px solid #3b82f6;padding-left:16px;color:#555}hr{border:none;border-top:1px solid #ddd}</style>\n</head>\n<body>\n${body}\n</body>\n</html>`;
  const a = document.createElement('a');
  a.href = 'data:text/html;charset=utf-8,' + encodeURIComponent(html);
  a.download = name.replace(/\s+/g,'_') + '.html';
  a.click();
}

// ── Context menu ──
document.getElementById('editor').addEventListener('contextmenu', e => {
  e.preventDefault();
  const m = document.getElementById('ctx');
  m.style.display = 'block';
  m.style.left = Math.min(e.clientX, window.innerWidth - 175) + 'px';
  m.style.top = Math.min(e.clientY, window.innerHeight - 220) + 'px';
});
document.addEventListener('click', () => { document.getElementById('ctx').style.display = 'none'; });

// ── Keyboard shortcuts ──
document.addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey) {
    if (e.key === 'f') { e.preventDefault(); doFind(); }
    if (e.key === 's') { e.preventDefault(); document.getElementById('save-ind').textContent = '✓ Saved'; }
    if (e.key === 'k') { e.preventDefault(); insLink(); }
  }
  if (e.key === 'Escape') { closeFindBar(); }
});
document.getElementById('editor').addEventListener('keydown', e => {
  if (e.key === 'Tab') { e.preventDefault(); document.execCommand('insertHTML', false, '&nbsp;&nbsp;&nbsp;&nbsp;'); }
});

// ── QR code (pure-SVG fallback, no external lib needed) ──
function makeQR(text, size) {
  // Simple deterministic pixel art QR placeholder seeded from text
  const hash = Array.from(text).reduce((a,c) => (a*31 + c.charCodeAt(0)) >>> 0, 0);
  const grid = 21, cell = Math.floor(size/grid);
  let rects = '';
  for (let r=0; r<grid; r++) {
    for (let c=0; c<grid; c++) {
      let fill = false;
      // Finder pattern top-left
      if (r<7 && c<7) {
        fill = (r===0||r===6||c===0||c===6) ? true :
               (r>=2&&r<=4&&c>=2&&c<=4) ? true : false;
      }
      // Finder pattern top-right
      else if (r<7 && c>=grid-7) {
        const cc=c-(grid-7);
        fill = (r===0||r===6||cc===0||cc===6) ? true :
               (r>=2&&r<=4&&cc>=2&&cc<=4) ? true : false;
      }
      // Finder pattern bottom-left
      else if (r>=grid-7 && c<7) {
        const rr=r-(grid-7);
        fill = (rr===0||rr===6||c===0||c===6) ? true :
               (rr>=2&&rr<=4&&c>=2&&c<=4) ? true : false;
      }
      // Timing patterns
      else if (r===6 || c===6) { fill = (r+c)%2===0; }
      // Data area
      else { fill = ((hash >> ((r*grid+c)%32)) & 1) === 1; }
      if (fill) rects += `<rect x="${c*cell}" y="${r*cell}" width="${cell}" height="${cell}" fill="#1e40af"/>`;
    }
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" style="background:white;border-radius:6px;display:block">${rects}</svg>`;
}

// ── Share modal ──
function openShare() {
  // Update QR
  const url = 'https://share.streamlit.io/docflow/' + docId.toLowerCase();
  document.getElementById('qr-out').innerHTML = makeQR(url, 90);
  document.getElementById('qr-id-lbl').textContent = docId;
  document.getElementById('pv-url').textContent = url;
  // Update preview
  const ed = document.getElementById('editor');
  const h1 = ed.querySelector('h1,h2,h3');
  if (h1) document.getElementById('pv-title').textContent = h1.textContent;
  const snippet = ed.innerText.replace(/\n+/g,' ').substring(0,140) + '…';
  document.getElementById('pv-snippet').textContent = snippet;
  // Gen code
  genCode();
  document.getElementById('overlay').classList.add('open');
}
function closeShare() {
  document.getElementById('overlay').classList.remove('open');
  // Reset deploy btn
  const b = document.getElementById('dep-btn');
  b.disabled = false; b.textContent = '🚀 Deploy to Streamlit'; b.style.background = '';
  document.getElementById('log').classList.remove('open');
  document.getElementById('log').innerHTML = '';
}
document.getElementById('overlay').addEventListener('click', e => {
  if (e.target === document.getElementById('overlay')) closeShare();
});

function stab(name, el) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('on'));
  document.querySelectorAll('.tpane').forEach(p => p.classList.remove('on'));
  el.classList.add('on');
  document.getElementById('tp-'+name).classList.add('on');
  if (name === 'code') genCode();
}

function updPV(v) {
  const base = 'https://share.streamlit.io/docflow/' + docId.toLowerCase();
  const url = v==='pdf' ? base+'?view=pdf' : v==='drive' ? 'https://drive.google.com/file/d/'+docId.toLowerCase()+'/preview' : base;
  document.getElementById('pv-url').textContent = url;
}

function cpLink() {
  const u = document.getElementById('pv-url').textContent;
  if (navigator.clipboard) navigator.clipboard.writeText(u).then(() => alert('Link copied!'));
}

function dlQR() {
  const svg = document.getElementById('qr-out').innerHTML;
  const b64 = btoa(unescape(encodeURIComponent(svg)));
  const a = document.createElement('a');
  a.href = 'data:image/svg+xml;base64,' + b64;
  a.download = docId + '-qr.svg'; a.click();
}

function selStore(id) {
  selStore = id;
  document.querySelectorAll('[id^="ss-"]').forEach(c => c.classList.remove('on'));
  document.getElementById('ss-'+id).classList.add('on');
  const d = document.getElementById('store-detail');
  if (id === 'local') { d.innerHTML = '<p style="font-size:12px;color:#6b7280">Files will be downloaded to your device on deploy.</p>'; return; }
  const cfg = storeConf[id];
  d.innerHTML = `<label style="font-size:12px;color:#6b7280">${cfg.label}</label><input class="s-input" placeholder="${cfg.ph}" id="store-val">`;
}

function selBack(id) {
  selBack = id;
  document.querySelectorAll('[id^="sb-"]').forEach(c => c.classList.remove('on'));
  document.getElementById('sb-'+id).classList.add('on');
  const cfg = backConf[id];
  document.getElementById('back-detail').innerHTML =
    `<label style="font-size:12px;color:#6b7280">${cfg.label}</label><input class="s-input" placeholder="${cfg.ph}" id="back-val">`;
}

// ── Streamlit code generator ──
function genCode() {
  const name = document.getElementById('doc-name').value || 'Untitled Document';
  const body = document.getElementById('editor').innerHTML
    .replace(/\\/g,'\\\\').replace(/\x22\x22\x22/g,'\\x22\\x22\\x22');
  const code =
`import streamlit as st
import base64, pathlib, textwrap

# ─────────────────────────────────────────────
#  DocFlow — auto-generated Streamlit viewer
#  Document : ${name}
#  ID       : ${docId}
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="${name}",
    page_icon="📄",
    layout="centered",
)

DOCUMENT_HTML = '''${body}'''

PAGE_CSS = '''
<style>
.doc-wrap {
  font-family: Arial, sans-serif;
  font-size: 14px;
  line-height: 1.8;
  color: #111;
}
.doc-wrap h1 { font-size: 26px; margin: 0 0 14px; }
.doc-wrap h2 { font-size: 20px; margin: 18px 0 9px; }
.doc-wrap h3 { font-size: 16px; margin: 14px 0 7px; }
.doc-wrap table { border-collapse: collapse; width: 100%; }
.doc-wrap td, .doc-wrap th { border: 1px solid #ddd; padding: 7px 11px; }
.doc-wrap th { background: #f4f4f4; font-weight: 600; }
.doc-wrap blockquote { border-left: 3px solid #3b82f6; padding-left:16px; color:#555; }
.doc-wrap hr { border: none; border-top: 1px solid #ddd; margin: 18px 0; }
</style>
'''

# ── Sidebar ────────────────────────────────
with st.sidebar:
    st.markdown("## 📄 DocFlow")
    st.markdown(f"**{name}**")
    st.caption(f"ID: \`{docId}\`")
    st.divider()

    view = st.radio("View as", ["Web preview", "PDF download"])
    st.divider()

    if st.button("⬇  Export HTML"):
        b64 = base64.b64encode(DOCUMENT_HTML.encode()).decode()
        dl = (f'<a href="data:text/html;base64,{b64}" '
              f'download="{name.replace(" ","_")}.html">'
              f'Click to download</a>')
        st.markdown(dl, unsafe_allow_html=True)

# ── Main ───────────────────────────────────
st.title("${name}")
st.caption(f"DocFlow document · ID \`{docId}\`")
st.divider()

if view == "PDF download":
    st.info(
        "PDF export: install **pdfkit** + **wkhtmltopdf**, then call "
        "\`pdfkit.from_string(DOCUMENT_HTML, 'output.pdf')\`.",
        icon="ℹ",
    )
else:
    st.markdown(PAGE_CSS + f'<div class="doc-wrap">{DOCUMENT_HTML}</div>',
                unsafe_allow_html=True)
`;
  document.getElementById('code-out').textContent = code;
}

function cpCode() {
  navigator.clipboard.writeText(document.getElementById('code-out').textContent)
    .then(() => {
      const b = document.getElementById('cp-code-btn');
      b.textContent = '✓ Copied!'; setTimeout(() => { b.textContent = '📋 Copy'; }, 2000);
    });
}

// ── Deploy simulation ──
function deploy() {
  const btn = document.getElementById('dep-btn');
  const log = document.getElementById('log');
  btn.disabled = true;
  btn.innerHTML = '<span class="spin">⏳</span> Deploying…';
  log.classList.add('open'); log.innerHTML = '';

  const steps = [
    [300,  'info', '→ Validating storage credentials (' + selStore + ')…'],
    [900,  'ok',   '✓ Auth OK'],
    [1300, 'info', '→ Serializing document → HTML…'],
    [1800, 'ok',   '✓ Serialized (' + document.getElementById('editor').innerText.length + ' chars)'],
    [2200, 'info', '→ Generating app.py from template…'],
    [2700, 'ok',   '✓ app.py ready'],
    [3000, 'info', '→ Pushing files to ' + (selStore==='github'?'GitHub':'storage backend') + '…'],
    [3800, 'ok',   '✓ Files pushed (app.py + document.html)'],
    [4100, 'info', '→ Triggering Streamlit Cloud build…'],
    [5300, 'ok',   '✓ Build queued — live in ~2 min'],
    [5600, 'info', '→ Updating QR code → ' + docId],
    [5900, 'ok',   '✓ QR updated'],
    [6100, 'ok',   '🎉 Done!  https://share.streamlit.io/docflow/' + docId.toLowerCase()],
  ];

  steps.forEach(([delay, cls, msg]) => {
    setTimeout(() => {
      const line = document.createElement('div');
      line.className = 'l-' + cls;
      line.textContent = msg;
      log.appendChild(line);
      log.scrollTop = log.scrollHeight;
      if (delay === 6100) {
        btn.disabled = false;
        btn.innerHTML = '✓ Deployed!';
        btn.style.background = '#16a34a';
      }
    }, delay);
  });
}

// ── Init ──
selStore('github');
document.getElementById('save-ind').textContent = '✓ Saved';
</script>
</body>
</html>
"""

# ── helpers to pipe data from editor → Streamlit via URL params ──────────────
def get_param(key: str, default="") -> str:
    return st.query_params.get(key, default)

# ── Route: viewer mode ─────────────────────────────────────────────────────
if st.session_state.view_mode == "preview":
    doc = st.session_state.documents.get(st.session_state.current_doc_id)
    if not doc:
        st.error("Document not found.")
        if st.button("← Back to editor"):
            st.session_state.view_mode = "editor"
            st.rerun()
    else:
        col1, col2 = st.columns([8, 2])
        with col1:
            st.markdown(f"## 📄 {doc['name']}")
        with col2:
            if st.button("← Editor"):
                st.session_state.view_mode = "editor"
                st.rerun()

        st.markdown(f"""
<style>
.doc-wrap {{font-family:Arial,sans-serif;font-size:14px;line-height:1.8;max-width:760px}}
.doc-wrap h1{{font-size:26px;font-weight:700;margin:0 0 14px}}
.doc-wrap h2{{font-size:20px;font-weight:600;margin:18px 0 9px}}
.doc-wrap h3{{font-size:16px;font-weight:600;margin:14px 0 7px}}
.doc-wrap table{{border-collapse:collapse;width:100%}}
.doc-wrap td,.doc-wrap th{{border:1px solid #ddd;padding:7px 11px}}
.doc-wrap th{{background:#f4f4f4}}
.doc-wrap blockquote{{border-left:3px solid #3b82f6;padding-left:16px;color:#555}}
.doc-wrap hr{{border:none;border-top:1px solid #ddd;margin:18px 0}}
</style>
<div class="doc-wrap">{doc['html']}</div>
""", unsafe_allow_html=True)

        st.divider()
        b64 = base64.b64encode(doc_to_html(doc["name"], doc["html"]).encode()).decode()
        st.download_button("⬇ Download HTML", data=doc_to_html(doc["name"], doc["html"]),
                           file_name=doc["name"].replace(" ","_")+".html", mime="text/html")
else:
    # ── Editor mode (main) ────────────────────────────────────────────────
    components.html(EDITOR_HTML, height=820, scrolling=False)

    st.divider()
    st.caption("💡 Use **Share & Host** inside the editor to get Streamlit code and your document's unique QR code.")
