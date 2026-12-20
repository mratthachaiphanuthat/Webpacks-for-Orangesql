"""Editor pack for the LUJO Noir webpack: a small backend web editor.

    python editor/editor.py            # opens http://127.0.0.1:8800

It reads editor/schema.json, shows a form for every document in data/, saves
your changes to the JSON files, rebuilds the site (editor/build.py) and shows a
live preview. "Publish" commits and pushes the repository so OrangeSQL can
deploy it (Projects > Deploy, or automatically with the push webhook).

Only the Python standard library is used. The editor listens on 127.0.0.1 only
and every change needs the per-run token in the form, so other sites and other
computers cannot drive it.
"""
import argparse
import email.parser
import email.policy
import html
import json
import mimetypes
import re
import secrets
import subprocess
import sys
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

SCHEMA = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
DOCS = {d["id"]: d for d in SCHEMA["documents"]}
TOKEN = secrets.token_urlsafe(24)
IMAGES = ROOT / "content" / "media" / SCHEMA["pack"] / "images"
MAX_UPLOAD = 25 * 1024 * 1024
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".avif"}
e = lambda v: html.escape(str(v if v is not None else ""), quote=True)  # noqa: E731


# ------------------------------------------------------------------ data

def load(doc):
    return json.loads((ROOT / doc["file"]).read_text(encoding="utf-8"))


def save(doc, data):
    path = ROOT / doc["file"]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def blank(f):
    t = f.get("type", "text")
    if t == "group":
        return {c["key"]: blank(c) for c in f["fields"]}
    return {"list": [], "pair": ["", ""], "boolean": False, "number": 0}.get(t, "")


def safe_name(name):
    stem, ext = Path(name).stem, Path(name).suffix.lower()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:60] or "image"
    return stem, ext


def store_upload(part):
    """Save an uploaded image in content/media/<pack>/images/ and return its pack path."""
    stem, ext = safe_name(part["filename"])
    if ext not in IMAGE_TYPES:
        raise ValueError("Only image files can be uploaded ({}).".format(", ".join(sorted(IMAGE_TYPES))))
    IMAGES.mkdir(parents=True, exist_ok=True)
    target, n = IMAGES / (stem + ext), 1
    while target.exists():
        target, n = IMAGES / "{}-{}{}".format(stem, n, ext), n + 1
    target.write_bytes(part["data"])
    return "images/" + target.name


def read_field(f, name, form, files, old):
    """Turn submitted form values back into JSON, following the schema."""
    t = f.get("type", "text")
    if t == "group":
        base = dict(old) if isinstance(old, dict) else {}
        for c in f["fields"]:
            base[c["key"]] = read_field(c, name + "." + c["key"], form, files, base.get(c["key"]))
        return base
    if t == "list":
        n = int(form.get(name + "__n", "0") or 0)
        old = old if isinstance(old, list) else []
        out = []
        for i in range(n):
            if form.get("{}.{}__del".format(name, i)):
                continue
            out.append(read_field(f["item"], "{}.{}".format(name, i), form, files, old[i] if i < len(old) else None))
        return out
    if t == "pair":
        return [form.get(name + ".0", ""), form.get(name + ".1", "")]
    if t == "boolean":
        return name in form
    if t == "number":
        try:
            return int(form.get(name, "0") or 0)
        except ValueError:
            return old or 0
    if t == "image" and files.get(name + "__file", {}).get("data"):
        return store_upload(files[name + "__file"])
    value = form.get(name, old if old is not None else "")
    if t != "textarea":
        value = value.replace("\r", "").replace("\n", " ").strip()
    else:
        value = value.replace("\r\n", "\n").strip()
    if t == "slug":
        value = re.sub(r"[^a-z0-9-]+", "-", value.lower()).strip("-")
    return value


def apply_actions(fields, data, form):
    """Handle 'Add item' and 'Move up' buttons after the values are read."""
    def walk(path):
        node = data
        for p in path:
            node = node[int(p)] if isinstance(node, list) else node[p]
        return node

    def field_for(path):
        fs, f = fields, None
        for p in path:
            if p.isdigit():
                fs = [f["item"]] if f and f.get("type") == "list" else fs
                f = f["item"] if f and f.get("type") == "list" else f
                fs = f.get("fields", []) if f else []
                continue
            f = next(x for x in fs if x["key"] == p)
            fs = f.get("fields", [])
        return f

    if form.get("_add"):
        path = form["_add"].split(".")[1:]
        walk(path).append(blank(field_for(path)["item"]))
    if form.get("_up"):
        *path, idx = form["_up"].split(".")[1:]
        lst, i = walk(path), int(idx)
        if 0 < i < len(lst):
            lst[i - 1], lst[i] = lst[i], lst[i - 1]


# ------------------------------------------------------------------ html

CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;background:#f4f2ee;color:#1d1c1a}
a{color:#7a5d2e}header{background:#121211;color:#e9e4da;padding:14px 24px;display:flex;gap:24px;align-items:center;flex-wrap:wrap}
header b{letter-spacing:.2em}header a{color:#c2a476;text-decoration:none}main{max-width:980px;margin:24px auto;padding:0 20px 80px}
.card{background:#fff;border:1px solid #e2ddd4;border-radius:10px;padding:20px 22px;margin:0 0 16px}
h1{font-size:24px;margin:0 0 14px}h2{font-size:17px;margin:0 0 8px}label{display:block;font-weight:600;margin:12px 0 4px}
input[type=text],input[type=url],input[type=email],input[type=number],textarea,select{width:100%;padding:9px 10px;border:1px solid #cfc9bf;border-radius:7px;font:inherit;background:#fff}
textarea{min-height:90px}.help{color:#6f6a62;font-size:13px;margin:2px 0 0}
details{border:1px solid #e6e1d8;border-radius:8px;padding:8px 14px;margin:10px 0;background:#fbfaf8}details>summary{cursor:pointer;font-weight:600}
.item{border-left:3px solid #c2a476;padding:6px 0 6px 12px;margin:10px 0}.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.row>*{flex:1}.tools{display:flex;gap:10px;align-items:center;font-size:13px;margin-top:4px}.tools label{display:inline;font-weight:400;margin:0}
button,.btn{background:#121211;color:#fff;border:0;border-radius:7px;padding:9px 16px;font:inherit;cursor:pointer;text-decoration:none;display:inline-block}
button.light{background:#e9e4da;color:#1d1c1a}.bar{position:sticky;bottom:0;background:#f4f2ee;padding:12px 0;display:flex;gap:10px;border-top:1px solid #e2ddd4}
.ok{background:#e7f3e6;border-color:#b9dbb5}.err{background:#fbe9e7;border-color:#efb9b1}pre{white-space:pre-wrap;font-size:13px}
.thumb{height:48px;width:72px;object-fit:cover;border-radius:4px;background:#ddd;flex:0 0 72px}table{width:100%;border-collapse:collapse}
td{padding:8px 6px;border-top:1px solid #eee;vertical-align:middle}
"""


def page(title, body, note=""):
    nav = "".join('<a href="/edit/{}">{}</a>'.format(d["id"], e(d["label"])) for d in SCHEMA["documents"])
    return """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t} · Editor</title><style>{css}</style></head><body>
<header><b>LUJO NOIR · EDITOR</b>{nav}<a href="/preview/" target="_blank">Preview ↗</a><a href="/publish">Publish</a></header>
<main>{note}{body}</main></body></html>""".format(t=e(title), css=CSS, nav=nav, note=note, body=body)


def preview_src(v):
    v = str(v or "")
    if v.startswith(("http://", "https://")):
        return e(v)
    return "/preview/media/{}/{}".format(SCHEMA["pack"], e(v)) if v else ""


def widget(f, name, value, root=None):
    t = f.get("type", "text")
    lab = '<label for="{}">{}</label>'.format(e(name), e(f.get("label", ""))) if f.get("label") else ""
    hlp = '<p class="help">{}</p>'.format(e(f["help"])) if f.get("help") else ""
    if t == "group":
        inner = "".join(widget(c, name + "." + c["key"], (value or {}).get(c["key"]), root) for c in f["fields"])
        if not f.get("label"):
            return inner
        return "<details open><summary>{}</summary>{}{}</details>".format(e(f["label"]), hlp, inner)
    if t == "list":
        items = value or []
        rows = []
        for i, v in enumerate(items):
            n = "{}.{}".format(name, i)
            lbl = f.get("item_label")
            head = e(v.get(lbl)) if lbl and isinstance(v, dict) else "Item {}".format(i + 1)
            body = widget(dict(f["item"], label=None), n, v, root)
            tools = '<div class="tools"><label><input type="checkbox" name="{0}__del" value="1"> Remove</label>{1}</div>'.format(
                e(n), '<button class="light" name="_up" value="{}">Move up</button>'.format(e(n)) if i else "")
            if f["item"].get("type") == "group":
                rows.append('<details class="item"><summary>{}</summary>{}{}</details>'.format(head, body, tools))
            else:
                rows.append('<div class="item">{}{}</div>'.format(body, tools))
        return '<div class="card" style="padding:12px 16px"><h2>{}</h2>{}<input type="hidden" name="{}__n" value="{}">{}<button class="light" name="_add" value="{}">+ Add</button></div>'.format(
            e(f.get("label", "")), hlp, e(name), len(items), "".join(rows), e(name))
    if t == "pair":
        a, b = (list(value or []) + ["", ""])[:2]
        la, lb = f.get("labels", ["", ""])
        return '<div class="row"><input type="text" name="{0}.0" value="{1}" placeholder="{3}" aria-label="{3}"><input type="text" name="{0}.1" value="{2}" placeholder="{4}" aria-label="{4}"></div>'.format(
            e(name), e(a), e(b), e(la), e(lb))
    if t == "boolean":
        return '<label><input type="checkbox" name="{}" value="1"{}> {}</label>{}'.format(e(name), " checked" if value else "", e(f.get("label", "")), hlp)
    if t == "textarea":
        return '{}<textarea id="{}" name="{}">{}</textarea>{}'.format(lab, e(name), e(name), e(value), hlp)
    if t == "select":
        opts = f.get("options") or [o["slug"] for o in (root or {}).get(f.get("options_from"), [])]
        return '{}<select id="{}" name="{}">{}</select>{}'.format(lab, e(name), e(name), "".join(
            '<option{}>{}</option>'.format(" selected" if o == value else "", e(o)) for o in opts), hlp)
    if t == "image":
        img = '<img class="thumb" src="{}" alt="">'.format(preview_src(value)) if value else '<span class="thumb"></span>'
        return '{}<div class="row">{}<input type="text" id="{}" name="{}" value="{}" placeholder="images/file.jpg or https://…"><input type="file" name="{}__file" accept="image/*" aria-label="Upload image"></div>{}'.format(
            lab, img, e(name), e(name), e(value), e(name), hlp)
    kind = {"url": "text", "email": "email", "number": "number"}.get(t, "text")
    return '{}<input type="{}" id="{}" name="{}" value="{}">{}'.format(lab, kind, e(name), e(name), e(value), hlp)


def form(action, fields, value, root, submit="Save and rebuild"):
    inner = "".join(widget(f, "v." + f["key"], value.get(f["key"]), root) for f in fields)
    return '<form method="post" action="{}" enctype="multipart/form-data"><input type="hidden" name="_token" value="{}">{}<div class="bar"><button>{}</button><a class="btn" style="background:#e9e4da;color:#1d1c1a" href="/preview/" target="_blank">Open preview</a></div></form>'.format(
        e(action), TOKEN, inner, submit)


# ------------------------------------------------------------------ server

def rebuild():
    try:
        return True, "\n".join(build.main(["--preview"]))
    except SystemExit as exc:
        return False, str(exc)
    except Exception:  # show any build error in the page
        return False, traceback.format_exc()


class Editor(BaseHTTPRequestHandler):
    server_version = "OrangeSQLWebpackEditor/1"

    def log_message(self, fmt, *args):
        sys.stderr.write("editor: " + fmt % args + "\n")

    def send(self, body, status=200, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, to):
        self.send_response(303)
        self.send_header("Location", to)
        self.end_headers()

    def host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    # --- GET
    def do_GET(self):
        if not self.host_ok():
            return self.send("Forbidden", 403, "text/plain")
        path = unquote(urlsplit(self.path).path)
        query = dict(parse_qsl(urlsplit(self.path).query))
        note = ""
        if query.get("saved"):
            note = '<div class="card ok">Saved. The site was rebuilt; open the preview to check it.</div>'
        if path == "/":
            return self.redirect("/edit/home")
        if path.startswith("/preview"):
            return self.serve_preview(path[len("/preview"):] or "/")
        if path == "/publish":
            return self.send(page("Publish", self.publish_form(), note))
        m = re.match(r"^/edit/([a-z]+)(?:/(\d+))?$", path)
        if m and m.group(1) in DOCS:
            return self.send(self.edit_page(DOCS[m.group(1)], m.group(2), note))
        self.send(page("Not found", "<p>Nothing here.</p>"), 404)

    def serve_preview(self, rel):
        base = (ROOT / "dist" / "preview").resolve()
        if not base.exists():
            rebuild()
        target = (base / rel.lstrip("/")).resolve()
        if base not in target.parents and target != base:
            return self.send("Forbidden", 403, "text/plain")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            return self.send("Not found", 404, "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix == ".woff2":
            ctype = "font/woff2"
        self.send(target.read_bytes(), 200, ctype)

    def edit_page(self, doc, index, note):
        data = load(doc)
        if "collection" in doc and index is None:
            rows = "".join(
                '<tr><td><img class="thumb" src="{img}" alt=""></td><td><a href="/edit/{d}/{i}">{t}</a><br><small>/{s}/ · {ty}{f}</small></td>'
                '<td style="text-align:right"><form method="post" action="/move/{d}/{i}" style="display:inline"><input type="hidden" name="_token" value="{tok}">{up}</form> '
                '<form method="post" action="/delete/{d}/{i}" style="display:inline"><input type="hidden" name="_token" value="{tok}"><button class="light">Delete</button></form></td></tr>'.format(
                    img=preview_src(it.get("cover")), d=doc["id"], i=i, t=e(it.get(doc["item_label"])), s=e(it.get("slug")), ty=e(it.get("type")),
                    f=" · on home page" if it.get("featured") else "", tok=TOKEN, up='<button class="light">Move up</button>' if i else "")
                for i, it in enumerate(data[doc["collection"]]))
            body = '<h1>{}</h1><div class="card"><table>{}</table></div><form method="post" action="/new/{}"><input type="hidden" name="_token" value="{}"><button>+ New project</button></form>'.format(
                e(doc["label"]), rows, doc["id"], TOKEN)
            return page(doc["label"], body, note)
        if "collection" in doc:
            items = data[doc["collection"]]
            i = int(index)
            if i >= len(items):
                return page("Not found", "<p>No such item.</p>")
            title = "{} · {}".format(doc["label"], items[i].get(doc["item_label"]))
            body = '<p><a href="/edit/{}">← All {}</a></p><h1>{}</h1>'.format(doc["id"], e(doc["label"].lower()), e(items[i].get(doc["item_label"]))) + form(
                "/edit/{}/{}".format(doc["id"], i), doc["fields"], items[i], data)
            return page(title, body, note)
        return page(doc["label"], "<h1>{}</h1>".format(e(doc["label"])) + form("/edit/" + doc["id"], doc["fields"], data, data), note)

    def publish_form(self):
        st = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True)
        changes = st.stdout.strip() or "No changes since the last publish."
        return ('<h1>Publish</h1><div class="card"><p>This commits every change in the pack and pushes it to GitHub. '
                'OrangeSQL then deploys it (Projects &gt; Deploy, or automatically if the push webhook is on).</p>'
                '<pre>{}</pre><form method="post" action="/publish"><input type="hidden" name="_token" value="{}">'
                '<label for="msg">Change note</label><input type="text" id="msg" name="message" value="Update site content">'
                '<div class="bar"><button>Commit and push</button></div></form></div>').format(e(changes), TOKEN)

    # --- POST
    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_UPLOAD:
            raise ValueError("The upload is larger than 25 MB.")
        raw = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        form, files = {}, {}
        if ctype.startswith("multipart/form-data"):
            msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if name is None:
                    continue
                fname = part.get_filename()
                payload = part.get_payload(decode=True) or b""
                if fname is not None:
                    files[name] = {"filename": fname, "data": payload}
                else:
                    form[name] = payload.decode("utf-8")
        else:
            form = dict(parse_qsl(raw.decode("utf-8"), keep_blank_values=True))
        return form, files

    def do_POST(self):
        if not self.host_ok():
            return self.send("Forbidden", 403, "text/plain")
        try:
            form, files = self.read_body()
        except ValueError as exc:
            return self.send(page("Error", '<div class="card err">{}</div>'.format(e(exc))), 400)
        if not secrets.compare_digest(form.get("_token", ""), TOKEN):
            return self.send(page("Expired", '<div class="card err">This page is out of date. Reload it and try again.</div>'), 403)
        path = urlsplit(self.path).path
        try:
            if path == "/publish":
                return self.publish(form)
            m = re.match(r"^/(edit|new|delete|move)/([a-z]+)(?:/(\d+))?$", path)
            if not m or m.group(2) not in DOCS:
                return self.send(page("Not found", "<p>Nothing here.</p>"), 404)
            return self.change(m.group(1), DOCS[m.group(2)], m.group(3), form, files)
        except ValueError as exc:
            return self.send(page("Error", '<div class="card err">{}</div>'.format(e(exc))), 400)

    def change(self, verb, doc, index, form, files):
        data = load(doc)
        coll = doc.get("collection")
        back = "/edit/" + doc["id"]
        if verb == "new" and coll:
            item = json.loads(json.dumps(doc.get("new_item") or {f["key"]: blank(f) for f in doc["fields"]}))
            taken = {x.get("slug") for x in data[coll]}
            base, n = item.get("slug", "new-item"), 2
            while item.get("slug") in taken:
                item["slug"], n = "{}-{}".format(base, n), n + 1
            data[coll].append(item)
            save(doc, data)
            return self.redirect("{}/{}".format(back, len(data[coll]) - 1))
        if verb in ("delete", "move") and coll:
            i = int(index)
            if verb == "delete" and i < len(data[coll]):
                data[coll].pop(i)
            if verb == "move" and 0 < i < len(data[coll]):
                data[coll][i - 1], data[coll][i] = data[coll][i], data[coll][i - 1]
            save(doc, data)
            ok, log = rebuild()
            return self.redirect(back + ("?saved=1" if ok else ""))
        if verb != "edit":
            return self.send(page("Not found", "<p>Nothing here.</p>"), 404)
        if coll:
            i = int(index)
            target = data[coll][i]
        else:
            target = data
        values = {}
        for f in doc["fields"]:
            values[f["key"]] = read_field(f, "v." + f["key"], form, files, target.get(f["key"]))
        target.update(values)
        apply_actions(doc["fields"], target, form)
        save(doc, data)
        here = back + ("/{}".format(index) if coll else "")
        if form.get("_add") or form.get("_up"):
            return self.redirect(here)
        ok, log = rebuild()
        if not ok:
            return self.send(page("Build problem", '<div class="card err"><b>Saved, but the site could not be built:</b><pre>{}</pre></div><p><a href="{}">Back to the form</a></p>'.format(e(log), here)))
        return self.redirect(here + "?saved=1")

    def publish(self, form):
        ok, log = rebuild()
        if not ok:
            return self.send(page("Publish", '<div class="card err"><pre>{}</pre></div>'.format(e(log))))
        msg = (form.get("message") or "Update site content").strip()[:200]
        steps = [["git", "add", "-A"], ["git", "commit", "-m", msg], ["git", "push"]]
        out = []
        for cmd in steps:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            out.append("$ {}\n{}{}".format(" ".join(cmd[:2]), r.stdout, r.stderr))
            if r.returncode and not (cmd[1] == "commit" and "nothing to commit" in r.stdout):
                return self.send(page("Publish", '<div class="card err"><b>Publish stopped.</b><pre>{}</pre></div>'.format(e("\n".join(out)))))
        self.send(page("Publish", '<div class="card ok"><b>Published.</b> Deploy it from OrangeSQL (Projects &gt; Deploy) if auto deploy is off.<pre>{}</pre></div>'.format(e("\n".join(out)))))


def main():
    ap = argparse.ArgumentParser(description="Edit this webpack's content in your browser.")
    ap.add_argument("--port", type=int, default=8800)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    rebuild()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Editor)
    link = "http://127.0.0.1:{}/".format(args.port)
    print("LUJO Noir editor running at " + link + "  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(link)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
