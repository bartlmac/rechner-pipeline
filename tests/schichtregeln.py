"""Benannte Importerlaubnis und Ausführungsbuiltins der PLV-Wachen.

Die fünf externen Module sind die vorhandenen Direktabhängigkeiten der
Cashflow-Probe. Eine benannte Compileranweisung erlaubt spätere
Typauswertung. Interne Rechte kommen weiterhin aus der Schichtenkarte.
Eine Erweiterung braucht eine begründete Änderung und die sichtbare Ratsche
in test_schichtwache_erlaubnis.py; sie wird nicht automatisch abgeleitet.

Knoten: system/architektur
"""

EXTERNE_IMPORTE = {
    "fractions": "Fraction summiert endliche Gleitkommawerte bei einem Zwischenüberlauf exakt.",
    "math": "fsum und isfinite dienen der Summierung und der Prüfung endlicher Beiträge.",
    "pathlib": "Path bezeichnet den Dateipfad der gelesenen Bestandstabelle.",
    "typing": "Dict beschreibt den vorhandenen Rückgabetyp der Beitragsreihe.",
    "pandas": "Pandas liest Parquet und gruppiert die geprüften Beiträge nach ganzen Jahren.",
}

SYMBOL_IMPORTE = {
    "__future__.annotations": "Die Compileranweisung erlaubt Vorwärtsreferenzen in Typannotationen ohne frühe Auswertung.",
}

AUSFUEHRUNGS_BUILTINS = {
    "__import__": "Der Builtin lädt Python-Module anhand eines Namens.",
    "exec": "Der Builtin führt Python-Quelltext oder Codeobjekte aus.",
    "eval": "Der Builtin wertet einen Python-Ausdruck oder ein Codeobjekt aus.",
    "compile": "Der Builtin übersetzt Quelltext in ausführbare Codeobjekte.",
    "breakpoint": "Der Builtin startet einen konfigurierbaren Debugger mit ausführbaren Hooks.",
    "help": "Die interaktive Hilfe kann benannte Python-Module über pydoc importieren.",
}
