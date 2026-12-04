"""doc-meta: who made this document, on what, and when?

Reads author / last-modified-by / company / software / dates / template paths out of
Office files (docx, xlsx, pptx, odt …) and PDFs. Sweeps whole folders and lists every
unique name and username it found, which is how leaked docs give away staff names.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

__version__ = "0.1.0"
OFFICE = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".dotx"}
ODF = {".odt", ".ods", ".odp"}

CORE = {"creator": "author", "lastModifiedBy": "last_modified_by", "created": "created", "modified": "modified",
        "title": "title", "subject": "subject", "description": "comments", "keywords": "keywords",
        "lastPrinted": "last_printed", "revision": "revision"}
APP = {"Application": "software", "AppVersion": "app_version", "Company": "company", "Manager": "manager",
       "Template": "template", "TotalTime": "edit_minutes"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def office(path: Path) -> dict:
    out: dict = {}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for part, table in (("docProps/core.xml", CORE), ("docProps/app.xml", APP)):
            if part in names:
                for el in ET.fromstring(z.read(part)).iter():
                    k = table.get(_local(el.tag))
                    if k and el.text and el.text.strip():
                        out[k] = el.text.strip()
        # word: tracked changes and comments carry author names too
        people = Counter()
        for part in ("word/document.xml", "word/comments.xml", "word/people.xml"):
            if part in names:
                people.update(re.findall(r'w(?:15)?:author="([^"]+)"', z.read(part).decode("utf-8", "replace")))
        if people:
            out["revision_authors"] = sorted(people)
        if "word/settings.xml" in names:
            m = re.search(r'attachedTemplate[^>]*r:id="([^"]+)"', z.read("word/settings.xml").decode("utf-8", "replace"))
            if m and "word/_rels/settings.xml.rels" in names:
                rel = z.read("word/_rels/settings.xml.rels").decode("utf-8", "replace")
                t = re.search(rf'Id="{m.group(1)}"[^>]*Target="([^"]+)"', rel)
                if t:
                    out["template_path"] = t.group(1)  # often a full path incl. windows username
        media = [n for n in names if "/media/" in n]
        if media:
            out["embedded_media"] = len(media)
    return out


def odf(path: Path) -> dict:
    out: dict = {}
    with zipfile.ZipFile(path) as z:
        if "meta.xml" not in z.namelist():
            return out
        table = {"initial-creator": "author", "creator": "last_modified_by", "creation-date": "created", "date": "modified",
                 "generator": "software", "title": "title", "editing-duration": "edit_time", "editing-cycles": "revision"}
        for el in ET.fromstring(z.read("meta.xml")).iter():
            k = table.get(_local(el.tag))
            if k and el.text:
                out[k] = el.text.strip()
    return out


def _pdf_str(raw: bytes) -> str:
    raw = raw.strip()
    if raw.startswith(b"<") and raw.endswith(b">"):
        try:
            raw = bytes.fromhex(raw[1:-1].decode())
        except ValueError:
            return ""
    elif raw.startswith(b"(") and raw.endswith(b")"):
        raw = re.sub(rb"\\([()\\])", rb"\1", raw[1:-1])
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    return raw.decode("latin-1")


def pdf_date(s: str) -> str:
    m = re.match(r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?([Z+-])?(\d{2})?'?(\d{2})?", s)
    if not m:
        return s
    y, mo, d, h, mi, se, z, oh, om = m.groups()
    out = f"{y}-{mo or '01'}-{d or '01'}T{h or '00'}:{mi or '00'}:{se or '00'}"
    if z == "Z":
        out += "Z"
    elif z and oh:
        out += f"{z}{oh}:{om or '00'}"
    return out


def pdf(path: Path) -> dict:
    data = path.read_bytes()
    out: dict = {}
    keys = {b"Author": "author", b"Creator": "software", b"Producer": "producer", b"Title": "title",
            b"Subject": "subject", b"Keywords": "keywords", b"CreationDate": "created", b"ModDate": "modified"}
    for k, name in keys.items():
        m = re.search(rb"/" + k + rb"\s*(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>)", data)
        if m:
            v = _pdf_str(m.group(1)).strip()
            if v:
                out[name] = pdf_date(v) if name in ("created", "modified") else v
    # XMP packet (newer PDFs), creator tool + document id
    x = re.search(rb"<x:xmpmeta[\s\S]*?</x:xmpmeta>", data)
    if x:
        xs = x.group(0).decode("utf-8", "replace")
        for tag, name in (("xmp:CreatorTool", "software"), ("pdf:Producer", "producer"), ("xmpMM:DocumentID", "document_id")):
            m = re.search(rf"<{tag}>([^<]+)</{tag}>|{tag}=\"([^\"]+)\"", xs)
            if m and name not in out:
                out[name] = (m.group(1) or m.group(2)).strip()
        m = re.search(r"<dc:creator>[\s\S]*?<rdf:li>([^<]+)</rdf:li>", xs)
        if m and "author" not in out:
            out["author"] = m.group(1).strip()
    out["pages"] = len(re.findall(rb"/Type\s*/Page[^s]", data)) or None
    return {k: v for k, v in out.items() if v}


def read(path: str | Path) -> dict:
    p = Path(path)
    ext = p.suffix.lower()
    try:
        meta = office(p) if ext in OFFICE else odf(p) if ext in ODF else pdf(p) if ext == ".pdf" else None
    except (zipfile.BadZipFile, ET.ParseError, OSError) as e:
        return {"file": str(p), "error": str(e)}
    if meta is None:
        return {"file": str(p), "error": "unsupported type"}
    return {"file": str(p), **meta}


def people(rows: list[dict]) -> Counter:
    c = Counter()
    for r in rows:
        for k in ("author", "last_modified_by", "manager"):
            if r.get(k):
                c[r[k]] += 1
        for a in r.get("revision_authors", []):
            c[a] += 1
        m = re.search(r"[\\/](?:Users|Documents and Settings|home)[\\/]([^\\/]+)", r.get("template_path", ""), re.I)
        if m:
            c[m.group(1) + " (from file path)"] += 1
    return c


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="doc-meta", description="document metadata for investigations")
    ap.add_argument("paths", nargs="+", help="files or folders")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    exts = OFFICE | ODF | {".pdf"}
    files = []
    for p in map(Path, a.paths):
        files += sorted(f for f in p.rglob("*") if f.suffix.lower() in exts) if p.is_dir() else [p]
    rows = [read(f) for f in files]
    if a.json:
        print(json.dumps({"files": rows, "people": people(rows).most_common()}, indent=2, ensure_ascii=False)); return 0
    for r in rows:
        print(f"\n{r['file']}")
        for k, v in r.items():
            if k != "file":
                print(f"  {k:<18}{', '.join(v) if isinstance(v, list) else v}")
    ppl = people(rows)
    if len(rows) > 1 and ppl:
        print("\npeople across all files")
        for n, c in ppl.most_common():
            print(f"  {c:>3}×  {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
