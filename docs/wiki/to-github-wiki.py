"""Convert docs/wiki/*.md into GitHub Wiki pages.

docs/wiki/ is the single source (it ships in the submission ZIP). The GitHub Wiki
is a copy for reading on the web: wiki pages live in a separate repository, so
relative links to repository files become absolute links to `main`.

    python docs/wiki/to-github-wiki.py <clone of https://github.com/tylmarek1/C01.wiki.git>
"""

import pathlib
import re
import sys

REPO = "https://github.com/tylmarek1/C01"
SRC = pathlib.Path(__file__).resolve().parent
ROOT = SRC.parent.parent

PAGES = {
    "README.md": "Home",
    "01-pro-hodnotitele.md": "Pro-hodnotitele",
    "02-rychly-start.md": "Rychly-start",
    "03-architektura.md": "Architektura",
    "04-confirm-od-cile-po-test.md": "Confirm-od-cile-po-test",
    "05-cviceni.md": "Cviceni-C01-C12",
    "06-glosar.md": "Glosar",
    "07-api.md": "API-endpointy",
    "08-backend.md": "Backend-reference",
    "09-frontend.md": "Frontend-reference",
}

SIDEBAR = """**Courtly — wiki**

- [Domů](Home)
- [Pro hodnotitele](Pro-hodnotitele)
- [Rychlý start](Rychly-start)
- [Architektura](Architektura)
- [Confirm od cíle po test](Confirm-od-cile-po-test)
- [Cvičení C01–C12](Cviceni-C01-C12)
- [Glosář ID](Glosar)

**Referenční příručka kódu**

- [API: endpointy](API-endpointy)
- [Backend: moduly a funkce](Backend-reference)
- [Frontend: komponenty a funkce](Frontend-reference)

[Repozitář](https://github.com/tylmarek1/C01) · [SUBMISSION.md](https://github.com/tylmarek1/C01/blob/main/SUBMISSION.md)
"""

FOOTER = (
    "_Generováno z [`docs/wiki/`]({repo}/tree/main/docs/wiki) — "
    "upravujte tam, ne tady._\n"
)


def rewrite(match: re.Match) -> str:
    text, target = match.group(1), match.group(2)
    if target.startswith(("http://", "https://", "#")):
        return match.group(0)
    path, _, anchor = target.partition("#")
    anchor = f"#{anchor}" if anchor else ""
    if path in PAGES:
        return f"[{text}]({PAGES[path]}{anchor})"
    resolved = (SRC / path).resolve()
    rel = resolved.relative_to(ROOT).as_posix()
    kind = "tree" if resolved.is_dir() else "blob"
    return f"[{text}]({REPO}/{kind}/main/{rel}{anchor})"


def main() -> None:
    out = pathlib.Path(sys.argv[1])
    for name, page in PAGES.items():
        body = (SRC / name).read_text(encoding="utf-8")
        if page != "Home":  # GitHub already shows the page title as a heading
            body = re.sub(r"\A(<!--.*?-->\n+)?# .*\n+", "", body)
        body = re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", rewrite, body)
        body += "\n---\n" + FOOTER.format(repo=REPO)
        (out / f"{page}.md").write_text(body, encoding="utf-8")
    (out / "_Sidebar.md").write_text(SIDEBAR, encoding="utf-8")


if __name__ == "__main__":
    main()
