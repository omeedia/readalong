# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = [
#   "kokoro-onnx>=0.4",
#   "ebooklib>=0.18",
#   "beautifulsoup4>=4.12",
#   "lxml>=5",
#   "av>=12",
#   "numpy",
#   "google-auth>=2.29",
#   "google-auth-oauthlib>=1.2",
#   "requests>=2.31",
#   "pillow",
# ]
# ///
"""
ReadAlong worker - runs on the Mac every few minutes (launchd).

Google Drive layout (created on first run):
    My Drive/ReadAlong/Inbox    <- drop .epub files here (from phone, Mac, anywhere)
    My Drive/ReadAlong/Library  <- finished .readalong.zip books appear here
    My Drive/ReadAlong/Done     <- EPUBs move here after converting
    My Drive/ReadAlong/Failed   <- EPUBs that could not be converted (+ a .log.txt)
    My Drive/ReadAlong/status.json  <- live progress, shown in the reader app

    uv run worker.py --auth     one-time Google sign-in (opens the browser)
    uv run worker.py            process the Inbox once (what launchd runs)
"""
import base64, fcntl, json, os, subprocess, sys, threading, time, traceback
from pathlib import Path

import requests

HOME = Path(os.environ.get("READALONG_HOME", Path.home() / "ReadAlong"))
sys.path.insert(0, str(HOME))
CONFIG = HOME / "config.json"
TOKEN = HOME / "token.json"
SCOPE_BY_ACCESS = {"full": "https://www.googleapis.com/auth/drive",
                   "app-files": "https://www.googleapis.com/auth/drive.file"}
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3"
FOLDER = "application/vnd.google-apps.folder"


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def cfg():
    c = json.loads(CONFIG.read_text())
    c.setdefault("voice", "af_heart"); c.setdefault("speed", 1.0); c.setdefault("drive_access", "full")
    return c


def scopes():
    return [SCOPE_BY_ACCESS.get(cfg()["drive_access"], SCOPE_BY_ACCESS["full"])]


# ---------------------------------------------------------------- auth
def creds(interactive=False):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    c = None
    if TOKEN.exists():
        c = Credentials.from_authorized_user_file(str(TOKEN), scopes())
    if c and c.valid:
        return c
    if c and c.expired and c.refresh_token:
        try:
            c.refresh(Request()); TOKEN.write_text(c.to_json()); return c
        except Exception as e:
            log("Token refresh failed:", e)
    if not interactive:
        raise SystemExit("Not signed in to Google. Run: uv run ~/ReadAlong/worker.py --auth")
    from google_auth_oauthlib.flow import InstalledAppFlow
    conf = cfg()
    flow = InstalledAppFlow.from_client_config({"installed": {
        "client_id": conf["client_id"], "client_secret": conf["client_secret"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost"]}}, scopes())
    c = flow.run_local_server(port=0, prompt="consent", access_type="offline",
                              success_message="ReadAlong is connected to Google Drive. You can close this tab.")
    TOKEN.write_text(c.to_json()); os.chmod(TOKEN, 0o600)
    return c


class Drive:
    def __init__(self, c):
        self.c = c; self.s = requests.Session()

    def h(self):
        from google.auth.transport.requests import Request
        if not self.c.valid:
            self.c.refresh(Request()); TOKEN.write_text(self.c.to_json())
        return {"Authorization": f"Bearer {self.c.token}"}

    def req(self, method, url, **kw):
        for attempt in range(4):
            r = self.s.request(method, url, headers={**self.h(), **kw.pop("headers", {})}, timeout=120, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt * 3); continue
            r.raise_for_status()
            return r
        r.raise_for_status()

    def find(self, name, parent, mime=None):
        q = f"name = '{name}' and '{parent}' in parents and trashed = false"
        if mime:
            q += f" and mimeType = '{mime}'"
        fs = self.req("GET", f"{API}/files", params={"q": q, "fields": "files(id,name)"}).json()["files"]
        return fs[0]["id"] if fs else None

    def folder(self, name, parent="root"):
        fid = self.find(name, parent, FOLDER)
        if fid:
            return fid
        return self.req("POST", f"{API}/files", json={"name": name, "mimeType": FOLDER, "parents": [parent]}).json()["id"]

    def ls(self, parent):
        out, tok = [], None
        while True:
            r = self.req("GET", f"{API}/files", params={
                "q": f"'{parent}' in parents and trashed = false", "pageToken": tok,
                "fields": "nextPageToken,files(id,name,size,mimeType,modifiedTime,appProperties)", "pageSize": 200}).json()
            out += r["files"]; tok = r.get("nextPageToken")
            if not tok:
                return out

    def download(self, fid, dest):
        with self.s.get(f"{API}/files/{fid}", params={"alt": "media"}, headers=self.h(), stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)

    def move(self, fid, new_parent, old_parent):
        self.req("PATCH", f"{API}/files/{fid}", params={"addParents": new_parent, "removeParents": old_parent})

    def put_json(self, name, parent, data, fid=None):
        body = json.dumps(data).encode()
        if fid:
            return self.req("PATCH", f"{UPLOAD}/files/{fid}", params={"uploadType": "media"},
                            headers={"Content-Type": "application/json"}, data=body).json()["id"]
        meta = {"name": name, "parents": [parent], "mimeType": "application/json"}
        files = {"metadata": ("m", json.dumps(meta), "application/json"), "file": ("f", body, "application/json")}
        return self.req("POST", f"{UPLOAD}/files", params={"uploadType": "multipart"}, files=files).json()["id"]

    def set_props(self, fid, props):
        self.req("PATCH", f"{API}/files/{fid}", json={"appProperties": props})

    def upload_big(self, path, name, parent, mime, props=None, thumb=None, fid=None):
        """Upload a large file; with fid, replace that file's content (same id, same place)."""
        meta = {"name": name, "mimeType": mime} if fid else {"name": name, "parents": [parent], "mimeType": mime}
        if props:
            meta["appProperties"] = props
        if thumb:
            meta["contentHints"] = {"thumbnail": {"image": base64.urlsafe_b64encode(thumb).decode(), "mimeType": "image/jpeg"}}
        size = path.stat().st_size
        r = self.req("PATCH" if fid else "POST", f"{UPLOAD}/files" + (f"/{fid}" if fid else ""), params={"uploadType": "resumable"},
                     headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)}, json=meta)
        url, CH, pos = r.headers["Location"], 16 << 20, 0
        with open(path, "rb") as f:
            while pos < size:
                f.seek(pos); data = f.read(CH); end = pos + len(data) - 1
                r = self.s.put(url, data=data, timeout=300, headers={
                    **self.h(), "Content-Range": f"bytes {pos}-{end}/{size}"})
                if r.status_code in (200, 201):
                    return r.json()["id"]
                if r.status_code == 308:
                    rng = r.headers.get("Range"); pos = int(rng.split("-")[1]) + 1 if rng else 0
                    continue
                r.raise_for_status()


def small_cover(cover):
    """Drive thumbnails must be < 2 MB; shrink big covers with PyAV-free PIL fallback if available."""
    if not cover or len(cover) < 1_500_000:
        return cover
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(cover)); im.thumbnail((600, 900))
        b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=82); return b.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------------- add pictures to books converted before image support
def backfill_images(d, ids, status):
    """One book per run: download it, slot in the pictures from its EPUB in Done, and replace it in place.
    The audio is copied as is, so reading positions and highlights stay valid."""
    import readalong
    todo = [f for f in d.ls(ids["Library"]) if f["name"].endswith(".readalong.zip")
            and (f.get("appProperties") or {}).get("upv") is None]
    if not todo:
        return
    book = todo[0]
    props = book.get("appProperties") or {}
    want = props.get("title") or book["name"][:-len(".readalong.zip")]
    work = HOME / "work" / "backfill"; work.mkdir(parents=True, exist_ok=True)
    cache_f = HOME / "done_titles.json"
    titles = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    epub = None
    for f in d.ls(ids["Done"]):
        if not f["name"].lower().endswith(".epub"):
            continue
        if f["id"] not in titles:
            tmp = work / "probe.epub"
            try:
                d.download(f["id"], tmp); titles[f["id"]] = readalong.load_epub(tmp)[0]
            except Exception:
                titles[f["id"]] = ""
            cache_f.write_text(json.dumps(titles))
        if titles[f["id"]] == want:
            epub = f; break
    if not epub:
        d.set_props(book["id"], {"upv": "none"}); log("No EPUB in Done for", want); return
    log("Updating", want)
    status(state="updating", file=want, progress=0, message="Adding pictures and the original layout")
    src, old, mid, new = work / "book.epub", work / "old.zip", work / "mid.zip", work / "new.zip"
    try:
        d.download(epub["id"], src); d.download(book["id"], old)
        for f in (mid, new):
            f.unlink(missing_ok=True)
        cur, changed = old, False
        if props.get("imgv") is None:
            n = readalong.add_images(cur, src, mid)
            if n:
                cur, changed = mid, True
            log(f"{want}: {n} pictures added")
        pct = readalong.add_original(cur, src, new, log=log)
        if pct:
            cur, changed = new, True
        if changed:
            d.upload_big(cur, book["name"], None, "application/zip", fid=book["id"])
        d.set_props(book["id"], {"imgv": "1", "upv": "2"})
    except Exception:
        log(traceback.format_exc())
        d.set_props(book["id"], {"upv": "error"})
    finally:
        for f in (src, old, mid, new):
            f.unlink(missing_ok=True)


# ---------------------------------------------------------------- auto-update (approved by Omeed, 2026-12-04)
_heat = {"at": 0, "v": None}
def thermal():
    """'hot' when macOS reports the CPU being slowed for heat (the fanless MacBook Air does this under long loads)."""
    if time.time() - _heat["at"] < 60:
        return _heat["v"]
    v = None
    try:
        out = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True, timeout=5).stdout
        lim = [int(x.split("=")[1]) for x in out.splitlines() if "CPU_Speed_Limit" in x and "=" in x]
        if (lim and lim[0] < 100) or "warning level set to" in out.lower() and "level set to 0" not in out.lower():
            v = "hot"
    except Exception:
        pass
    _heat.update(at=time.time(), v=v)
    return v

BUG_ERRORS = ("KeyError", "TypeError", "AttributeError", "IndexError", "NameError", "UnboundLocalError", "ZeroDivisionError")

def retry_failed_after_update(d, ids):
    """After the converter updates, move books that failed on a converter bug (not a bad file) back to the Inbox,
    once per update. Their audio is cached, so a retry that only failed at the end takes minutes."""
    # once per converter version: compare a fingerprint of the code with the one we last retried on
    import hashlib
    here = Path(__file__).parent
    ver = hashlib.sha1(b"".join((here / n).read_bytes() for n in ("worker.py", "readalong.py") if (here / n).exists())).hexdigest()
    mark = HOME / ".retried_version"
    if mark.exists() and mark.read_text().strip() == ver:
        return
    mark.write_text(ver)
    try:
        files = d.ls(ids["Failed"])
        logs = {f["name"][:-len(".log.txt")]: f for f in files if f["name"].endswith(".log.txt")}
        for f in files:
            lg = logs.get(f["name"])
            if not f["name"].lower().endswith(".epub") or not lg:
                continue
            err = d.req("GET", f"{API}/files/{lg['id']}", params={"alt": "media"}).json().get("error", "")
            last = err.strip().splitlines()[-1] if err.strip() else ""
            if last.startswith(BUG_ERRORS):
                d.move(f["id"], ids["Inbox"], ids["Failed"])
                d.req("PATCH", f"{API}/files/{lg['id']}", json={"trashed": True})
                log("Retrying after update:", f["name"])
    except Exception as e:
        log("retry of failed books skipped:", e)

def self_update(conf):
    """Each run (every ~5 minutes), ask GitHub for the newest commit on main - one tiny request.
    Only when it changed are the converter files fetched and installed; they're used from the next run.
    Set "auto_update": false in config.json to turn off."""
    if conf.get("auto_update", True) is False:
        return False
    repo = conf.get("repo", "omeedia/readalong")
    seen_f = HOME / ".installed_commit"
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}/commits/main", timeout=15,
                         headers={"Accept": "application/vnd.github.sha"})
        if r.status_code != 200:
            return False
        sha = r.text.strip()
    except Exception as e:
        log("update check failed:", e); return False
    if seen_f.exists() and seen_f.read_text().strip() == sha:
        return False
    base = f"https://raw.githubusercontent.com/{repo}/{sha}/mac/"
    changed = []
    for name in ("readalong.py", "worker.py"):
        try:
            r = requests.get(base + name, timeout=30)
            if r.status_code != 200 or b"def " not in r.content:
                return False  # try again next run
            path = HOME / name
            if not path.exists() or path.read_bytes() != r.content:
                compile(r.content, name, "exec")  # never install code that doesn't parse
                tmp = path.with_suffix(".new"); tmp.write_bytes(r.content); tmp.replace(path)
                changed.append(name)
        except Exception as e:
            log("update failed:", e); return False
    seen_f.write_text(sha)
    if changed:
        log("Updated", ", ".join(changed), "to", sha[:7], "- the new version runs from the next check")
    return bool(changed)


# ---------------------------------------------------------------- main loop
def run_once():
    lock = open(HOME / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return  # a conversion is already running
    conf = cfg()
    if self_update(conf):
        return  # launchd starts the worker again within 5 minutes, now on the new code
    d = Drive(creds())
    root = d.folder("ReadAlong")
    ids = {n: d.folder(n, root) for n in ("Inbox", "Library", "Done", "Failed")}
    retry_failed_after_update(d, ids)
    status_id = d.find("status.json", root)
    tried = set()
    def inbox():
        # oldest first; the app can move a book to the front by giving it an earlier modified time
        return sorted([f for f in d.ls(ids["Inbox"]) if f["name"].lower().endswith(".epub") and f["id"] not in tried],
                      key=lambda f: f["modifiedTime"])
    queue = inbox()

    hb = {"s": None, "at": 0, "real": time.time()}  # not "last": run_once uses that name for the progress throttle
    def status(_beat=False, **s):
        nonlocal status_id
        if not _beat:
            hb["real"] = time.time()
        s.update(updated=time.time(), queue=[f["name"] for f in queue], quiet=int(time.time() - hb["real"]))
        heat = thermal()
        if heat:
            s["heat"] = heat
        hb["s"], hb["at"] = dict(s), time.time()
        try:
            status_id = d.put_json("status.json", root, s, status_id)
        except Exception as e:
            log("status update failed:", e)
    # heartbeat: some steps (packaging, encoding, uploading) report no progress for minutes;
    # re-send the last status every minute so the app can tell "slow" from "stuck or asleep"
    beat_stop = threading.Event()
    def beat():
        while not beat_stop.wait(60):
            s = hb["s"]
            if s and s.get("state") in ("converting", "uploading", "updating") and time.time() - hb["at"] > 50:
                s = {k: v for k, v in s.items() if k not in ("updated", "queue", "heat", "quiet")}
                status(_beat=True, **s)
    threading.Thread(target=beat, daemon=True).start()

    if not queue:
        backfill_images(d, ids, status)
        status(state="idle")
        return
    import readalong
    inbox_dir = HOME / "work" / "inbox"; inbox_dir.mkdir(parents=True, exist_ok=True)
    while queue:
        f = queue.pop(0); tried.add(f["id"])
        name = f["name"]
        log("Converting", name)
        status(state="converting", file=name, progress=0, message="Starting", eta=None)
        src = inbox_dir / name
        try:
            d.download(f["id"], src)
            last, meta = [0], {}
            def prog(frac, msg, eta, title=None):
                if title:
                    meta["title"] = title; last[0] = 0
                if time.time() - last[0] > 15:
                    last[0] = time.time(); status(state="converting", file=name, progress=round(frac, 3), message=msg, eta=eta, **meta)
            out, book, cover, work = readalong.convert(src, HOME / "work" / (Path(name).stem + ".readalong.zip"),
                                                        conf["voice"], conf["speed"], progress=prog, log=log)
            status(state="uploading", file=name, progress=1, message="Uploading to Library")
            final_name = f"{book['title']}.readalong.zip"
            props = {"title": book["title"][:100], "author": (book.get("author") or "")[:100],
                     "duration": str(int(book["duration"])), "readalong": "1", "imgv": "1", "upv": "2",
                     # the EPUB's file name, so a spot you gave the book in Up next while it waited carries over
                     "src": name.encode()[:121].decode(errors="ignore")}
            d.upload_big(out, final_name, ids["Library"], "application/zip", props, small_cover(cover))
            d.move(f["id"], ids["Done"], ids["Inbox"])
            out.unlink(missing_ok=True); src.unlink(missing_ok=True)
            import shutil; shutil.rmtree(work, ignore_errors=True)
            log("Finished", final_name)
        except Exception:
            err = traceback.format_exc(); log(err)
            try:
                d.move(f["id"], ids["Failed"], ids["Inbox"])
                d.put_json(name + ".log.txt", ids["Failed"], {"error": err[-4000:]})
            except Exception as e:
                log("could not move failed file:", e)
            status(state="failed", file=name, message=err.strip().splitlines()[-1][:300])
            src.unlink(missing_ok=True)
            if self_update(conf):
                status(state="idle", last=name); return  # restart on the new code before the next book
            queue = inbox()
            continue
        # a long queue can run for hours: pick up converter fixes between books, not only between runs
        if self_update(conf):
            status(state="idle", last=name); return  # launchd starts the worker again within 5 minutes, on the new code
        # re-read the Inbox: picks up books added while converting, and any reordering from the app
        queue = inbox()
    status(state="idle", last=name)


if __name__ == "__main__":
    if "--auth" in sys.argv:
        creds(interactive=True)
        d = Drive(creds()); root = d.folder("ReadAlong")
        for n in ("Inbox", "Library", "Done", "Failed"):
            d.folder(n, root)
        log("Signed in. Drive folders are ready under My Drive/ReadAlong.")
        if "--warm" in sys.argv:
            import readalong; readalong.get_model(); log("Voice model ready.")
    else:
        run_once()
