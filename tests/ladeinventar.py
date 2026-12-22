"""Menschlich zu prüfendes Budget für Mechanismusnennungen (ADR-033).

Bestand der bekannten Mechanismen gemäß ADR-033. Kein automatischer
Erneuerungspfad: neue Dateien und höhere Zahlen brauchen eine menschliche
Ergänzung samt Begründung; Verringerungen sind erlaubt. Gezählt werden
nicht überlappende AST-Nennungen durch tests.schichtwache.mechanismen.

Knoten: system/architektur
"""

LADEINVENTAR = {
    "src/rechner_pipeline/gates/_provenienz.py": (
        13, "Die Provenienzprüfung liest Git über subprocess und vergleicht Bytecode über marshal, Importmetadaten und compile ohne Codeausführung; cache_from_source bestimmt den aktiven Cachepfad; importlib.metadata liest Python und Paketversionen der Laufumgebung."),
    "src/rechner_pipeline/kern/tafeln.py": (
        2, "Der Tafelleser öffnet mit importlib.resources die mitgelieferten Datentafeln, keinen fremden Code."),
    "src/rechner_pipeline/ontologie/code_karte.py": (
        21, "Die statische Code-Karte nennt Mechanismen als Prüfvokabular und führt sie nicht aus."),
    "werkzeuge/quellsystem/kommutation.py": (
        1, "Das Quellsystem führt den bestehenden Import von importlib.resources für Paketressourcen mit."),
    "werkzeuge/quellsystem/tafeln.py": (
        2, "Das Quellsystem liest mit importlib.resources seine mitgelieferten Datentafeln."),
    "werkzeuge/auftritt.py": (
        2, "Die bestehende Baukette startet ihre einzelnen Werkzeugschritte über subprocess."),
    "werkzeuge/drift.py": (
        3, "Der Driftvergleich liest ein Git-Archiv und entpackt es über vorhandene Unterprozessaufrufe."),
    "werkzeuge/quellsystem/dokumente.py": (
        2, "Die Dokumenterzeugung startet die vorhandene lokale Render-Engine als Unterprozess."),
    "werkzeuge/rahmen_pr.py": (
        3, "Das bestehende Rahmenwerkzeug führt Git-Kommandos und die Seitenbaukette über subprocess aus."),
    "werkzeuge/seitenpruefung.py": (
        2, "Die Seitenprüfung verifiziert referenzierte Commitkennungen mit dem bestehenden lesenden Git-Unterprozess."),
    "werkzeuge/umbaubudget.py": (
        3, "Die Budgetmessung liest Git-Differenzen und behandelt Fehler ihrer bestehenden Unterprozesse."),
    "werkzeuge/unternehmensseite.py": (
        5, "Der vorhandene Seitenbau liest den Git-Stand und erzeugt Landkarte und Gateregister über lokale Unterprozesse."),
    "werkzeuge/vorzeigeseite.py": (
        3, "Der Seitenbau liest den Git-Systemstand und behandelt Fehler der bestehenden lesenden Unterprozesse."),
    "system/aufzeichnung.py": (
        2, "Das vorhandene Aufzeichnungswerkzeug startet die ausdrücklich angeforderte Terminalaufnahme über subprocess."),
    "system/lagebild.py": (
        3, "Das Lagebild liest den Git-Stand und behandelt Fehler des bestehenden lesenden Unterprozesses."),
    "system/sitzungsprobe.py": (
        3, "Die vorhandene Sitzungsprobe prüft und steuert ihre benannte tmux-Sitzung über Unterprozesse."),
    "system/vorfuehrung.py": (
        3, "Das vorhandene Vorführungswerkzeug prüft die tmux-Sitzung und startet seine ausdrücklich angeforderten Schritte über subprocess."),
    "werkzeuge/welt/kernregression_export.py": (
        2, "Der Exporthelfer liest mit importlib.metadata die installierten Paketversionen für den Regressionsbeleg."),
    "werkzeuge/welt/kernregression_start.py": (
        3, "Der Regressionsstart führt die Bewertung je Codebaum mit demselben Interpreter als Unterprozess aus."),
    "werkzeuge/welt/paketstand.py": (
        2, "Die Paketbindung liest den Git-Stand eines Baums über einen lesenden Unterprozess."),
}
