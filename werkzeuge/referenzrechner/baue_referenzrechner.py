"""Baut referenzrechner-beitragszerlegung.xlsx (Grundsatzdokumentation 4.4).

Alle Rechenwerte stehen als Excel-Formeln in der Datei; Python schreibt nur
Daten (Tafeln, Generationentabelle) und Formeltexte.
Aufruf: python -I baue_referenzrechner.py [ziel.xlsx] [tafeln.xml]
"""
import os
import sys
import xml.etree.ElementTree as ET
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as CL
from openpyxl.workbook.defined_name import DefinedName

HIER = os.path.dirname(os.path.abspath(__file__))
TAFELN = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
    HIER, "..", "..", "src", "rechner_pipeline", "kern", "tafeln.xml")
ZIEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HIER, "referenzrechner-beitragszerlegung.xlsx")
NMAX = 60            # hoechstens 60 Perioden (Vertragsjahre a = 0..59)
R0 = 21              # erste Datenzeile im Blatt Rechnung (a = 0)
RL = R0 + NMAX       # letzte Zeile (a = 60, Terminalzeile)
FETT = Font(bold=True)
GELB = PatternFill("solid", fgColor="FFF2CC")

wb = Workbook()


def name(nm, ref):
    dn = DefinedName(nm, attr_text=ref)
    try:
        wb.defined_names[nm] = dn
    except TypeError:
        wb.defined_names.append(dn)


# ---------------------------------------------------------------- Tafeln
spalten = []  # (kopf, [qx fuer Alter 0..123])
for t in ET.parse(TAFELN).getroot().findall("table"):
    nm = t.get("name")
    sel = t.get("select_max")
    werte = {}
    for e in t.findall("entry"):
        werte[(int(e.get("age")), int(e.get("dauer") or 0))] = float(e.get("qx"))
    dauern = range(int(sel) + 1) if sel else [None]
    for d in dauern:
        kopf = nm if d is None else f"{nm}|d{d}"
        vek = [werte[(x, d or 0)] for x in range(124)]  # KeyError = Luecke im Gitter
        spalten.append((kopf, vek))
ws = wb.active
ws.title = "Eingaben"
wt = wb.create_sheet("Tafeln")
wt["A1"] = "Alter"
wt["A1"].font = FETT
for x in range(124):
    wt.cell(2 + x, 1, x)
for j, (kopf, vek) in enumerate(spalten):
    wt.cell(1, 2 + j, kopf).font = FETT
    for x, q in enumerate(vek):
        wt.cell(2 + x, 2 + j, q)
letzte = CL(1 + len(spalten))
name("Tafel_Kopf", f"Tafeln!$B$1:${letzte}$1")
name("Tafel_Daten", f"Tafeln!$B$2:${letzte}$125")

# ---------------------------------------------------------------- Eingaben
ws["A1"] = "Referenzrechner tarifliche Beitragszerlegung (Grundsatzdokumentation 4.4) - Eingaben"
ws["A1"].font = FETT
for c, h in enumerate(["Beschriftung", "Wert", "Einheit", "Definierter Name", "Erlaeuterung"], 1):
    ws.cell(2, c, h).font = FETT

GK = ["Generation", "Produkt", "zins", "tafel", "alpha", "beta1", "gamma1", "gamma2", "gamma3",
      "kappa", "ratzu2", "ratzu4", "ratzu12", "zillmer", "tafel_aktiv", "tafel_i", "tafel_ri",
      "tafel_ti", "zuschlag"]
GZ0 = 61  # Kopfzeile der Generationentabelle
gen = []
for nm, z, taf, kap in [("KLV-1994", .04, "DAV1994_T", 24), ("KLV-2000", .0325, "DAV1994_T", 24),
                        ("KLV-2004", .0275, "DAV1994_T", 24), ("KLV-2007", .0225, "DAV1994_T", 24),
                        ("KLV-2008", .0225, "DAV2008_T", 30), ("KLV-2012", .0175, "DAV2008_T", 30),
                        ("KLV-2015", .0125, "DAV2008_T", 30), ("KLV-2017", .009, "DAV2008_T", 30),
                        ("KLV-2022", .0025, "DAV2008_T", 30), ("KLV-2025", .01, "DAV2008_T", 30)]:
    gen.append([nm, "KLV", z, taf, .025, .025, .0008, .00125, .0025, kap, 0, 0, 0, 5] + [None] * 5)
for st, taf in [("NR", "DAV2008_T_NR_U70"), ("R", "DAV2008_T_R_U70")]:
    for art, a, b, g1, g2, kap, rz in [("einzel", .025, .03, .001, .00125, 12, (.02, .03, .05)),
                                        ("haus", 0, .01, .0008, .001, 0, (0, 0, 0)),
                                        ("kollektiv", .015, .015, .0008, .001, 12, (.01, .015, .025))]:
        gen.append([f"TG2015-{st}-{art}", "KLV", .0125, taf, a, b, g1, g2, .0025, kap, *rz, 5]
                   + [None] * 5)
for nm, z in [("BU-2000", .0175), ("BU-2017", .009), ("BU-2025", .01)]:
    gen.append([nm, "BU", z] + [None] * 11 + ["DAV1997_TAA", "DAV1997_I", "DAV1997_RI",
                                              "DAV1997_TI", .05])
ws.cell(GZ0 - 1, 1, "Generationentabelle (Daten aus tarifplaene/*.md Par. 13 und configs/*.toml)").font = FETT
for c, h in enumerate(GK, 1):
    ws.cell(GZ0, c, h).font = FETT
for r, zeile in enumerate(gen, GZ0 + 1):
    for c, v in enumerate(zeile, 1):
        if v is not None:
            ws.cell(r, c, v)
gl = GZ0 + len(gen)
name("Gen_Kopf", f"Eingaben!$A${GZ0}:$S${GZ0}")
name("Gen_Tabelle", f"Eingaben!$A${GZ0 + 1}:$S${gl}")
name("Gen_Namen", f"Eingaben!$A${GZ0 + 1}:$A${gl}")


def gp(feld):
    return f'=INDEX(Gen_Tabelle,MATCH(e_Generation,Gen_Namen,0),MATCH("{feld}",Gen_Kopf,0))'


EIN = [  # (name, beschriftung, wert, einheit, erlaeuterung) ; None = Zwischenueberschrift
    (None, "Vertragsdaten"),
    ("e_Produkt", "Produkt", "KLV", "Text", "KLV oder BU"),
    ("e_Generation", "Tarifgeneration", "KLV-2012", "Text", "Name aus der Generationentabelle (Spalte A ab Zeile %d); belegt die Tarifparameter vor" % (GZ0 + 1)),
    ("e_Geschlecht", "Geschlecht", "M", "Text", "M oder F; Tafelname wird um _M/_F ergaenzt, falls vorhanden"),
    ("e_Alter", "Eintrittsalter x", 40, "Jahre", "technisches Alter bei Beginn"),
    ("e_Dauer_n", "Versicherungsdauer n", 25, "Jahre", "1..60 (Perioden der Datei)"),
    ("e_Dauer_t", "Beitragszahlungsdauer t", 20, "Jahre", "KLV: 1..n; BU: wird nicht gelesen (t = n)"),
    ("e_Summe", "Versicherungssumme S", 50000, "EUR", "nur KLV"),
    ("e_Rente", "BU-Jahresrente R", 12000, "EUR p. a.", "nur BU"),
    ("e_Zahlweise", "Zahlweise zw", 12, "Raten p. a.", "1, 2, 4 oder 12 (nur KLV)"),
    (None, "Lokale Vorfaelle am Jahrestag (0 = keiner)"),
    ("e_PEX_Jahr", "Beitragsfreistellung am Jahrestag a0", 0, "Vertragsjahr", "nur KLV; 0 < a0 < t"),
    ("e_INV_Jahr", "Invalidisierung am Jahrestag", 0, "Vertragsjahr", "nur BU; 1 <= a < n"),
    ("e_REA_Jahr", "Reaktivierung am Jahrestag", 0, "Vertragsjahr", "nur BU; INV < a < n"),
    (None, "Teilperiode"),
    ("e_TP_von", "Teilperiode von", 0, "volle Vertragsmonate", "0 <= von <= bis <= 12 n"),
    ("e_TP_bis", "Teilperiode bis", 12, "volle Vertragsmonate", ""),
    ("e_Endphase", "Endphase am Ablauf", "gewoehnlich", "Text", "gewoehnlich (ohne Ablaufzahlung) oder nach_Ablauf (mit Ablaufzahlung)"),
    (None, "Tarifparameter (vorbelegt aus der Generation; mit Zahl/Text ueberschreibbar)"),
    ("e_Zins", "Rechnungszins i", gp("zins"), "p. a. (dezimal)", ""),
    ("e_Tafel", "Sterbetafel KLV", gp("tafel"), "Tafelname", "Kopf im Blatt Tafeln ohne _M/_F"),
    ("e_alpha", "Abschlusskostensatz alpha", gp("alpha"), "je EUR S und Beitragsjahr", "KLV"),
    ("e_beta1", "Inkassokostensatz beta1", gp("beta1"), "je EUR Jahresbeitrag", "KLV"),
    ("e_gamma1", "Verwaltungskosten gamma1", gp("gamma1"), "je EUR S p. a.", "KLV, beitragspflichtig"),
    ("e_gamma2", "Verwaltungskosten gamma2", gp("gamma2"), "je EUR S p. a.", "KLV, nach Beitragsende"),
    ("e_gamma3", "Verwaltungskosten gamma3", gp("gamma3"), "je EUR S p. a.", "KLV, beitragsfrei gestellt"),
    ("e_kappa", "Stueckkosten kappa", gp("kappa"), "EUR p. a.", "KLV"),
    ("e_ratzu", "Ratenzuschlag r_zw", '=IF(e_Zahlweise=1,0,INDEX(Gen_Tabelle,MATCH(e_Generation,Gen_Namen,0),MATCH("ratzu"&e_Zahlweise,Gen_Kopf,0)))', "dezimal", "KLV, zur gewaehlten Zahlweise"),
    ("e_zillmer", "Zillmerdauer z", gp("zillmer"), "Jahre", "KLV, Amortisation in V^MRV"),
    ("e_Tafel_aktiv", "Tafel Aktivensterblichkeit", gp("tafel_aktiv"), "Tafelname", "BU"),
    ("e_Tafel_i", "Tafel Invalidisierung", gp("tafel_i"), "Tafelname", "BU"),
    ("e_Tafel_ri", "Tafel Reaktivierung (Select)", gp("tafel_ri"), "Tafelname", "BU"),
    ("e_Tafel_ti", "Tafel Invalidensterblichkeit (Select)", gp("tafel_ti"), "Tafelname", "BU"),
    ("e_Zuschlag", "Kostenzuschlag", gp("zuschlag"), "dezimal auf Nettobeitrag", "BU"),
]
EINZELLE = {}
r = 3
for e in EIN:
    if e[0] is None:
        ws.cell(r, 1, e[1]).font = FETT
    else:
        nm, lab, wert, einh, erl = e
        ws.cell(r, 1, lab)
        ws.cell(r, 2, wert).fill = GELB
        ws.cell(r, 3, einh)
        ws.cell(r, 4, nm)
        ws.cell(r, 5, erl)
        name(nm, f"Eingaben!$B${r}")
        EINZELLE[nm] = (r, lab, einh, erl, wert)
    r += 1
ws.column_dimensions["A"].width = 40
ws.column_dimensions["B"].width = 18
ws.column_dimensions["E"].width = 60

# ---------------------------------------------------------------- Rechnung
import re
wr = wb.create_sheet("Rechnung")
wr["A1"] = "Rechnung: Skalare (Zeilen 2-16) und Herleitung je Vertragsjahr a (ab Zeile %d)" % R0
wr["A1"].font = FETT
K = ["a", "y", "q", "an", "at", "A", "az", "DR", "Vbfr", "VMRV", "bfr", "V0", "P", "C", "HT",
     "V1v", "Hn", "V1n", "RR", "Sp", "Z", "Hv", "JT", "K1",
     "ix", "qa"] + [f"r{d}" for d in range(6)] + [f"ti{d}" for d in range(6)] + \
    ["La"] + [f"Lb{d}" for d in range(6)] + ["Pa"] + [f"Pb{d}" for d in range(6)] + \
    ["Va"] + [f"Vb{d}" for d in range(6)] + \
    ["st", "d", "dT", "bV0", "bP", "bC", "bHv", "bV1", "bRR", "bSp", "bZ", "bJT", "bJW", "bK1", "bWZ",
     "uZust", "ud", "uV0", "uP", "uC", "uRR", "uSp", "uZ", "uHv", "uHn", "uV1v", "uV1n", "uJT",
     "uJW", "uK1", "dw", "dwP", "dwF", "dwPF"]
SP = {k: CL(i + 1) for i, k in enumerate(K)}
TITEL = {
    "a": "Vertragsjahr a", "y": "Alter x+a", "q": "KLV q(x+a)", "an": "KLV ae(y:n-a)",
    "at": "KLV ae(y:t-a)", "A": "KLV A(y:n-a) gemischt", "az": "KLV ae(y:max(z-a,0))",
    "DR": "KLV DR_bpfl(a) = S*V_bpfl", "Vbfr": "KLV V_bfr(a) je EUR S", "VMRV": "KLV V_MRV(a)",
    "bfr": "KLV beitragsfrei (1/0)", "V0": "KLV V0", "P": "KLV P", "C": "KLV C",
    "HT": "KLV H_Tod", "V1v": "KLV V1 vor Auszahlung", "Hn": "KLV H_n", "V1n": "KLV V1 nach Auszahlung",
    "RR": "KLV R_Ris", "Sp": "KLV Sparanteil S", "Z": "KLV Zins Z", "Hv": "KLV H_v",
    "JT": "KLV J bei Tod", "K1": "KLV Kontrolle Rekursion",
    "ix": "BU i(x+a)", "qa": "BU qa(x+a)", "La": "BU L aktiv", "Pa": "BU P aktiv", "Va": "BU V aktiv",
    "st": "BU Zustand bu (1/0)", "d": "BU Dauer exakt", "dT": "BU Dauer Tafel", "bV0": "BU V0",
    "bP": "BU P", "bC": "BU C", "bHv": "BU H_v", "bV1": "BU V1 Verbleib", "bRR": "BU R_Ris",
    "bSp": "BU Sparanteil S", "bZ": "BU Zins Z", "bJT": "BU J bei Tod", "bJW": "BU J bei Wechsel",
    "bK1": "BU Kontrolle Rekursion", "bWZ": "BU max Wegzugsumme",
    "uZust": "Zustand", "ud": "Dauer d", "uV0": "V0", "uP": "P", "uC": "C", "uRR": "R_Ris",
    "uSp": "S (Spar)", "uZ": "Z", "uHv": "H_v", "uHn": "H_n", "uV1v": "V1 vor Ausz.",
    "uV1n": "V1 nach Ausz.", "uJT": "J Tod", "uJW": "J Wechsel", "uK1": "Kontrolle K1",
    "dw": "Gewichtsdiff. Teilperiode", "dwP": "Punktgewicht Teilperiode",
    "dwF": "Gewichtsdiff. [0,12n]", "dwPF": "Punktgewicht [0,12n]",
}
for d in range(6):
    TITEL.update({f"r{d}": f"BU r(x+a,{d})", f"ti{d}": f"BU qi(x+a,{d})", f"Lb{d}": f"BU L bu d{d}",
                  f"Pb{d}": f"BU P bu d{d}", f"Vb{d}": f"BU V bu d{d}"})
wr.cell(R0 - 2, 1, "KLV-Herleitung").font = FETT
wr.cell(R0 - 2, K.index("ix") + 1, "BU-Herleitung").font = FETT
wr.cell(R0 - 2, K.index("uZust") + 1, "Gewaehlter Pfad (Produkt) und Teilperioden-Gewichte").font = FETT
for k in K:
    wr[f"{SP[k]}{R0 - 1}"] = TITEL[k]
    wr[f"{SP[k]}{R0 - 1}"].font = FETT


def spalte(k):
    return f"Rechnung!${SP[k]}${R0}:${SP[k]}${RL}"


def fx(t, r):
    t = re.sub(r"\[(\w+)\+\]", lambda m: f"{SP[m.group(1)]}{r + 1}", t)
    return re.sub(r"\[(\w+)\]", lambda m: f"{SP[m.group(1)]}{r}", t)


n, tt = "e_Dauer_n", "e_Dauer_t"
F = {
    "a": None, "y": "=e_Alter+[a]",
    "q": "=IF([a]<MAX(e_Dauer_n,e_zillmer),INDEX(Tafel_Daten,[y]+1,r_col_q),0)",
    "an": "=IF([a]<e_Dauer_n,1+r_v*(1-[q])*[an+],0)",
    "at": "=IF([a]<e_Dauer_t,1+r_v*(1-[q])*[at+],0)",
    "A": "=IF([a]<e_Dauer_n,r_v*[q]+r_v*(1-[q])*[A+],IF([a]=e_Dauer_n,1,0))",
    "az": "=IF([a]<e_zillmer,1+r_v*(1-[q])*[az+],0)",
    "DR": "=IF([a]<=e_Dauer_n,e_Summe*([A]-r_Pxt*[at]+e_gamma2*([an]-r_k*[at])),0)",
    "Vbfr": "=IF([a]<=e_Dauer_n,[A]+e_gamma3*[an],0)",
    "VMRV": "=IF([a]<=e_Dauer_n,[DR]+r_CAK*[az]/r_az0,0)",
    "bfr": "=IF(AND(e_PEX_Jahr>0,[a]>=e_PEX_Jahr),1,0)",
    "V0": "=IF([a]<e_Dauer_n,IF([bfr]=1,r_SBfr*[Vbfr],[DR]),0)",
    "P": "=IF(AND([a]<e_Dauer_n,[bfr]=0,[a]<e_Dauer_t),r_PJahr,0)",
    "C": "=IF([a]<e_Dauer_n,IF([bfr]=1,e_gamma3*r_SBfr,IF([a]<e_Dauer_t,e_beta1*r_BJB+e_gamma1*e_Summe+(r_PJahr-r_BJB),e_gamma2*e_Summe)),0)",
    "HT": "=IF([a]<e_Dauer_n,IF([bfr]=1,r_SBfr,e_Summe),0)",
    "V1v": "=IF([a]<e_Dauer_n,IF([bfr]=1,r_SBfr*[Vbfr+],[DR+]),0)",
    "Hn": "=IF([a]+1=e_Dauer_n,[HT],0)",
    "V1n": "=[V1v]-[Hn]",
    "RR": "=[q]*([HT]-[V1v])",
    "Sp": "=[P]-[C]-[RR]",
    "Z": "=e_Zins*([V0]+[P]-[C]-[Hv])",
    "Hv": "=0",
    "JT": "=IF([a]<e_Dauer_n,[HT]-[V1v],0)",
    "K1": "=IF([a]<e_Dauer_n,[V1n]-[V0]-([Sp]+[Z]-[Hv]-[Hn]),0)",
    "ix": "=IF([a]<e_Dauer_n,INDEX(Tafel_Daten,[y]+1,r_col_ia),0)",
    "qa": "=IF([a]<e_Dauer_n,INDEX(Tafel_Daten,[y]+1,r_col_qa),0)",
    "La": "=IF([a]<e_Dauer_n,r_v*([ix]*[Lb0+]+(1-[ix]-[qa])*[La+]),0)",
    "Pa": "=IF([a]<e_Dauer_n,1+r_v*([ix]*[Pb0+]+(1-[ix]-[qa])*[Pa+]),0)",
    "Va": "=IF([a]<=e_Dauer_n,e_Rente*[La]-r_pnetto*[Pa],0)",
    "st": "=IF(AND(e_INV_Jahr>0,[a]>=e_INV_Jahr,OR(e_REA_Jahr=0,[a]<e_REA_Jahr)),1,0)",
    "d": "=IF([st]=1,[a]-e_INV_Jahr,0)",
    "dT": "=MIN([d],5)",
    "bV0": "=IF([a]<e_Dauer_n,IF([st]=1,INDEX([Vb0]:[Vb5],1,[dT]+1),[Va]),0)",
    "bP": "=IF(AND([a]<e_Dauer_n,[st]=0),r_pbrutto,0)",
    "bC": "=IF(AND([a]<e_Dauer_n,[st]=0),r_pbrutto-r_pnetto,0)",
    "bHv": "=IF(AND([a]<e_Dauer_n,[st]=1),e_Rente,0)",
    "bV1": "=IF([a]<e_Dauer_n,IF([st]=1,INDEX([Vb0+]:[Vb5+],1,MIN([d]+1,5)+1),[Va+]),0)",
    "bRR": "=IF([a]<e_Dauer_n,IF([st]=1,INDEX([r0]:[r5],1,[dT]+1)*([Va+]-[bV1])+INDEX([ti0]:[ti5],1,[dT]+1)*(0-[bV1]),[ix]*([Vb0+]-[Va+])+[qa]*(0-[Va+])),0)",
    "bSp": "=[bP]-[bC]-[bRR]",
    "bZ": "=e_Zins*([bV0]+[bP]-[bC]-[bHv])",
    "bJT": "=IF([a]<e_Dauer_n,0-[bV1],0)",
    "bJW": "=IF([a]<e_Dauer_n,IF([st]=1,[Va+]-[bV1],[Vb0+]-[Va+]),0)",
    "bK1": "=IF([a]<e_Dauer_n,[bV1]-[bV0]-([bSp]+[bZ]-[bHv]),0)",
    "bWZ": "=IF([a]<e_Dauer_n,MAX([ix]+[qa]," + ",".join(f"[r{d}]+[ti{d}]" for d in range(6)) + "),0)",
    "uZust": '=IF(r_ist_KLV,IF([bfr]=1,"beitragsfrei",IF([a]<e_Dauer_t,"beitragspflichtig","ausfinanziert")),IF([st]=1,"bu","aktiv"))',
    "ud": "=IF(r_ist_KLV,0,[d])",
}
for d in range(6):
    dp = min(d + 1, 5)
    F[f"r{d}"] = f"=IF([a]<e_Dauer_n,INDEX(Tafel_Daten,[y]+1,r_col_ri0+{d}),0)"
    F[f"ti{d}"] = f"=IF([a]<e_Dauer_n,INDEX(Tafel_Daten,[y]+1,r_col_ti0+{d}),0)"
    F[f"Lb{d}"] = f"=IF([a]<e_Dauer_n,1+r_v*([r{d}]*[La+]+(1-[r{d}]-[ti{d}])*[Lb{dp}+]),0)"
    F[f"Pb{d}"] = f"=IF([a]<e_Dauer_n,r_v*([r{d}]*[Pa+]+(1-[r{d}]-[ti{d}])*[Pb{dp}+]),0)"
    F[f"Vb{d}"] = f"=IF([a]<=e_Dauer_n,e_Rente*[Lb{d}]-r_pnetto*[Pb{d}],0)"
for u, kk, bb in [("uV0", "V0", "bV0"), ("uP", "P", "bP"), ("uC", "C", "bC"), ("uRR", "RR", "bRR"),
                  ("uSp", "Sp", "bSp"), ("uZ", "Z", "bZ"), ("uHv", "Hv", "bHv"), ("uV1v", "V1v", "bV1"),
                  ("uV1n", "V1n", "bV1"), ("uJT", "JT", "bJT"), ("uK1", "K1", "bK1")]:
    F[u] = f"=IF(r_ist_KLV,[{kk}],[{bb}])"
F["uHn"] = "=IF(r_ist_KLV,[Hn],0)"
F["uJW"] = "=IF(r_ist_KLV,0,[bJW])"
# Gewichte (Tarifplaene 5.1): KLV w = m/12 im Vertragsjahr; BU und Punktzahlungen: 0 bis Folgejahrestag, dort 1
WK = "IF(r_ist_KLV,MIN(1,MAX(0,({m}-12*[a])/12)),IF({m}>=12*([a]+1),1,0))"
WP = "IF({m}>=12*([a]+1),1,0)"
F["dw"] = "=IF([a]<e_Dauer_n," + WK.format(m="e_TP_bis") + "-" + WK.format(m="e_TP_von") + ",0)"
F["dwP"] = "=IF([a]<e_Dauer_n," + WP.format(m="e_TP_bis") + "-" + WP.format(m="e_TP_von") + ",0)"
F["dwF"] = "=IF([a]<e_Dauer_n," + WK.format(m="12*e_Dauer_n") + "-" + WK.format(m="0") + ",0)"
F["dwPF"] = "=IF([a]<e_Dauer_n," + WP.format(m="12*e_Dauer_n") + "-" + WP.format(m="0") + ",0)"
for a in range(NMAX + 1):
    r = R0 + a
    wr[f"{SP['a']}{r}"] = a
    for k in K[1:]:
        wr[f"{SP[k]}{r}"] = fx(F[k], r)

# Skalare
def zeile0(k):
    return f"{SP[k]}{R0}"


def sel_basis(feld):
    return (f'=IF(ISNUMBER(MATCH({feld}&"_"&e_Geschlecht&"|d0",Tafel_Kopf,0)),'
            f'{feld}&"_"&e_Geschlecht,{feld})')


def basis(feld):
    return (f'=IF(ISNUMBER(MATCH({feld}&"_"&e_Geschlecht,Tafel_Kopf,0)),'
            f'{feld}&"_"&e_Geschlecht,{feld})')


SKALARE = [  # (name, beschriftung, formel)
    ("r_ist_KLV", "Produkt ist KLV", '=e_Produkt="KLV"'),
    ("r_v", "Diskontfaktor v", "=1/(1+e_Zins)"),
    ("r_key_q", "KLV Tafelspalte q", basis("e_Tafel")),
    ("r_col_q", "Spaltenindex", "=MATCH(r_key_q,Tafel_Kopf,0)"),
    ("r_key_ia", "BU Tafelspalte i", basis("e_Tafel_i")),
    ("r_col_ia", "Spaltenindex", "=MATCH(r_key_ia,Tafel_Kopf,0)"),
    ("r_key_qa", "BU Tafelspalte qa", basis("e_Tafel_aktiv")),
    ("r_col_qa", "Spaltenindex", "=MATCH(r_key_qa,Tafel_Kopf,0)"),
    ("r_key_ri", "BU Tafel r (Basis)", sel_basis("e_Tafel_ri")),
    ("r_col_ri0", "Spaltenindex d0", '=MATCH(r_key_ri&"|d0",Tafel_Kopf,0)'),
    ("r_key_ti", "BU Tafel qi (Basis)", sel_basis("e_Tafel_ti")),
    ("r_col_ti0", "Spaltenindex d0", '=MATCH(r_key_ti&"|d0",Tafel_Kopf,0)'),
    ("r_an0", "KLV ae(x:n)", f"={zeile0('an')}"),
    ("r_at0", "KLV ae(x:t)", f"={zeile0('at')}"),
    ("r_A0", "KLV A(x:n)", f"={zeile0('A')}"),
    ("r_az0", "KLV ae(x:z)", f"={zeile0('az')}"),
    ("r_Bxt", "KLV Bxt (Brutto je EUR S)", "=(r_A0+e_gamma1*r_at0+e_gamma2*(r_an0-r_at0))/((1-e_beta1)*r_at0-e_alpha*e_Dauer_t)"),
    ("r_Pxt", "KLV Pxt (Netto je EUR S)", "=(r_A0+e_Dauer_t*e_alpha*r_Bxt)/r_at0"),
    ("r_k", "KLV ae(x:n)/ae(x:t)", "=r_an0/r_at0"),
    ("r_BJB", "KLV BJB", "=e_Summe*r_Bxt"),
    ("r_BZB", "KLV BZB (Ratenbeitrag)", "=(1+e_ratzu)/e_Zahlweise*(r_BJB+e_kappa)"),
    ("r_PJahr", "KLV P = zw*BZB", "=e_Zahlweise*r_BZB"),
    ("r_CAK", "KLV C_AK = alpha*t*BJB", "=e_alpha*e_Dauer_t*r_BJB"),
    ("r_SBfr", "KLV beitragsfreie Summe", f"=IF(e_PEX_Jahr>0,MAX(0,INDEX({spalte('VMRV')},e_PEX_Jahr+1)/INDEX({spalte('Vbfr')},e_PEX_Jahr+1)),0)"),
    ("r_HEnd", "KLV Endleistung", "=IF(e_PEX_Jahr>0,r_SBfr,e_Summe)"),
    ("r_L0", "BU L(aktiv) a=0", f"={zeile0('La')}"),
    ("r_P0", "BU P(aktiv) a=0", f"={zeile0('Pa')}"),
    ("r_pnetto", "BU Nettobeitrag p.a.", "=e_Rente*r_L0/r_P0"),
    ("r_pbrutto", "BU Bruttobeitrag p.a.", "=r_pnetto*(1+e_Zuschlag)"),
]
for i, (nm, lab, f) in enumerate(SKALARE):
    r, c = 2 + i % 15, 1 + 3 * (i // 15)
    wr.cell(r, c, lab)
    wr.cell(r, c + 1, f)
    name(nm, f"Rechnung!${CL(c + 1)}${r}")

# ---------------------------------------------------------------- Ausgabe
wa = wb.create_sheet("Ausgabe")
TOL = "1E-6"


def kette(paare, ende):
    f = ende
    for bed, feld in reversed(paare):
        f = f'IF({bed},"Zerlegungsfehler: {feld}",{f})'
    return f


def ganz(x, lo, hi=None):
    b = f"NOT(ISNUMBER({x})),{x}<{lo},{x}<>INT({x})"
    return f"OR({b}" + (f",{x}>{hi})" if hi is not None else ")")


ALLG = [
    ('AND(e_Produkt<>"KLV",e_Produkt<>"BU")', "e_Produkt"),
    ("ISNA(MATCH(e_Generation,Gen_Namen,0))", "e_Generation"),
    ('AND(e_Geschlecht<>"M",e_Geschlecht<>"F")', "e_Geschlecht"),
    (ganz("e_Alter", 0), "e_Alter"),
    (ganz("e_Dauer_n", 1, NMAX), "e_Dauer_n"),
    ("e_Alter+e_Dauer_n-1>123", "Tafelgrenze (e_Alter + e_Dauer_n - 1 > 123)"),
    ("OR(NOT(ISNUMBER(e_Zins)),e_Zins<=-1)", "e_Zins"),
    ("OR(NOT(ISNUMBER(e_TP_von)),e_TP_von<0,e_TP_von>e_TP_bis)", "e_TP_von"),
    ("OR(NOT(ISNUMBER(e_TP_bis)),e_TP_bis>12*e_Dauer_n)", "e_TP_bis"),
    ('AND(e_Endphase<>"gewoehnlich",e_Endphase<>"nach_Ablauf")', "e_Endphase"),
]
KLVP = [
    (ganz("e_Dauer_t", 1, "e_Dauer_n"), "e_Dauer_t"),
    ("OR(NOT(ISNUMBER(e_Summe)),e_Summe<=0)", "e_Summe"),
    ("AND(e_Zahlweise<>1,e_Zahlweise<>2,e_Zahlweise<>4,e_Zahlweise<>12)", "e_Zahlweise"),
    ("ISNA(MATCH(r_key_q,Tafel_Kopf,0))", "e_Tafel"),
    ("MIN(e_alpha,e_beta1,e_gamma1,e_gamma2,e_gamma3,e_kappa,e_ratzu)<0", "Kostensaetze (negativ)"),
    (ganz("e_zillmer", 1), "e_zillmer"),
    ("AND(e_PEX_Jahr<>0,OR(e_PEX_Jahr<1,e_PEX_Jahr>=e_Dauer_t,e_PEX_Jahr<>INT(e_PEX_Jahr)))", "e_PEX_Jahr"),
    ("OR(e_INV_Jahr<>0,e_REA_Jahr<>0)", "e_INV_Jahr/e_REA_Jahr (nur BU)"),
    (f'COUNTIFS({spalte("q")},">=1",{spalte("a")},"<"&(e_Dauer_n-1))>0', "Tafelerschoepfung (q >= 1 vor dem letzten Jahr)"),
    ("OR(r_at0<=0,(1-e_beta1)*r_at0-e_alpha*e_Dauer_t<=0)", "Tarifierbarkeit (Beitragsnenner)"),
    ("OR(r_Bxt<0,r_Pxt<0)", "Tarifierbarkeit (negativer Beitragssatz)"),
]
BUP = [
    ("OR(NOT(ISNUMBER(e_Rente)),e_Rente<=0)", "e_Rente"),
    ("e_Dauer_n<2", "e_Dauer_n (BU mit n = 1 nicht tarifierbar)"),
    ("ISNA(MATCH(r_key_qa,Tafel_Kopf,0))", "e_Tafel_aktiv"),
    ("ISNA(MATCH(r_key_ia,Tafel_Kopf,0))", "e_Tafel_i"),
    ('ISNA(MATCH(r_key_ri&"|d0",Tafel_Kopf,0))', "e_Tafel_ri"),
    ('ISNA(MATCH(r_key_ti&"|d0",Tafel_Kopf,0))', "e_Tafel_ti"),
    ("OR(NOT(ISNUMBER(e_Zuschlag)),e_Zuschlag<0)", "e_Zuschlag"),
    ("e_PEX_Jahr<>0", "e_PEX_Jahr (nur KLV)"),
    ("AND(e_INV_Jahr<>0,OR(e_INV_Jahr<1,e_INV_Jahr>=e_Dauer_n,e_INV_Jahr<>INT(e_INV_Jahr)))", "e_INV_Jahr"),
    ("AND(e_REA_Jahr<>0,OR(e_INV_Jahr=0,e_REA_Jahr<=e_INV_Jahr,e_REA_Jahr>=e_Dauer_n,e_REA_Jahr<>INT(e_REA_Jahr)))", "e_REA_Jahr"),
    (f"MAX({spalte('bWZ')})>1+1E-12", "Wegzugsumme > 1 (Tafelgrenze BU)"),
    ("OR(r_L0<=0,r_P0<=0)", "Tarifierbarkeit (Leistungs-/Beitragsbarwert)"),
]
wa["A1"] = "Ausgabe: tarifliche Beitragszerlegung nach Grundsatzdokumentation 4.4"
wa["A1"].font = FETT
wa["A2"] = "Status der Eingabepruefung"
wa["B2"] = "=" + kette(ALLG, "IF(r_ist_KLV," + kette(KLVP, '"OK"') + "," + kette(BUP, '"OK"') + ")")
wa["B2"].font = FETT
name("a_Status", "Ausgabe!$B$2")

# Kennzahlen
wa["A4"] = "Kennzahlen des Vertrags"
wa["A4"].font = FETT
KZ = [("KLV Bruttobeitragssatz Bxt je EUR S", "r_Bxt"), ("KLV Nettobeitragssatz Pxt je EUR S", "r_Pxt"),
      ("KLV Jahresbruttobeitrag BJB (EUR)", "r_BJB"), ("KLV Ratenbeitrag BZB (EUR je Rate)", "r_BZB"),
      ("KLV tariflicher Jahresbeitrag P = zw*BZB (EUR)", "r_PJahr"),
      ("KLV Abschlusskosten C_AK = alpha*t*BJB (EUR)", "r_CAK"),
      ("KLV beitragsfreie Summe nach Freistellung (EUR)", "r_SBfr"),
      ("BU Nettobeitrag p. a. (EUR)", "r_pnetto"), ("BU Bruttobeitrag p. a. (EUR)", "r_pbrutto")]
for i, (lab, nm) in enumerate(KZ):
    wa.cell(5 + i, 1, lab)
    istk = lab.startswith("KLV")
    wa.cell(5 + i, 2, f'=IF({"" if istk else "NOT"}(r_ist_KLV),{nm},"-")')

# Vorfaelle (Zeilen 16-21)
wa["A15"] = "Lokale Vorfaelle (Abschnitte ohne Zeitdauer): J = V_nach - V_vor + H + C_AK"
wa["A15"].font = FETT
for c, h in enumerate(["Vorfall", "wirksam (1/0)", "Jahrestag", "V_vor", "V_nach", "H", "C_AK", "J"], 1):
    wa.cell(16, c, h).font = FETT
VB = f"Rechnung!${SP['Vb0']}${R0}:${SP['Vb5']}${RL}"
VF = [
    ("Zugang", "1", "0", "0", f"INDEX({spalte('uV0')},1)", "0", "IF(r_ist_KLV,r_CAK,0)"),
    ("Beitragsfreistellung (KLV)", "IF(AND(r_ist_KLV,e_PEX_Jahr>0),1,0)", "e_PEX_Jahr",
     f"IF(B18=1,INDEX({spalte('DR')},e_PEX_Jahr+1),0)", f"IF(B18=1,r_SBfr*INDEX({spalte('Vbfr')},e_PEX_Jahr+1),0)", "0", "0"),
    ("Invalidisierung (BU)", "IF(AND(NOT(r_ist_KLV),e_INV_Jahr>0),1,0)", "e_INV_Jahr",
     f"IF(B19=1,INDEX({spalte('Va')},e_INV_Jahr+1),0)", f"IF(B19=1,INDEX({spalte('Vb0')},e_INV_Jahr+1),0)", "0", "0"),
    ("Reaktivierung (BU)", "IF(AND(NOT(r_ist_KLV),e_REA_Jahr>0),1,0)", "e_REA_Jahr",
     f"IF(B20=1,INDEX({VB},e_REA_Jahr+1,MIN(e_REA_Jahr-e_INV_Jahr,5)+1),0)", f"IF(B20=1,INDEX({spalte('Va')},e_REA_Jahr+1),0)", "0", "0"),
    ("Ablauf (eigener Ablaufabschnitt)", "1", "e_Dauer_n", f"INDEX({spalte('uV1v')},e_Dauer_n)", "0",
     f"INDEX({spalte('uHn')},e_Dauer_n)", "0"),
]
for i, zeile in enumerate(VF):
    r = 17 + i
    wa.cell(r, 1, zeile[0])
    for c, f in enumerate(zeile[1:], 2):
        wa.cell(r, c, "=" + f)
    wa.cell(r, 8, f"=E{r}-D{r}+F{r}+G{r}")

# Teilperiode (Zeilen 24-31)
wa["A23"] = "Teilperiode [e_TP_von, e_TP_bis] in Vertragsmonaten (Gewichtsdifferenzen der Jahresanker)"
wa["A23"].font = FETT
TP = [("P", "uP", "dw"), ("C", "uC", "dw"), ("R_Ris", "uRR", "dw"), ("S (Sparanteil)", "uSp", "dw"),
      ("Z (Zinsanteil)", "uZ", "dw"), ("H_v", "uHv", "dw")]
for i, (lab, k, w) in enumerate(TP):
    wa.cell(24 + i, 1, lab)
    wa.cell(24 + i, 2, f"=SUMPRODUCT({spalte(w)},{spalte(k)})")
wa.cell(30, 1, "H_n (Ablaufzahlung, Punktzahlung; nur bei Endphase nach_Ablauf)")
wa.cell(30, 2, f'=IF(e_Endphase="nach_Ablauf",SUMPRODUCT({spalte("dwP")},{spalte("uHn")}),0)')

# Kontrollen (Zeilen 34-41)
wa["A33"] = "Kontrollzeilen (geschlossen, wenn |Abweichung| <= %s)" % TOL
wa["A33"].font = FETT
for c, h in enumerate(["Kontrolle", "Abweichung", "Ergebnis"], 1):
    wa.cell(34, c, h).font = FETT
SUMME = (f"(INDEX({spalte('uV1n')},e_Dauer_n)-INDEX({spalte('uV0')},1))"
         f"-(SUM({spalte('uSp')})+SUM({spalte('uZ')})-SUM({spalte('uHv')})-SUM({spalte('uHn')}))"
         "-((E18-D18)+(E19-D19)+(E20-D20))")
KO = [
    ("K1 je Periode: V1_nach - V0 = S + Z - H_v - H_n (max. Betrag ueber alle Perioden)",
     f"MAX(MAX({spalte('uK1')}),-MIN({spalte('uK1')}))"),
    ("K2 Zugang: J = 0 (Abschlusskosten erklaeren die negative Anfangsreserve)", "H17"),
    ("K3 Ablaufabschnitt: J = 0 (Reserve vor Auszahlung = Endleistung)", "H21"),
    ("K4 Summe ueber die Laufzeit: V1_nach(n-1) - V0(0) = Summe(S+Z-H_v-H_n) + Summe dV der Vorfaelle", SUMME),
    ("K5 Teilperiode [0,12n] = Summe der Jahresanker (S, R_Ris, C, Z, H_v, H_n)",
     "+".join(f"ABS(SUMPRODUCT({spalte(w)},{spalte(k)})-SUM({spalte(k)}))" for k, w in
              [("uSp", "dwF"), ("uRR", "dwF"), ("uC", "dwF"), ("uZ", "dwF"), ("uHv", "dwF"), ("uHn", "dwPF")])),
    ("K6 KLV: P - C = S*(Pxt + gamma2*(k-1)) im Beitragsjahr; BU: V_aktiv(0) = 0",
     f"IF(r_ist_KLV,r_PJahr-(e_beta1*r_BJB+e_gamma1*e_Summe+(r_PJahr-r_BJB))-e_Summe*(r_Pxt+e_gamma2*(r_k-1)),INDEX({spalte('Va')},1))"),
    ("K7 KLV: R_Ris im letzten Jahr = 0; BU: V am Ablauf = 0",
     f"IF(r_ist_KLV,INDEX({spalte('uRR')},e_Dauer_n),INDEX({spalte('uV1n')},e_Dauer_n))"),
    ("K8 KLV: DR(0) = -C_AK; BU: Wegzugsumme <= 1",
     f"IF(r_ist_KLV,INDEX({spalte('DR')},1)+r_CAK,MAX(0,MAX({spalte('bWZ')})-1))"),
]
for i, (lab, f) in enumerate(KO):
    r = 35 + i
    wa.cell(r, 1, lab)
    wa.cell(r, 2, "=" + f)
    wa.cell(r, 3, f'=IF(ABS(B{r})<={TOL},"geschlossen","OFFEN")')
wa.cell(43, 1, "Alle Kontrollen geschlossen").font = FETT
wa.cell(43, 3, f'=IF(AND(a_Status="OK",COUNTIF(C35:C{34 + len(KO)},"geschlossen")={len(KO)}),"ja","nein")')

# Periodentabelle ab Zeile 47
AZ = 46
wa.cell(AZ - 1, 1, "Zerlegung je Periode (Vertragsjahr a, Monate [12a, 12a+12]); leer ab a >= n").font = FETT
PT = [("a", "a"), ("Monat von", None), ("Monat bis", None), ("Alter", "y"), ("Zustand", "uZust"),
      ("Dauer d", "ud"), ("V0", "uV0"), ("P", "uP"), ("C", "uC"), ("R_Ris", "uRR"),
      ("S (Sparanteil)", "uSp"), ("Z (Zinsanteil)", "uZ"), ("H_v", "uHv"), ("H_n", "uHn"),
      ("V1 vor Auszahlung", "uV1v"), ("V1 nach Auszahlung", "uV1n"), ("J bei Tod am Periodenende", "uJT"),
      ("J bei Wechsel aktiv/bu am Periodenende", "uJW"), ("K1", "uK1")]
for c, (h, _) in enumerate(PT, 1):
    wa.cell(AZ, c, h).font = FETT
for a in range(NMAX):
    r, rr = AZ + 1 + a, R0 + a
    for c, (h, k) in enumerate(PT, 1):
        if h == "Monat von":
            f = f'=IF({a}<e_Dauer_n,{12 * a},"")'
        elif h == "Monat bis":
            f = f'=IF({a}<e_Dauer_n,{12 * a + 12},"")'
        else:
            f = f'=IF({a}<e_Dauer_n,Rechnung!{SP[k]}{rr},"")'
        wa.cell(r, c, f)
wa.column_dimensions["A"].width = 70
wa.column_dimensions["B"].width = 22

wb._sheets = [wb["Eingaben"], wb["Tafeln"], wb["Rechnung"], wb["Ausgabe"]]
wb.save(ZIEL)
print("geschrieben:", ZIEL, "Tafelspalten:", len(spalten), "Generationen:", len(gen))
