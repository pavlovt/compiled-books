#!/usr/bin/env python3
"""Build the EPUBs in this repository from Markdown sources.

Usage:
    python build.py                       # build every book
    python build.py svelte-5-in-depth     # build one or more books by folder name
    python build.py --list                # list the books
    python build.py --strict              # also fail on source warnings

Each book is a folder under books/ holding meta.yaml (title page and EPUB
metadata, plus the output file name), an optional cover.png and src/*.md.
Files are assembled in filename order, so the two-digit prefix decides where a
file sits in the book. Every file must start with a level-1 heading; each
level-1 heading becomes a new EPUB chapter.
Output goes to dist/. Requires pandoc on PATH (2.9 or later).
"""
import ast, os, re, subprocess, sys, glob, textwrap, zipfile, shutil
import xml.etree.ElementTree as ET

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


def validate_epub(book, epub):
    """Verify every XML/XHTML file inside the EPUB is well-formed."""
    ok = True
    with zipfile.ZipFile(epub) as z:
        for name in z.namelist():
            if name.endswith((".xhtml", ".opf", ".ncx", ".xml")):
                try:
                    ET.fromstring(z.read(name))
                except ET.ParseError as e:
                    print(f"{book}: XML ERROR in {name}: {e}")
                    ok = False
    return ok


_FENCE_OPEN = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
_FILE_COMMENT = re.compile(r"<!--\s*file:\s*([^>]+?)\s*-->")


def python_error(code):
    """Return the syntax error of a python listing, or None if it is fine.

    Skips REPL sessions, notebook magics and blocks marked "(excerpt)".
    The books use 3.15 syntax, so an older interpreter checks nothing.
    """
    if (sys.version_info < (3, 15) or ">>>" in code or "(excerpt)" in code
            or code.lstrip().startswith("%")):
        return None
    flags = ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
    try:
        compile(textwrap.dedent(code), "listing", "exec", flags)
    except SyntaxError as e:
        return e.msg
    return None


def check_sources(book, files):
    """Print a warning for each common source issue; return how many."""
    count = 0

    def warn(message):
        nonlocal count
        count += 1
        print(f"{book}: WARNING {message}")

    chap_qs = {}
    ans_qs = {}
    wide = []
    for f in files:
        name = os.path.basename(f)
        lines = open(f, encoding="utf-8").read().splitlines()
        in_fence = False
        f_indent = 0
        f_char = ""
        f_len = 0
        for i, line in enumerate(lines, 1):
            if not in_fence:
                m_file = _FILE_COMMENT.search(line)
                if m_file:
                    fname = m_file.group(1).strip()
                    ctx = "\n".join(
                        lines[max(0, i - 6):min(len(lines), i + 4)]
                    ).replace(line, "")
                    if fname not in ctx:
                        warn(f"{name}:{i} hidden filename '{fname}' not mentioned nearby")
                m_open = _FENCE_OPEN.match(line)
                if m_open:
                    in_fence = True
                    f_indent = len(m_open.group(1))
                    f_char = m_open.group(2)[0]
                    f_len = len(m_open.group(2))
                    f_lang = m_open.group(3).strip()
                    f_start, f_body = i, []
            else:
                if re.match(rf"^\s*{re.escape(f_char)}{{{f_len},}}\s*$", line):
                    in_fence = False
                    if f_lang == "python":
                        error = python_error("\n".join(f_body))
                        if error:
                            warn(f"{name}:{f_start} python listing does not parse: {error}")
                else:
                    stripped = line[f_indent:] if line[:f_indent].strip() == "" else line
                    f_body.append(stripped)
                    # Printed output stays as the program wrote it, and wrap_code()
                    # wraps it. Only code, which the author can reflow, is checked.
                    is_repl = any(s.startswith(">>>") for s in f_body)
                    is_output = f_lang in ("", "text") or (
                        is_repl and not stripped.startswith((">>>", "...")))
                    if len(stripped) > CODE_WIDTH and not is_output:
                        wide.append(f"{name}:{i}")

        text = "\n".join(lines)
        m_num = re.match(r"^(\d+)-", name)
        if m_num and 2 <= int(m_num.group(1)) <= 21:
            m_rq = re.search(r"^## Review Questions\s*$", text, re.M)
            if m_rq:
                rq = text[m_rq.end():]
                m_next = re.search(r"^## ", rq, re.M)
                if m_next:
                    rq = rq[:m_next.start()]
                rq_nocode = re.sub(r"```.*?```", "", rq, flags=re.S)
                nums = [int(x) for x in re.findall(r"^(\d+)\.\s+", rq_nocode, re.M)]
                chap_qs[int(m_num.group(1)) - 1] = len(nums)
        if name == "23-answers-to-chapter-review-questions.md":
            for sec in re.split(r"^## ", text, flags=re.M)[1:]:
                header = sec.splitlines()[0]
                m_ch = re.search(r"Chapter\s+(\d+)", header)
                if m_ch:
                    sec_nc = re.sub(r"```.*?```", "", sec, flags=re.S)
                    nums = [int(x) for x in re.findall(r"^(?:\*\*)?(\d+)\.(?:\*\*)?\s+", sec_nc, re.M)]
                    ans_qs[int(m_ch.group(1))] = len(nums)

    if chap_qs and ans_qs:
        for ch, q_cnt in sorted(chap_qs.items()):
            a_cnt = ans_qs.get(ch)
            if a_cnt is not None and q_cnt != a_cnt:
                warn(f"Chapter {ch} has {q_cnt} review questions but {a_cnt} answers")
    if wide:
        warn(f"{len(wide)} code lines over {CODE_WIDTH} characters will be "
             f"wrapped: {', '.join(wide[:5])}{' ...' if len(wide) > 5 else ''}")
    return count


def build(book, strict=False):
    folder = os.path.join(BOOKS_DIR, book)
    files = sorted(glob.glob(os.path.join(folder, "src", "*.md")))
    if not files:
        print(f"{book}: no source files, skipped")
        return False
    for f in files:
        first = open(f, encoding="utf-8").readline()
        if not first.startswith("# "):
            print(f"{book}: WARNING {os.path.basename(f)} does not start with a '# ' heading")
    if check_sources(book, files) and strict:
        print(f"{book}: not built, because --strict treats warnings as errors")
        return False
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
    if not validate_epub(book, out):
        return False
    words = sum(len(open(f, encoding="utf-8").read().split()) for f in files)
    print(f"{book}: {len(files)} files, ~{words:,} words -> dist/{os.path.basename(out)}")
    return True


def main(argv):
    books = all_books()
    if "--list" in argv:
        print("\n".join(books))
        return 0
    strict = "--strict" in argv
    argv = [a for a in argv if a != "--strict"]
    unknown = [a for a in argv if a not in books]
    if unknown:
        print(f"unknown book(s): {', '.join(unknown)}; known: {', '.join(books)}")
        return 1
    if not shutil.which("pandoc"):
        print("pandoc not found on PATH; install it from https://pandoc.org/installing.html")
        return 1
    ok = all([build(b, strict) for b in (argv or books)])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
