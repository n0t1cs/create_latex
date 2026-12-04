#!/usr/bin/env python3
"""migrate_main.py — part of create_latex.
Copyright (c) 2026 Gabriel André Araújo, https://github.com/n0t1cs/create_latex (MIT License, see LICENSE)

Carries the text of a project's previous main.tex into the main.tex of the
template it is switching to. The new template keeps its own preamble, front
matter, author block (filled from your profile) and back matter; from the old
file it takes:

  * the title, abstract and keywords,
  * the body (from the first \\part/\\chapter/\\section, \\include or \\input up to
    the bibliography or back matter), and the appendices,
  * the bibliography files (\\bibliography{...} / \\addbibresource{...}),
  * your own preamble lines (packages and macros you added; template lines are
    recognised and left behind),
  * the packages the text needs that the new template does not load
    (cleveref for \\cref, siunitx for \\si, booktabs, ...).

When the new class has no \\chapter, chapters become sections (and so on down).
With the cite package (IEEE), natbib's \\citep/\\citet become \\cite.

usage: migrate_main.py OLD_MAIN NEW_MAIN PROJECT_ROOT [OLD_TEMPLATE_MAIN]
exit 0 = migrated, 2 = not migrated (slides <-> document), message on stdout.
"""
import os
import re
import subprocess
import sys

old_path, new_path, root = sys.argv[1], sys.argv[2], sys.argv[3]
old_tpl_path = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else ""

def read(p):
    with open(p, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()

OLD = read(old_path)
NEW = read(new_path)
OLD_TPL = read(old_tpl_path) if old_tpl_path and os.path.isfile(old_tpl_path) else ""

notes, warnings = [], []

# ------------------------------------------------------------------ helpers --
def uncommented(line):
    """line without its % comment (respecting \\%)."""
    return re.sub(r"(?<!\\)%.*", "", line)

def split_doc(text):
    """-> (preamble_lines, body_lines, tail_lines) around \\begin/\\end{document}."""
    lines = text.split("\n")
    b = next((i for i, l in enumerate(lines) if re.match(r"\s*\\begin\{document\}", uncommented(l))), None)
    e = None
    for i in range(len(lines) - 1, -1, -1):
        if re.match(r"\s*\\end\{document\}", uncommented(lines[i])):
            e = i
            break
    if b is None or e is None or e < b:
        return None
    return lines[: b + 1], lines[b + 1 : e], lines[e:]

def balanced(text, i, open_c="{", close_c="}"):
    """text[i] == open_c -> index just after the matching close_c (or -1)."""
    depth = 0
    j = i
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return -1

def find_cmd(text, names):
    """first \\name[opt]{arg} (not in a comment) -> dict with spans, or None."""
    rx = re.compile(r"\\(" + "|".join(names) + r")(?![A-Za-z])\*?")
    for m in rx.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if "%" in uncommented(text[line_start:m.start()]) or re.search(r"(?<!\\)%", text[line_start:m.start()]):
            continue
        j = m.end()
        while j < len(text) and text[j] in " \t\n":
            j += 1
        opt = None
        if j < len(text) and text[j] == "[":
            k = balanced(text, j, "[", "]")
            if k < 0:
                continue
            opt = (j + 1, k - 1)
            j = k
            while j < len(text) and text[j] in " \t\n":
                j += 1
        if j < len(text) and text[j] == "{":
            k = balanced(text, j)
            if k < 0:
                continue
            return {"name": m.group(1), "start": m.start(), "end": k, "opt": opt, "arg": (j + 1, k - 1)}
    return None

def find_env(text, names):
    rx = re.compile(r"\\begin\{(" + "|".join(names) + r")\}(.*?)\\end\{\1\}", re.S)
    for m in rx.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if re.search(r"(?<!\\)%", text[line_start:m.start()]):
            continue
        return {"name": m.group(1), "start": m.start(), "end": m.end(), "arg": (m.start(2), m.end(2))}
    return None

def is_blank_or_comment(l):
    return uncommented(l).strip() == ""

def strip_edges(lines):
    while lines and is_blank_or_comment(lines[0]) and lines[0].strip() == "":
        lines = lines[1:]
    while lines and is_blank_or_comment(lines[-1]):
        lines = lines[:-1]
    return lines

# ----------------------------------------------------------- document parts --
SEC = re.compile(r"\s*\\(part|chapter|section)\s*[\[{]")
INC = re.compile(r"\s*\\include\s*\{")
INP = re.compile(r"\s*\\input\s*\{")
END = re.compile(
    r"\s*\\(bibliographystyle|bibliography|printbibliography|appendix|balance|EOD|"
    r"authorcontributions|funding|dataavailability|acknowledgments|conflictsofinterest|"
    r"abbreviations|reftitle|backmatter|PublishersNote)(?![A-Za-z])"
    r"|\s*\\begin\{(thebibliography|adjustwidth|IEEEbiography|IEEEbiographynophoto)\}"
)
BIBLINE = re.compile(r"\s*\\(bibliographystyle|bibliography|printbibliography)(?![A-Za-z])")

def content_start(body):
    # theses: the text starts after \mainmatter (front matter files come before it)
    mm = next((i for i, l in enumerate(body) if re.match(r"\s*\\mainmatter\b", uncommented(l))), -1)
    for rx in (SEC, INC, INP):
        for i in range(mm + 1, len(body)):
            if rx.match(uncommented(body[i])):
                return i
    return None

def frame_start(body, e):
    """index of the frame still open at line e (beamer), else e"""
    st = []
    for i in range(e):
        for m in re.finditer(r"\\(begin|end)\{frame\}", uncommented(body[i])):
            if m.group(1) == "begin":
                st.append(i)
            elif st:
                st.pop()
    return st[-1] if st else e

def content_end(body, start):
    for i in range(start, len(body)):
        if END.match(uncommented(body[i])):
            return max(start, frame_start(body, i))
    return len(body)

def appendix_block(body, frm):
    """lines after \\appendix (at or after frm) up to the next end marker."""
    a = next((i for i in range(frm, len(body)) if re.match(r"\s*\\appendix\b", uncommented(body[i]))), None)
    if a is None:
        return None, None, None
    e = len(body)
    for i in range(a + 1, len(body)):
        u = uncommented(body[i])
        if END.match(u) and not re.match(r"\s*\\appendix\b", u):
            e = max(a + 1, frame_start(body, i))
            break
    return a, e, strip_edges(body[a + 1 : e])

def is_beamer(text):
    m = find_cmd(text, ["documentclass"])
    return bool(m and "beamer" in text[m["arg"][0]:m["arg"][1]]) or "\\begin{frame}" in text

# ------------------------------------------------------------- class info --
def kpse(name):
    try:
        out = subprocess.run(["kpsewhich", name], capture_output=True, text=True, timeout=10).stdout.strip()
        return out or None
    except Exception:
        return None

def class_file(cls):
    for cand in (os.path.join(root, cls + ".cls"), kpse(cls + ".cls")):
        if cand and os.path.isfile(cand):
            return cand
    return None

_class_cache = {}
def class_text(cls, depth=0):
    if cls in _class_cache:
        return _class_cache[cls]
    p = class_file(cls)
    t = read(p) if p else ""
    if depth < 2:
        for m in re.finditer(r"\\LoadClass(?:WithOptions)?(?:\[[^\]]*\])?\{([^}]*)\}", t):
            if "\\" not in m.group(1):
                t += "\n" + class_text(m.group(1), depth + 1)
    _class_cache[cls] = t
    return t

def doc_class(text):
    m = find_cmd(text, ["documentclass"])
    return text[m["arg"][0]:m["arg"][1]].strip() if m else ""

NEW_CLASS = doc_class(NEW)
NEW_CLASS_TEXT = class_text(NEW_CLASS)

def class_has_chapters(cls):
    if cls in ("report", "book", "memoir", "scrreprt", "scrbook"):
        return True
    t = class_text(cls)
    if re.search(r"\\(newcommand|renewcommand|def|DeclareRobustCommand)\s*\{?\\chapter(?![A-Za-z])", t):
        return True
    if re.search(r"\\LoadClass[^\n]*\{\s*(report|book|memoir|scrreprt|scrbook)\s*\}", t):
        return True
    # classes that load their base class through a macro (\LoadClass{\baseclass})
    return bool(re.search(r"\\LoadClass[^\n]*\{\\", t) and "\\chapter" in t)

def pkgs_in(text):
    names = set()
    for m in re.finditer(r"\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", text):
        if re.search(r"(?<!\\)%", text[text.rfind("\n", 0, m.start()) + 1 : m.start()]):
            continue
        names.update(n.strip() for n in m.group(1).split(",") if n.strip())
    return names

def top_level_pkgs(text):
    """packages a class always loads (outside any if...fi block or {...} argument)"""
    names, ifs, braces = set(), 0, 0
    tok = re.compile(
        r"\\(?:newif|let|def|gdef|edef|xdef|global\\let)\s*\\if[A-Za-z@]*(?:\s*=?\s*\\if(?:true|false))?"
        r"|\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}"
        r"|\\if[A-Za-z@]*(\s*\{)?|\\fi(?![A-Za-z@])|\\[{}]|\\[A-Za-z@]+|[{}]")
    for line in text.split("\n"):
        for m in tok.finditer(uncommented(line)):
            t = m.group(0)
            if m.group(1) is not None:
                if ifs == 0 and braces == 0:
                    names.update(n.strip() for n in m.group(1).split(",") if n.strip())
            elif re.match(r"\\(newif|let|def|gdef|edef|xdef|global)", t) and "\\if" in t:
                continue
            elif t.startswith("\\if"):
                if m.group(2):                       # \ifdef{...}{...}: a macro, not a conditional
                    braces += 1
                else:
                    ifs += 1
            elif t == "\\fi":
                ifs = max(0, ifs - 1)
            elif t == "{":
                braces += 1
            elif t == "}":
                braces = max(0, braces - 1)
    return names

NEW_PKGS = pkgs_in(NEW) | top_level_pkgs(NEW_CLASS_TEXT)     # surely loaded
NEW_MAYBE = NEW_PKGS | pkgs_in(NEW_CLASS_TEXT)               # perhaps loaded by the class
def target_has(p):
    return p in NEW_PKGS
TARGET_BIBLATEX = "biblatex" in NEW_MAYBE or re.search(r"\\(addbibresource|printbibliography)", NEW) is not None

# --------------------------------------------------------- old document --
old_parts = split_doc(OLD)
new_parts = split_doc(NEW)
if not old_parts or not new_parts:
    print("  could not find \\begin{document}/\\end{document}; text not carried over")
    sys.exit(2)
if is_beamer(OLD) != is_beamer(NEW):
    print("  slides and documents cannot be converted into each other automatically:")
    print("  the new template is used as it is; your text is in the backup")
    sys.exit(2)

old_pre, old_body, _ = old_parts
old_s = content_start(old_body)
if old_s is None:
    print("  no \\section/\\chapter/\\input found in the old main.tex; text not carried over")
    sys.exit(2)
old_e = content_end(old_body, old_s)
content = strip_edges(old_body[old_s:old_e])
_, _, old_app = appendix_block(old_body, old_e)

old_full = "\n".join(old_pre + old_body)
TITLE_CMDS = ["title", "Title", "reporttitle", "thesistitle"]
o_title = find_cmd(old_full, TITLE_CMDS)
old_title = old_full[o_title["arg"][0]:o_title["arg"][1]] if o_title else None
if old_title is not None:                     # drop the template's commented \thanks etc.
    old_title = re.sub(r"\s*\n\s*", " ", "\n".join(uncommented(l) for l in old_title.split("\n"))).strip() or None

def get_abstract(text):
    m = find_env(text, ["abstract"])
    if m:
        return text[m["arg"][0]:m["arg"][1]].strip()
    m = find_cmd(text, ["abstract"])
    if m:
        return text[m["arg"][0]:m["arg"][1]].strip()
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if re.match(r"\s*\\chapter\*\s*\{\s*(Abstract|Resumo|Summary)\s*\}", uncommented(l)):
            out = []
            for k in range(i + 1, len(lines)):
                u = uncommented(lines[k])
                if re.match(r"\s*\\addcontentsline", u):
                    continue
                if re.match(r"\s*\\(tableofcontents|listof\w+|chapter|section|cleardoublepage|clearpage|newpage|pagenumbering|mainmatter)", u):
                    break
                out.append(lines[k])
            return "\n".join(strip_edges(out)).strip() or None
    return None

def get_keywords(text):
    m = find_env(text, ["IEEEkeywords", "keywords"])
    if m:
        return text[m["arg"][0]:m["arg"][1]].strip()
    m = find_cmd(text, ["keyword", "keywords"])
    if m:
        return text[m["arg"][0]:m["arg"][1]].strip()
    return None

old_abstract = get_abstract(old_full)
old_keywords = get_keywords(old_full)

def author_arg(text):
    m = find_cmd(text, ["author", "Author"])
    if not m:
        return None
    raw = text[m["arg"][0]:m["arg"][1]]
    return re.sub(r"\s+", " ", " ".join(uncommented(l) for l in raw.split("\n"))).strip()

a = author_arg(old_full)
if a:
    t = author_arg(OLD_TPL) if OLD_TPL else None
    # still the template's own author block (one profile value per placeholder, no extra names)?
    untouched = bool(t) and re.fullmatch(re.sub(r"@@[A-Z0-9_]+@@", lambda m: r"[^\\,]*?", re.escape(t)), a) is not None
    coauthors = bool(re.search(r"\\and\b", a)) or len(re.findall(r"\\IEEEauthorblockN", a)) > 1
    if not coauthors and "\\IEEEauthorblock" not in a:
        names = re.split(r"\\\\|\\thanks|\\inst\b|\\affil", a)[0]
        names = re.sub(r"\\textsuperscript\s*\{[^}]*\}|\\orcid[A-Za-z]*\s*\{[^}]*\}|\\footnote\s*\{[^}]*\}", "", names)
        coauthors = bool(re.search(r",|\band\b", names))
    if coauthors and not untouched:
        warnings.append("authors now come from your profile; add your co-authors again. Old author block: " + a[:160])

# bibliography of the old document
old_bibfiles = []
for m in re.finditer(r"\\bibliography\s*\{([^}]*)\}", old_full):
    if not re.search(r"(?<!\\)%", old_full[old_full.rfind("\n", 0, m.start()) + 1 : m.start()]):
        old_bibfiles += [x.strip() for x in m.group(1).split(",") if x.strip()]
for m in re.finditer(r"\\addbibresource\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", old_full):
    if not re.search(r"(?<!\\)%", old_full[old_full.rfind("\n", 0, m.start()) + 1 : m.start()]):
        old_bibfiles.append(m.group(1).strip())
old_bibfiles = [re.sub(r"\.bib$", "", f) for f in old_bibfiles]
o_style = find_cmd(old_full, ["bibliographystyle"])
old_style = old_full[o_style["arg"][0]:o_style["arg"][1]].strip() if o_style else None
old_bib_frame = None                          # beamer: the frame holding \bibliography
for i, l in enumerate(old_body):
    if BIBLINE.match(uncommented(l)):
        b = frame_start(old_body, i)
        if b != i:
            e = next((k for k in range(i, len(old_body)) if re.search(r"\\end\{frame\}", uncommented(old_body[k]))), None)
            if e is not None:
                old_bib_frame = old_body[b : e + 1]
        break
o_inline = find_env(old_full, ["thebibliography"])
old_inline_bib = old_full[o_inline["start"]:o_inline["end"]] if o_inline else None

# ------------------------------------------------- your own preamble lines --
STMT = re.compile(
    r"\s*\\(usepackage|RequirePackage|newcommand|renewcommand|providecommand|DeclareRobustCommand|"
    r"DeclareMathOperator|newtheorem|theoremstyle|newenvironment|renewenvironment|def|let|"
    r"definecolor|colorlet|hypersetup|newacronym|newglossaryentry|tikzset|usetikzlibrary|"
    r"pgfplotsset|sisetup|captionsetup|lstset|lstdefinestyle|crefname|Crefname|newcounter|"
    r"DeclareMathAlphabet|newlength)(?![A-Za-z])"
)

def statements(lines):
    out, buf, depth = [], [], 0
    for l in lines:
        u = uncommented(l)
        if not buf:
            if not STMT.match(u):
                continue
        buf.append(l)
        depth += u.count("{") - u.count("\\{") - (u.count("}") - u.count("\\}"))
        if depth <= 0:
            out.append("\n".join(buf))
            buf, depth = [], 0
    return out

def norm(s):
    return re.sub(r"\s+", " ", uncommented(s.replace("\n", " "))).strip()

tpl_patterns = []
if OLD_TPL:
    tp = split_doc(OLD_TPL)
    for st in statements(tp[0] if tp else OLD_TPL.split("\n")):
        rx = re.sub(r"@@[A-Z0-9_]+@@", ".*?", re.escape(norm(st)))
        tpl_patterns.append(re.compile(rx + r"$"))

new_norm = {norm(s) for s in statements(new_parts[0])}
def defined_names(lines):
    names = set()
    for st in statements(lines):
        m = re.match(r"\s*\\(?:newcommand|renewcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\\([A-Za-z@]+)", st)
        if m:
            names.add(m.group(1))
    return names
new_defined = defined_names(new_parts[0])

carried = []
for st in statements(old_pre):
    n = norm(st)
    if not n or n in new_norm:
        continue
    if any(p.match(n) for p in tpl_patterns):
        continue                                    # came from the old template
    kind = re.match(r"\s*\\([A-Za-z]+)", st).group(1)
    if kind in ("usepackage", "RequirePackage"):
        if not OLD_TPL:
            continue                                # cannot tell yours from the template's
        m = re.search(r"\{([^}]*)\}", st)
        pk = [x.strip() for x in m.group(1).split(",")] if m else []
        if pk and all(target_has(x) for x in pk):
            continue
    m = re.match(r"(\s*\\)(newcommand)(\*?\s*\{?\\([A-Za-z@]+))", st)
    if m and m.group(4) in new_defined:
        st = st[: m.start(2)] + "renewcommand" + st[m.end(2):]
        notes.append("your own \\%s replaces the template's" % m.group(4))
    carried.append(st)

# ------------------------------------------- packages the text needs --
text_all = "\n".join(content + (old_app or [])) + "\n" + (old_abstract or "") + (old_keywords or "") + (old_title or "")
CMD_PKG = {
    "cref": "cleveref", "Cref": "cleveref", "crefrange": "cleveref", "labelcref": "cleveref",
    "si": "siunitx", "SI": "siunitx", "num": "siunitx", "qty": "siunitx", "unit": "siunitx",
    "SIrange": "siunitx", "numrange": "siunitx", "ang": "siunitx", "tablenum": "siunitx",
    "toprule": "booktabs", "midrule": "booktabs", "bottomrule": "booktabs", "cmidrule": "booktabs",
    "multirow": "multirow", "bm": "bm", "mathbb": "amssymb", "mathfrak": "amssymb",
    "text": "amsmath", "eqref": "amsmath", "mathscr": "mathrsfs", "url": "url", "href": "hyperref",
    "autoref": "hyperref", "nameref": "hyperref", "lstinline": "listings", "textcolor": "xcolor",
    "color": "xcolor", "colorbox": "xcolor", "includegraphics": "graphicx",
    "FloatBarrier": "placeins", "hl": "soul", "sout": "ulem", "lipsum": "lipsum",
}
ENV_PKG = {
    "align": "amsmath", "align*": "amsmath", "gather": "amsmath", "gather*": "amsmath",
    "multline": "amsmath", "equation*": "amsmath", "cases": "amsmath", "pmatrix": "amsmath",
    "bmatrix": "amsmath", "tabularx": "tabularx", "longtable": "longtable",
    "lstlisting": "listings", "algorithm": "algorithm", "tikzpicture": "tikz", "axis": "pgfplots",
    "subfigure": "subcaption",
}
need = []
used_cmds = set(re.findall(r"\\([A-Za-z]+)", text_all))
used_envs = set(re.findall(r"\\begin\{([A-Za-z*]+)\}", text_all))
for c, p in CMD_PKG.items():
    if c in used_cmds:
        need.append(p)
for e, p in ENV_PKG.items():
    if e in used_envs:
        need.append(p)
if "algorithmic" in used_envs:
    need.append("algpseudocode" if "State" in used_cmds else "algorithmic")
if re.search(r"\\begin\{(itemize|enumerate|description)\}\s*\[", text_all):
    need.append("enumitem")
if re.search(r"\\begin\{(figure|table)\}\s*\[H\]", text_all):
    need.append("float")
already = set()
for st in carried:
    already |= pkgs_in(st)
added_pkgs = []
for p in dict.fromkeys(need):
    if target_has(p) or p in already or p in added_pkgs:
        continue
    if p == "subcaption" and target_has("subfig"):
        warnings.append("the text uses subfigure (subcaption), but the new template uses subfig: convert those figures by hand")
        continue
    if p in ("algpseudocode", "algorithmic") and (target_has("algorithmic") or target_has("algpseudocode")):
        warnings.append("the text uses %s, the new template another algorithm package: check the algorithms" % p)
        continue
    added_pkgs.append(p)
# accented letters (in the text or in the .bib files) need the T1 font encoding
def bib_text():
    out = ""
    for f in old_bibfiles:
        p = os.path.join(root, f + ".bib")
        if os.path.isfile(p):
            out += read(p)
    return out
if not target_has("fontenc") and ("fontenc" in pkgs_in(OLD) or
        any(ord(c) > 127 for c in text_all) or any(ord(c) > 127 for c in bib_text())):
    added_pkgs.append("fontenc")
# links in the bibliography (url/doi fields) or text need \url
if not target_has("url") and not target_has("hyperref") and "hyperref" not in added_pkgs and (
        {"url", "hyperref"} & pkgs_in(OLD) or re.search(r"^\s*(url|doi)\s*=", bib_text(), re.M | re.I)):
    added_pkgs.append("url")
# fontenc first, hyperref before cleveref
added_pkgs.sort(key=lambda p: {"fontenc": -1, "hyperref": 0, "cleveref": 2}.get(p, 1))

# ------------------------------------------- conversions of the text --
_new_body = "\n".join(uncommented(l) for l in (new_parts[1] if new_parts else []))
PROMOTE = (not any(re.search(r"\\chapter(?![A-Za-z])", uncommented(l)) for l in content)
           and any(re.match(r"\s*\\section(?![A-Za-z])", uncommented(l)) for l in content)
           and class_has_chapters(NEW_CLASS)
           and (re.search(r"\\chapter\s*\{", _new_body) is not None          # chapters in main.tex
                or (content_start(new_parts[1]) is not None                  # or in \include'd files
                    and INC.match(uncommented(new_parts[1][content_start(new_parts[1])])) is not None)))
def convert(lines):
    t = "\n".join(lines)
    if "\\chapter" in t and not class_has_chapters(NEW_CLASS):
        order = {"chapter": "section", "section": "subsection", "subsection": "subsubsection",
                 "subsubsection": "paragraph", "paragraph": "subparagraph"}
        t = re.sub(r"\\(chapter|section|subsection|subsubsection|paragraph)(?![A-Za-z])",
                   lambda m: "\\" + order[m.group(1)], t)
        t = re.sub(r"(\\addcontentsline\{toc\}\{)chapter\}", r"\1section}", t)
        convert.demoted = True
    elif PROMOTE:
        order = {"section": "chapter", "subsection": "section", "subsubsection": "subsection",
                 "paragraph": "subsubsection", "subparagraph": "paragraph"}
        t = re.sub(r"\\(section|subsection|subsubsection|paragraph|subparagraph)(?![A-Za-z])",
                   lambda m: "\\" + order[m.group(1)], t)
        t = re.sub(r"(\\addcontentsline\{toc\}\{)section\}", r"\1chapter}", t)
        convert.promoted = True
    if re.search(r"\\cite(p|t|alp|alt|yearpar)(?![A-Za-z])", t) and TARGET_BIBLATEX:
        bl = {"p": "parencite", "t": "textcite", "alp": "cite", "alt": "cite", "yearpar": "parencite*"}
        n = len(re.findall(r"\\cite(p|t|alp|alt|yearpar)(?![A-Za-z])", t))
        t = re.sub(r"\\cite(p|t|alp|alt|yearpar)(?![A-Za-z])", lambda m: "\\" + bl[m.group(1)], t)
        convert.bl_cites += n
    elif re.search(r"\\cite(p|t|alp|alt)(?![A-Za-z])", t) and not target_has("natbib"):
        if target_has("cite") or NEW_CLASS in ("IEEEtran", "ieeeaccess"):
            n = len(re.findall(r"\\cite(p|t|alp|alt)(?![A-Za-z])", t))
            t = re.sub(r"\\cite(p|t|alp|alt)(?![A-Za-z])", r"\\cite", t)
            convert.cites += n
        elif "natbib" not in added_pkgs:
            added_pkgs.insert(0, "natbib")
    return t.split("\n")
convert.demoted = False
convert.promoted = False
convert.cites = 0
convert.bl_cites = 0
content = convert(content)
if old_app:
    old_app = convert(old_app)
if old_abstract:
    old_abstract = "\n".join(convert(old_abstract.split("\n")))
if convert.demoted:
    notes.append("chapters became sections (the new class has no \\chapter)")
    for l in content:
        if re.match(r"\s*\\(input|include)\{", uncommented(l)):
            warnings.append("files you \\input/\\include may still use \\chapter: change those by hand")
            break
if convert.promoted:
    notes.append("sections became chapters (the new template is organised in chapters)")
if convert.cites:
    notes.append("%d \\citep/\\citet became \\cite (the new template uses numeric citations)" % convert.cites)
if convert.bl_cites:
    notes.append("%d \\citep/\\citet became \\parencite/\\textcite (the new template uses biblatex)" % convert.bl_cites)

# --------------------------------------------- build the new main.tex --
def replace_span(text, span, value):
    if re.search(r"(?<!\\)%[^\n]*$", value):
        value += "\n"
    return text[: span[0]] + value + text[span[1]:]

new_text = NEW
if old_title:
    m = find_cmd(new_text, TITLE_CMDS)
    if m:
        if m["opt"]:
            new_text = replace_span(new_text, m["arg"], old_title)
            m2 = find_cmd(new_text, TITLE_CMDS)
            new_text = replace_span(new_text, m2["opt"], old_title)
        else:
            new_text = replace_span(new_text, m["arg"], old_title)
        notes.append("title")
if old_abstract:
    m = find_env(new_text, ["abstract"])
    if m:
        new_text = replace_span(new_text, m["arg"], "\n" + old_abstract + "\n")
        notes.append("abstract")
    else:
        m = find_cmd(new_text, ["abstract"])
        if m:
            new_text = replace_span(new_text, m["arg"], old_abstract)
            notes.append("abstract")
        else:
            lines = new_text.split("\n")
            for i, l in enumerate(lines):
                if re.match(r"\s*\\chapter\*\s*\{\s*(Abstract|Resumo|Summary)\s*\}", uncommented(l)):
                    k = i + 1
                    while k < len(lines) and re.match(r"\s*\\addcontentsline", uncommented(lines[k])):
                        k += 1
                    e = k
                    while e < len(lines) and not re.match(r"\s*\\(tableofcontents|listof\w+|chapter|section|cleardoublepage|clearpage|newpage|pagenumbering|mainmatter)", uncommented(lines[e])):
                        e += 1
                    lines[k:e] = [old_abstract, ""]
                    new_text = "\n".join(lines)
                    notes.append("abstract")
                    break
    if "abstract" not in notes:
        warnings.append("the new template keeps its abstract outside main.tex (e.g. in a front/ file): copy yours from the backup")
if old_keywords:
    m = find_env(new_text, ["IEEEkeywords", "keywords"])
    if m:
        new_text = replace_span(new_text, m["arg"], "\n" + old_keywords + "\n")
        notes.append("keywords")
    else:
        m = find_cmd(new_text, ["keyword", "keywords"])
        if m:
            new_text = replace_span(new_text, m["arg"], old_keywords)
            notes.append("keywords")

pre, body, tail = split_doc(new_text)
ns = content_start(body)
if ns is None:
    ns = next((i for i, l in enumerate(body) if END.match(uncommented(l))), len(body))
    ne = ns
else:
    ne = content_end(body, ns)

front = body[:ns]
rest = body[ne:]

# the new template's own appendix sample is replaced by yours (or dropped)
a, ae, _ = appendix_block(rest, 0)
appendix_inserted = False
if a is not None:
    rest = rest[:a] + ((["\\appendix"] + old_app + [""]) if old_app else []) + rest[ae:]
    appendix_inserted = bool(old_app)

# bibliography
if old_bibfiles or old_inline_bib:
    out, i, done = [], 0, False
    while i < len(rest):
        u = uncommented(rest[i])
        if re.match(r"\s*\\begin\{thebibliography\}", u):
            j = i
            while j < len(rest) and not re.search(r"\\end\{thebibliography\}", rest[j]):
                j += 1
            if old_bibfiles:
                style = old_style if old_style and (target_has("natbib") or not old_style.endswith("nat")) else None
                if NEW_CLASS in ("IEEEtran", "ieeeaccess"):
                    style = "IEEEtran"
                out += ["\\bibliographystyle{%s}" % (style or "plain"), "\\bibliography{%s}" % ",".join(old_bibfiles)]
            else:
                out += old_inline_bib.split("\n")
            i, done = j + 1, True
            continue
        m = re.match(r"(\s*\\bibliography\s*\{)[^}]*(\}.*)", rest[i])
        if m and not u.strip().startswith("\\bibliographystyle"):
            if old_bibfiles:
                out.append(m.group(1) + ",".join(old_bibfiles) + m.group(2))
            else:
                out += old_inline_bib.split("\n")
            done = True
            i += 1
            continue
        out.append(rest[i])
        i += 1
    rest = out
    if not done and old_bibfiles:
        pre_txt = "\n".join(pre)
        if "\\addbibresource" in pre_txt:
            pre_txt = re.sub(r"\\addbibresource(\[[^\]]*\])?\{[^}]*\}",
                             lambda m: "\n".join("\\addbibresource{%s.bib}" % f for f in old_bibfiles), pre_txt, count=1)
            pre = pre_txt.split("\n")
        elif old_bib_frame:
            rest = old_bib_frame + [""] + rest
        else:
            rest = ["\\bibliographystyle{%s}" % (old_style or "plain"),
                    "\\bibliography{%s}" % ",".join(old_bibfiles), ""] + rest
    notes.append("bibliography (%s)" % (", ".join(f + ".bib" for f in old_bibfiles) or "your reference list"))
else:
    # no bibliography before: drop the template's sample reference list
    out, i = [], 0
    while i < len(rest):
        if re.match(r"\s*\\begin\{thebibliography\}", uncommented(rest[i])):
            while i < len(rest) and not re.search(r"\\end\{thebibliography\}", rest[i]):
                i += 1
            i += 1
            continue
        out.append(rest[i])
        i += 1
    rest = out

# after the bibliography, keep only what the class needs (biographies, \EOD, ...);
# sample text there (e.g. IEEE's red guidance paragraph) goes
last_bib = max((i for i, l in enumerate(rest) if BIBLINE.match(uncommented(l))
                or re.search(r"\\end\{thebibliography\}", l)), default=None)
def open_envs(lines):
    st = []
    for l in lines:
        for m in re.finditer(r"\\(begin|end)\{([^}]*)\}", uncommented(l)):
            if m.group(1) == "begin":
                st.append(m.group(2))
            elif m.group(2) in st:
                del st[len(st) - 1 - st[::-1].index(m.group(2))]
    return st
if last_bib is not None:
    keep, inside = [], False
    still_open = open_envs(rest[: last_bib + 1])
    for l in rest[last_bib + 1:]:
        u = uncommented(l)
        if re.match(r"\s*\\begin\{IEEEbiography", u):
            inside = True
        m_end = re.match(r"\s*\\end\{([^}]*)\}", u)
        if m_end and m_end.group(1) in still_open and m_end.group(1) != "document":
            still_open.remove(m_end.group(1))
            keep.append(l)
        elif inside or re.match(r"\s*(\\(EOD|PublishersNote|balance|appendix)|\\end\{adjustwidth\})", u) or \
           (appendix_inserted and l in old_app):
            keep.append(l)
        elif is_blank_or_comment(l):
            keep.append(l)
        if re.search(r"\\end\{IEEEbiography", u):
            inside = False
    rest = rest[: last_bib + 1] + keep

body_new = front + content + [""]
if old_app and not appendix_inserted:
    body_new += ["\\appendix"] + old_app + [""]
body_new += rest

if carried or added_pkgs:
    block = ["% ---- carried over from your previous main.tex -------------------------------"]
    special = {"natbib": "\\usepackage[numbers]{natbib}", "fontenc": "\\usepackage[T1]{fontenc}"}
    maybe = [p for p in added_pkgs if p in NEW_MAYBE and p != "fontenc"]
    block += [special.get(p, "\\usepackage{%s}" % p) for p in added_pkgs if p not in maybe]
    hooked = ["\\@ifpackageloaded{%s}{}{\\usepackage{%s}}" % (p, p) for p in maybe]
    plain_carried = []
    for st in carried:
        m = re.match(r"\s*\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{([^},]*)\}\s*$", uncommented(st))
        if m and m.group(1).strip() in NEW_MAYBE:
            hooked.append("\\@ifpackageloaded{%s}{}{%s}" % (m.group(1).strip(), uncommented(st).strip()))
        else:
            plain_carried.append(st)
    if hooked:
        block += ["% (the class may load these itself; they are loaded only if it did not)",
                  "\\makeatletter",
                  "\\AddToHook{begindocument/before}{" + "".join(hooked) + "}",
                  "\\makeatother"]
    block += plain_carried
    meta = (old_title or "") + (old_abstract or "") + (old_keywords or "")
    in_meta = []
    for st in carried:
        m = re.match(r"\s*\\(?:newcommand|renewcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\\([A-Za-z]+)\}?\s*\[1\]", st)
        if m and re.search(r"\\%s(?![A-Za-z])" % m.group(1), meta):
            in_meta.append(m.group(1))
    if in_meta:
        block += ["% (keeps " + ", ".join("\\" + x for x in in_meta) + " out of the PDF title/subject fields)",
                  "\\makeatletter",
                  "\\AddToHook{package/hyperref/after}{\\pdfstringdefDisableCommands{"
                  + "".join("\\let\\%s\\@firstofone" % x for x in in_meta) + "}}",
                  "\\makeatother"]
    pre = pre[:-1] + block + [""] + pre[-1:]
    if added_pkgs:
        notes.append("packages your text needs: " + ", ".join(added_pkgs))
    if carried:
        notes.append("%d line(s) of your own preamble (packages, macros)" % len(carried))

result = "\n".join(pre + body_new + tail)
with open(new_path, "w", encoding="utf-8", errors="surrogateescape") as f:
    f.write(result)

secs = len([l for l in content if SEC.match(uncommented(l)) or re.match(r"\s*\\(sub)*section", uncommented(l))])
print("  carried over: your text (%d lines, %d headings)%s" % (len(content), secs,
      (", " + ", ".join(notes)) if notes else ""))
for w in warnings:
    print("  check: " + w)
sys.exit(0)
