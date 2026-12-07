"""Generate the code-reference pages of the wiki from the docstrings in the code.

The code is the single source: every module, class, function, method, React
component and hook carries its own docstring / JSDoc, and this script only
collects them into three browsable pages with a link to the exact line:

    07-api.md       every HTTP/WebSocket endpoint (method, path, handler, description)
    08-backend.md   every backend module, class, function and method
    09-frontend.md  every frontend module, component, hook, function and type

    python docs/wiki/gen-code-reference.py           # regenerate the pages
    python docs/wiki/gen-code-reference.py --check   # exit 1 if anything is undocumented

Standard library only (ast for Python, a small declaration scanner for TypeScript),
so it runs anywhere the repository is checked out.
"""

import ast
import pathlib
import re
import sys
from dataclasses import dataclass, field

WIKI = pathlib.Path(__file__).resolve().parent
ROOT = WIKI.parent.parent
BACKEND = ROOT / "backend" / "src" / "reservations"
FRONTEND = ROOT / "frontend" / "src"

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "websocket"}

HEADER = (
    "<!-- Generováno skriptem docs/wiki/gen-code-reference.py z docstringů v kódu. "
    "Neupravujte ručně: upravte docstring v kódu a skript spusťte znovu. -->\n"
)


# ---------------------------------------------------------------- helpers


def rel(path: pathlib.Path) -> str:
    """Path of a repository file relative to the wiki folder (for Markdown links)."""
    return "../../" + path.relative_to(ROOT).as_posix()


def esc(text: str) -> str:
    """Escape what would break Markdown: ``|`` (table cells) everywhere, ``<``/``>``
    only outside code spans (inside them GitHub would show ``&lt;`` literally)."""
    parts = re.split(r"(`[^`]*`)", text)
    for i, part in enumerate(parts):
        if not part.startswith("`"):
            part = part.replace("<", "&lt;").replace(">", "&gt;")
        parts[i] = part.replace("|", "\\|")
    return "".join(parts)


def code(text: str) -> str:
    """Inline code span (for list items, not tables) that survives backticks inside."""
    return f"`` {text} ``" if "`" in text else f"`{text}`"


def paragraphs(doc: str) -> list[str]:
    """Split a docstring into paragraphs, each folded to one line.

    Lines that start a Google-style section item (``Args:``, ``- x``, ``name: ...``
    after a section header) are kept as separate lines so the structure survives.
    """
    out: list[str] = []
    for block in re.split(r"\n\s*\n", doc.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        if re.match(r"^(Args|Arguments|Returns|Raises|Yields|Note|Notes|Example|Examples):", lines[0]):
            out.append("**" + lines[0] + "** " + "; ".join(lines[1:]))
        else:
            out.append(" ".join(lines))
    return out


def summary(doc: str | None) -> str:
    """First paragraph of a docstring, or a visible marker when there is none."""
    if not doc:
        return "_(bez dokumentace)_"
    return esc(paragraphs(doc)[0])


def render_doc(doc: str | None, indent: str) -> str:
    """Whole docstring as indented Markdown under a list item."""
    if not doc:
        return f"{indent}_(bez dokumentace)_\n"
    return "".join(f"{indent}{esc(p)}\n\n" for p in paragraphs(doc)).rstrip("\n") + "\n"


def anchor(title: str) -> str:
    """GitHub heading slug (lowercase, punctuation dropped, spaces to dashes)."""
    slug = re.sub(r"[^\w\- ]", "", title.strip().lower(), flags=re.UNICODE)
    return slug.replace(" ", "-")


# ---------------------------------------------------------------- Python


@dataclass
class PySymbol:
    kind: str  # "class" | "def" | "method"
    name: str
    signature: str
    line: int
    doc: str | None
    members: list["PySymbol"] = field(default_factory=list)


@dataclass
class PyModule:
    path: pathlib.Path
    doc: str | None
    symbols: list[PySymbol]
    total: int  # documentable nodes (module + every class/def, nested ones included)
    documented: int
    missing: list[str]


def py_signature(node: ast.AST) -> str:
    """Compact one-line signature of a function or class."""
    if isinstance(node, ast.ClassDef):
        bases = ", ".join(ast.unparse(b) for b in node.bases)
        return f"class {node.name}({bases})" if bases else f"class {node.name}"
    args = ast.unparse(node.args)
    args = re.sub(r"\s*=\s*Depends\([^()]*(\([^()]*\))?[^()]*\)", "", args)  # FastAPI DI noise
    ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    sig = f"{prefix} {node.name}({args}){ret}"
    return sig if len(sig) <= 140 else sig[:137] + "…"


def parse_python(path: pathlib.Path) -> PyModule:
    """Read one module: its docstring, top-level symbols with methods, coverage."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    missing = [f"{path.relative_to(ROOT)}:{n.lineno} {n.name}" for n in nodes if not ast.get_docstring(n)]
    if not ast.get_docstring(tree):
        missing.insert(0, f"{path.relative_to(ROOT)}:1 <module>")
    symbols = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            sym = PySymbol(
                "class" if isinstance(node, ast.ClassDef) else "def",
                node.name,
                py_signature(node),
                node.lineno,
                ast.get_docstring(node),
            )
            if isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        sym.members.append(
                            PySymbol("method", sub.name, py_signature(sub), sub.lineno, ast.get_docstring(sub))
                        )
            symbols.append(sym)
    total = len(nodes) + 1
    return PyModule(path, ast.get_docstring(tree), symbols, total, total - len(missing), missing)


def backend_modules() -> list[PyModule]:
    """Every backend module except Alembic revision files (they are history, not API)."""
    files = sorted(p for p in BACKEND.rglob("*.py") if "migrations/versions" not in p.as_posix())
    return [parse_python(p) for p in files]


# ---------------------------------------------------------------- endpoints


@dataclass
class Endpoint:
    method: str
    path: str
    handler: str
    file: pathlib.Path
    line: int
    doc: str | None


def router_prefix(tree: ast.Module) -> str:
    """The ``prefix=`` of the module's ``router = APIRouter(...)``, or ``""``."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            if getattr(node.value.func, "id", "") == "APIRouter":
                for kw in node.value.keywords:
                    if kw.arg == "prefix" and isinstance(kw.value, ast.Constant):
                        return kw.value.value
    return ""


def endpoints() -> dict[str, list[Endpoint]]:
    """All routes per API module, read from ``@router.<method>(path)`` decorators."""
    result: dict[str, list[Endpoint]] = {}
    for path in sorted((BACKEND / "api").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        prefix = router_prefix(tree)
        found = []
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if (
                    isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and getattr(dec.func.value, "id", "") == "router"
                    and dec.func.attr in HTTP_METHODS
                    and dec.args
                    and isinstance(dec.args[0], ast.Constant)
                ):
                    method = "WS" if dec.func.attr == "websocket" else dec.func.attr.upper()
                    found.append(
                        Endpoint(method, prefix + dec.args[0].value or "/", node.name, path, node.lineno, ast.get_docstring(node))
                    )
        if found:
            result[path.stem] = found
    return result


# ---------------------------------------------------------------- TypeScript

TS_DECL = re.compile(
    r"^(?P<export>export\s+(?:default\s+)?)?(?:declare\s+)?"
    r"(?P<kind>async\s+function|function|const|let|class|interface|type|enum)\s+"
    r"(?P<name>[A-Za-z_$][\w$]*)"
)


@dataclass
class TsSymbol:
    kind: str
    name: str
    exported: bool
    signature: str
    line: int
    doc: str | None


@dataclass
class TsModule:
    path: pathlib.Path
    doc: str | None
    symbols: list[TsSymbol]
    total: int
    documented: int
    missing: list[str]


def jsdoc_text(block: str) -> str:
    """Strip ``/** */`` and leading ``*`` from a JSDoc block."""
    body = block.strip()[3:-2]
    return "\n".join(re.sub(r"^\s*\* ?", "", ln) for ln in body.splitlines()).strip()


def parse_ts(path: pathlib.Path) -> TsModule:
    """Find top-level declarations and the JSDoc block directly above each.

    Counted as documentable: every exported declaration and every top-level
    ``function`` (exported or not, e.g. shadcn-style ``function Button`` that is
    exported later via ``export { Button }``). A ``//`` comment line between the
    JSDoc and the declaration (lint pragmas) does not break the association.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    symbols: list[TsSymbol] = []
    module_doc = None
    pending: list[str] = []  # lines of the last JSDoc block not yet consumed
    in_block = False
    block: list[str] = []
    first_code_seen = False
    for idx, raw in enumerate(lines):
        line = raw.rstrip()
        if in_block:
            block.append(line)
            if "*/" in line:
                in_block = False
                pending = block
            continue
        if line.startswith("/**"):
            block = [line]
            if "*/" in line[3:]:
                pending = block
            else:
                in_block = True
            continue
        if not line.strip() or line.lstrip().startswith("//"):
            if not line.strip() and pending and not first_code_seen and module_doc is None:
                # a JSDoc followed by a blank line before any code = module comment
                module_doc = jsdoc_text("\n".join(pending))
                pending = []
            continue
        if line.startswith("import ") or line.startswith("} from") or line.startswith('"use'):
            if pending and module_doc is None and not first_code_seen:
                module_doc = jsdoc_text("\n".join(pending))
            pending = []
            continue
        match = TS_DECL.match(line)
        if match and not raw.startswith((" ", "\t")):
            first_code_seen = True
            kind = match["kind"].replace("async ", "")
            exported = bool(match["export"])
            documentable = exported or kind == "function"
            if documentable:
                if kind in ("function", "class", "interface", "enum"):
                    sig = line.split(" {")[0]
                elif "=>" in line:
                    sig = line.split("=>")[0] + "=>"
                else:
                    sig = line.split(" = ")[0]
                sig = sig.rstrip("{ ").strip()
                if len(sig) > 140:
                    sig = sig[:137] + "…"
                doc = jsdoc_text("\n".join(pending)) if pending else None
                symbols.append(TsSymbol(kind, match["name"], exported, sig, idx + 1, doc))
        elif line.strip():
            first_code_seen = first_code_seen or not line.startswith("import")
        pending = []
    missing = [f"{path.relative_to(ROOT)}:{s.line} {s.name}" for s in symbols if not s.doc]
    return TsModule(path, module_doc, symbols, len(symbols), len(symbols) - len(missing), missing)


def frontend_modules() -> list[TsModule]:
    """Every .ts/.tsx under frontend/src except translation tables and type shims."""
    files = sorted(
        p
        for p in FRONTEND.rglob("*.ts*")
        if "/locales/" not in p.as_posix() and not p.name.endswith(".d.ts")
    )
    return [parse_ts(p) for p in files]


# ---------------------------------------------------------------- rendering


def coverage_line(done: int, total: int) -> str:
    pct = 100 * done / total if total else 100
    return f"Zdokumentováno **{done} z {total}** ({pct:.0f} %)."


def render_api(groups: dict[str, list[Endpoint]]) -> str:
    total = sum(len(v) for v in groups.values())
    done = sum(1 for v in groups.values() for e in v if e.doc)
    out = [
        HEADER,
        "# API: všechny endpointy\n",
        "[← Domů](README.md) · [Backend: moduly a funkce](08-backend.md) · [Frontend](09-frontend.md)\n",
        "Každý HTTP a WebSocket endpoint backendu. Popis je první odstavec docstringu obsluhující "
        "funkce, odkaz vede na její řádek v kódu. Stejné popisy ukazuje i běžící aplikace na "
        "`http://localhost:8000/docs` (Swagger UI) a `/redoc`, protože FastAPI z docstringu "
        "skládá popis endpointu.\n",
        coverage_line(done, total) + "\n",
        "| Modul | Endpointů |\n|---|---|\n"
        + "".join(f"| [`api/{m}.py`](#{anchor('api/' + m + '.py')}) | {len(v)} |\n" for m, v in groups.items()),
    ]
    for module, eps in groups.items():
        path = eps[0].file
        out.append(f"\n## api/{module}.py\n\n[Zdrojový soubor]({rel(path)})\n\n")
        out.append("| Metoda | Cesta | Funkce | Popis |\n|---|---|---|---|\n")
        for e in eps:
            out.append(
                f"| `{e.method}` | `{esc(e.path)}` | [`{e.handler}`]({rel(e.file)}#L{e.line}) | {summary(e.doc)} |\n"
            )
    return "\n".join(out)


BACKEND_GROUPS = [
    ("Doména a služby", lambda p: p.parent == BACKEND),
    ("API (routery)", lambda p: p.parent.name == "api"),
    ("Modely (tabulky)", lambda p: p.parent.name == "models"),
    ("Schémata (Pydantic, tvar JSON)", lambda p: p.parent.name == "schemas"),
    ("Migrace (prostředí Alembicu)", lambda p: "migrations" in p.parts),
]


def render_backend(mods: list[PyModule]) -> str:
    total = sum(m.total for m in mods)
    done = sum(m.documented for m in mods)
    out = [
        HEADER,
        "# Backend: moduly, třídy a funkce\n",
        "[← Domů](README.md) · [API: endpointy](07-api.md) · [Frontend](09-frontend.md)\n",
        "Celý balíček `backend/src/reservations/`: u každého modulu jeho docstring, pak každá třída "
        "(s metodami) a funkce se signaturou, odkazem na řádek a celým docstringem. Revize migrací "
        "(`migrations/versions/`) nejsou zahrnuté: jsou to záznamy historie schématu, ne API.\n",
        "Kudy začít: stavový automat rezervace je [`lifecycle.py`](#lifecyclepy), obchodní pravidla "
        "[`rules.py`](#rulespy) a [`booking_validation.py`](#booking_validationpy), tabulka rezervací "
        "s exclusion constraintem [`models/reservation.py`](#modelsreservationpy).\n",
        coverage_line(done, total) + " Počítá se modul, každá třída, funkce i metoda.\n",
    ]
    for title, pred in BACKEND_GROUPS:
        group = [m for m in mods if pred(m.path)]
        if not group:
            continue
        out.append(f"\n## {title}\n\n")
        out.append(
            " · ".join(
                f"[`{m.path.relative_to(BACKEND).as_posix()}`](#{anchor(m.path.relative_to(BACKEND).as_posix())})"
                for m in group
            )
            + "\n"
        )
        for m in group:
            name = m.path.relative_to(BACKEND).as_posix()
            out.append(f"\n### `{name}`\n\n[Zdrojový soubor]({rel(m.path)})\n\n")
            out.append(render_doc(m.doc, "") + "\n")
            for s in m.symbols:
                out.append(f"- **[{code(s.signature)}]({rel(m.path)}#L{s.line})**\n\n")
                out.append(render_doc(s.doc, "  ") + "\n")
                for mem in s.members:
                    out.append(f"  - [{code(mem.signature)}]({rel(m.path)}#L{mem.line})\n\n")
                    out.append(render_doc(mem.doc, "    ") + "\n")
    return "\n".join(out)


FRONTEND_GROUPS = [
    ("Vstup a routování", lambda p: p.parent == FRONTEND),
    ("Knihovna (lib/): API klient, dotazy, formátování, i18n", lambda p: p.parent.name == "lib"),
    ("Typy (types/)", lambda p: p.parent.name == "types"),
    ("Stránky (pages/)", lambda p: "pages" in p.relative_to(FRONTEND).parts),
    ("Sdílené komponenty (components/shared/)", lambda p: p.parent.name == "shared"),
    ("UI primitiva (components/ui/)", lambda p: p.parent.name == "ui"),
]


def render_frontend(mods: list[TsModule]) -> str:
    total = sum(m.total for m in mods)
    done = sum(m.documented for m in mods)
    out = [
        HEADER,
        "# Frontend: stránky, komponenty, hooky a funkce\n",
        "[← Domů](README.md) · [API: endpointy](07-api.md) · [Backend](08-backend.md)\n",
        "Celé `frontend/src/` kromě překladových tabulek (`locales/`). U každého souboru jeho úvodní "
        "komentář, pak každá exportovaná deklarace a každá funkce na nejvyšší úrovni s odkazem na "
        "řádek a JSDoc.\n",
        coverage_line(done, total) + "\n",
    ]
    for title, pred in FRONTEND_GROUPS:
        group = [m for m in mods if pred(m.path)]
        if not group:
            continue
        out.append(f"\n## {title}\n")
        for m in group:
            name = m.path.relative_to(FRONTEND).as_posix()
            out.append(f"\n### `{name}`\n\n[Zdrojový soubor]({rel(m.path)})\n\n")
            if m.doc:
                out.append(render_doc(m.doc, "") + "\n")
            for s in m.symbols:
                out.append(f"- **[{code(s.signature)}]({rel(m.path)}#L{s.line})**\n\n")
                out.append(render_doc(s.doc, "  ") + "\n")
    return "\n".join(out)


# ---------------------------------------------------------------- main


def main() -> int:
    """Write the three pages, or with ``--check`` only report undocumented symbols."""
    py = backend_modules()
    ts = frontend_modules()
    eps = endpoints()
    missing = [x for m in py for x in m.missing] + [x for m in ts for x in m.missing]
    if "--check" in sys.argv:
        for item in missing:
            print("undocumented:", item)
        print(f"backend {sum(m.documented for m in py)}/{sum(m.total for m in py)}, "
              f"frontend {sum(m.documented for m in ts)}/{sum(m.total for m in ts)}")
        return 1 if missing else 0
    (WIKI / "07-api.md").write_text(render_api(eps), encoding="utf-8")
    (WIKI / "08-backend.md").write_text(render_backend(py), encoding="utf-8")
    (WIKI / "09-frontend.md").write_text(render_frontend(ts), encoding="utf-8")
    print(f"wrote 07-api.md, 08-backend.md, 09-frontend.md ({len(missing)} undocumented)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
