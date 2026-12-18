# Beitragszerlegung: Eingangsprüfung

Was die lokale Beitragszerlegung des Rechenkerns an ihren Eingaben prüft,
bevor sie bewertet. Den Grundsatz setzt die
[Grundsatzdokumentation](../../plv/mathematik/grundsatzdokumentation.md),
Abschnitt 4.4: Geprüft wird vor der Bewertung, und eine ungültige Eingabe
führt zu einem benannten Zerlegungsfehler mit dem betroffenen Feld, nicht
zu einer Ersatznull. Hier stehen die Einzelheiten der Umsetzung
(`kern/zerlegung_eingaben.py`). Die Tafelgrenzen je Produkt stehen im
jeweiligen [Tarifplan](../../plv/tarifplaene/README.md), Abschnitt 9.

## Kernanschlüsse

Tafeldomänen, Tarifierbarkeit, Vorgangsjahre und Reduktionsanteile werden
über die bestehenden Kernanschlüsse geprüft.

## Tarifierbarkeit

Zur Tarifierbarkeit gehören die abgeleiteten Beitrags- und Barwertgrößen,
auch wenn ein Zustand keine Beiträge mehr zahlt. Die vorhandenen
Beitragsfunktionen liefern Netto- und Bruttosätze, Jahres- und Zahlbeiträge;
auch die Hochrechnung der Zahlbeiträge auf das jährliche Soll wird geprüft.
Bei mehreren Bausteinen muss auch das vertragsweite Beitragssoll aus den
fortgeführten Beitragskernen endlich sein. Herabsetzungen gehen mit ihren
wirksamen Beitragsfaktoren ein; die ursprünglichen Einzeltarife bleiben
gesondert geprüft. Ein zur Erhöhung vorgeschlagener Baustein wird einbezogen.
Die vorhandenen Barwertfunktionen liefern die zugehörigen Renten- und
Leistungsbarwerte. Diese Größen müssen endlich und ihrem Zweck entsprechend
nicht negativ beziehungsweise als Rentennenner positiv sein.

## Überlauf und negative Null

Ein negativer
Beitragssatz bleibt auch dann unzulässig, wenn ein Überlauf oder die
Multiplikation mit einer Nullsumme ihn als negative Null darstellt. Eine
zulässige Nullsumme oder eine beitragsfreie Zeit bleiben davon unberührt.
