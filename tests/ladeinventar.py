"""Menschlich zu prüfendes Budget für Mechanismusnennungen (ADR-033).

Initialbestand gemäß Auftrag A-128, Nachtrag 2. Kein automatischer
Erneuerungspfad: neue Dateien und höhere Zahlen brauchen eine menschliche
Ergänzung samt Begründung; Verringerungen sind erlaubt. Gezählt werden
nicht überlappende AST-Nennungen durch tests.schichtwache.mechanismen.

Knoten: system/architektur
"""

LADEINVENTAR = {
    "src/rechner_pipeline/gates/_provenienz.py": (
        5, "Die Provenienzprüfung vergleicht Bytecode mit Quelle und nutzt Importmetadaten und compile ohne Ausführung."),
    "src/rechner_pipeline/kern/tafeln.py": (
        2, "Der Tafelleser öffnet mit importlib.resources die mitgelieferten Datentafeln, keinen fremden Code."),
    "src/rechner_pipeline/ontologie/code_karte.py": (
        21, "Die statische Code-Karte nennt Mechanismen als Prüfvokabular und führt sie nicht aus."),
    "werkzeuge/quellsystem/kommutation.py": (
        1, "Das Quellsystem führt den bestehenden Import von importlib.resources für Paketressourcen mit."),
    "werkzeuge/quellsystem/tafeln.py": (
        2, "Das Quellsystem liest mit importlib.resources seine mitgelieferten Datentafeln."),
}
