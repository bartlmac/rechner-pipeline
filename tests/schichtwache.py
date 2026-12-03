"""Drei dateilokale Wachen für die Schichtgrenzen der PLV (ADR-033).

In cashflow, plv_soll, plv_finanzdaten und finanzen ist jede AST-Nennung
von importlib, runpy, pkgutil/zipimport, Python-Ausführung, Dateiladern oder
sys.modules verboten, auch unbenutzt, umbenannt oder als bekannter kurzer
oder qualifizierter Symbolstring. importlib umfasst auch seine direkten
CPython-Bootstrapursprünge und das alte imp.
Kommentare/Docstrings sind Prosa. Außerhalb dieser Schichten sperrt das
begründete Inventar neue Dateien und höhere Nennungszahlen. Sein Budget
prüft keine Bedeutung einer Änderung innerhalb derselben Zahl; neue
Einträge und Erhöhungen sind menschlich zu prüfen, nie automatisch zu erneuern.

Das Symbolvokabular liest ausschließlich die bekannten Standardbibliothek-
Namensräume von CPython 3.11, niemals Prüflingscode oder Prüflingsimporte.
Die zweite Linie erfasst Importziele und die in ADR-033 einzeln benannten
literalen Laderargumente,
auch Tupelaliase, Parameterdefaults und literale **-Schlüsselwörter. Pfade
zählen nur als Argument eines erkannten Laders. Explizite Path-Konstruktionen
gelten auch mit Symbolnamen als Pfade: Metadaten und Datenpfade
sollen ohne Codezugriff erlaubt bleiben. Explizite Dateilader werden auch
für Verzeichnisse und abweichende Dateiendungen geprüft.

Keine allgemeine Datenfluss-, Scope- oder Ausführungsanalyse: berechnete
Namen, Reflexion und dateiübergreifende Weitergaben werden nicht vollständig
aufgelöst. Die Code-Karte bleibt die zusätzliche Wache für das Paket.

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
            if len(ziel.elts) == len(wert.elts):
                for z, w in zip(ziel.elts, wert.elts):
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
}
AUSFUEHRUNG = {"__import__", "exec", "eval", "compile"}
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
            or innerhalb(name, "sys.modules")
            or name in {"sys.__dict__", "sys.__getattribute__"} or name.split(".")[-1] in LADEATTRIBUTE | AUSFUEHRUNG)


# Symbolstrings sind exakte Namen, keine Präfixsuche in Dateinamen.
SYMBOLSTRINGS = MECHANISMUS_MODULE | AUSFUEHRUNG | LADEATTRIBUTE | {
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
                                  ast.JoinedStr, ast.FormattedValue)):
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
                                    or pfad in {"sys.*", "builtins.*"}):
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


def ladeziele(quelle, *, paket=""):
    """Zielnamen einer Quelldatei; relative Importe beziehen sich auf paket."""
    baum = ast.parse(quelle)
    aufrufnamen = _namensmengen(baum)
    aliase, werte, ziele = {}, {}, set()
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
            argumente = {}
            def schluesselwoerter(wert):
                wert = aufloesen(wert)
                if isinstance(wert, ast.Dict):
                    for k, v in zip(wert.keys, wert.values):
                        if k is None:
                            schluesselwoerter(v)
                        else:
                            name = _literal(k, werte, aliase)
                            if name is not None:
                                argumente[name] = v
            for k in n.keywords:
                if k.arg is None:
                    schluesselwoerter(k.value)
                else:
                    argumente[k.arg] = k.value
            dateilader = {
                "importlib.util.spec_from_file_location": (1, "location"),
                "importlib.machinery.SourceFileLoader": (1, "path"),
                "importlib.machinery.SourcelessFileLoader": (1, "path"),
                "importlib.machinery.ExtensionFileLoader": (1, "path"),
                "runpy.run_path": (0, "path_name"),
            }
            if name in dateilader:
                position, schluessel = dateilader[name]
                arg = n.args[position] if len(n.args) > position else argumente.get(schluessel)
                pfad = _literal(arg, werte, aliase)
                if pfad is not None:
                    ziele.add(_normalisiere(pfad, code=True))
                continue
            if name not in {"importlib.import_module", "__import__", "builtins.__import__", "importlib.__import__", "runpy.run_module", "bootstrap_import", "pkgutil.resolve_name"}:
                continue
            arg = n.args[0] if n.args else argumente.get("mod_name" if name == "runpy.run_module" else "name")
            ziel = _literal(arg, werte, aliase)
            if ziel is None:
                continue
            if name == "pkgutil.resolve_name":
                ziel = ziel.split(":", 1)[0]
            if bootstrap and gcd_import:
                levelarg = n.args[2] if len(n.args) > 2 else argumente.get("level")
                levelarg = aufloesen(levelarg)
                level = levelarg.value if isinstance(levelarg, ast.Constant) else 0
                if isinstance(level, int) and level > 0:
                    basis = n.args[1] if len(n.args) > 1 else argumente.get("package")
                    try:
                        ziel = resolve_name("." * level + ziel, _literal(basis, werte, aliase))
                    except (ImportError, ValueError, AttributeError):
                        continue
            builtin = name in {"__import__", "builtins.__import__", "importlib.__import__"}
            if builtin:
                levelarg = n.args[4] if len(n.args) > 4 else argumente.get("level")
                levelarg = aufloesen(levelarg)
                level = levelarg.value if isinstance(levelarg, ast.Constant) else 0
                if isinstance(level, int) and level > 0:
                    basis = paket
                    globalsarg = n.args[1] if len(n.args) > 1 else argumente.get("globals")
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
                liste = n.args[3] if len(n.args) > 3 else argumente.get("fromlist")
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
                basis = n.args[1] if len(n.args) > 1 else argumente.get("package")
                try:
                    ziel = resolve_name(ziel, _literal(basis, werte, aliase))
                except (ImportError, ValueError, AttributeError):
                    continue
            ziele.add(ziel)
    return sorted({_normalisiere(z) for z in ziele})
