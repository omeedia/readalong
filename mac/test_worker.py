"""Dry run of the Mac converter's Inbox loop with Drive and speech faked out.

Run before pushing any change to worker.py or readalong.py:   python3 mac/test_worker.py
It exercises status updates, the progress throttle, packaging, upload and the move to Done,
which is where a slip would otherwise only show up hours into a real conversion on the Mac.
"""
import os, sys, tempfile, time, types
from pathlib import Path

home = Path(tempfile.mkdtemp())
(home / "work").mkdir()
os.environ["READALONG_HOME"] = str(home)
sys.path.insert(0, str(Path(__file__).parent))
sys.modules.setdefault("kokoro_onnx", types.SimpleNamespace(Kokoro=object))
import worker, readalong  # noqa: E402

calls = []
class FakeDrive:
    def __init__(self, *a):
        self.inbox = [{"id": "e1", "name": "Book.epub", "modifiedTime": "2025-01-01T00:00:00Z", "size": "10"}]
        # a book that failed on a converter bug: retried once after an update
        self.failed = [{"id": "e2", "name": "Old.epub", "modifiedTime": "2025-01-02T00:00:00Z", "size": "10"},
                       {"id": "l2", "name": "Old.epub.log.txt", "modifiedTime": "2025-01-02T00:00:00Z"}]
    def folder(self, n, parent=None): return "F_" + n
    def find(self, n, parent=None): return None
    def ls(self, fid, *a, **k): return list(self.inbox) if fid == "F_Inbox" else list(self.failed) if fid == "F_Failed" else []
    def req(self, method, url, **k):
        calls.append(("req", method, url.rsplit("/", 1)[-1]))
        return types.SimpleNamespace(json=lambda: {"error": "Traceback...\nKeyError: 'img'\n"})
    def download(self, fid, path, *a, **k): Path(path).write_bytes(b"x")
    def move(self, fid, to, frm):
        calls.append(("move", fid, to))
        moved = [f for f in self.inbox + self.failed if f["id"] == fid]
        self.inbox = [f for f in self.inbox if f["id"] != fid]; self.failed = [f for f in self.failed if f["id"] != fid]
        if to == "F_Inbox": self.inbox += moved
    def put_json(self, name, parent, obj, fid=None):
        calls.append(("json", name, obj.get("state"), obj.get("error"))); return "j1"
    def __getattr__(self, n): return lambda *a, **k: (calls.append((n,)) or "u1")

def fake_convert(src, out, voice, speed, chapters=None, progress=None, log=print):
    progress(0.0, "Starting", 0, title="Book")
    progress(0.5, "[1/2] One", 100)
    progress(0.99, "Packaging the book", 0)
    Path(out).write_bytes(b"zip")
    cache = Path(tempfile.mkdtemp())  # the real converter returns that book's own audio cache, which the worker deletes
    return out, {"title": "Book", "author": "A", "duration": 100.0, "chapters": []}, b"", cache

worker.Drive = FakeDrive
worker.creds = lambda *a, **k: None
worker.cfg = lambda: {"voice": "af_heart", "speed": 1.0}
worker.self_update = lambda conf: False
worker.backfill_images = lambda *a, **k: None
readalong.convert = fake_convert
worker.run_once()

assert ("move", "e1", "F_Done") in calls, f"book did not reach Done: {calls}"
assert ("move", "e2", "F_Inbox") in calls and ("move", "e2", "F_Done") in calls, f"bug-failed book was not retried: {calls}"
assert not any(c[0] == "json" and c[1].endswith(".log.txt") for c in calls), f"conversion failed: {calls}"
print("ok: Inbox → convert → upload → Done, and a bug-failed book retried after an update")
