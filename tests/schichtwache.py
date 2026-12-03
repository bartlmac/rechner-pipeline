"""Statisch lesbare Ladeziele für die Grenzwachen der PLV (ADR-033).

Die Code-Karte bleibt die Wache für das Paket. Diese Ergänzung prüft auch
werkzeuge und system, unabhängig davon, ob das Zielmodul schon existiert.
Erfasst werden Importe, relative import_module-Aufrufe mit Basispaket und
literale Codepfade einschließlich Path-Verknüpfungen und einfacher Zuweisungen.
Verzeichnispfade allein sind Daten; bekannte explizite Lader werden auch
für Verzeichnisse und abweichende Dateiendungen geprüft.
Keine vollständige Datenfluss- oder Scope-Analyse: berechnete Namen, getattr,
exec und dateiübergreifende Weitergaben bleiben außerhalb dieser Prüfung.

Knoten: system/architektur
"""

import ast
import posixpath
from importlib.util import resolve_name

PAKETWURZELN = {"rechner_pipeline", "cashflow"}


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
        elif teile[0] == "cashflow":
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


def ladeziele(quelle, *, paket=""):
    """Zielnamen einer Quelldatei; relative Importe beziehen sich auf paket."""
    baum = ast.parse(quelle)
    eltern = {kind: n for n in ast.walk(baum) for kind in ast.iter_child_nodes(n)}
    aliase, werte, ziele = {}, {}, set()
    definitionen = {}
    for n in ast.walk(baum):
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            for z in n.targets if isinstance(n, ast.Assign) else [n.target]:
                if isinstance(z, ast.Name):
                    definitionen[z.id] = n.value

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
        for n in ast.walk(baum):
            if not isinstance(n, (ast.Assign, ast.AnnAssign)) or n.value is None:
                continue
            for ziel in n.targets if isinstance(n, ast.Assign) else [n.target]:
                if isinstance(ziel, ast.Name):
                    wert = _literal(n.value, werte, aliase)
                    if wert is not None:
                        werte[ziel.id] = wert
                    name = _dotted(n.value, aliase)
                    if name and (isinstance(n.value, ast.Attribute) or isinstance(n.value, ast.Name)):
                        # Derselbe API-Name bleibt auch über einfache lokale Aliase sichtbar.
                        aliase[ziel.id] = name
        if vorher == (werte, aliase):
            break
    for n in ast.walk(baum):
        # Beschreibender Text ist kein Ladezugriff.
        if isinstance(n, ast.Constant) and isinstance(eltern.get(n), ast.Expr):
            continue
        wert = _literal(n, werte, aliase)
        if wert is not None and _literal(eltern.get(n), werte, aliase) is None:
            if "/" in wert or "\\" in wert:
                ziele.add(wert)
        if not isinstance(n, ast.Call):
            continue
        name = _dotted(n.func, aliase)
        argumente = {k.arg: k.value for k in n.keywords}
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
        if name not in {"importlib.import_module", "__import__", "builtins.__import__", "importlib.__import__", "runpy.run_module"}:
            continue
        arg = n.args[0] if n.args else argumente.get("mod_name" if name == "runpy.run_module" else "name")
        ziel = _literal(arg, werte, aliase)
        if ziel is None:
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
