# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = [
#   "kokoro-onnx>=0.4",
#   "ebooklib>=0.18",
#   "beautifulsoup4>=4.12",
#   "lxml>=5",
#   "av>=12",
#   "numpy",
# ]
# ///
"""
ReadAlong converter - turns a DRM-free EPUB into a ".readalong.zip" book file:
one audio track (AAC) + the book text with sentence timings, for the ReadAlong reader.

Usage (with uv installed):
    uv run readalong.py "Book.epub"                    # whole book
    uv run readalong.py "Book.epub" --chapters 1-2     # just a sample
    uv run readalong.py "Book.epub" --voice am_michael --speed 1.05
    uv run readalong.py --list-voices

Progress is cached per chapter, so if it gets interrupted, run the same command again
and it picks up where it left off.
"""
import argparse, posixpath, hashlib, io, json, os, re, sys, time, urllib.request, warnings, zipfile
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

SR = 24000
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = ["kokoro-v1.0.onnx", "voices-v1.0.bin"]
CACHE = Path(os.environ.get("READALONG_CACHE", Path.home() / ".cache" / "readalong"))

GAP_SENT, GAP_PARA, GAP_CHAPTER = 0.18, 0.45, 1.4
SKIP_TITLES = re.compile(r"^(cover|title( page)?|copyright( page)?|contents|table of contents|also by\b.*|"
                         r"books by\b.*|praise for\b.*|about the (author|authors|publisher)\b.*|"
                         r"next reads?|what.s next.*|newsletter.*|sign up.*)$", re.I)
BLOCKS = ["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "dd", "dt", "figcaption", "caption"]
CONTAINERS = BLOCKS + ["div", "section", "article", "figure", "table"]
MIN_IMAGE_BYTES = 6000          # skip icons, rules and spacer images
MAX_IMAGE_SIDE = 1400           # downscale big magazine photos


# Magazine layout roles, read from element names and class/id names
ROLE_PATTERNS = [
    ("skip",    re.compile(r"(^|[-_ ])(ad|ads|advert\w*|sponsor\w*|promo\w*|subscribe\w*|house-?ad)($|[-_ ])", re.I)),
    ("pull",    re.compile(r"pull-?_?quote|pullout|pull-?out|callout|call-?out|big-?quote|blurb", re.I)),
    ("sidebar", re.compile(r"side-?_?bar|boxout|box-?out|(^|[-_ ])aside($|[-_ ])|infobox|info-?box|panel", re.I)),
]


def layout_role(el):
    """'skip' (ads), 'pull' (pull quote: shown, not read), 'sidebar' (read after the article) or None."""
    for node in [el, *el.parents]:
        if getattr(node, "name", None) in (None, "body", "html", "[document]"):
            break
        if node.name == "aside":
            return "sidebar"
        names = " ".join([*(node.get("class") or []), node.get("id") or "", node.get("epub:type") or ""])
        if not names.strip():
            continue
        for role, rx in ROLE_PATTERNS:
            if rx.search(names):
                return role
    return None


def _norm(t):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", t.lower())).strip()


def arrange_layout(main, sidebars):
    """Pull quotes that repeat the article's own words are shown but not read;
    sidebars move to the end of the article under a label."""
    texts = [_norm(p) for p in main if isinstance(p, str)]
    out = []
    for p in main:
        if isinstance(p, str) and len(p) >= 60:
            n = _norm(p)
            if sum(1 for t in texts if n and n in t) > 1:  # appears inside a longer paragraph too
                out.append({"quote": p}); continue
        out.append(p)
    if sidebars:
        out.append({"label": "Sidebar"})
        out += sidebars
    return out


CREDIT = re.compile(r"^\s*(©|\(c\)\s|copyright\b|(photo(graph)?|illustration|image|art(work)?|cover)s?\s*(by|:|courtesy|credit)|courtesy of\b|credit:)", re.I)
SKIP_DOCS = re.compile(r"(^|/)(masthead|toc|contents|copyright|colophon|nav)[^/]*\.x?html?$", re.I)


def plen(p):
    """Characters of speech in a paragraph (image entries have none)."""
    return len(p) if isinstance(p, str) else 0


def shrink_image(data, media_type):
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(data))
        if max(im.size) <= MAX_IMAGE_SIDE and len(data) < 600_000:
            return data, media_type
        im.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
        b = io.BytesIO()
        if im.mode in ("RGBA", "LA", "P") and "png" in media_type:
            im.save(b, "PNG", optimize=True); return b.getvalue(), "image/png"
        im.convert("RGB").save(b, "JPEG", quality=82); return b.getvalue(), "image/jpeg"
    except Exception:
        return data, media_type


# ---------------------------------------------------------------- EPUB -> text
def find_cover(path, book):
    """Best-effort cover image: EPUB3 cover-image property, OPF <meta name="cover">,
    an image named 'cover', then the first image on the first pages."""
    import ebooklib
    from bs4 import BeautifulSoup
    imgs = [it for it in book.get_items() if it.get_type() in (ebooklib.ITEM_IMAGE, ebooklib.ITEM_COVER)]
    for it in imgs:
        if "cover-image" in (getattr(it, "properties", None) or []):
            return it.get_content()
    try:
        with zipfile.ZipFile(path) as z:
            cont = z.read("META-INF/container.xml").decode("utf-8", "ignore")
            opf = re.search(r'full-path="([^"]+)"', cont).group(1)
            xml = z.read(opf).decode("utf-8", "ignore")
        m = (re.search(r'<meta[^>]*name=["\']cover["\'][^>]*content=["\']([^"\']+)', xml)
             or re.search(r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']cover["\']', xml))
        if m:
            it = book.get_item_with_id(m.group(1))
            if it is not None and it.media_type.startswith("image/"):
                return it.get_content()
    except Exception:
        pass
    for it in imgs:
        if it.get_type() == ebooklib.ITEM_COVER or "cover" in it.get_name().lower():
            return it.get_content()
    by_name = {Path(it.get_name()).name: it for it in imgs}
    for idref, _ in book.spine[:3]:
        doc = book.get_item_with_id(idref)
        if doc is None or doc.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(doc.get_content(), "lxml")
        for tag in soup.find_all(["img", "image"]):
            src = tag.get("src") or tag.get("xlink:href") or tag.get("href")
            if src and Path(src).name in by_name:
                return by_name[Path(src).name].get_content()
    return None


def load_epub(path):
    import ebooklib
    from ebooklib import epub
    from bs4 import BeautifulSoup

    book = epub.read_epub(str(path), options={"ignore_ncx": False})
    meta = lambda k: (book.get_metadata("DC", k) or [[""]])[0][0]
    title, author = meta("title") or Path(path).stem, meta("creator")

    # TOC labels keyed by file name
    toc = {}
    def walk(items):
        for it in items:
            if isinstance(it, tuple):
                sec, kids = it
                if getattr(sec, "href", None):
                    toc.setdefault(sec.href.split("#")[0], sec.title)
                walk(kids)
            elif getattr(it, "href", None):
                toc.setdefault(it.href.split("#")[0], it.title)
    walk(book.toc)
    toc_by_base = {Path(k).name: v for k, v in toc.items()}

    cover = find_cover(path, book)

    meta_text = " ".join(str(v[0]) for k in ("subject", "type") for v in (book.get_metadata("DC", k) or []))
    magazine = bool(re.search(r"\b(no\.|issue|vol\.?|volume)\s*\d+", title or "", re.I)
                    or re.search(r"\b(magazine|periodical|newspaper)s?\b", meta_text, re.I))
    chapters, images = [], {}
    for idref, _ in book.spine:
        item = book.get_item_with_id(idref)
        if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(item.get_content(), "lxml")
        for bad in soup(["script", "style", "nav", "sup"]):
            bad.decompose()
        label = toc_by_base.get(Path(item.get_name()).name)
        if (label and SKIP_TITLES.match(label.strip())) or SKIP_DOCS.search(item.get_name()):
            continue
        if magazine:
            # magazines: the headline on the page is the article title; tables of contents often carry other labels
            h1 = soup.find("h1")
            ht = re.sub(r"\s+", " ", h1.get_text(" ")).strip() if h1 else ""
            if 0 < len(ht) <= 120:
                label = ht
        if label:
            label = re.sub(r"([“\"‘'(])\s+", r"\1", re.sub(r"\s+", " ", label)).strip()
        paras, sidebars, n_img = [], [], 0
        doc_dir = posixpath.dirname(item.get_name())
        for el in soup.find_all(CONTAINERS + ["img", "image"]):
            if el.name in ("img", "image"):
                src = el.get("src") or el.get("xlink:href") or el.get("href")
                if not src or src.startswith("data:"):
                    continue
                href = posixpath.normpath(posixpath.join(doc_dir, src.split("#")[0]))
                img = book.get_item_with_href(href)
                if img is None or len(img.get_content()) < MIN_IMAGE_BYTES:
                    continue
                if href not in images:
                    data, mt = shrink_image(img.get_content(), img.media_type or "image/jpeg")
                    ext = {"image/png": ".png", "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg"}.get(mt, ".jpg")
                    images[href] = (f"img/{len(images):04}{ext}", data)
                entry = {"img": images[href][0], "alt": (el.get("alt") or "").strip()[:300]}
                role = layout_role(el)
                if role == "skip":
                    continue
                dest = sidebars if role == "sidebar" else paras
                if not dest or dest[-1] != entry:
                    dest.append(entry); n_img += 1
                continue
            # text: leaf blocks only (a div counts when it holds text directly and no blocks inside)
            if el.find(CONTAINERS):
                continue
            t = re.sub(r"\s+", " ", el.get_text(" ")).strip()
            t = re.sub(r"\s+([,.;:!?’”)])", r"\1", t)
            if not t:
                continue
            role = layout_role(el)
            if role == "skip":
                continue
            if CREDIT.match(t) or re.search(r"credit", " ".join(el.get("class") or []), re.I):
                paras.append({"caption": t}); continue  # photo credits: shown under the picture, not read
            if role == "pull":
                paras.append({"quote": t}); continue
            dest = sidebars if role == "sidebar" else paras
            if not (dest and dest[-1] == t):
                dest.append(t)
        paras = arrange_layout(paras, sidebars)
        if not any(isinstance(p, str) for p in paras):
            body = soup.body.get_text("\n") if soup.body else ""
            paras += [re.sub(r"\s+", " ", p).strip() for p in body.split("\n") if p.strip()]
        size = sum(plen(p) for p in paras)
        if (size < 40 and not (n_img and label)) or (not label and size < 300):
            continue
        chapters.append({"title": label or "", "paras": paras, "doc": item.get_name()})

    # number untitled chapters
    n = 0
    for ch in chapters:
        n += 1
        if not ch["title"]:
            ch["title"] = f"Chapter {n}"
    return title, author, cover, chapters, {name: data for name, data in images.values()}


_ABBR = r"(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e|Mt|No|Vol|Fig|Inc|Ltd|Co)"

def split_sentences(text):
    out, start = [], 0
    for m in re.finditer(r"[.!?…]+[\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z0-9])", text):
        chunk = text[start:m.end()]
        if re.search(r"\b" + _ABBR + r"\.\s*$", chunk) or re.search(r"\b[A-Z]\.\s*$", chunk):
            continue
        out.append(chunk.strip()); start = m.end()
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    # merge tiny fragments, split very long ones on ; or ,
    merged = []
    for s in out:
        if merged and len(s) < 12:
            merged[-1] += " " + s
        else:
            merged.append(s)
    final = []
    for s in merged:
        while len(s) > 400:
            cut = max(s.rfind("; ", 0, 380), s.rfind(", ", 0, 380))
            if cut < 100:
                break
            final.append(s[:cut + 1]); s = s[cut + 2:]
        final.append(s)
    return final


def speakable(s):
    s = s.replace("—", ", ").replace("–", ", ").replace("…", "...")
    s = re.sub(r"[*_#~]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- TTS
def get_model():
    CACHE.mkdir(parents=True, exist_ok=True)
    for f in MODEL_FILES:
        p = CACHE / f
        if not p.exists():
            print(f"Downloading {f} (one time)...", flush=True)
            urllib.request.urlretrieve(MODEL_URL + f, p.with_suffix(".part"))
            p.with_suffix(".part").rename(p)
    from kokoro_onnx import Kokoro
    return Kokoro(str(CACHE / MODEL_FILES[0]), str(CACHE / MODEL_FILES[1]))


def synth(kokoro, text, voice, speed):
    t = speakable(text)
    if not re.search(r"[A-Za-z0-9]", t):
        return np.zeros(int(SR * 0.3), dtype=np.float32)
    samples, sr = kokoro.create(t, voice=voice, speed=speed, lang="en-us")
    assert sr == SR
    return samples.astype(np.float32)


def silence(sec):
    return np.zeros(int(SR * sec), dtype=np.float32)


# ---------------------------------------------------------------- main
def parse_range(r, n):
    if not r:
        return list(range(n))
    idx = set()
    for part in r.split(","):
        a, _, b = part.partition("-")
        a = int(a); b = int(b) if b else a
        idx.update(range(a - 1, min(b, n)))
    return sorted(i for i in idx if 0 <= i < n)


def encode_aac(pcm_iter, out_path, bitrate=56000):
    import av
    c = av.open(str(out_path), "w", format="mp4")
    st = c.add_stream("aac", rate=SR)
    st.bit_rate = bitrate
    st.layout = "mono"
    pts = 0
    for pcm in pcm_iter:
        for i in range(0, len(pcm), SR * 10):
            block = pcm[i:i + SR * 10]
            fr = av.AudioFrame.from_ndarray(block.reshape(1, -1), format="flt", layout="mono")
            fr.sample_rate = SR; fr.pts = pts; pts += len(block)
            for pkt in st.encode(fr):
                c.mux(pkt)
    for pkt in st.encode(None):
        c.mux(pkt)
    c.close()


def convert(src, out=None, voice="af_heart", speed=1.0, chapters=None, progress=None, log=print):
    """Convert an EPUB to a .readalong.zip. progress(fraction, message) is called after each chapter.
    Returns (out_path, book_dict, cover_bytes)."""
    src = Path(src).expanduser()
    title, author, cover, chs, images = load_epub(src)
    sel = parse_range(chapters, len(chs))
    chs = [chs[i] for i in sel]
    if not chs:
        raise ValueError("No readable chapters found in this EPUB")
    total_chars = max(1, sum(plen(p) for c in chs for p in c["paras"]))
    log(f"{title} - {author}: {len(chs)} chapters, {total_chars:,} characters, voice {voice}")
    if progress:  # tell the caller the book's real title (the app shows it instead of the download's file name)
        try:
            progress(0.0, "Starting", 0, title=title)
        except TypeError:
            pass

    key = hashlib.sha1(f"{src.resolve()}|{src.stat().st_size}|{voice}|{speed}|v3".encode()).hexdigest()[:12]
    work = CACHE / "work" / key
    work.mkdir(parents=True, exist_ok=True)

    kokoro = get_model()
    t0, done_chars, new_chars, last_report = time.time(), 0, 0, 0.0
    for ci, ch in enumerate(chs):
        cid = sel[ci]
        f_pcm, f_js = work / f"ch{cid:04}.f32", work / f"ch{cid:04}.json"
        chars = sum(plen(p) for p in ch["paras"])
        if f_pcm.exists() and f_js.exists():
            done_chars += chars
            continue
        pieces, paras, n = [], [], 0
        for p in ch["paras"]:
            if not isinstance(p, str):
                paras.append(p)  # image, pull quote or label: shown in the text, not read aloud
                if "label" in p:  # breathing room before a sidebar
                    gap = silence(GAP_CHAPTER * 0.6); pieces.append(gap); n += len(gap)
                continue
            row = []
            for s in split_sentences(p):
                audio = synth(kokoro, s, voice, speed)
                row.append([s, n, len(audio)])
                n += len(audio)
                pieces.append(audio)
                gap = silence(GAP_SENT); pieces.append(gap); n += len(gap)
            extra = silence(GAP_PARA - GAP_SENT); pieces.append(extra); n += len(extra)
            paras.append(row)
            # report progress within long chapters too, at most every 15 s (each report is a small Drive write)
            if progress and time.time() - last_report > 15:
                last_report = time.time()
                part = done_chars + sum(plen(q) for q in ch["paras"][:len(paras)])
                el = time.time() - t0; nc = new_chars + part - done_chars
                eta = el / nc * (total_chars - part) if nc else 0
                progress(part / total_chars, f"[{ci + 1}/{len(chs)}] {ch['title'][:40]}", eta)
        tail = silence(GAP_CHAPTER); pieces.append(tail); n += len(tail)
        pcm = np.concatenate(pieces)
        pcm.tofile(f_pcm.with_suffix(".tmp")); f_pcm.with_suffix(".tmp").rename(f_pcm)
        f_js.write_text(json.dumps({"title": ch["title"], "paras": paras, "samples": len(pcm)}))
        done_chars += chars; new_chars += chars
        el = time.time() - t0
        eta = el / new_chars * (total_chars - done_chars) if new_chars else 0
        msg = (f"[{ci + 1}/{len(chs)}] {ch['title'][:40]} - {done_chars / total_chars:.0%} done, "
               f"about {eta / 60:.0f} min left")
        log("  " + msg)
        if progress:
            progress(done_chars / total_chars, msg, eta)

    book = {"format": 1, "title": title, "author": author, "voice": voice, "chapters": []}
    offset = 0
    for cid in sel:
        js = json.loads((work / f"ch{cid:04}.json").read_text())
        ch = {"title": js["title"], "start": round(offset / SR, 3), "paras": []}
        for row in js["paras"]:
            if isinstance(row, dict):
                ch["paras"].append(row); continue
            ch["paras"].append([[s, round((offset + st) / SR, 3), round((offset + st + ln) / SR, 3)]
                                for s, st, ln in row])
        book["chapters"].append(ch)
        offset += js["samples"]
    book["duration"] = round(offset / SR, 3)

    out = Path(out).expanduser() if out else src.with_name(
        re.sub(r"[^\w .-]", "", title).strip() + ".readalong.zip")
    m4a = work / "audio.m4a"
    log("Encoding audio...")
    encode_aac((np.fromfile(work / f"ch{cid:04}.f32", dtype=np.float32) for cid in sel), m4a)

    if progress:
        progress(0.99, "Packaging the book", 0)
    try:
        orig_files = build_original(src, book, [c.get("doc") for c in chs], log=log)
    except Exception as e:
        log("Original layout skipped:", e); orig_files = {}

    tmp = out.with_name(out.name + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        z.writestr("book.json", json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        for name, data in orig_files.items():
            z.writestr(name, data)
        if cover:
            z.writestr("cover.jpg", cover)
        used = {p["img"] for c in book["chapters"] for p in c["paras"] if isinstance(p, dict) and p.get("img") in images}
        for name in sorted(used):
            z.writestr(name, images[name])
        z.write(m4a, "audio.m4a")
    tmp.rename(out)
    h, m = divmod(int(book["duration"] / 60), 60)
    log(f"Done: {out}  ({h}h {m}m of audio, {out.stat().st_size / 1e6:.0f} MB)")
    return out, book, cover, work


# ---------------------------------------------------------------- original layout
# Keeps the publisher's own pages and styles, with every spoken sentence wrapped in
# <span class="rs" data-i="N">, so the app can show the original design and still highlight along.
ORIG_DIR = "orig/"
DROP_TAGS = ["script", "iframe", "object", "embed", "form", "input", "button", "noscript", "audio", "video"]


def _epub_manifest(z):
    from bs4 import BeautifulSoup
    cont = z.read("META-INF/container.xml").decode("utf-8", "ignore")
    opf = re.search(r'full-path="([^"]+)"', cont).group(1)
    x = BeautifulSoup(z.read(opf), "xml")
    base = posixpath.dirname(opf)
    man = {}
    for it in x.find_all("item"):
        man[it.get("id")] = (posixpath.normpath(posixpath.join(base, it.get("href", ""))), it.get("media-type", ""))
    meta = " ".join(t.get_text(" ") for t in x.find_all(["type", "subject"])).lower()
    fixed = bool(x.find("meta", attrs={"property": "rendition:layout"}, string=re.compile("pre-paginated")))
    return man, meta, fixed


def _full_path(z_names, doc_name):
    """ebooklib names are relative to the OPF folder; find the matching path inside the zip."""
    doc_name = doc_name.lstrip("/")
    for n in z_names:
        if n == doc_name or n.endswith("/" + doc_name):
            return n
    return None


def _zip_url(path):
    return "zip:" + ORIG_DIR + path


def _rewrite_css(css, css_path, need):
    def fix(m):
        url = m.group(2).strip()
        if not url or url.startswith(("data:", "http:", "https:", "#")):
            return m.group(0)
        full = posixpath.normpath(posixpath.join(posixpath.dirname(css_path), url.split("#")[0].split("?")[0]))
        need.add(full)
        return f'url("{_zip_url(full)}")'
    css = re.sub(r"@import[^;]+;", "", css)
    css = re.sub(r"position\s*:\s*fixed", "position:absolute", css, flags=re.I)
    return re.sub(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)", fix, css)


def wrap_sentences(soup, root, sents):
    """Wrap each (index, text) sentence in spans inside root, matching on letters and digits only.
    Sentences found out of order (e.g. sidebars read at the end) are searched from the top.
    Returns how many sentences were placed."""
    from bs4 import NavigableString, Comment
    nodes = [t for t in root.find_all(string=True)
             if not isinstance(t, Comment) and t.parent.name not in ("script", "style", "title")
             and not t.find_parent(["sup", "nav"])]  # the converter drops these from the spoken text
    chars, flat = [], []
    for ni, t in enumerate(nodes):
        for oi, ch in enumerate(str(t)):
            if ch.isalnum():
                chars.append((ni, oi)); flat.append(ch.lower())
    flat = "".join(flat)
    cuts, pos, placed = {}, 0, 0
    for idx, text in sents:
        key = "".join(ch.lower() for ch in text if ch.isalnum())
        if not key:
            continue
        k = flat.find(key, pos)
        if 0 <= k and k - pos < 20000:
            pos = k + len(key)
        else:
            k = flat.find(key)
            if k < 0:
                continue
        a, b = k, k + len(key) - 1
        i = a
        while i <= b:
            ni = chars[i][0]; j = i
            while j + 1 <= b and chars[j + 1][0] == ni:
                j += 1
            cuts.setdefault(ni, []).append((chars[i][1], chars[j][1] + 1, idx))
            i = j + 1
        placed += 1
    for ni, lst in cuts.items():
        node, text = nodes[ni], str(nodes[ni])
        pieces, cur = [], 0
        for st, en, idx in sorted(lst):
            st = max(st, cur)
            if en <= st:
                continue
            if st > cur:
                pieces.append(NavigableString(text[cur:st]))
            sp = soup.new_tag("span", attrs={"class": "rs", "data-i": str(idx)})
            sp.string = text[st:en]
            pieces.append(sp); cur = en
        if cur < len(text):
            pieces.append(NavigableString(text[cur:]))
        if pieces:
            node.replace_with(*pieces)
    return placed


def build_original(epub_path, book, docs, log=print):
    """Add original-layout pages to book (in place). docs[i] is the EPUB document for book chapter i.
    Returns {zip path: bytes} of files to store."""
    from bs4 import BeautifulSoup
    files, need = {}, set()
    with zipfile.ZipFile(epub_path) as z:
        names = z.namelist()
        try:
            man, meta, fixed = _epub_manifest(z)
        except Exception:
            meta, fixed = "", False
        idx, total, placed, css_seen = 0, 0, 0, {}
        for ci, ch in enumerate(book["chapters"]):
            sents = []
            for p in ch["paras"]:
                if isinstance(p, list):
                    for s in p:
                        sents.append((idx, s[0])); idx += 1
            doc = docs[ci] if ci < len(docs) else None
            full = _full_path(names, doc) if doc else None
            if not full:
                continue
            soup = BeautifulSoup(z.read(full), "lxml")
            base = posixpath.dirname(full)
            css_list, inline = [], []
            for ln in soup.find_all("link"):
                if "stylesheet" in " ".join(ln.get("rel") or []).lower() and ln.get("href"):
                    cp = posixpath.normpath(posixpath.join(base, ln["href"]))
                    if cp in names:
                        if cp not in css_seen:
                            css_seen[cp] = _rewrite_css(z.read(cp).decode("utf-8", "ignore"), cp, need)
                        css_list.append(_zip_url(cp)[4:])
            for st in soup.find_all("style"):
                inline.append(_rewrite_css(st.get_text(), full, need)); st.decompose()
            body = soup.body or soup
            for t in body.find_all(DROP_TAGS):
                t.decompose()
            for t in body.find_all(True):
                for attr in list(t.attrs):
                    if attr.lower().startswith("on"):
                        del t[attr]
                for attr in ("src", "href", "xlink:href", "poster"):
                    v = t.get(attr)
                    if not v or not isinstance(v, str):
                        continue
                    if t.name == "a" and attr == "href":
                        del t[attr]; continue  # links inside the book would navigate away
                    if v.startswith(("data:", "#")):
                        continue
                    if v.startswith(("http:", "https:")):
                        del t[attr]; continue
                    rp = posixpath.normpath(posixpath.join(base, v.split("#")[0]))
                    if rp in names:
                        need.add(rp); t[attr] = _zip_url(rp)
                if t.get("style"):
                    t["style"] = _rewrite_css(t["style"], full, need)
            total += len(sents)
            placed += wrap_sentences(soup, body, sents)
            cls = " ".join(body.get("class") or []) if body is not soup else ""
            html = f'<div class="epub-body {cls}">' + body.decode_contents() + "</div>"
            name = f"{ORIG_DIR}ch{ci:03}.html"
            files[name] = html.encode("utf-8")
            ch["orig"] = {"html": name, "css": css_list, "style": "\n".join(inline)}
        for cp, css in css_seen.items():
            files[ORIG_DIR + cp] = css.encode("utf-8")
        for rp in sorted(need):
            if rp in names and (ORIG_DIR + rp) not in files:
                data = z.read(rp)
                if rp.lower().endswith((".jpg", ".jpeg", ".png")) and len(data) > 600_000:
                    data = shrink_image(data, "image/png" if rp.lower().endswith(".png") else "image/jpeg")[0]
                files[ORIG_DIR + rp] = data
    if not any("orig" in c for c in book["chapters"]):
        return {}
    magazine = fixed or bool(re.search(r"\b(magazine|periodical|newspaper)s?\b", meta)) \
        or bool(re.search(r"\b(no\.|issue|vol\.?|volume)\s*\d+", book.get("title", ""), re.I))
    book["layout"] = {"original": True, "fixed": fixed, "magazine": magazine,
                      "matched": round(placed / max(1, total), 3)}
    log(f"Original layout: {placed}/{total} sentences placed on the publisher's pages")
    return files


def match_chapters(book, chs):
    """Pair each chapter of a converted book with the EPUB chapter it came from:
    by title first, then by its opening sentence (titles can change between converter versions)."""
    by_title = {}
    for c in chs:
        by_title.setdefault(c["title"], c)
    firsts = [(_norm(next((p for p in c["paras"] if isinstance(p, str)), ""))[:400], c) for c in chs]
    out = []
    for ch in book["chapters"]:
        hit = by_title.get(ch["title"])
        if hit is None:
            first = next((p for p in ch["paras"] if isinstance(p, list) and p), None)
            key = _norm(first[0][0])[:80] if first else ""
            if len(key) > 8:
                hit = next((c for t, c in firsts if key in t), None)
        out.append(hit)
    return out


def _ptext(para):
    return _norm(" ".join(x[0] for x in para)) if isinstance(para, list) else None


def add_images(old_zip, epub_path, out_zip):
    """Slot pictures from the EPUB into an already converted book without touching its audio.
    Each image goes after the paragraph it follows in the EPUB. Returns the number of images added."""
    with zipfile.ZipFile(old_zip) as zin:
        book = json.loads(zin.read("book.json"))
        if any(isinstance(p, dict) and "img" in p for c in book["chapters"] for p in c["paras"]):
            return 0  # already has images
        _, _, cover, chapters, images = load_epub(epub_path)
        pairs = match_chapters(book, chapters)
        used, added = {}, 0
        for ch, new in zip(book["chapters"], pairs):
            if not new or not any(isinstance(p, dict) and "img" in p for p in new["paras"]):
                continue
            old = ch["paras"]
            olds = [_ptext(p) for p in old]
            j, inserts, hits, texts = 0, [], 0, 0   # j = index in old paras after the last matched text
            for p in new["paras"]:
                if isinstance(p, str):
                    n = _norm(p); texts += 1
                    for k in range(j, min(j + 40, len(olds))):
                        if olds[k] and (olds[k] == n or (len(n) > 30 and olds[k].startswith(n[:60]))):
                            j = k + 1; hits += 1; break
                elif "img" in p:
                    inserts.append((j, p))
            if texts and hits < texts * 0.5:
                continue  # chapter text doesn't line up; leave this chapter as it was
            for pos, img in reversed(inserts):
                old.insert(pos, img); used[img["img"]] = images[img["img"]]; added += 1
        if not added:
            return 0
        book["format"] = 2
        tmp = Path(str(out_zip) + ".part")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            z.writestr("book.json", json.dumps(book, ensure_ascii=False, separators=(",", ":")))
            names = zin.namelist()
            if "cover.jpg" in names:
                z.writestr("cover.jpg", zin.read("cover.jpg"))
            elif cover:
                z.writestr("cover.jpg", cover)
            for name in sorted(used):
                z.writestr(name, used[name])
            with zin.open("audio.m4a") as src, z.open(zipfile.ZipInfo("audio.m4a"), "w", force_zip64=True) as dst:
                while True:
                    chunk = src.read(8 << 20)
                    if not chunk:
                        break
                    dst.write(chunk)
        tmp.rename(out_zip)
        return added


def add_original(old_zip, epub_path, out_zip, log=print):
    """Add original-layout pages to an already converted book (audio untouched). Returns sentences placed."""
    with zipfile.ZipFile(old_zip) as zin:
        book = json.loads(zin.read("book.json"))
        if (book.get("layout") or {}).get("original"):
            return 0
        chs = load_epub(epub_path)[3]
        files = build_original(epub_path, book, [c["doc"] if c else None for c in match_chapters(book, chs)], log=log)
        if not files:
            return 0
        tmp = Path(str(out_zip) + ".part")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            z.writestr("book.json", json.dumps(book, ensure_ascii=False, separators=(",", ":")))
            for name, data in files.items():
                z.writestr(name, data)
            for name in zin.namelist():
                if name == "book.json" or name in files:
                    continue
                if name == "audio.m4a":
                    with zin.open(name) as src, z.open(zipfile.ZipInfo(name), "w", force_zip64=True) as dst:
                        while True:
                            chunk = src.read(8 << 20)
                            if not chunk:
                                break
                            dst.write(chunk)
                else:
                    z.writestr(name, zin.read(name))
        tmp.rename(out_zip)
        return round(book["layout"]["matched"] * 100)


def main():
    ap = argparse.ArgumentParser(description="EPUB -> ReadAlong book file")
    ap.add_argument("epub", nargs="?")
    ap.add_argument("-o", "--out", help="output file (default: next to the EPUB)")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--chapters", help="e.g. 1-3 or 1,4,7 (default: all)")
    ap.add_argument("--list-voices", action="store_true")
    ap.add_argument("--list-chapters", action="store_true")
    a = ap.parse_args()

    if a.list_voices:
        k = get_model()
        print("\n".join(v for v in sorted(k.get_voices()) if v[:2] in ("af", "am", "bf", "bm")))
        return
    if not a.epub:
        ap.error("give an EPUB file")
    if a.list_chapters:
        for i, c in enumerate(load_epub(Path(a.epub).expanduser())[3], 1):
            print(f"{i:3}  {c['title'][:50]:50}  {sum(map(plen, c['paras'])):>7} chars")
        return
    convert(a.epub, a.out, a.voice, a.speed, a.chapters)


if __name__ == "__main__":
    main()
