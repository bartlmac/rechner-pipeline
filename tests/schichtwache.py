"""Drei dateilokale Wachen für die Schichtgrenzen der PLV (ADR-033).

Geschützte Schichten: AST-Importe nur gemäß Schichtenkarte und zentraler
Erlaubnisliste in tests.schichtregeln; benannte Ausführungsbuiltins sind
per Name verboten. Außerhalb: lesbare Zielargumente unterstützter APIs
und ein Inventar bekannter Mechanismen, auch Serialisierung, Unterprozesse
und Bytecode. Sternimporte bekannter Namensräume zählen konservativ.
Literale Positionssterne werden normalisiert; nicht auswertbare Sternargumente
erkannter Lader werden ausdrücklich gemeldet. Die benannte Compileranweisung
__future__.annotations ist erlaubt. Neue Dateien/höhere Zahlen brauchen menschliche Ergänzung;
gleiche Zahlen beweisen keine unveränderte Bedeutung.

Schutz vor versehentlicher Kopplung. Keine Garantie gegen absichtliche
Umgehung durch Reflexion, Ladefunktionen erlaubter Bibliotheken,
berechnete Namen oder Datenfluss zwischen Dateien. Keine allgemeine
Datenfluss-, Scope- oder Ausführungsanalyse; absichtliche Umgehung bleibt
Aufgabe des Reviews durch den Code Owner.

Kommentare/Docstrings sind Prosa. Pfade zählen nur in erkannten Ladern;
belegte literale Path-Bestandteile sind Daten, ausführbare Unteraufrufe
übernehmen diese Ausnahme nicht. Einzelheiten und die endliche Liste der
Ziel-APIs stehen in ADR-033. Die Code-Karte bleibt zusätzliche Paketwache.

Knoten: system/architektur
"""

import ast
import _imp
import importlib
import importlib.machinery
import importlib.resources
import importlib.util
import pkgutil
import posixpath
import runpy
import types
import warnings
import zipimport
from importlib.util import resolve_name

from rechner_pipeline.ontologie.code_karte import SCHICHT_ERLAUBT
from tests.schichtregeln import AUSFUEHRUNGS_BUILTINS, EXTERNE_IMPORTE, SYMBOL_IMPORTE

# Die Referenzumgebung ist CPython 3.11. Der alte Importursprung gehört
# ebenfalls zum Verbot; seine Deprecation ist kein Fehler des Prüflings.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import imp

PAKETWURZELN = {"rechner_pipeline", *SCHICHT_ERLAUBT}
PFADKONSTRUKTOREN = {"pathlib." + n for n in ("Path", "PurePath", "PurePosixPath", "PureWindowsPath")}


def _bindungen(baum):
    """Literale Tupelbindungen und Parameterdefaults, ohne Aufrufsimulation."""
    def paare(ziel, wert):
        if isinstance(ziel, (ast.Tuple, ast.List)) and isinstance(wert, (ast.Tuple, ast.List)):
            sterne = [i for i, z in enumerate(ziel.elts) if isinstance(z, ast.Starred)]
            if not sterne and len(ziel.elts) == len(wert.elts):
                for z, w in zip(ziel.elts, wert.elts):
                    yield from paare(z, w)
            elif len(sterne) == 1 and len(wert.elts) >= len(ziel.elts) - 1:
                i = sterne[0]
                ende = len(wert.elts) - (len(ziel.elts) - i - 1)
                for z, w in zip(ziel.elts[:i], wert.elts[:i]):
                    yield from paare(z, w)
                yield from paare(ziel.elts[i].value, ast.List(elts=wert.elts[i:ende]))
                for z, w in zip(ziel.elts[i + 1:], wert.elts[ende:]):
                    yield from paare(z, w)
        elif isinstance(ziel, ast.Name):
            yield ziel.id, wert

    for n in ast.walk(baum):
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            for z in n.targets if isinstance(n, ast.Assign) else [n.target]:
                yield from paare(z, n.value)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            positionen = n.args.posonlyargs + n.args.args
            for a, wert in zip(positionen[len(positionen) - len(n.args.defaults):], n.args.defaults):
                yield a.arg, wert
            for a, wert in zip(n.args.kwonlyargs, n.args.kw_defaults):
                if wert is not None:
                    yield a.arg, wert


def _dotted(knoten, aliase):
    if isinstance(knoten, ast.Name):
        return aliase.get(knoten.id, knoten.id)
    if isinstance(knoten, ast.Attribute):
        return _dotted(knoten.value, aliase) + "." + knoten.attr
    return ""


def _literal(knoten, werte, aliase):
    if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str):
        return knoten.value
    if isinstance(knoten, ast.Name):
        return werte.get(knoten.id)
    if isinstance(knoten, ast.BinOp):
        a, b = _literal(knoten.left, werte, aliase), _literal(knoten.right, werte, aliase)
        if a is not None and b is not None:
            if isinstance(knoten.op, ast.Div):
                return posixpath.join(a, b)
            if isinstance(knoten.op, ast.Add):
                return a + b
    if isinstance(knoten, ast.Call):
        name = _dotted(knoten.func, aliase)
        if name in {"Path", "PurePath", "PurePosixPath", "PureWindowsPath", "str",
                    "pathlib.Path", "pathlib.PurePath", "pathlib.PurePosixPath",
                    "pathlib.PureWindowsPath", "os.path.join", "posixpath.join", "ntpath.join"}:
            teile = [_literal(a, werte, aliase) for a in knoten.args]
            if teile and all(t is not None for t in teile):
                return posixpath.join(*teile)
        if isinstance(knoten.func, ast.Attribute) and knoten.func.attr == "joinpath":
            teile = [_literal(knoten.func.value, werte, aliase),
                     *[_literal(a, werte, aliase) for a in knoten.args]]
            if all(t is not None for t in teile):
                return posixpath.join(*teile)
    return None


def _normalisiere(name, *, code=False):
    name = name.replace("\\", "/")
    if "/" in name:
        teile = posixpath.normpath(name).split("/")
        wurzeln = [i + 1 for i in range(len(teile) - 1)
                   if teile[i] in {"src", "site-packages"}
                   and teile[i + 1] in PAKETWURZELN]
        if wurzeln:
            start = wurzeln[-1]
        elif "rechner_pipeline" in teile:
            start = teile.index("rechner_pipeline")
        elif teile[0] in SCHICHT_ERLAUBT:
            start = 0
        else:
            return name
        teile = teile[start:]
        if teile[-1].endswith((".py", ".pyw", ".pyc", ".pyo")):
            teile[-1] = teile[-1].rsplit(".", 1)[0]
        elif not code:
            return name
        if teile[-1] == "__init__":
            teile.pop()
        return ".".join(teile)
    teile = name.split(".")
    if len(teile) > 1 and teile[0] == "src" and teile[1] in PAKETWURZELN:
        name = ".".join(teile[1:])
    return name


def innerhalb(name, paket):
    """Nur ganze Namenssegmente gehören zu einem Paket (T104-04)."""
    return name == paket or name.startswith(paket + ".")


MECHANISMUS_MODULE = {
    "importlib", "runpy", "pkgutil", "zipimport", "imp", "_imp",
    "_frozen_importlib", "_frozen_importlib_external",
    # Bekannte Familien, keine vollständige Ausführungsanalyse.
    "pickle", "_pickle", "shelve", "marshal", "dill", "cloudpickle", "joblib",
    "subprocess", "_posixsubprocess", "multiprocessing", "concurrent", "pty",
    "ctypes", "_ctypes", "code", "codeop", "_xxsubinterpreters",
}
AUSFUEHRUNG = set(AUSFUEHRUNGS_BUILTINS)
MECHANISMUS_SYMBOLE = {
    "types.FunctionType", "types.LambdaType", "types.CodeType",
    "asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell",
} | {
    modul + "." + name for modul in ("os", "posix", "nt")
    for name in ("system", "popen", "fork", "forkpty", "startfile",
                 "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
                 "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
                 "posix_spawn", "posix_spawnp")
}
LADEATTRIBUTE = {
    "spec_from_file_location", "module_from_spec", "exec_module", "load_module",
    "SourceFileLoader", "SourcelessFileLoader", "ExtensionFileLoader",
    "FileFinder", "zipimporter", "get_loader", "find_loader",
    "load_source", "load_compiled", "load_dynamic",
    "import_module", "run_module", "run_path", "_gcd_import", "_find_and_load",
}
GESCHUETZT = {"cashflow", "plv_soll", "plv_finanzdaten", "finanzen"}


def _mechanismusname(name):
    # Reguläre Ausdrücke zu kompilieren führt keinen Python-Quelltext aus.
    if name == "re.compile":
        return False
    return (name.split(".")[0] in MECHANISMUS_MODULE or name in AUSFUEHRUNG
            or any(innerhalb(name, "builtins." + n) for n in AUSFUEHRUNG)
            or any(innerhalb(name, symbol) for symbol in MECHANISMUS_SYMBOLE)
            or innerhalb(name, "sys.modules")
            or name in {"sys.__dict__", "sys.__getattribute__"} or name.split(".")[-1] in LADEATTRIBUTE | AUSFUEHRUNG)


def _mechanismus_namespace(namespace):
    """Sternimporte bekannter Namensräume zählen konservativ einmal.

    Gezählt wird der Import, ohne die verfügbaren Exporte auszuführen oder
    einzeln aufzulösen. Unbekannte Unternamensräume sind nicht freigegeben.
    """
    return (_mechanismusname(namespace + ".*") or namespace in {"sys", "builtins"}
            or any(innerhalb(symbol, namespace) for symbol in MECHANISMUS_SYMBOLE))


# Symbolstrings sind exakte Namen, keine Präfixsuche in Dateinamen.
SYMBOLSTRINGS = (MECHANISMUS_MODULE - {"code"}) | MECHANISMUS_SYMBOLE | AUSFUEHRUNG | LADEATTRIBUTE | {
    "sys.modules", "importlib.util", "importlib.machinery", "importlib.resources",
    "importlib.import_module", "runpy.run_module", "runpy.run_path",
}

# Keine Ausführung von Prüflingsnamen: nur die bereits importierten
# Standardbibliothek-Namensräume liefern das Symbolvokabular. Damit fallen
# auch native Lader unter dieselbe Regel, ohne Datenendungen zu erraten.
SYMBOLRAEUME = {
    "importlib": importlib, "imp": imp, "_imp": _imp,
    "runpy": runpy, "pkgutil": pkgutil, "zipimport": zipimport,
    "_frozen_importlib": importlib._bootstrap,
    "_frozen_importlib_external": importlib._bootstrap_external,
}
KURZE_STDLIBSYMBOLE = {
    name for modul in SYMBOLRAEUME.values() for name, wert in vars(modul).items()
    if callable(wert) and getattr(wert, "__module__", "").split(".")[0] in MECHANISMUS_MODULE
}


def _stdlibobj(wert):
    """Nur vars/MRO vertrauenswürdiger Standardbibliothek, keine Deskriptoren."""
    teile = wert.split(".")
    obj = SYMBOLRAEUME.get(teile[0])
    if obj is None or len(teile) < 2:
        return None
    for teil in teile[1:]:
        if isinstance(obj, types.ModuleType):
            namespace = vars(obj)
        elif isinstance(obj, type):
            namespace = {k: v for basis in reversed(obj.__mro__) for k, v in vars(basis).items()}
        else:
            return None
        if teil not in namespace:
            return None
        obj = namespace[teil]
    return obj


# Der öffentliche Export und ein Bootstrap-Reexport desselben Objekts
# sind dieselbe API. Nur bekannte Ziel-APIs bekommen eine Auswertung.
ZIEL_LADER = [
    (importlib.import_module, "importlib.import_module"),
    (importlib.__import__, "__import__"),
    (runpy.run_module, "runpy.run_module"),
    (runpy.run_path, "runpy.run_path"),
    (importlib.util.spec_from_file_location, "importlib.util.spec_from_file_location"),
    *[(getattr(importlib.machinery, n), "importlib.machinery." + n)
      for n in ("SourceFileLoader", "SourcelessFileLoader", "ExtensionFileLoader")],
    *[(getattr(importlib._bootstrap, n), "importlib._bootstrap." + n)
      for n in ("_gcd_import", "_find_and_load", "_find_and_load_unlocked")],
    (pkgutil.resolve_name, "pkgutil.resolve_name"),
]


def _kanonischer_lader(name):
    obj = _stdlibobj(name)
    return next((kanonisch for lader, kanonisch in ZIEL_LADER if lader is obj), name)


def _stdlibsymbol(wert):
    return wert in KURZE_STDLIBSYMBOLE or _stdlibobj(wert) is not None


def _symbolstring(wert):
    return (wert in SYMBOLSTRINGS or _stdlibsymbol(wert) or
            (wert != "re.compile" and "." in wert
             and all(teil.isidentifier() for teil in wert.split("."))
             and wert.split(".")[-1] in LADEATTRIBUTE | AUSFUEHRUNG))


def _namensmengen(baum):
    """Aliase als Mengen: spätere Neubelegung löscht keine frühere Nennung.

    Konservativ dateilokal, ohne Ausführungsreihenfolge und Scopeanalyse.
    Nur Mechanismusursprünge, Empfänger und explizite Pfadkonstruktoren
    werden weitergereicht.
    """
    aliase = {}
    for n in ast.walk(baum):
        if isinstance(n, ast.Import):
            for a in n.names:
                aliase.setdefault(a.asname or a.name.split(".")[0], set()).add(
                    a.name if a.asname else a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom) and not n.level:
            for a in n.names:
                aliase.setdefault(a.asname or a.name, set()).add((n.module or "") + "." + a.name)

    def namen(n):
        if isinstance(n, ast.Name):
            # Ein lokales `imp = impact(...)` ist kein Importursprung.
            # Modulnamen beziehen ihre Identität aus dem Import; ein Alias
            # bleibt in der Menge auch nach einer Neubelegung erhalten.
            return aliase.get(n.id, set() if n.id in MECHANISMUS_MODULE else {n.id})
        if isinstance(n, ast.Attribute):
            return {p + "." + n.attr for p in namen(n.value)}
        return set()

    bindungen = list(_bindungen(baum))
    # Höchstens eine Ausbreitung pro Bindung; zyklische Attributzuweisungen
    # sind kein Anlass, ein beliebiges Programm symbolisch auszuführen.
    for _ in range(len(bindungen) + 1):
        vorher = {k: set(v) for k, v in aliase.items()}
        for ziel, wert in bindungen:
            neue = {p for p in namen(wert) if _mechanismusname(p) or p in {"sys", "builtins"} | PFADKONSTRUKTOREN}
            if neue:
                aliase.setdefault(ziel, set()).update(neue)
        if aliase == vorher:
            break
    return namen


def mechanismen(quelle):
    """Nicht überlappende AST-Nennungen: (Zeile, Spalte, Mechanismus).

    Importe, Namen/Attribute und exakte Symbolstrings zählen, auch ohne
    Aufruf; dadurch bleibt ein umbenannter oder unbenutzter Lader sichtbar.
    Kommentare und Docstrings zählen nicht. Explizite Path-Konstruktionen
    sind Pfade, auch mit Symbolnamen, sofern die Bindungen eindeutig sind.
    Attributänderungen, Sternimporte und erkannte reflektierende
    Bindungszugriffe in derselben Datei heben diese Ausnahme auf;
    ausführbare Unteraufrufe übernehmen sie nicht. Keine allgemeine
    Datenfluss-, Scope- oder Ausführungsanalyse. re.compile ist kein Python-Lader.
    """
    baum = ast.parse(quelle)
    namen = _namensmengen(baum)
    eltern = {k: n for n in ast.walk(baum) for k in ast.iter_child_nodes(n)}
    docstrings = {n.body[0].value for n in ast.walk(baum)
                  if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and n.body and isinstance(n.body[0], ast.Expr)
                  and isinstance(n.body[0].value, ast.Constant)
                  and isinstance(n.body[0].value.value, str)}
    sys_namespace = any(
        isinstance(n, ast.Import) and any(a.name == "sys" for a in n.names)
        for n in ast.walk(baum))
    pfadnamen = set()
    stores = {}
    andersgebunden = set()
    importnamen = set()
    reflektierend = False
    reflexionsnamen = {"setattr", "delattr", "__setattr__", "__delattr__", "globals", "locals", "vars", "__dict__", "__getattribute__", "__setitem__", "__delitem__"}

    def wurzelname(n):
        while isinstance(n, ast.Attribute):
            n = n.value
        return n.id if isinstance(n, ast.Name) else ""

    for n in ast.walk(baum):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            stores[n.id] = stores.get(n.id, 0) + 1
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, (ast.Store, ast.Del)):
            andersgebunden.add(wurzelname(n))
            reflektierend = True
        elif isinstance(n, ast.arg):
            andersgebunden.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            andersgebunden.add(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            andersgebunden.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            andersgebunden.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            andersgebunden.add(n.rest)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            importnamen.update(a.asname or (a.name.split(".")[0] if isinstance(n, ast.Import) else a.name)
                               for a in n.names)
        wort = (n.name.rsplit(".", 1)[-1] if isinstance(n, ast.alias)
                else n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute)
                else n.value.rsplit(".", 1)[-1] if isinstance(n, ast.Constant) and isinstance(n.value, str) else "")
        reflektierend |= wort in reflexionsnamen
        reflektierend |= isinstance(n, ast.alias) and n.name == "*"

    def pfadausdruck(n):
        if reflektierend:
            return False
        if isinstance(n, ast.Name):
            return n.id in pfadnamen
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            return pfadausdruck(n.left) or pfadausdruck(n.right)
        if isinstance(n, ast.Call):
            urspruenge = namen(n.func)
            if (urspruenge and urspruenge <= PFADKONSTRUKTOREN
                    and wurzelname(n.func) not in set(stores) | andersgebunden):
                return True
            if isinstance(n.func, ast.Attribute) and n.func.attr == "joinpath":
                return pfadausdruck(n.func.value)
        return False

    bindungen = list(_bindungen(baum))
    for _ in range(len(bindungen) + 1):
        for ziel, wert in bindungen:
            if (stores.get(ziel) == 1 and ziel not in andersgebunden | importnamen
                    and pfadausdruck(wert)):
                pfadnamen.add(ziel)

    def pfadkontext(n):
        parent = eltern.get(n)
        while isinstance(parent, (ast.Call, ast.BinOp, ast.Attribute, ast.keyword,
                                  ast.JoinedStr, ast.FormattedValue, ast.Starred, ast.Tuple, ast.List)):
            if pfadausdruck(parent):
                return True
            # Ein beliebiger Unteraufruf wird vor Path ausgeführt. Seine
            # Argumente sind deshalb keine belegten Pfadbestandteile.
            if isinstance(parent, ast.Call):
                return False
            parent = eltern.get(parent)
        return False

    treffer = {}
    for n in ast.walk(baum):
        wert = set()
        if isinstance(n, ast.Import):
            for a in n.names:
                if _mechanismusname(a.name):
                    treffer[(a.lineno, a.col_offset)] = a.name
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                pfad = (n.module or "") + "." + a.name
                if not n.level and (_mechanismusname(pfad)
                                    or (a.name == "*" and _mechanismus_namespace(n.module or ""))):
                    treffer[(a.lineno, a.col_offset)] = pfad
        elif isinstance(n, (ast.Name, ast.Attribute)):
            wert = {p for p in namen(n) if _mechanismusname(p)}
            # importlib.util.spec wird einmal gezählt, nicht zusätzlich
            # als importlib.util und importlib. Unabhängige Ausdrücke bleiben.
            parent = eltern.get(n)
            if isinstance(parent, ast.Attribute) and any(_mechanismusname(p) for p in namen(parent)):
                continue
            if isinstance(n, ast.Attribute) and n.attr in LADEATTRIBUTE:
                wert.add(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n not in docstrings:
            if (_symbolstring(n.value) or (sys_namespace and n.value == "modules")) and not pfadkontext(n):
                wert.add(n.value)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getattr":
            if (len(n.args) > 1 and "sys" in namen(n.args[0])
                    and isinstance(n.args[1], ast.Constant) and n.args[1].value == "modules"):
                wert.add("sys.modules")
        if wert:
            treffer[(n.lineno, n.col_offset)] = "|".join(sorted(wert))
    return [(zeile, spalte, name) for (zeile, spalte), name in sorted(treffer.items())]


def importbefunde(quelle, *, schicht, paket):
    """AST-Importe: benannte externe Module und interne Schichtenrechte.

    Erlaubt sind die Module selbst und benannte Symbole daraus, keine
    implizite Freigabe beliebiger Untermodule. Aliase ändern den Ursprung
    nicht. Nicht auflösbare relative Importe werden zurückgewiesen.
    """
    befunde = []
    for n in ast.walk(ast.parse(quelle)):
        if not isinstance(n, (ast.Import, ast.ImportFrom)):
            continue
        for a in n.names:
            basis = n.module or "" if isinstance(n, ast.ImportFrom) else a.name
            if isinstance(n, ast.ImportFrom) and n.level:
                try:
                    basis = resolve_name("." * n.level + basis, paket)
                except (ImportError, ValueError):
                    befunde.append((n.lineno, "nicht auflösbarer relativer Import"))
                    continue
            ziel = (basis + "." + a.name if isinstance(n, ast.ImportFrom) and a.name != "*" else basis)
            ziel = _normalisiere(ziel)
            if ziel.split(".")[0] in SCHICHT_ERLAUBT:
                ziel = "rechner_pipeline." + ziel
            if innerhalb(ziel, "rechner_pipeline"):
                teile = ziel.split(".")
                erlaubt = len(teile) > 1 and teile[1] in SCHICHT_ERLAUBT[schicht]
            else:
                erlaubt = (basis in EXTERNE_IMPORTE or
                           (isinstance(n, ast.ImportFrom) and ziel in SYMBOL_IMPORTE))
            if not erlaubt:
                befunde.append((n.lineno, ziel))
    return sorted(set(befunde))


def ausfuehrungsbefunde(quelle):
    """Bekannte Ausführungsbuiltins per Name, auch unter einem Alias.

    Das ist keine Garantie gegen Reflexion oder die Ladefunktionen einer
    erlaubten Bibliothek. Der Name wird konservativ behandelt.
    """
    return [(zeile, spalte, name) for zeile, spalte, name in mechanismen(quelle)
            if any(teil.rsplit(".", 1)[-1] in AUSFUEHRUNG for teil in name.split("|"))]


def inventarbefunde(wurzel):
    """Neue Datei/höhere Nennungszahl braucht einen menschlichen Inventareintrag."""
    from tests.ladeinventar import LADEINVENTAR

    befunde = []
    for teil in ("src", "werkzeuge", "system"):
        for datei in sorted((wurzel / teil).rglob("*.py")):
            rel = datei.relative_to(wurzel)
            if rel.parts[:2] == ("src", "rechner_pipeline") and len(rel.parts) > 3 and rel.parts[2] in GESCHUETZT:
                continue
            anzahl = len(mechanismen(datei.read_text(encoding="utf-8")))
            erlaubt, _ = LADEINVENTAR.get(rel.as_posix(), (0, ""))
            if anzahl > erlaubt:
                befunde.append((rel.as_posix(), f"Lademechanismen: {anzahl} > Inventar {erlaubt}"))
    return befunde


def ladeanalyse(quelle, *, paket=""):
    """Ziele und ausdrückliche Befunde nicht auswertbarer Sternargumente.

    Literale Positions- und Schlüsselwortentpackung wird ohne Ausführung normalisiert. Relative
    Importe beziehen sich auf paket; gewöhnliche berechnete Namen bleiben
    außerhalb der zugesagten Zielauflösung.
    """
    baum = ast.parse(quelle)
    aufrufnamen = _namensmengen(baum)
    aliase, werte, ziele, befunde = {}, {}, set(), set()
    bindungen = list(_bindungen(baum))
    definitionen = dict(bindungen)

    def aufloesen(n):
        besucht = set()
        while isinstance(n, ast.Name) and n.id in definitionen and n.id not in besucht:
            besucht.add(n.id)
            n = definitionen[n.id]
        return n
    for n in ast.walk(baum):
        if isinstance(n, ast.Import):
            for a in n.names:
                aliase[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
                ziele.add(a.name)
        elif isinstance(n, ast.ImportFrom):
            basis = n.module or ""
            if n.level:
                try:
                    basis = resolve_name("." * n.level + basis, paket)
                except (ImportError, ValueError):
                    continue
            for a in n.names:
                ziel = basis if a.name == "*" else basis + "." + a.name
                ziele.add(ziel)
                aliase[a.asname or a.name] = ziel
    # Nur einfache, dateilokale Zuweisungen. Ein fester Punkt löst auch
    # mehrstufige Path-Zuweisungen auf, ohne fremden Code auszuführen.
    for _ in range(len(list(ast.walk(baum)))):
        vorher = (dict(werte), dict(aliase))
        for ziel, ausdruck in bindungen:
            wert = _literal(ausdruck, werte, aliase)
            if wert is not None:
                werte[ziel] = wert
            name = _dotted(ausdruck, aliase)
            if name and isinstance(ausdruck, (ast.Name, ast.Attribute)):
                aliase[ziel] = name
        if vorher == (werte, aliase):
            break
    def literaler_knoten(n, besucht=frozenset()):
        n = aufloesen(n)
        if id(n) in besucht:
            raise ValueError("zyklische Literalbindung")
        besucht = besucht | {id(n)}
        if isinstance(n, (ast.List, ast.Tuple)):
            return type(n)(elts=positionen(n.elts, literal=True, besucht=besucht), ctx=ast.Load())
        if isinstance(n, ast.Dict):
            keys, values = [], []
            for k, v in zip(n.keys, n.values):
                v = literaler_knoten(v, besucht)
                if k is None:
                    if not isinstance(v, ast.Dict):
                        raise ValueError("keine literale Schlüsselwortabbildung")
                    keys.extend(v.keys)
                    values.extend(v.values)
                else:
                    keys.append(literaler_knoten(k, besucht))
                    values.append(v)
            n = ast.Dict(keys=keys, values=values)
        elif isinstance(n, ast.Set):
            n = ast.Set(elts=[literaler_knoten(e, besucht) for e in n.elts])
        else:
            wert = _literal(n, werte, aliase)
            if wert is not None:
                return ast.Constant(value=wert)
        ast.literal_eval(n)  # Nur Python-Literale, keine Ausführung von Prüflingscode.
        return n

    def positionen(elemente, *, literal=False, besucht=frozenset()):
        ergebnis = []
        for arg in elemente:
            if not isinstance(arg, ast.Starred):
                ergebnis.append(literaler_knoten(arg, besucht) if literal else arg)
                continue
            knoten = literaler_knoten(arg.value, besucht)
            if isinstance(knoten, (ast.List, ast.Tuple)):
                ergebnis.extend(knoten.elts)
                continue
            wert = ast.literal_eval(knoten)
            if not isinstance(wert, (str, bytes, dict, set)) or isinstance(wert, set) and len(wert) > 1:
                raise ValueError("keine deterministisch entpackbare literale Folge")
            ergebnis.extend(ast.parse(repr(v), mode="eval").body for v in wert)
        return ergebnis

    for n in ast.walk(baum):
        if not isinstance(n, ast.Call):
            continue
        # Alle erhaltenen Ursprünge prüfen; weder eine spätere Neubelegung
        # noch ein zweiter Lader unter demselben Namen darf einen verdrängen.
        for name in sorted(aufrufnamen(n.func) | {_dotted(n.func, aliase)}):
            name = _kanonischer_lader(name)
            gcd_import = name.endswith("._gcd_import")
            bootstrap = (name.startswith(("_frozen_importlib.", "importlib._bootstrap."))
                         and name.split(".")[-1] in {"_gcd_import", "_find_and_load", "_find_and_load_unlocked"})
            if bootstrap:
                name = "bootstrap_import"
            if name.split(".")[-1] == "__import__":
                name = "__import__"
            dateilader = {
                "importlib.util.spec_from_file_location": (1, "location"),
                "importlib.machinery.SourceFileLoader": (1, "path"),
                "importlib.machinery.SourcelessFileLoader": (1, "path"),
                "importlib.machinery.ExtensionFileLoader": (1, "path"),
                "runpy.run_path": (0, "path_name"),
            }
            modullader = {"importlib.import_module", "__import__", "builtins.__import__", "importlib.__import__",
                           "runpy.run_module", "bootstrap_import", "pkgutil.resolve_name"}
            if name not in dateilader and name not in modullader:
                continue
            try:
                args = positionen(n.args)
            except (ValueError, TypeError, SyntaxError):
                befunde.add((n.lineno, f"Sternargument von {name} nicht statisch auswertbar"))
                continue
            argumente = {}
            try:
                for k in n.keywords:
                    if k.arg is not None:
                        argumente[k.arg] = k.value
                        continue
                    wert = literaler_knoten(k.value)
                    if not isinstance(wert, ast.Dict):
                        raise ValueError("keine literale Schlüsselwortabbildung")
                    for key, value in zip(wert.keys, wert.values):
                        key = ast.literal_eval(key)
                        if not isinstance(key, str):
                            raise ValueError("Schlüsselwort ist keine Zeichenkette")
                        argumente[key] = value
            except (ValueError, TypeError, SyntaxError):
                befunde.add((n.lineno, f"Sternargument von {name} nicht statisch auswertbar"))
                continue
            if name in dateilader:
                position, schluessel = dateilader[name]
                arg = args[position] if len(args) > position else argumente.get(schluessel)
                pfad = _literal(arg, werte, aliase)
                if pfad is not None:
                    ziele.add(_normalisiere(pfad, code=True))
                continue
            if name not in modullader:
                continue
            arg = args[0] if args else argumente.get("mod_name" if name == "runpy.run_module" else "name")
            ziel = _literal(arg, werte, aliase)
            if ziel is None:
                continue
            if name == "pkgutil.resolve_name":
                ziel = ziel.split(":", 1)[0]
            if bootstrap and gcd_import:
                levelarg = args[2] if len(args) > 2 else argumente.get("level")
                levelarg = aufloesen(levelarg)
                level = levelarg.value if isinstance(levelarg, ast.Constant) else 0
                if isinstance(level, int) and level > 0:
                    basis = args[1] if len(args) > 1 else argumente.get("package")
                    try:
                        ziel = resolve_name("." * level + ziel, _literal(basis, werte, aliase))
                    except (ImportError, ValueError, AttributeError):
                        continue
            builtin = name in {"__import__", "builtins.__import__", "importlib.__import__"}
            if builtin:
                levelarg = args[4] if len(args) > 4 else argumente.get("level")
                levelarg = aufloesen(levelarg)
                level = levelarg.value if isinstance(levelarg, ast.Constant) else 0
                if isinstance(level, int) and level > 0:
                    basis = paket
                    globalsarg = args[1] if len(args) > 1 else argumente.get("globals")
                    globalsarg = aufloesen(globalsarg)
                    if isinstance(globalsarg, ast.Dict):
                        eintraege = {_literal(k, werte, aliase): v
                                     for k, v in zip(globalsarg.keys, globalsarg.values)
                                     if _literal(k, werte, aliase) is not None}
                        explizit = _literal(eintraege.get("__package__"), werte, aliase)
                        modulname = _literal(eintraege.get("__name__"), werte, aliase)
                        if explizit is not None:
                            basis = explizit
                        elif modulname is not None:
                            basis = modulname if "__path__" in eintraege else modulname.rpartition(".")[0]
                    try:
                        ziel = resolve_name("." * level + ziel, basis)
                    except (ImportError, ValueError, AttributeError):
                        continue
                liste = args[3] if len(args) > 3 else argumente.get("fromlist")
                liste = aufloesen(liste)
                elemente = (liste.keys if isinstance(liste, ast.Dict) else
                            liste.elts if isinstance(liste, (ast.List, ast.Tuple, ast.Set)) else None)
                if elemente is not None:
                    unterziele = []
                    for element in elemente:
                        unter = _literal(element, werte, aliase)
                        if unter and unter != "*":
                            unterziele.append(ziel + "." + unter)
                    ziele.update(unterziele)
                    if unterziele and not any(isinstance(e, ast.Constant) and e.value == "*" for e in elemente):
                        continue
            elif ziel.startswith("."):
                basis = args[1] if len(args) > 1 else argumente.get("package")
                try:
                    ziel = resolve_name(ziel, _literal(basis, werte, aliase))
                except (ImportError, ValueError, AttributeError):
                    continue
            ziele.add(ziel)
    return sorted({_normalisiere(z) for z in ziele}), sorted(befunde)


def ladeziele(quelle, *, paket=""):
    """Nur Zielnamen; ausdrückliche Sternargumentbefunde liefert ladeanalyse."""
    return ladeanalyse(quelle, paket=paket)[0]
