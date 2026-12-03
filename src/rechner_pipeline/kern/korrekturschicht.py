"""Korrekturschicht des Migrationszugangs: dieselbe Rekursion, andere Zahlungen.

Normative Referenz: Grundsatzdokumentation Abschnitt 9. Ein uebernommener
Vertrag wird konstruktiv neu gerechnet; die am Verankerungszeitpunkt
verbleibende Bewertungsdifferenz traegt eine eigene Schicht.

**Warum es keine zweite Engine braucht.** Abschnitt 9.6 sagt es selbst:
"Die Korrekturschicht ist kein zweiter Rechenweg, sondern dieselbe
Rekursion mit anderen Zahlungen." Die Kollapsform

.. math::
    V^{korr}_j(s, d) = c_s(j, d) + v \\cdot
    ( 1 - \\sum_{s' \\in F_s} p_{s \\to s'} ) \\cdot V^{korr}_{j+1}(s, d^+)

entsteht aus der vorhandenen Thiele-Rekursion
(:class:`~rechner_pipeline.kern.zustandsmodell.Zustandsmodell`), indem man
die **wertkontinuierlichen** Uebergaenge aus der Uebergangsfunktion
weglaesst: Ihre Wahrscheinlichkeitsmasse bleibt per Residuum-Regel im
Zustand — und genau das ist die richtige Dynamik, denn ein
wertkontinuierlicher Uebergang traegt den Schichtwert eins zu eins weiter.
Nur die **vererbenden** Ursachen zehren am Wert.

Der Nebeneffekt ist der Beweis fuer die Optionsunabhaengigkeit aus 9.8:
Storno und Beitragsfreistellung sind wertkontinuierlich, fallen also aus
der reduzierten Dynamik heraus und koennen den Kalibrierungsfaktor
$\\rho$ gar nicht beeinflussen. Was in der Grundsatzdokumentation eine
Aussage ist, wird hier eine Eigenschaft der Konstruktion.

**Historienfreiheit** (9.14): Dieses Modul sieht kein Journal. Es bekommt
den Verankerungszustand als Parameter — abgeleitet hat ihn die
Uebernahmestrecke, nicht der Kern.

Knoten: klv, bu
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from rechner_pipeline.kern.zustandsmodell import Zustandsmodell

# Es gibt hier bewusst KEINE feste Schwelle fuer "zu kurze Restlaufzeit".
#
# Ein frueherer Entwurf hatte eine, mit der Begruendung aus
# Grundsatzdokumentation 9.10: unterhalb einer Schwelle explodiere
# $\rho = R/\Pi$. Nachgemessen traegt das nicht. $\rho$ ist ein
# Zwischenwert, kein Ausweiswert: Er waechst zwar (von 54 auf 850 bei
# einer Restlaufzeit von 20 auf 1 Jahr), wird aber mit einer im selben
# Mass kleineren Formfunktion multipliziert. Der Schichtwert bleibt in
# jedem Fall exakt das Residuum, der Terminalwert exakt null — die
# Rechnung ist bei jeder Restlaufzeit korrekt.
#
# Eine feste Zahl haette deshalb kein Ergebnis beurteilt (das tun die
# Toleranzen des aktuariellen Tests), sondern die METHODE umgeschaltet:
# ab drei Jahren verteilen, darunter ausbuchen. Zwei verschiedene
# Behandlungen desselben Sachverhalts, getrennt durch einen Wert, den
# niemand begruenden kann.
#
# Was bleibt, ist eine Entscheidung des Rechnungswesens: Ob ein
# Unternehmen kurze Restlaufzeiten ABSICHTLICH ausbuchen statt verteilen
# will. Die kommt als ``ausbuchungsgrenze`` je Aufruf herein und steht
# damit im Beleg, statt als Konstante im Kern zu stecken.

#: Schichttypen (9.13): das Historienresiduum ist die primaere
#: Qualitaetskennzahl, das Konventionsresiduum die optionale Zweitschicht.
SCHICHT_HIST = "hist"
SCHICHT_CONV = "conv"


class KorrekturschichtFehler(ValueError):
    """Verankerung nicht durchfuehrbar — fail-fast statt stiller Naeherung."""


class KeinAmortisationsraum(KorrekturschichtFehler):
    """$\\Pi = 0$: es gibt keinen Zeitraum, ueber den verteilt werden koennte.

    Der einzige mathematisch zwingende Grenzfall — nicht eine Frage der
    Bilanzpolitik, sondern eine Division durch null.
    """


class Degeneration(KorrekturschichtFehler):
    """Die gesetzte Ausbuchungsgrenze ist unterschritten.

    Wird NUR geworfen, wenn der Aufrufer eine ``ausbuchungsgrenze``
    mitgibt. Ohne sie rechnet die Schicht auch kurze Restlaufzeiten — die
    Werte stimmen dort (siehe Kopf des Moduls).
    """


class FloorVerletzung(KorrekturschichtFehler):
    """Basis plus Korrektur unterschreitet die Mindestwerte (9.10)."""

    def __init__(self, jahr: int, wert: float, floor: float) -> None:
        super().__init__(
            f"Jahr {jahr}: Basis plus Korrektur {wert!r} unter dem "
            f"Mindestwert {floor!r} — R waere zu kappen, der gekappte Teil "
            "geht in den Klaerungsprozess (Grundsatzdokumentation 9.4), nie "
            "in die Schicht"
        )
        self.jahr = jahr
        self.wert = wert
        self.floor = floor


# --------------------------------------------------------------------------- #
# Formfunktion
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Formfunktion:
    """Wie sich das Residuum ueber die Restlaufzeit verteilt (9.9).

    Anforderung der Grundsatzdokumentation: in ALLEN Erlebenszustaenden
    definiert (ein Vertrag kann beitragsfrei oder im Rentenbezug
    migrieren, eine rein beitragsproportionale Form waere unvollstaendig)
    und ueber die Restlaufzeit integrierbar mit $\\Pi > 0$.

    ``werte`` ist der Einheitsstrom je Jahr ab dem Verankerungszeitpunkt.
    ``kennung`` und ``parameter`` gehen in den Beleg — aus ihnen ist die
    Form reproduzierbar, ohne die Werte selbst zu speichern (9.11).
    """

    kennung: str
    werte: Tuple[float, ...]
    parameter: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.werte:
            raise KorrekturschichtFehler(
                f"Formfunktion {self.kennung!r}: leerer Einheitsstrom"
            )
        for i, w in enumerate(self.werte):
            if not math.isfinite(w):
                raise KorrekturschichtFehler(
                    f"Formfunktion {self.kennung!r}: Wert {i} ist {w!r}"
                )
            if w < 0.0:
                raise KorrekturschichtFehler(
                    f"Formfunktion {self.kennung!r}: Wert {i} ist negativ "
                    f"({w!r}) — der Einheitsstrom traegt kein Vorzeichen, "
                    "das Vorzeichen des Residuums steckt in rho"
                )
        if not any(w > 0.0 for w in self.werte):
            raise KorrekturschichtFehler(
                f"Formfunktion {self.kennung!r}: durchweg null — Pi waere "
                "null und rho nicht definiert"
            )

    def als_beleg(self) -> Dict[str, Any]:
        return {"kennung": self.kennung, "parameter": dict(self.parameter)}


def form_proportional_zur_basis(basisverlauf: Sequence[float]) -> Formfunktion:
    """Default aus 9.9: $g \\propto V^{base}(t)$ — glatt, ueberall definiert.

    ``basisverlauf`` sind die prospektiven Basiswerte je Jahr AB dem
    Verankerungszeitpunkt. Negative Basiswerte (ungetilgter Zillmerrest)
    tragen keinen Einheitsstrom: Ein Residuum dort zu verrenten hiesse,
    es auf einer Groesse zu verteilen, die selbst noch nicht existiert.
    """
    werte = tuple(max(0.0, float(v)) for v in basisverlauf)
    return Formfunktion(kennung="proportional_zur_basis", werte=werte)


def form_konstantes_fenster(horizont: int, fenster: int) -> Formfunktion:
    """$g \\equiv 1$ auf $[t_a,\\, t_a + n]$ (9.9, Kandidat 2).

    Am leichtesten zu erklaeren; ``fenster`` ist Produktparameter. Bei
    kurzer Restlaufzeit wird der Abbau steil (bei einem Jahr Restlaufzeit
    traegt dieses eine Jahr die ganze Differenz) — richtig gerechnet
    bleibt es trotzdem. Ob ein so steiler Abbau noch als Verteilung
    gelten soll, entscheidet der Aufrufer ueber ``ausbuchungsgrenze``.
    """
    if fenster <= 0:
        raise KorrekturschichtFehler(f"Amortisationsfenster {fenster} <= 0")
    werte = tuple(1.0 if j < fenster else 0.0 for j in range(horizont))
    return Formfunktion(
        kennung="konstantes_fenster", werte=werte, parameter={"fenster": fenster}
    )


# --------------------------------------------------------------------------- #
# Persistierte Parameter
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Schichtparameter:
    """Alles, woraus $V^{korr}$ jederzeit reproduzierbar ist (9.11).

    Persistiert werden **Parameter, keine Zwischenwerte**. Der Kern bekommt
    diesen Satz als Vertragsattribut — abgeleitet hat ihn die
    Uebernahmestrecke (9.14: die Ableitungslast liegt quellseitig oder im
    Migrationssystem, der Rechenkern bleibt historienfrei).
    """

    schichttyp: str
    verankerungszustand: str
    verweildauer: int
    rho: float
    formfunktion: str
    formparameter: Mapping[str, Any] = field(default_factory=dict)
    vererbend: Tuple[Tuple[str, str], ...] = ()
    kohorte: str = "t_a"
    in_ueberschuss: bool = True
    in_zzr: bool = True
    #: Rumpfmonate der Verankerung (9.6-Nachtrag 2026-08-31): t_a liegt
    #: ``rumpfmonate`` Monate NACH dem Gitterjahrestag, auf dem die
    #: Rekursion beginnt. 0 = Verankerung auf dem Jahresgitter (der alte
    #: und weiterhin haeufigste Fall).
    rumpfmonate: int = 0

    def __post_init__(self) -> None:
        if self.schichttyp not in (SCHICHT_HIST, SCHICHT_CONV):
            raise KorrekturschichtFehler(
                f"unbekannter Schichttyp {self.schichttyp!r}"
            )
        if not math.isfinite(self.rho):
            raise KorrekturschichtFehler(f"rho ist {self.rho!r}")
        if self.verweildauer < 0:
            raise KorrekturschichtFehler(
                f"Verweildauer {self.verweildauer} negativ"
            )
        if not 0 <= self.rumpfmonate < 12:
            raise KorrekturschichtFehler(
                f"Rumpfmonate {self.rumpfmonate} ausserhalb 0..11 — zwoelf "
                "Monate Rumpf sind ein ganzes Jahr und gehoeren aufs Gitter"
            )

    def als_beleg(self) -> Dict[str, Any]:
        return {
            "schichttyp": self.schichttyp,
            "verankerungszustand": self.verankerungszustand,
            "verweildauer": self.verweildauer,
            "rho": self.rho,
            "formfunktion": self.formfunktion,
            "formparameter": dict(self.formparameter),
            "vererbend": [list(p) for p in self.vererbend],
            "kohorte": self.kohorte,
            "in_ueberschuss": self.in_ueberschuss,
            "in_zzr": self.in_zzr,
            "rumpfmonate": self.rumpfmonate,
        }


# --------------------------------------------------------------------------- #
# Die Schicht
# --------------------------------------------------------------------------- #


def _rumpf_zahlung(form, zustand: str, rumpfmonate: int):
    """Zustandszahlung des Einheitsstroms mit anteiligem erstem Gitterjahr.

    m Rumpfmonate heisst: Vom ersten Gitterjahr liegen nur (12-m) Monate
    nach dem Verankerungszeitpunkt — der Einheitsstrom dieses Jahres wird
    pro rata gekuerzt. m = 0 laesst alles unveraendert.
    """
    faktor = (12 - rumpfmonate) / 12.0

    def zahlung(s: str, j: int) -> float:
        if s != zustand:
            return 0.0
        wert = form.werte[j]
        return wert * faktor if j == 0 else wert

    return zahlung


def vererbende_dynamik(
    uebergang: Callable[[str, str, int, int], float],
    vererbend: Tuple[Tuple[str, str], ...],
) -> Callable[[str, str, int, int], float]:
    """Uebergangsfunktion, in der NUR die vererbenden Ursachen wirken (9.6).

    Alles andere wird auf null gesetzt; seine Wahrscheinlichkeitsmasse
    bleibt per Residuum-Regel im Zustand
    (:meth:`Zustandsmodell._wegzuege`). Das ist die Kollapsform — nicht
    naeherungsweise, sondern exakt: Ein wertkontinuierlicher Uebergang
    traegt den Schichtwert eins zu eins weiter, der Wert verhaelt sich
    also, als waere der Vertrag geblieben.
    """
    erlaubt = frozenset(vererbend)

    def reduziert(von: str, nach: str, alter: int, dauer: int) -> float:
        if (von, nach) not in erlaubt:
            return 0.0
        return uebergang(von, nach, alter, dauer)

    return reduziert


class Korrekturschicht:
    """Die zweite Bewertungsschicht auf der Dynamik der ersten.

    Sie rechnet mit demselben :class:`Zustandsmodell` wie die Basisschicht,
    nur auf einer Uebergangsfunktion, aus der die wertkontinuierlichen
    Uebergaenge entfernt sind. Zahlungsprofil, Faelligkeit, Diskontierung
    und Rundung sind dieselben.
    """

    def __init__(
        self,
        modell: Zustandsmodell,
        vererbend: Tuple[Tuple[str, str], ...],
    ) -> None:
        unbekannt = [
            p for p in vererbend
            if p[0] not in modell.zustaende or p[1] not in modell.zustaende
        ]
        if unbekannt:
            raise KorrekturschichtFehler(
                f"vererbende Uebergaenge ausserhalb des Zustandsraums: "
                f"{unbekannt} (Zustaende: {list(modell.zustaende)})"
            )
        self.vererbend = tuple(vererbend)
        self.modell = Zustandsmodell(
            modell.zustaende,
            modell.zins,
            vererbende_dynamik(modell.uebergang, self.vererbend),
            max_dauer=modell.max_dauer,
        )

    # -- Barwert des Einheitsstroms ---------------------------------------- #

    def pi(
        self,
        form: Formfunktion,
        alter0: int,
        zustand: str,
        *,
        verweildauer: int = 0,
        rumpfmonate: int = 0,
    ) -> float:
        r"""$\\Pi_s(t,d)$ — Barwert des Einheitsstroms unter der Dynamik (9.8).

        Eine geschlossene Form ist ausdruecklich nicht erforderlich: Es ist
        DIESELBE Rekursion wie fuer $V^{korr}$, nur mit $c = g$.

        **Rumpfjahr** (9.6-Nachtrag): Liegt t_a ``rumpfmonate`` Monate nach
        dem Gitterjahrestag, traegt das erste Gitterjahr den Einheitsstrom
        nur anteilig ((12-m)/12 — der Rest des Jahres liegt nach t_a), und
        $\Pi(t_a)$ ist die lineare Mischung der Gitterwerte — dieselbe
        Monatskonvention wie ueberall im Kern, keine dritte Uhr (9.5).
        """
        verlauf = self.modell.barwert_verlauf(
            zustand,
            alter0,
            len(form.werte),
            zahlung_zustand=_rumpf_zahlung(form, zustand, rumpfmonate),
            start_dauer=verweildauer,
        )
        if rumpfmonate == 0:
            return verlauf[0]
        theta = rumpfmonate / 12.0
        return (1.0 - theta) * verlauf[0] + theta * verlauf[1]

    # -- Verankerungsoperator ---------------------------------------------- #

    def verankere(
        self,
        form: Formfunktion,
        alter0: int,
        zustand: str,
        residuum: float,
        *,
        verweildauer: int = 0,
        schichttyp: str = SCHICHT_HIST,
        ausbuchungsgrenze: Optional[float] = None,
        kohorte: str = "t_a",
        in_ueberschuss: bool = True,
        in_zzr: bool = True,
        rumpfmonate: int = 0,
    ) -> Schichtparameter:
        """$\\mathcal{A}(t, s, d, R)$: $\\rho = R/\\Pi_s(t,d)$, $c_s = \\rho g$.

        Ein Operator, vier Aufrufkontexte (9.8) — Erstverankerung bei der
        Migration, Klasse-C-Uebergang, Klasse-A-Geschaeftsvorfall mit
        $R = 0$, Zweitverankerung fuer das Konventionsresiduum. Alle vier
        rufen diese eine Funktion mit anderen Argumenten.
        """
        if not math.isfinite(residuum):
            raise KorrekturschichtFehler(f"Residuum ist {residuum!r}")
        p = self.pi(form, alter0, zustand, verweildauer=verweildauer,
                    rumpfmonate=rumpfmonate)
        if p <= 0.0:
            # Der einzige zwingende Grenzfall: kein Zeitraum, ueber den
            # verteilt werden koennte. Keine Ermessensfrage.
            raise KeinAmortisationsraum(
                f"Pi = {p!r}: die Formfunktion traegt ueber die Restlaufzeit "
                "keinen Einheitsstrom (kein erlebter Zeitraum oder durchweg "
                "null) — es gibt nichts, worauf sich das Residuum verteilen "
                "liesse"
            )
        if ausbuchungsgrenze is not None and p < ausbuchungsgrenze:
            # Bilanzentscheidung des Aufrufers, keine Eigenschaft der Methode:
            # Er will kurze Restlaufzeiten ausbuchen statt verteilen. Die
            # Rechnung selbst waere auch hier korrekt.
            raise Degeneration(
                f"Pi = {p!r} unter der gesetzten Ausbuchungsgrenze "
                f"{ausbuchungsgrenze!r}: Das Residuum ist nach dieser Vorgabe "
                "sofort ueber das Ergebnis auszubuchen statt zu verteilen — "
                "und die Ausbuchung ist auszuweisen"
            )
        return Schichtparameter(
            schichttyp=schichttyp,
            verankerungszustand=zustand,
            verweildauer=verweildauer,
            rho=residuum / p,
            formfunktion=form.kennung,
            formparameter=form.parameter,
            vererbend=self.vererbend,
            kohorte=kohorte,
            in_ueberschuss=in_ueberschuss,
            in_zzr=in_zzr,
            rumpfmonate=rumpfmonate,
        )

    # -- Bewertung ---------------------------------------------------------- #

    def verlauf(
        self, parameter: Schichtparameter, form: Formfunktion, alter0: int
    ) -> List[float]:
        """$V^{korr}$ zu jedem Jahresbeginn ab dem Verankerungszeitpunkt.

        ``werte[0]`` ist der Wert AM Verankerungszeitpunkt; er ist
        konstruktionsbedingt das Residuum selbst (bis auf Gleitkomma), weil
        die Rekursion linear in der Zahlung ist und $\\rho\\Pi = R$ gilt.
        Das ist der Selbsttest, der ohne Zusatzaufwand mitlaeuft.
        """
        zustand = parameter.verankerungszustand
        rho = parameter.rho
        einheit = _rumpf_zahlung(form, zustand, parameter.rumpfmonate)
        return self.modell.barwert_verlauf(
            zustand,
            alter0,
            len(form.werte),
            zahlung_zustand=lambda s, j: rho * einheit(s, j),
            start_dauer=parameter.verweildauer,
        )

    def wert(
        self,
        parameter: Schichtparameter,
        form: Formfunktion,
        alter0: int,
        jahr: int,
    ) -> float:
        """$V^{korr}$ zu Beginn des Jahres ``jahr`` nach der Verankerung."""
        verlauf = self.verlauf(parameter, form, alter0)
        if not 0 <= jahr < len(verlauf):
            raise KorrekturschichtFehler(
                f"Jahr {jahr} ausserhalb des Verlaufs (0..{len(verlauf) - 1})"
            )
        return verlauf[jahr]

    # -- Guardrail: pfadweiser Floor ---------------------------------------- #

    def pruefe_floor(
        self,
        parameter: Schichtparameter,
        form: Formfunktion,
        alter0: int,
        basisverlauf: Sequence[float],
        mindestwerte: Sequence[float],
    ) -> None:
        """Basis plus Korrektur gegen die Mindestwerte — FUER ALLE ZEITPUNKTE.

        Grundsatzdokumentation 9.10: Bei $R < 0$ (typisch bei nicht
        getilgtem Abschlusskostenanteil) genuegt es NICHT, am
        Verankerungspunkt zu pruefen. Die Schicht laeuft ueber die
        Restlaufzeit und kann dazwischen unter den Floor tauchen.
        """
        korr = self.verlauf(parameter, form, alter0)
        n = min(len(korr), len(basisverlauf), len(mindestwerte))
        for j in range(n):
            gesamt = float(basisverlauf[j]) + korr[j]
            floor = float(mindestwerte[j])
            if gesamt < floor - 1e-9:
                raise FloorVerletzung(j, gesamt, floor)


# --------------------------------------------------------------------------- #
# Heilung: welcher Geschaeftsvorfall die Schicht aufloest (9.7, Klasse A)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Heilungsregel:
    """Was ein Geschaeftsvorfall mit der Korrekturschicht macht.

    ``heilt`` heisst: Der Vorfall rechnet den Vertrag neu und rechnet dabei
    das Gesamt-Deckungskapital EINSCHLIESSLICH der Schicht an. Danach ist
    der Kalibrierungsfaktor null — der Vertrag ist rein prospektiv, das
    Migrationsresiduum ist erledigt (9.7, Klasse A).

    ``geprueft`` unterscheidet eine fachlich entschiedene Zuordnung von
    einer vorlaeufigen. Vorlaeufige Eintraege sind bewusst vollstaendig
    aufgefuehrt statt weggelassen: Ein fehlender Vorfall wuerde stillschweigend
    nicht heilen, und niemand faende die Luecke.
    """

    heilt: bool
    geprueft: bool
    begruendung: str


#: Je Geschaeftsvorfall, ob er die Korrekturschicht aufloest.
#:
#: **Ziel der Zuordnung** (Beschluss 2026-08-28): Das Residuum soll so
#: schnell wie moeglich verschwinden, aber nur dort, wo es rechtskonform
#: ist — naemlich wo der Vertrag ohnehin neu gerechnet wird.
#:
#: **Abweichung von Grundsatzdokumentation 9.7:** Die Tabelle dort fuehrt
#: "Dynamik" unter den rechnenden Geschaeftsvorfaellen der Klasse A. Das
#: trifft fuer die dynamische Erhoehung dieses Systems nicht zu: Sie legt
#: eine NEUE SCHEIBE an und laesst den bestehenden Vertrag unberuehrt
#: (``kern.rechenkern.erhoehungs_scheibe``). Es wird nichts neu gerechnet,
#: also gibt es keinen Anlass, die Schicht aufzuloesen. Der Abschnitt ist
#: entsprechend praezisiert.
HEILUNG: Mapping[str, Heilungsregel] = {
    "RED": Heilungsregel(
        heilt=True, geprueft=True,
        begruendung="Beitragsreduktion rechnet den Vertrag neu — das "
                    "Gesamt-Deckungskapital einschliesslich Schicht geht in "
                    "die Neuberechnung ein (9.7, Klasse A)",
    ),
    "TKU": Heilungsregel(
        heilt=True, geprueft=True,
        begruendung="Teilkuendigung (eigener Geschaeftsvorfall, Entscheid "
                    "des Maintainers 2026-10-01): Der Vertrag wird neu "
                    "gerechnet (f x S), die Schicht geht vollstaendig in die "
                    "Auszahlung des gekuendigten Anteils (9.7, Klasse A; "
                    "Entscheid 2026-09-15)",
    ),
    "PEX": Heilungsregel(
        heilt=True, geprueft=True,
        begruendung="Beitragsfreistellung rechnet neu (9.7, Klasse A), und "
                    "zwar WERTSTETIG: Das Residuum wird in die beitragsfreie "
                    "Summe ueberfuehrt (absorptions_zuschlag), weil diese "
                    "eine garantierte Leistung ist — der Wert bleibt an der "
                    "Naht erhalten, danach gibt es keine eigene Schicht mehr "
                    "(Maintainer, 2026-09-15)",
    ),
    "ERH": Heilungsregel(
        heilt=False, geprueft=True,
        begruendung="Die dynamische Erhoehung legt eine neue Scheibe an und "
                    "laesst den bestehenden Vertrag unberuehrt — es wird "
                    "nichts neu gerechnet. Abweichung von 9.7, wo Dynamik "
                    "unter Klasse A steht",
    ),
    "STO": Heilungsregel(
        heilt=False, geprueft=True,
        begruendung="Rueckkauf ist wertkontinuierlich (9.7, Klasse B): Die "
                    "Schicht zahlt sich im Rueckkaufswert mit aus, statt "
                    "aufgeloest zu werden",
    ),
    "TOD": Heilungsregel(
        heilt=False, geprueft=True,
        begruendung="Tod mit fester Versicherungssumme ist vererbend (9.7, "
                    "Klasse B): Der Schichtwert verfaellt",
    ),
    "ABL": Heilungsregel(
        heilt=False, geprueft=True,
        begruendung="Der Ablauf traegt die Terminalbedingung V_korr(T) = 0 — "
                    "die Schicht ist dort ohnehin null",
    ),
    "INV": Heilungsregel(
        heilt=False, geprueft=False,
        begruendung="Invalidisierung wechselt den Zustand des BU-Graphen. Ob "
                    "der Wechsel neu rechnet, haengt an der noch offenen "
                    "BU-Zustandsbewertung",
    ),
    "REA": Heilungsregel(
        heilt=False, geprueft=False,
        begruendung="Reaktivierung wie INV — offen bis zur BU-Bewertung",
    ),
    "MIG": Heilungsregel(
        heilt=False, geprueft=True,
        begruendung="Der Migrationszugang ERZEUGT die Schicht; er kann sie "
                    "nicht im selben Vorgang aufloesen",
    ),
}


def heilt(vorfall: str) -> bool:
    """Ob dieser Geschaeftsvorfall die Korrekturschicht aufloest.

    Ein unbekannter Vorfall ist ein harter Fehler, keine stille
    Nicht-Heilung: Wer eine neue Vorfallart einfuehrt, muss ihre Wirkung
    auf die Schicht entscheiden.
    """
    regel = HEILUNG.get(vorfall)
    if regel is None:
        raise KorrekturschichtFehler(
            f"unbekannter Geschaeftsvorfall {vorfall!r} — seine Wirkung auf "
            "die Korrekturschicht ist zu entscheiden, bevor er gebucht wird "
            f"(bekannt: {sorted(HEILUNG)})"
        )
    return regel.heilt


def ungeprueft() -> List[str]:
    """Die Vorfaelle, deren Zuordnung fachlich noch nicht bestaetigt ist."""
    return sorted(k for k, r in HEILUNG.items() if not r.geprueft)


def absorbiere(parameter: Schichtparameter) -> Schichtparameter:
    """Klasse-A-Absorption: der Vertrag ist geheilt, die Schicht ist null.

    Der Verankerungsoperator mit $R = 0$ (9.8, dritter Aufrufkontext).
    Die uebrigen Parameter bleiben stehen, damit im Beleg nachvollziehbar
    ist, dass hier einmal eine Schicht war — eine geloeschte Schicht und
    eine nie vorhandene sind verschiedene Sachverhalte.
    """
    return dataclasses.replace(parameter, rho=0.0)


def absorptions_zuschlag(
    parameter: Schichtparameter, monate_anker: int, kern: Any, pex_jahr: int,
) -> float:
    """Der wertstetige Gegenwert der Schicht als Zuschlag auf ``VS_bfr``.

    Eine Beitragsfreistellung NACH der Verankerung laesst das Residuum
    nicht fallen, sondern fuehrt es in die beitragsfreie Summe ueber: Die
    beitragsfreie Summe ist eine GARANTIERTE Leistung, die Umwandlung muss
    werthaltend sein (Entscheid des Maintainers 2026-09-15 zu 9.7, Klasse
    A). Vorher hoerte die Bewertung an dieser Naht einfach auf, den
    Schichtwert zu addieren — Deckungskapital und Rueckkaufswert fielen
    ohne Gegenbuchung, und dem Versicherten ginge im Moment einer
    Beitragsfreistellung Wert verloren, nur weil sein Vertrag migriert
    wurde.

    Gerechnet wird ueber die Linearitaet des Blatts: Die beitragsfreie
    Reserve ist proportional zur beitragsfreien Summe
    (``reserve_beitragsfrei(a0, a) = VS_bfr(a0) * vx_bfr(a)``). Der
    Zuschlag ist damit der Schichtwert geteilt durch den
    Umwandlungssatz ``vx_bfr(a0)`` des Freistellungsjahres, und beide
    Groessen kommen aus der oeffentlichen Kern-API — hier entsteht kein
    zweiter Rechenweg neben dem Blatt.

    **Fachliche Grenze, benannt statt gebaut:** Die Regel setzt voraus,
    dass die beitragsfreie Summe RECHNERISCH aus der Reserve entsteht.
    Sagt ein Bedingungswerk sie GARANTIERT zu, traegt die Zusage den Wert
    und nicht die Reserve; dann ist die wertstetige Umwandlung nicht der
    richtige Weg und die aktuarielle Logik ist anzupassen. Im Fall
    Baldrian kommt das nicht vor (Maintainer, 2026-09-15). Kein Schalter,
    solange kein Fall ihn braucht — eine tote Verzweigung waere schlechter
    als ein benannter Vorbehalt (dev-docs/offene-punkte.md).
    """
    basis_reserve = _umwandlungsreserve(kern, pex_jahr)
    wert = schichtwert_bei(parameter, monate_anker, kern.mp, 12 * pex_jahr)
    return wert * kern.beitragsfreie_summe(pex_jahr) / basis_reserve


def absorbierter_wert(
    parameter: Schichtparameter, monate_anker: int, kern: Any,
    pex_jahr: int, jahr: int,
) -> float:
    """Der ueberfuehrte Schichtwert im Vertragsjahr ``jahr`` nach der PEX.

    Nach der Umwandlung ist das Residuum keine eigene Schicht mehr — es
    laeuft als Teil der beitragsfreien Summe auf dem beitragsfreien
    Reservesatz weiter, waechst also mit demselben Faktor wie sie. Der
    Ausweis bleibt trotzdem noetig: Grundsatzdokumentation 9.11 verlangt,
    dass die Schicht nie unsichtbar im Deckungskapital steht, und sie ist
    nach der Absorption weiterhin darin enthalten. Deshalb fuehrt der
    Abschluss diesen Betrag in der Spalte ``korrekturschicht`` fort,
    statt sie auf null springen zu lassen.
    """
    basis_reserve = _umwandlungsreserve(kern, pex_jahr)
    wert = schichtwert_bei(parameter, monate_anker, kern.mp, 12 * pex_jahr)
    return wert * kern.reserve_beitragsfrei(pex_jahr, jahr) / basis_reserve


def ab_verankerung(monate_anker: int, monate: int) -> bool:
    """Die EINE Grenze der Korrekturschicht: ab dem Verankerungsmonat.

    ``schichtwert_bei`` ist vor dem Verankerungspunkt nicht definiert,
    also muss jeder Konsument vorher fragen, ob die Schicht ueberhaupt
    schon traegt. Genau diese Frage stand in sechs Modulen abgetippt
    (Ereignis-Engine, Ledger-Herleitung, Herabsetzung zweimal,
    Absorption, Uebernahme) — und eine der Abschriften geriet aus dem
    Tritt: die Uebernahme filterte ihre PEX-Buchungen mit einer eigenen
    Kopie, waehrend die Fuehrung dieselben Vertraege laengst mit
    Zuschlag buchte. Wer die Grenze verschieben will, verschiebt sie
    hier, und alle sechs folgen.
    """
    return monate >= monate_anker


def schicht_traegt(schicht: Optional[Sequence[Any]], monate: int) -> bool:
    """Traegt ``schicht`` im Vertragsmonat ``monate`` zu einer Groesse bei?

    Null-Fall und Grenzfall in einer Frage: kein uebernommener Vertrag
    (keine Schicht) oder ein Zeitpunkt vor der Verankerung.
    """
    return schicht is not None and ab_verankerung(int(schicht[1]), monate)


def zuschlag_bei_pex(
    schicht: Optional[Sequence[Any]], kern: Any, pex_jahr: int,
) -> float:
    """Der Zuschlag auf ``VS_bfr``, den eine Beitragsfreistellung ausloest.

    Die EINE Tuer fuer alle Konsumenten — Ereignis-Engine, Bewertung,
    Ledger-Herleitung und Fuehrungsprobe fragen dieselbe Regel hier ab,
    statt sie je fuer sich abzutippen. Genau das Abtippen war der Befund
    bei der Korrekturschicht: ``rkw()`` rechnete die Schicht mit,
    ``beitragsfreie_summe()`` nicht, und die beiden Gegenrechnungen
    wiederholten den Fehler, statt ihn zu widerlegen.

    Null in zwei Faellen, die verschieden aussehen und dasselbe bedeuten:
    kein uebernommener Vertrag (keine Schicht), oder die Freistellung
    liegt VOR der Verankerung — dann ist sie der Verankerungszustand
    selbst, und die Schicht laeuft als eigene Position auf dem
    beitragsfreien Track weiter, statt in die Summe einzugehen.
    """
    if not schicht_traegt(schicht, 12 * pex_jahr):
        return 0.0
    return absorptions_zuschlag(schicht[0], int(schicht[1]), kern, pex_jahr)


def _umwandlungsreserve(kern: Any, pex_jahr: int) -> float:
    """Die beitragsfreie Reserve im Freistellungsjahr — der Nenner beider
    Umrechnungen; null ist kein Umrechnungspunkt, sondern ein Fehler."""
    basis_reserve = kern.reserve_beitragsfrei(pex_jahr, pex_jahr)
    if basis_reserve <= 0.0:
        raise KorrekturschichtFehler(
            f"Beitragsfreistellung in Jahr {pex_jahr}: die beitragsfreie "
            f"Reserve ist {basis_reserve!r} — ein Schichtwert laesst sich "
            "nicht wertstetig in eine beitragsfreie Summe ueberfuehren, "
            "wenn es keine Reserve gibt, auf der sie aufsetzt"
        )
    return basis_reserve


def schichtwert_bei(
    parameter: Schichtparameter, monate_anker: int, mp: Any, monate: int,
) -> float:
    """Der Wert EINER Schicht zu einem Vertragsmonat (Konsumenten-API).

    Die Schicht rechnet ab ihrem Verankerungszeitpunkt; ein Zeitpunkt
    DAVOR liegt ausserhalb ihrer Definition und ist ein Aufruffehler.
    Auf dem Jahresgitter wird der Verlaufswert genommen, unterjaehrig
    linear zwischen den Jahresraendern gemischt — dieselbe Konvention wie
    fuer die Basisschicht (Grundsatzdokumentation 9.6), denn die Schicht
    ist dieselbe Rekursion mit anderen Zahlungen und darf keine eigene
    Zeitachse bekommen ("Overlay ohne dritte Uhr", 9.5).

    ``mp`` ist der Grund-Modellpunkt des Vertrags (die Welt, auf der
    verankert wurde); die Basis $V^{base}$ ist seine prospektive
    Deckungsrueckstellung ab dem Gitterjahrestag vor dem Anker.

    Im Kern, weil ALLE drei Rechenwege denselben Wert brauchen: die
    Engines des aktuariellen Tests und des Migrationscontrollings
    (Pruefstrecke) und seit der Freischaltung (Schritt 5) die
    Bestandsfuehrung — Storno zahlt Basiswert plus Schichtwert, der
    Abschluss weist ihn aus. Bis dahin lebte die Funktion in
    ``qa.aktuarieller_test`` (dort weiter unter demselben Namen
    erreichbar); Rechenwerte unveraendert.
    """
    from rechner_pipeline.kern.rechenkern import Rechenkern

    # Das GITTER beginnt am Jahrestag vor dem Anker; bei einer
    # Rumpfjahr-Verankerung (9.6-Nachtrag) liegt t_a mitten im ersten
    # Gitterjahr. Abgelesen wird ab dem Gitterjahrestag, linear gemischt
    # -- am t_a selbst ergibt das konstruktionsbedingt das Residuum.
    jahr_ta = monate_anker // 12
    kern = Rechenkern(mp)
    # Zahlungsjahre jahr_ta .. n-1: das Ablaufjahr traegt keine
    # Amortisations-Zahlung (Terminalbedingung V_korr(n) = 0, 9.7) —
    # dieselbe Grenze wie bei der Verankerung
    # (bestand.migrationszugang._basisverlauf), sonst passte rho nicht
    # zur Form und das Residuum am t_a risse.
    basis = [kern.verlaufszeile(a).drx_bpfl for a in range(jahr_ta, mp.n)]
    if parameter.formfunktion == "konstantes_fenster":
        fenster = int(parameter.formparameter["fenster"])
        form = form_konstantes_fenster(len(basis), min(fenster, len(basis)))
    else:
        form = form_proportional_zur_basis(basis)
    bw = kern.produkt.bw
    schicht = Korrekturschicht(
        bw.modell, tuple(tuple(pair) for pair in parameter.vererbend)
    )
    verlauf = schicht.verlauf(parameter, form, mp.x + jahr_ta)

    seit_gitter = monate - 12 * jahr_ta
    j, rest = divmod(seit_gitter, 12)
    if j >= len(verlauf) - 1:
        return verlauf[-1]
    if rest == 0:
        return verlauf[j]
    anteil = rest / 12.0
    return (1.0 - anteil) * verlauf[j] + anteil * verlauf[j + 1]
