#!/usr/bin/env python3
"""Site checks for the xHain website (functional and accessibility).

Builds the site with Hugo into a temp folder and checks the output:
build without errors, accessibility (one h1, alt texts, skip link, menu button
with aria-expanded, link names, duplicate ids), dead internal links, map and
space map markup, required CSS/JS rules, files, and matching i18n keys DE/EN.

Python standard library only. Console output is German on purpose (the
maintainer reads it); keep code comments in English.

Usage (from the repo root):
    python3 tests/check_site.py              # build and check
    python3 tests/check_site.py --dir public # check an existing build
    python3 tests/check_site.py --strict     # warnings count as errors

Per-page expectations: tests/site-checks.json.
Exit code 0 = OK, 1 = errors found, 2 = build failed.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(ROOT, "tests", "site-checks.json")
BASE_URL = "https://x-hain.de"  # from config.toml (canonifyurls = true)

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "source", "track", "wbr"}


# --------------------------------------------------------------------------
# Minimal DOM tree built with html.parser
# --------------------------------------------------------------------------

class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "text", "line")

    def __init__(self, tag, attrs=None, parent=None, line=0):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []
        self.parent = parent
        self.text = ""
        self.line = line

    def classes(self):
        return self.attrs.get("class", "").split()

    def iter(self):
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.iter()

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent

    def hidden_from_at(self):
        """True if the element or an ancestor has aria-hidden="true"."""
        for node in [self] + list(self.ancestors()):
            if node.attrs.get("aria-hidden") == "true":
                return True
        return False

    def accessible_text(self):
        """Rough approximation of the accessible name: aria-label, else text + img alt."""
        if self.attrs.get("aria-label"):
            return self.attrs["aria-label"].strip()
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif child.attrs.get("aria-hidden") == "true":
                continue
            elif child.tag == "img":
                parts.append(child.attrs.get("alt") or "")
            else:
                parts.append(child.accessible_text())
        return " ".join(" ".join(parts).split())


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current, self.getpos()[0])
        self.current.children.append(node)
        if tag not in VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.current, self.getpos()[0])
        self.current.children.append(node)

    def handle_endtag(self, tag):
        node = self.current
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self.current = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


def parse_html(path):
    builder = TreeBuilder()
    with open(path, encoding="utf-8") as fh:
        builder.feed(fh.read())
    return builder.root


# --------------------------------------------------------------------------
# Simple CSS selectors: tag, #id, .class, [attr], [attr=value],
# compounds of these and the descendant combinator (space). Nothing else.
# --------------------------------------------------------------------------

SIMPLE_RE = re.compile(r"([a-zA-Z0-9]+)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:=\"?([^\]\"]*)\"?)?\]")


def parse_simple(sel):
    tag, ids, classes, attrs = None, [], [], []
    for m in SIMPLE_RE.finditer(sel):
        if m.group(1):
            tag = m.group(1).lower()
        elif m.group(2):
            ids.append(m.group(2))
        elif m.group(3):
            classes.append(m.group(3))
        elif m.group(4):
            attrs.append((m.group(4), m.group(5)))
    return tag, ids, classes, attrs


def matches_simple(node, simple):
    tag, ids, classes, attrs = simple
    if tag and node.tag != tag:
        return False
    if any(node.attrs.get("id") != i for i in ids):
        return False
    node_classes = node.classes()
    if any(c not in node_classes for c in classes):
        return False
    for name, value in attrs:
        if name not in node.attrs:
            return False
        if value is not None and node.attrs.get(name) != value:
            return False
    return True


def select(root, selector):
    parts = [parse_simple(p) for p in selector.split()]
    found = []
    for node in root.iter():
        if not matches_simple(node, parts[-1]):
            continue
        idx = len(parts) - 2
        for anc in node.ancestors():
            if idx < 0:
                break
            if matches_simple(anc, parts[idx]):
                idx -= 1
        if idx < 0:
            found.append(node)
    return found


# --------------------------------------------------------------------------
# Result collection
# --------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.passed = 0

    def ok(self):
        self.passed += 1

    def error(self, where, msg):
        self.errors.append("%s: %s" % (where, msg))

    def warn(self, where, msg):
        self.warnings.append("%s: %s" % (where, msg))

    def check(self, cond, where, msg):
        if cond:
            self.ok()
        else:
            self.error(where, msg)
        return cond


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def build_site(dest):
    if not shutil.which("hugo"):
        print("FEHLER: hugo nicht gefunden (brew install hugo).")
        sys.exit(2)
    cmd = ["hugo", "--source", ROOT, "--destination", dest, "--cleanDestinationDir"]
    print("Baue Seite: " + " ".join(cmd))
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True)
    lines = proc.stdout.splitlines()
    errors = [l for l in lines if l.startswith("ERROR") or " ERROR " in l]
    if proc.returncode != 0 or errors:
        print(proc.stdout)
        print("FEHLER: Hugo-Build fehlgeschlagen (Exit-Code %d)." % proc.returncode)
        sys.exit(2)
    warnings = [l for l in lines if l.startswith("WARN")
                and "@import" not in l and "deprecat" not in l.lower()]
    for w in warnings:
        print("  Hugo-Warnung: " + w)
    print("Build OK.\n")


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def resolve_internal(site, href):
    """Return the output file path for an internal link, or None if external."""
    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if href.startswith(BASE_URL):
        href = href[len(BASE_URL):] or "/"
    elif href.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", href):
        return None
    elif not href.startswith("/"):
        return None  # relative links do not occur with canonifyurls = true
    path = unquote(urlsplit(href).path)
    target = os.path.join(site, path.lstrip("/"))
    if path.endswith("/"):
        target = os.path.join(target, "index.html")
    elif os.path.isdir(target):
        target = os.path.join(target, "index.html")
    return target


def check_page(site, rel, root, report, ignore_prefixes, link_cache):
    where = rel

    # Language
    html = next((n for n in root.iter() if n.tag == "html"), None)
    report.check(html is not None and html.attrs.get("lang"), where,
                 "<html> ohne lang-Attribut")

    # Exactly one h1
    h1 = select(root, "h1")
    report.check(len(h1) == 1, where,
                 "genau eine h1 erwartet, gefunden: %d" % len(h1))

    # Heading order: no skipped levels (warning only)
    last = 0
    for node in root.iter():
        if re.fullmatch(r"h[1-6]", node.tag):
            level = int(node.tag[1])
            if last and level > last + 1:
                report.warn(where, "Überschrift springt von h%d auf h%d (Zeile %d): %s"
                            % (last, level, node.line, node.accessible_text()[:50]))
            last = level

    # Every image needs an alt attribute
    for img in select(root, "img"):
        report.check("alt" in img.attrs, where,
                     "Bild ohne alt-Attribut: %s (Zeile %d)"
                     % (img.attrs.get("src"), img.line))

    # Unique ids
    seen = {}
    for node in root.iter():
        nid = node.attrs.get("id")
        if nid:
            seen[nid] = seen.get(nid, 0) + 1
    dupes = [i for i, c in seen.items() if c > 1]
    report.check(not dupes, where, "doppelte IDs: %s" % ", ".join(dupes))

    # Skip link to content
    skip = select(root, "a.skip-link")
    if report.check(len(skip) == 1, where, "Sprunglink a.skip-link fehlt"):
        target = skip[0].attrs.get("href", "").lstrip("#")
        report.check(target in seen, where,
                     "Sprunglink zeigt auf fehlende ID #%s" % target)

    # Main navigation and menu button
    nav = select(root, "nav#main-navigation")
    if report.check(len(nav) == 1, where, "nav#main-navigation fehlt"):
        report.check(nav[0].attrs.get("aria-label"), where,
                     "Hauptnavigation ohne aria-label")
        toggle = select(nav[0], "button.nav-toggle")
        if report.check(len(toggle) == 1, where, "Menü-Button button.nav-toggle fehlt"):
            t = toggle[0]
            report.check(t.attrs.get("type") == "button", where,
                         "Menü-Button ohne type=\"button\"")
            report.check(t.attrs.get("aria-expanded") == "false", where,
                         "Menü-Button: aria-expanded=\"false\" fehlt")
            report.check(t.attrs.get("aria-controls") in seen, where,
                         "Menü-Button: aria-controls zeigt auf fehlende ID")
        menu = select(nav[0], "ul#main-menu")
        if report.check(len(menu) == 1, where, "ul#main-menu fehlt"):
            report.check("style" not in menu[0].attrs, where,
                         "Menü hat Inline-Style (Auf-/Zuklappen gehört in CSS-Klassen)")
            items = select(menu[0], "li a")
            report.check(len(items) >= 5, where,
                         "Menü hat zu wenige Einträge: %d" % len(items))
        current = [n for n in nav[0].iter() if n.attrs.get("aria-current") == "page"]
        report.check(len(current) <= 1, where,
                     "mehr als ein aria-current=\"page\" im Menü")

    # Footer navs need a label
    for fnav in select(root, "footer nav"):
        report.check(fnav.attrs.get("aria-labelledby") in seen
                     or fnav.attrs.get("aria-label"), where,
                     "Footer-Navigation ohne Beschriftung (Zeile %d)" % fnav.line)

    # Buttons and links need an accessible name
    for btn in select(root, "button"):
        if btn.hidden_from_at():
            continue
        report.check(btn.accessible_text(), where,
                     "Button ohne Text/aria-label (Zeile %d)" % btn.line)
    for a in select(root, "a"):
        if "href" not in a.attrs or a.hidden_from_at():
            continue
        report.check(a.accessible_text(), where,
                     "Link ohne erkennbaren Namen: %s (Zeile %d)"
                     % (a.attrs.get("href"), a.line))
        if a.attrs.get("target") == "_blank":
            report.check("noopener" in a.attrs.get("rel", ""), where,
                         "target=_blank ohne rel=noopener: %s" % a.attrs.get("href"))

    # Internal links and resources
    refs = []
    for node in root.iter():
        if node.tag == "a" and "href" in node.attrs:
            refs.append(node.attrs["href"])
        elif node.tag in ("img", "script", "source") and node.attrs.get("src"):
            refs.append(node.attrs["src"])
        elif node.tag == "link" and node.attrs.get("rel") in ("stylesheet", "icon", "shortcut icon"):
            refs.append(node.attrs.get("href"))
    for href in refs:
        target = resolve_internal(site, href)
        if target is None:
            continue
        path = urlsplit(href.replace(BASE_URL, "", 1)).path
        if any(path.startswith(p) for p in ignore_prefixes):
            continue
        if target not in link_cache:
            link_cache[target] = os.path.isfile(target)
        report.check(link_cache[target], where, "toter interner Link: %s" % href)


def check_page_rules(site, pages, rules, report):
    for rule in rules:
        for rel in rule["pages"]:
            where = "%s [%s]" % (rel, rule["name"])
            root = pages.get(rel)
            if not report.check(root is not None, where, "Seite fehlt"):
                continue
            for sel in rule.get("selectors", []):
                report.check(select(root, sel), where, "Element fehlt: %s" % sel)
            for sel in rule.get("forbidden_selectors", []):
                report.check(not select(root, sel), where,
                             "Element sollte nicht mehr vorkommen: %s" % sel)
            srcs = [n.attrs.get("src", "") for n in select(root, "script")]
            for script in rule.get("scripts", []):
                report.check(any(script in s for s in srcs), where,
                             "Skript nicht eingebunden: %s" % script)


def find_built(site, folder, prefix, ext):
    base = os.path.join(site, folder)
    if not os.path.isdir(base):
        return None
    for name in sorted(os.listdir(base)):
        if name.startswith(prefix) and name.endswith(ext) and not name.endswith(".map"):
            return os.path.join(base, name)
    return None


def check_assets(site, cfg, report):
    for rel in cfg.get("files", []):
        report.check(os.path.isfile(os.path.join(site, rel)), "Dateien",
                     "fehlt im Build: %s" % rel)

    css = find_built(site, "css", "main", ".css")
    if report.check(css, "CSS", "css/main.*.css nicht gebaut"):
        text = open(css, encoding="utf-8").read()
        for needle in cfg.get("css_must_contain", []):
            report.check(needle in text, "CSS", "Regel fehlt: %s" % needle)
        # Every font referenced in @font-face must exist
        for url in re.findall(r"url\(\"?(/fonts/[^\")]+)\"?\)", text):
            report.check(os.path.isfile(os.path.join(site, url.lstrip("/"))), "CSS",
                         "Schriftdatei fehlt: %s" % url)

    js = find_built(site, "js", "main", ".js")
    if report.check(js, "JS", "js/main.*.js nicht gebaut"):
        text = open(js, encoding="utf-8").read()
        for needle in cfg.get("js_main_must_contain", []):
            report.check(needle in text, "JS", "main.js: fehlt %s" % needle)

    style = os.path.join(site, "js", "mapstyle.json")
    if os.path.isfile(style):
        try:
            json.load(open(style, encoding="utf-8"))
            report.ok()
        except ValueError as exc:
            report.error("Karte", "mapstyle.json ist kein gültiges JSON: %s" % exc)


def i18n_keys(path):
    keys = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r'^-\s*id:\s*"?([^"\s]+)"?', line)
            if not m:
                m = re.match(r"^([A-Za-z][\w.]*)\s*:", line)
            if m:
                keys.add(m.group(1))
    return keys


def check_i18n(cfg, report):
    langs = cfg.get("languages", [])
    sets = {}
    for lang in langs:
        path = os.path.join(ROOT, "i18n", lang + ".yaml")
        if report.check(os.path.isfile(path), "i18n", "fehlt: i18n/%s.yaml" % lang):
            sets[lang] = i18n_keys(path)
    for lang, keys in sets.items():
        for other, okeys in sets.items():
            missing = sorted(okeys - keys)
            if lang != other:
                report.check(not missing, "i18n",
                             "in %s.yaml fehlen Schlüssel aus %s.yaml: %s"
                             % (lang, other, ", ".join(missing)))


# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", help="vorhandenen Build-Ordner prüfen statt neu zu bauen")
    parser.add_argument("--strict", action="store_true", help="Warnungen als Fehler werten")
    parser.add_argument("--keep", action="store_true", help="temporären Build-Ordner behalten")
    args = parser.parse_args()

    cfg = json.load(open(CONFIG_FILE, encoding="utf-8"))

    tmp = None
    if args.dir:
        site = os.path.abspath(args.dir)
    else:
        tmp = tempfile.mkdtemp(prefix="xhain-test-")
        site = tmp
        build_site(site)

    report = Report()
    try:
        for rel in cfg.get("required_pages", []):
            report.check(os.path.isfile(os.path.join(site, rel)), "Seiten",
                         "Seite fehlt: %s" % rel)

        pages = {}
        for dirpath, _, files in os.walk(site):
            for name in files:
                if name.endswith(".html"):
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, site).replace(os.sep, "/")
                    # skip Hugo alias redirect pages
                    with open(full, encoding="utf-8") as fh:
                        head = fh.read(400)
                    if 'http-equiv="refresh"' in head or "http-equiv=refresh" in head:
                        continue
                    # Taxonomy pages without a layout render only "page not found"
                    # without an HTML skeleton: report as warning, do not check
                    if "<html" not in head.lower():
                        report.warn(rel, "Platzhalterseite ohne Layout (%d Bytes)"
                                    % os.path.getsize(full))
                        continue
                    pages[rel] = parse_html(full)

        link_cache = {}
        for rel in sorted(pages):
            check_page(site, rel, pages[rel], report,
                       cfg.get("ignore_link_prefixes", []), link_cache)

        check_page_rules(site, pages, cfg.get("page_rules", []), report)
        check_assets(site, cfg, report)
        check_i18n(cfg, report)
    finally:
        if tmp and not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
        elif tmp:
            print("Build behalten in: " + tmp)

    print("Geprüfte Seiten: %d" % len(pages))
    print("Bestanden: %d Prüfungen" % report.passed)
    if report.warnings:
        print("\nWarnungen (%d):" % len(report.warnings))
        for w in report.warnings:
            print("  - " + w)
    if report.errors:
        print("\nFEHLER (%d):" % len(report.errors))
        for e in report.errors:
            print("  - " + e)

    failed = report.errors or (args.strict and report.warnings)
    print("\nErgebnis: " + ("FEHLGESCHLAGEN" if failed else "OK"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
