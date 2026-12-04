# create_latex

Start a LaTeX project from a template with one command, and compile it with one
more. Bash, Linux, TeX Live. No sudo.

```bash
create_latex <project_name> report
cd <project_name> && build_tex          # or ./build.sh  -> main.pdf
```

Every project gets the same layout:

```
<project_name>/
├── main.tex          the template's main file, your name/affiliation filled in
├── references.bib    (only if the template has no .bib of its own)
├── figures/          \graphicspath points here
├── main.pdf          the compiled PDF, copied here after every successful build
├── build/            work files (aux, log, bbl, build/main.pdf)
├── build.sh          ./build.sh | ./build.sh watch | ./build.sh open | ./build.sh clean
├── .latexmkrc        build/ as output dir, glossaries, \include{} subfolders
├── .create_latex    the project's template and profile (for --template/--profile)
├── .gitignore
└── .vscode/settings.json   LaTeX Workshop writes to build/ too
```

`build.sh` uses `latexmk` (BibTeX or Biber, glossaries, reruns) and falls back to
plain `pdflatex` passes when `latexmk` is missing. A draft with
`\bibliography{...}` but no `\cite` yet still builds (BibTeX would otherwise
stop it). When `bibtexu` is installed (it comes with TeX Live) it replaces
`bibtex`, so names with accents such as "Łukasz Zamęcki" survive abbreviation
by styles like IEEEtran; a `\cite` key missing from the `.bib` stays a warning. After every successful build,
including in `./build.sh watch`, it copies `build/main.pdf` to `main.pdf` in the
project folder; a failed build leaves the last good `main.pdf` in place. On
failure it prints the first LaTeX errors, and it tells you when a `.bib` or
`.bst` file is missing.

**This repository ships only three generic example templates** (`article`,
`report`, `beamer`) that need nothing but TeX Live. Journal, conference and
university templates are not redistributed here: you download them from their
publishers and install them in one command, see
[Installing new templates](#installing-new-templates).

---

## Install

```bash
# 1. LaTeX (Debian/Ubuntu)
sudo apt install texlive-latex-extra texlive-publishers texlive-science \
                 texlive-bibtex-extra biber latexmk texlive-font-utils unzip

# 2. this tool
git clone https://github.com/n0t1cs/create_latex.git
cd create_latex
./install.sh            # asks for your name, ORCID and a first affiliation profile
source ~/.bashrc        # or open a new terminal
```

Re-run `./install.sh` after `git pull` to update. Your config and the templates
you installed are kept.

| what              | where |
|-------------------|-------|
| command           | `~/.local/bin/create_latex` |
| templates         | `~/.local/share/create_latex/templates/<name>/` |
| your details      | `~/.config/create_latex/config` |
| installed classes | `~/texmf/tex/latex/<name>/`, `~/texmf/bibtex/bst/<name>/`, `~/texmf/fonts/*/<name>/` |

## Usage

```bash
create_latex <project_name> <template>               # new project in the current folder
create_latex -p <profile> <project_name> <template>  # with a specific author profile
create_latex --local <project_name> <template>       # + copy of shared class files (submission / Overleaf)
create_latex --list                                  # templates, and what is missing
create_latex --profiles                              # your author profiles
create_latex --add-template <name> <folder|zip> [main.tex]
create_latex --install-class <name> <folder|zip|file>
create_latex --remove-template <name>

# inside a project (from any of its folders)
create_latex --template <name>                       # switch the project to another template
create_latex --profile <name>                        # switch the author profile
create_latex --info                                  # template and profile of this project
```

Tab completion works for options, template names and profile names.

### Inside a project: switch template or profile

Every project remembers its template and profile in a small `.create_latex`
file, so from any folder of the project you can change your mind later:

```bash
create_latex --template mdpi          # same project, now an MDPI paper
create_latex --profile university     # same project, now under your student affiliation
create_latex --template ieee_conf --profile university   # both at once
create_latex --info                   # what this project uses now
```

- `--template` rebuilds `main.tex` from the new template and **carries your
  text over**: everything from your first `\section`/`\chapter` to the
  bibliography, the appendix, title, abstract, keywords, your `.bib` files and
  your own preamble lines (packages, `\newcommand`s, ...). The front matter and
  author block become the new template's, filled from your profile. Along the
  way it adapts what the new class needs:
  - chapters become sections in a class without `\chapter` (IEEE, MDPI,
    article), and sections become chapters in a template organised in chapters
    (report, thesis), so a round trip gives back the same structure;
  - `\citep`/`\citet` become `\cite` for numeric IEEE styles, or
    `\parencite`/`\textcite` when the new template uses biblatex;
  - packages your text uses (`\cref`, `\si`, `booktabs`, ...) are added when
    the new template lacks them, plus `fontenc` (T1) when the text or the `.bib`
    has accented letters; packages the new class may load itself are loaded
    only if it did not, so options never clash;
  - slides go to slides (`beamer` to `isep_inesctec`, with the References
    frame); slides and documents are not converted into each other.

  It prints what it carried over and what to check by hand (co-authors, an
  abstract the new template keeps in a `front/` file). Your old file is kept as
  `main.tex.bak`, and the new template's other files are added only where the
  project does not have them yet: your chapters, figures, `.bib` and `build.sh`
  are never overwritten. Converting this needs `python3`.
- `--profile` updates the author block in place: the lines still as the
  template wrote them are filled in again with the new profile (also fields the
  old one left empty), and the old affiliation/e-mail/... are replaced in lines
  you edited. Comments and your own text are not touched. It shows every change
  and asks before applying; changed files are saved first as `<file>.bak`.
- Projects created before this existed work too: the template and profile are
  recognised from `main.tex`. If the profile cannot be recognised:
  `create_latex --profile <new> --from <old>`.

### Export to Overleaf

```bash
create_latex --export overleaf        # inside the project -> <project>-overleaf.zip
```

On Overleaf: **New Project > Upload Project** and choose the zip. It holds your
sources (`main.tex`, `.bib`, chapters, figures) and every file the build takes
from your own `~/texmf` that Overleaf does not have: classes, styles, `.bst`
files, logos and fonts. They are placed as the publisher's own Overleaf template
places them (MDPI keeps its `Definitions/` folder, IEEE Access its fonts next to
`main.tex`). The list comes from the build itself (`build/main.fls` and the
BibTeX/Biber files), so nothing unused is added and nothing used is missed.

A `latexmkrc` is added when needed (Overleaf reads it): class subfolders on the
search path, `bibtexu` for accented names in the `.bib`, and `makeglossaries`.
Before writing the zip the project is built, and afterwards the zip's content is
built again with your `~/texmf` hidden, so a zip that would fail on Overleaf is
reported here. Files read from outside the project (an absolute `\input` path,
say) are listed, because Overleaf cannot see them. Build output, backups and
the tool's own files (`build/`, `*.bak`, `build.sh`, `.create_latex`) stay out.
For XeLaTeX/LuaLaTeX projects it reminds you to set Overleaf's compiler.

### Notes while writing: `\todo{}` and `\idea{}`

Every project, whatever its template, has two draft-note commands:

```latex
\todo{find the source of this claim}   % red, bold:  ToDo: find the source of this claim
\idea{maybe compare with the 2019 survey} % blue, bold
```

They are defined just before `\begin{document}` in `main.tex` (also in templates
you add later), in a block marked "remove before submission". If a template
already defines them, or loads `todonotes`, its own version is kept.

### Building: `build_tex`

Inside a project, `build_tex` does the same as `./build.sh`, from any folder of
the project (also `Chapters/`, `figures/`, `build/`):

```bash
build_tex            # compile -> main.pdf
build_tex watch      # recompile on every save (arguments go to build.sh)
build_tex open | clean
```

It looks for a `build.sh` next to a `.tex` file in the current folder and the
folders above it; if there is none, up to 3 levels below, and when it finds
several projects there it asks which one to build. Build scripts of non-LaTeX
projects are never run.

## Example templates

| name      | document |
|-----------|----------|
| `article` | article, A4, natbib numeric, cleveref, siunitx |
| `report`  | report: title page (with course/supervisor when your profile has them), abstract, TOC/LOF/LOT, chapters, appendix |
| `beamer`  | beamer 16:9, Madrid theme, outline per section, references frame |

They are starting points and examples of how a template is written; edit them
freely in `~/.local/share/create_latex/templates/`.

## Author profiles

`~/.config/create_latex/config` holds your details. One person often writes
under several affiliations (a research institute for papers, a university as a
student for the thesis and coursework), so the config has one **profile per
affiliation**. `[defaults]` says who you are; each profile says where you write
from. The annotated file is [`config.example`](config.example).

```ini
[defaults]
author          = John Doe
orcid           = XXXX-XXXX-XXXX-XXXX
default_profile = institute

# Research job: papers, project reports, conference talks
[profile institute]
affiliation       = Research Institute -- Full Name of the Institute, City, Country
affiliation_short = Research Institute
email             = john.doe@institute.org
role              = Researcher

# Student: thesis, coursework, defence slides
[profile university]
affiliation       = School of Engineering, University, City, Country
affiliation_short = University
email             = 1234567@university.edu
role              = Student
student_number    = 1234567
course            = Doctoral Programme in Engineering
supervisor        = Jane Roe, Richard Roe
```

```bash
create_latex paper_x article                    # institute profile (default_profile)
create_latex -p university phd_proposal report  # university (student) profile
create_latex --profiles                         # list them
```

Which profile is used: `-p` if given, else the template's preferred profile
(`PROFILE=` in its `template.conf`), else `default_profile`.

Every key is a placeholder in templates: `student_number` → `@@STUDENT_NUMBER@@`,
`course` → `@@COURSE@@`, and so on. Comments are whole lines starting with `#`.
A placeholder the profile does not define is left empty (create_latex tells you
which ones).

---

## Installing new templates

A template is a folder with a `main.tex` (plus anything else it needs: class
files, chapters, logos, a `.bib`). Installed templates live in
`~/.local/share/create_latex/templates/<name>/`, and `create_latex --list`
shows them.

### 1. Download the template

From **Overleaf**: open the template's page → **Open as Template** →
**Menu → Download → Source**. You get a `.zip`.
From a **publisher or university**: download their LaTeX package (usually a `.zip`).

Where to find common ones:

| template | where |
|----------|-------|
| MDPI journals | [mdpi.com/authors/latex](https://www.mdpi.com/authors/latex) · [Overleaf](https://www.overleaf.com/latex/templates/mdpi-article-template/fcpwsspfzsph) |
| IEEE Access | [ieeeaccess.ieee.org → Preparing your article](https://ieeeaccess.ieee.org/authors/preparing-your-article/) |
| IEEE conference | [Overleaf: IEEE Conference Template](https://www.overleaf.com/latex/templates/ieee-conference-template/grfzhhncsfqn) · [ieee.org conference templates](https://www.ieee.org/conferences/publishing/templates.html) |
| IEEE journals (IEEEtran) | [Overleaf: IEEE Official Templates](https://www.overleaf.com/gallery/tagged/ieee-official) (the class ships with TeX Live) |
| ISEP MEEC MSc thesis | [Overleaf](https://www.overleaf.com/latex/templates/isep-meec-msc-thesis-slash-dissertation-latex-template/zdyypsqypqnm) |
| ISEP DEE BSc report | [Overleaf](https://www.overleaf.com/latex/templates/isep-dee-bsc-latex-template/kqkmqnjbbpvj) |
| ISEP DEE beamer | [Overleaf](https://www.overleaf.com/latex/templates/isep-dee-beamer-presentation-template/phnvnnqhjzcn) |

### 2. Install it under a short name

```bash
create_latex --add-template mdpi            ~/Downloads/MDPI_template_ACS.zip
create_latex --add-template ieee_access     ~/Downloads/ACCESS_latex_template_20240429.zip
create_latex --add-template ieee_conference ~/Downloads/IEEE_Conference_Template.zip
```

The source can be a `.zip` or an unzipped folder. `--add-template`:

- unwraps a download that is just one folder inside another,
- finds the main file (the only top-level `.tex` with `\documentclass`) and
  renames it to `main.tex`. If there are several, name it:
  `create_latex --add-template thesis ~/Downloads/thesis_template main_en.tex`
- drops aux/log files, the compiled sample PDF, and class files identical to
  the ones TeX Live already has,
- writes a `template.conf` you can edit (step 4).

Then use it like any other template:

```bash
create_latex my_paper mdpi
cd my_paper && ./build.sh          # -> my_paper/main.pdf
```

### 3. Mark where your details go (optional)

Your details themselves are already in `~/.config/create_latex/config`; nothing
to change there. But a downloaded template has a sample author typed into its
`main.tex` (e.g. `First A. Author`), and create_latex cannot guess that this is
where your name belongs. So, once per template, open
`~/.local/share/create_latex/templates/<name>/main.tex` and replace the sample
data with placeholders. From then on every new project from that template gets
your details from the config (from the profile chosen with `-p`):

```latex
\author{@@AUTHOR@@}                                  % was: First A. Author
\address{@@AFFILIATION@@ (e-mail: @@EMAIL@@)}
\newcommand{\orcidauthorA}{@@ORCID@@}
\title{@@TITLE@@}                                    % the project name
```

| placeholder | value |
|-------------|-------|
| `@@AUTHOR@@ @@ORCID@@ @@AFFILIATION@@ @@AFFILIATION_SHORT@@ @@EMAIL@@` | your profile |
| `@@ANY_KEY@@` | any other key in your profile (`student_number`, `course`, ...) |
| `@@TITLE@@` | project name with `_`/`-` as spaces |
| `@@AUTHOR_UPPER@@`, `@@AUTHOR_SURNAME@@` | derived from `author` |
| `@@PROFILE@@`, `@@YEAR@@` | profile used, current year |

### 4. Describe it (optional)

`~/.local/share/create_latex/templates/<name>/template.conf`:

```bash
DESCRIPTION="IEEE Access article"        # shown by --list
REQUIRES="IEEEtran.cls"                  # files LaTeX must find; --list flags missing ones
HINT="sudo apt install texlive-publishers"   # shown when something is missing
SOURCE="https://ieeeaccess.ieee.org/authors/preparing-your-article/"
PROFILE="university"                     # preferred author profile for this template
BUNDLE=""                                # see step 5
```

### 5. Share class files between projects (optional, advanced)

`--add-template` keeps a copy of the class files in every project, which is the
simplest and what publishers expect at submission. For a journal you write for
often, you can instead install its class once into `~/texmf` and drop the copy
from the template:

```bash
create_latex --install-class mdpi ~/Downloads/MDPI_template_ACS     # class, .bst, logos -> ~/texmf
create_latex --add-template  mdpi ~/Downloads/MDPI_template_ACS
rm -r ~/.local/share/create_latex/templates/mdpi/Definitions         # use the shared copy
echo 'BUNDLE="mdpi"' >> ~/.local/share/create_latex/templates/mdpi/template.conf
```

`--install-class` sorts a bundle into the right `~/texmf` folders (`.cls/.sty`/logos
→ `tex/latex/<name>`, `.bst` → `bibtex/bst/<name>`, `.map/.tfm/.pfb` →
`fonts/...`), skips the sample document and files TeX Live already has, and
pre-converts EPS logos to PDF. With `BUNDLE` set,
`create_latex --local <project> mdpi` copies the class files back into a project
when you need to submit it or upload it to Overleaf.

### Custom bibliography styles (.bst) and packages (.sty)

A project normally needs only its `.bib`: the `.bib` holds the references, and
the standard styles that format them (`IEEEtran`, `plain`, `unsrt`, `apalike`,
...) come with TeX Live. A **custom** style, such as a modified
`IEEEtran_doi.bst`, or a `.sty` of your own, is installed once and from then on
works in every project, exactly like the standard ones:

```bash
create_latex --install-class bibstyles ~/Downloads/IEEEtran_doi.bst
```

It goes to `~/texmf/bibtex/bst/bibstyles/` (a `.sty` to `~/texmf/tex/latex/bibstyles/`).
Run it again with other files under the same name to grow the collection.
If a project uses a style that is not installed, `./build.sh` says so and prints
this command.

When you share a project (co-author, Overleaf, journal submission), also keep a
copy of any custom `.bst`/`.sty` in the project folder: other computers do not
have your `~/texmf`.

### Update or remove a template

Edit its files in place, or remove it and add the new version:

```bash
create_latex --remove-template mdpi
create_latex --add-template mdpi ~/Downloads/MDPI_template_ACS_new.zip
```

`./install.sh` only refreshes the three example templates; the ones you added
are never touched.

---

## Uninstall

```bash
rm -rf ~/.local/bin/create_latex ~/.local/bin/build_tex ~/.local/share/create_latex ~/.config/create_latex \
       ~/.local/share/bash-completion/completions/create_latex
# then delete the two "create_latex" lines at the end of ~/.bashrc
# installed classes: rm -rf ~/texmf/*/*/<name> ~/texmf/fonts/*/*/<name>
```

## License

create_latex is released under the [MIT License](LICENSE). Anyone can use, copy,
modify, distribute and sell it, also in commercial and closed-source work, as
long as the copyright notice with the link to this repository stays in every
copy or substantial part of it:

```
Copyright (c) 2026 Gabriel André Araújo (https://github.com/n0t1cs/create_latex)
```

If you build something on top of create_latex, a line such as "Based on
[create_latex](https://github.com/n0t1cs/create_latex) by Gabriel André Araújo"
in your README is much appreciated.

As an extra permission, the files create_latex writes into your projects (the
`main.tex` skeletons, `build.sh`, `.latexmkrc`, `.gitignore` and the other
template files) are yours to use, change and share in those projects without the
notice. Your papers, reports, theses and their repositories never need to credit
create_latex.

Templates you download from publishers and universities keep their own licenses.
