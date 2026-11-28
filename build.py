#!/usr/bin/env python3
"""Build the EPUBs in this repository from Markdown sources.

Usage:
    python build.py                       # build every book
    python build.py svelte-5-in-depth     # build one or more books by folder name
    python build.py --list                # list the books

Each book is a folder under books/ holding meta.yaml (title page and EPUB
metadata, plus the output file name), an optional cover.png and src/*.md.
Files are assembled in filename order, so the two-digit prefix decides where a
file sits in the book. Every file must start with a level-1 heading; each
level-1 heading becomes a new EPUB chapter.
Output goes to dist/. Requires pandoc on PATH (2.9 or later).
"""
import os, re, subprocess, sys, glob, zipfile, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BOOKS_DIR = os.path.join(ROOT, "books")


def all_books():
    return sorted(os.path.basename(os.path.dirname(p))
                  for p in glob.glob(os.path.join(BOOKS_DIR, "*", "meta.yaml")))


def output_name(book):
    meta = open(os.path.join(BOOKS_DIR, book, "meta.yaml"), encoding="utf-8").read()
    m = re.search(r"^output:\s*(.+)$", meta, re.M)
    return m.group(1).strip() if m else book + ".epub"


# Longest code line, in characters, before it is broken onto the next line.
CODE_WIDTH = 62
_ATOM = re.compile(r"<[^>]*>|&[#\w]+;|[^<&]", re.S)
_PRE = re.compile(r"(<pre\b[^>]*>)(.*?)(</pre>)", re.S)
# pandoc puts each heading's id on the wrapping <section>. Some readers
# (SumatraPDF among them) do not resolve links to a <section> id, so TOC
# entries for subchapters land at the start of the chapter file instead.
_SECTION_ID = re.compile(r'<section id="([^"]+)"([^>]*)>(\s*)<(h[1-6])>')


def _wrap_line(line, width=CODE_WIDTH):
    """Hard-wrap one line of (possibly highlighted) code markup.

    Tags take no width and entities count as one character. Breaks go after
    the last space that fits; a continuation line is indented four spaces
    past the original line's indent.
    """
    atoms = _ATOM.findall(line)
    visible = [a for a in atoms if not a.startswith("<")]
    if len(visible) <= width:
        return line
    indent = 0
    for a in visible:
        if a != " ":
            break
        indent += 1
    cont = " " * min(indent + 4, width // 2)
    out, col, brk = [], 0, None  # brk: (index in out, col) just after a space
    for a in atoms:
        if a.startswith("<"):
            out.append(a)
            continue
        if col >= width:
            if brk and brk[1] > len(cont):
                i, c = brk
                out.insert(i, "\n" + cont)
                col = len(cont) + (col - c)
            else:
                out.append("\n" + cont)
                col = len(cont)
            brk = None
        out.append(a)
        col += 1
        if a == " " and col > indent:
            brk = (len(out), col)
    return "".join(out)


# pandoc wraps every highlighted code line in <span id="cbN-M"> holding an
# empty <a> anchor. Many readers lay these line spans out badly (blank gaps in
# the block, lines dropped or drawn without text), so they are removed and
# only the colour spans for each token are kept.
_LINE_SPAN = re.compile(
    r'^(<code\b[^>]*>)?<span id="cb\d+-\d+"><a href="#cb\d+-\d+"[^>]*></a>(.*)</span>(</code>)?$')


def _unwrap_line(line):
    m = _LINE_SPAN.match(line)
    if not m:
        return line
    return (m.group(1) or "") + m.group(2) + (m.group(3) or "")


def _wrap_pre(m):
    body = "\n".join(_wrap_line(_unwrap_line(l)) for l in m.group(2).split("\n"))
    return m.group(1) + body + m.group(3)


def wrap_code(epub):
    """Rewrite the EPUB in place so code blocks wrap instead of being cut off.

    Long code lines get real line breaks, because some readers (SumatraPDF's
    ebook view among them) ignore CSS wrapping on <pre>. For readers that do
    follow CSS, pandoc's injected `white-space: pre` on highlighted code is
    turned into pre-wrap, and style.css inside the book is refreshed.
    Heading ids are also moved from their <section> onto the heading itself.
    """
    css = open(os.path.join(ROOT, "style.css"), encoding="utf-8").read()
    tmp = epub + ".tmp"
    with zipfile.ZipFile(epub) as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            name = item.filename
            if name.endswith(".xhtml"):
                text = data.decode("utf-8")
                text = re.sub(r"(pre > code\.sourceCode \{[^}]*?)white-space:\s*pre;",
                              r"\1white-space: pre-wrap;", text)
                text = re.sub(r"(pre > code\.sourceCode > span \{[^}]*?)display:\s*inline-block;(?! max-width)",
                              r"\1display: inline-block; max-width: 100%;", text)
                text = _PRE.sub(_wrap_pre, text)
                text = _SECTION_ID.sub(r'<section\2>\3<\4 id="\1">', text)
                data = text.encode("utf-8")
            elif name.endswith(".css") and "stylesheet" in os.path.basename(name):
                data = css.encode("utf-8")
            comp = zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
            zout.writestr(item, data, compress_type=comp)
    shutil.move(tmp, epub)


_SPLIT_FLAG = None


def split_flag():
    """Chapter-split option for the installed pandoc.

    pandoc 3.0 renamed --epub-chapter-level to --split-level and warns on the
    old name; older versions only know the old one.
    """
    global _SPLIT_FLAG
    if _SPLIT_FLAG is None:
        out = subprocess.run(["pandoc", "--version"], capture_output=True, text=True).stdout
        m = re.search(r"pandoc(?:\.exe)? (\d+)", out)
        major = int(m.group(1)) if m else 3
        _SPLIT_FLAG = "--split-level=1" if major >= 3 else "--epub-chapter-level=1"
    return _SPLIT_FLAG


def build(book):
    folder = os.path.join(BOOKS_DIR, book)
    files = sorted(glob.glob(os.path.join(folder, "src", "*.md")))
    if not files:
        print(f"{book}: no source files, skipped")
        return False
    for f in files:
        first = open(f, encoding="utf-8").readline()
        if not first.startswith("# "):
            print(f"{book}: WARNING {os.path.basename(f)} does not start with a '# ' heading")
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", output_name(book))
    cmd = ["pandoc", "-f", "markdown-smart", "-t", "epub3",
           "--metadata-file", os.path.join(folder, "meta.yaml"),
           "--css", os.path.join(ROOT, "style.css"),
           "--lua-filter", os.path.join(ROOT, "svelte-as-vue.lua"),
           "--toc", "--toc-depth=2", split_flag()]
    cover = os.path.join(folder, "cover.png")
    if os.path.exists(cover):
        cmd += ["--epub-cover-image", cover]
    # Embed the body font so readers never substitute a system font for it.
    for font in sorted(glob.glob(os.path.join(ROOT, "fonts", "*.ttf"))):
        cmd += ["--epub-embed-font", font]
    cmd += ["-o", out] + files
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"{book}: pandoc failed\n{r.stderr}")
        return False
    if r.stderr.strip():
        print(r.stderr.strip())
    wrap_code(out)
    words = sum(len(open(f, encoding="utf-8").read().split()) for f in files)
    print(f"{book}: {len(files)} files, ~{words:,} words -> dist/{os.path.basename(out)}")
    return True


def main(argv):
    books = all_books()
    if "--list" in argv:
        print("\n".join(books))
        return 0
    unknown = [a for a in argv if a not in books]
    if unknown:
        print(f"unknown book(s): {', '.join(unknown)}; known: {', '.join(books)}")
        return 1
    if not shutil.which("pandoc"):
        print("pandoc not found on PATH; install it from https://pandoc.org/installing.html")
        return 1
    ok = all([build(b) for b in (argv or books)])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
