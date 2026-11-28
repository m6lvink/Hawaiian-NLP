import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

experiment_root = Path(__file__).resolve().parent
base_url = "https://wehe.hilo.hawaii.edu/"


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


class Node:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    def text(self):
        return "".join(c.text() if isinstance(c, Node) else c for c in self.children)

    def find(self, tag=None, cls=None):
        out = []
        for child in self.children:
            if isinstance(child, Node):
                if (tag is None or child.tag == tag) and (
                    cls is None or cls in child.attrs.get("class", "").split()
                ):
                    out.append(child)
                out.extend(child.find(tag, cls))
        return out


class DOM(HTMLParser):
    VOID = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.current = self.root
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)
        if tag not in self.VOID:
            self.current = node
        elif tag == "br":
            self.current.children.append("\n")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        node = self.current
        while node.parent is not None:
            if node.tag == tag:
                self.current = node.parent
                if tag in {"p", "li", "div"}:
                    self.current.children.append("\n")
                return
            node = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


def clean(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def pagination(html):
    inputs = DOM(html).root.find("input")
    pages = [
        int(n.attrs["max"])
        for n in inputs
        if n.attrs.get("name") == "page" and n.attrs.get("max", "").isdigit()
    ]
    if not pages:
        raise ValueError("Missing pagination: refusing to treat an error page as a dataset")
    return max(pages)


def validate_page(html, page, expected=None):
    """Check a page is the one asked for and has entries. Returns the total page count."""
    total = pagination(html)
    current = {
        int(n.attrs["value"])
        for n in DOM(html).root.find("input")
        if n.attrs.get("name") == "page" and n.attrs.get("value", "").isdigit()
    }
    if current != {page}:
        raise ValueError(f"Expected page {page}, received {sorted(current)}")
    if expected is not None and total != expected:
        raise ValueError("Pagination changed during collection")
    if not parse_page(html, page):
        raise ValueError("Page has no dictionary entries")
    return total


def section_classes(node):
    classes = set()
    while node is not None:
        classes.update(node.attrs.get("class", "").split())
        node = node.parent
    return classes


def english_text(node):
    """English text of a definition, cut off before any "literally" explanation."""
    if isinstance(node, str):
        return node
    classes = node.attrs.get("class", "").split()
    if any(c.startswith("defs-") for c in classes):
        return ""
    if node.tag in {"em", "i"} and re.fullmatch(r"\s*literally\s*[,.:]?\s*", node.text(), re.I):
        return " LITERAL_BOUNDARY "
    text = "".join(english_text(c) for c in node.children)
    if node.tag in {"p", "li", "div"}:
        text = re.split(r"LITERAL_BOUNDARY|\bliterally\b", text, flags=re.I)[0]
    return text


def parse_page(html, page):
    """Pull every dictionary entry on one results page into a record with its flags."""
    root = DOM(html).root
    rows = []
    for article in root.find("article", "w2w2"):
        heads, definitions = article.find(cls="headword"), article.find(cls="definition")
        flags = []
        if not heads or not definitions:
            flags.append("missing_fields")
        head = clean(heads[0].text()) if heads else ""
        definition = definitions[0] if definitions else Node()
        original = definition.text().strip()
        
        literal_nodes = [
            n
            for tag in ("em", "i")
            for n in definition.find(tag)
            if re.fullmatch(r"\s*literally\s*[,.:]?\s*", n.text(), re.I)
        ]
        literals, headword_literals, literal_contexts = [], [], []
        for node in literal_nodes:
            parent = node.parent
            while parent.parent and parent.tag not in {"p", "li", "div"}:
                parent = parent.parent
            text = clean(parent.text())
            m = re.search(r"\bliterally\s*[,.:]?\s*(.+)", text, re.I)
            if m:
                value = m.group(1).strip()
                literals.append(value)
                context = (
                    "example_or_related"
                    if any(c.startswith("defs-") for c in section_classes(node))
                    else "headword"
                )
                literal_contexts.append(dict(text=value, context=context))
                if context == "headword":
                    headword_literals.append(value)
        literals = list(dict.fromkeys(literals))
        english = clean(english_text(definition))
        if literals and not headword_literals:
            flags.append("literal_only_in_example_or_related")
        if not literals:
            flags.append(
                "incidental_mention"
                if re.search(r"\bliterally\b", original, re.I)
                else "no_literal_label"
            )
        if len(literals) > 1:
            flags.append("multiple_literal_explanations")
        if any(len(x.split(". ")) > 1 for x in literals):
            flags.append("literal_boundary_review")
        if " " in head:
            flags.append("phrase")
        dictionaries = article.find(cls="dictionary")
        dictionary = clean(dictionaries[0].text()) if dictionaries else ""
        if any(c in article.attrs.get("class", "").split() for c in ("pp", "cl")):
            flags.append("place_name")
        if not english:
            flags.append("missing_english")
        links = article.find("a", "permalink")
        direction = (
            "english_to_hawaiian"
            if "en" in article.attrs.get("class", "").split()
            else "hawaiian_to_english"
        )
        hawaiian = head
        if direction == "english_to_hawaiian":
            flags.append("english_headword")
            hawaiian, english = "", head
        rows.append(
            dict(
                entry_id=article.attrs.get("id"),
                source_headword=head,
                direction=direction,
                hawaiian=hawaiian,
                english=english,
                headword_literals=list(dict.fromkeys(headword_literals)),
                literal_contexts=literal_contexts,
                literally=literals,
                dictionary=dictionary,
                source_url=links[0].attrs.get("href")
                if links
                else f"{base_url}?q=literally&ds=1&page={page}",
                pages=[page],
                original_definition=original,
                flags=flags,
            )
        )
    return rows


def download(root=experiment_root, interval=2, attempts=3, fetch=None, sleep=time.sleep):
    """Download every Wehewehe results page for "literally" into cache/.

    Each page is checked and its checksum saved in manifest.json, and cached pages are
    reused. Returns the manifest.
    """
    root = Path(root)
    cache = root / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"pages": {}}
    manifest.update(query="literally", source=base_url, complete=False)
    write_json(manifest_path, manifest)
    last_request = None

    def get(page):
        nonlocal last_request
        path = cache / f"{page:03d}.html"
        if path.exists():
            html = path.read_bytes().decode("utf-8")
            validate_page(html, page, manifest.get("expected_pages"))
            recorded = manifest["pages"].get(str(page), {}).get("sha256")
            if recorded and hashlib.sha256(html.encode()).hexdigest() != recorded:
                raise ValueError("Cache checksum mismatch")
            return html
        url = f"{base_url}?q=literally&ds=1&page={page}"
        for attempt in range(attempts):
            try:
                if last_request is not None:
                    sleep(max(0, interval - (time.monotonic() - last_request)))
                last_request = time.monotonic()
                if fetch:
                    html = fetch(url)
                else:
                    request = Request(url, headers={"User-Agent": "LocalAcademicCompoundStudy/1.0"})
                    with urlopen(request, timeout=45) as response:
                        html = response.read().decode("utf-8")
                validate_page(html, page, manifest.get("expected_pages"))
                temp = path.with_suffix(".tmp")
                temp.write_text(html, encoding="utf-8")
                temp.replace(path)
                manifest["pages"][str(page)] = {
                    "url": url,
                    "sha256": hashlib.sha256(html.encode()).hexdigest(),
                    "fetched_at": datetime.now(UTC).isoformat(),
                }
                write_json(manifest_path, manifest)
                return html
            except Exception as exc:
                if attempt == attempts - 1:
                    manifest["pages"][str(page)] = {"url": url, "error": str(exc)}
                    write_json(manifest_path, manifest)
                    raise
                sleep(2 ** (attempt + 1))

    total = pagination(get(1))
    manifest["expected_pages"] = total
    failures = []
    for page in range(1, total + 1):
        try:
            get(page)
            print(f"page {page}/{total}", flush=True)
        except Exception as exc:
            failures.append(page)
            print(f"FAILED page {page}: {exc}", flush=True)
    manifest["missing_pages"] = failures
    manifest["complete"] = not failures
    write_json(manifest_path, manifest)
    return manifest


def parse_cache(root=experiment_root):
    """Parse all cached pages into dataset.json and write a parse_audit.json summary.

    Duplicate entries are merged; conflicting ones are listed in the audit.
    """
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text())
    records, missing, duplicates, conflicts = {}, [], 0, []
    page_counts = {}
    for page in range(1, manifest["expected_pages"] + 1):
        path = root / "cache" / f"{page:03d}.html"
        if not path.exists():
            missing.append(page)
            continue
        html = path.read_bytes().decode("utf-8")
        validate_page(html, page, manifest["expected_pages"])
        recorded = manifest["pages"].get(str(page), {}).get("sha256")
        if recorded and hashlib.sha256(html.encode()).hexdigest() != recorded:
            raise ValueError(f"Cache checksum mismatch on page {page}")
        rows = parse_page(html, page)
        page_counts[str(page)] = len(rows)
        for row in rows:
            key = row["entry_id"] or f"missing-id-{page}-{len(records)}"
            if key in records:
                duplicates += 1
                if any(
                    records[key][k] != row[k]
                    for k in ("hawaiian", "original_definition", "dictionary")
                ):
                    conflicts.append(key)
                records[key]["pages"].append(page)
            else:
                records[key] = row
    data = list(records.values())
    write_json(root / "dataset.json", data)
    audit = dict(
        expected_pages=manifest["expected_pages"],
        parsed_pages=len(page_counts),
        missing_pages=missing,
        page_counts=page_counts,
        unique_entries=len(data),
        duplicate_occurrences=duplicates,
        conflicting_ids=conflicts,
        flags=dict(Counter(f for r in data for f in r["flags"])),
        complete=manifest.get("complete", False) and not missing and not conflicts,
    )
    write_json(root / "parse_audit.json", audit)
    print(
        json.dumps(
            {k: v for k, v in audit.items() if k != "page_counts"}, ensure_ascii=False, indent=2
        )
    )
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["download", "parse"])
    args = parser.parse_args()
    if args.command == "download":
        if not download()["complete"]:
            raise SystemExit(1)
    else:
        parse_cache()
