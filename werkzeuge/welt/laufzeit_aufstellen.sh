#!/usr/bin/env bash
# Eine Laufzeit aus einem festgehaltenen Fall aufstellen — in einem Aufruf:
# erst die Welt auf dem Stand VOR dem Fall, dann der Fall aus seinem Paket,
# bis zum Ende oder bis zu einem Haltepunkt.
#
#   werkzeuge/welt/laufzeit_aufstellen.sh <welt> <paket> [--bis <haltepunkt>]
#
# Ein Fall, der das Zielsystem geaendert hat, braucht zwei Staende des
# Codebaums: Die Linie der Welt wird auf dem Stand abgenommen, den der Fall
# vorgefunden hat; nachgefahren wird auf dem Stand, den er hinterlassen hat —
# dem Nachfahrcommit des Pakets. Beide nennt das Paket (Datei STAND, Zeilen
# VOR=<commit>; paket_bauen.sh liest ihn aus der Linie des festgehaltenen
# Falls). Das Skript legt ihn als eigenen Baum in die Welt (<welt>/baum-vor,
# ein Klon dieses Baums auf dem Commit), stellt die Welt darauf auf
# (welt_aufstellen.sh) und faehrt danach das Paket auf diesem Baum nach
# (fall_nachfahren.sh) im getrennten Baum <welt>/baum-nach.
#
# Wiederholbar: Steht die Welt schon (welt_aufstellen.sh hat "WELT STEHT"
# protokolliert), faehrt derselbe Aufruf nur noch das Paket weiter, hinter dem letzten
# erledigten Schritt. Ein Verzeichnis, das keine aufgestellte Welt ist, fasst
# das Skript nicht an — nach einem abgebrochenen Aufstellen beginnt ein neuer
# Versuch unter einem anderen Namen der Welt.
#
# Die Schluessel der Welt liegen, wenn SCHLUESSEL nichts anderes nennt, unter
# ~/.plv-schluessel/<name der welt>: je Welt ein eigenes Verzeichnis, damit
# ein zweiter Versuch und eine zweite Welt einander nicht im Weg stehen.
#
# Umgebung sonst wie bei welt_aufstellen.sh: MANDATGEBER, ENTSCHEIDER (nur
# beim Aufstellen), BAUM, PYTHON. Das Aufstellen rechnet einige Minuten, der
# Zugang eines Falls (Probe und Aufbaulauf) rund eine halbe Stunde.

HIER="$(cd "$(dirname "$0")" && pwd)"
WELT="${1:-}"; PAKET="${2:-}"
[ -n "$WELT" ] && [ -n "$PAKET" ] || { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 2; }
shift 2
HALT_BEI=()
while [ $# -gt 0 ]; do
  case "$1" in
    --bis) [ -n "${2:-}" ] || { echo "HALT: --bis verlangt einen Haltepunkt"; exit 2; }; HALT_BEI=(--bis "$2"); shift 2 ;;
    *) echo "HALT: unbekanntes Argument $1"; exit 2 ;;
  esac
done
halt() { echo "HALT: $*"; exit 2; }
WELT="$(realpath -m "$WELT")"; PAKET="$(realpath -m "$PAKET")"
BAUM="$(realpath -m "${BAUM:-$HIER/../..}")"
PY="${PYTHON:-$BAUM/.venv/bin/python}"
VORBAUM="$WELT/baum-vor"
NACHBAUM="$WELT/baum-nach"
[ -d "$BAUM/src/rechner_pipeline" ] || halt "$BAUM ist kein Codebaum dieses Repositorys"
[ -x "$PY" ] || halt "Interpreter $PY fehlt — die Umgebung des Baums einrichten oder PYTHON setzen"
[ -f "$PAKET/rezept.sh" ] && [ -f "$PAKET/SHA256SUMS" ] || halt "$PAKET ist kein Paket"
[ -z "$(git -C "$BAUM" status --porcelain)" ] || halt "der Codebaum $BAUM ist nicht sauber"
case "$WELT/" in "$BAUM"/*) halt "die Welt liegt nicht im Codebaum" ;; esac
bindung="$(PYTHONPATH="$HIER/../../src" "$PY" "$HIER/paketstand.py" "$PAKET" --baum "$BAUM")" || exit 2
read -r VOR NACH KERNSTAND_SHA256 PAKET_SHA <<< "$bindung"

# Eine Welt steht, wenn welt_aufstellen.sh sein letztes Wort geschrieben hat:
# Die vier Erstabnahmen allein genuegen nicht — nach der letzten wird noch der
# Anfangsbestand gebunden.
steht() { grep -q '^WELT STEHT: ' "$WELT/aufstellen.log" 2>/dev/null; }

if steht; then
  [ -f "$WELT/nachfahrbindung" ] && [ "$(cat "$WELT/nachfahrbindung")" = "$PAKET_SHA $VOR $NACH $KERNSTAND_SHA256" ] \
    || halt "die stehende Welt gehoert zu einer anderen Paketbindung"
  PYTHONPATH="$HIER/../../src" "$PY" "$HIER/paketstand.py" "$PAKET" --baum "$BAUM" --laufbaum "$NACHBAUM" --vorbaum "$VORBAUM" >/dev/null || exit 2
  [ "$(git -C "$VORBAUM" rev-parse HEAD)" = "$VOR" ] && [ -z "$(git -C "$VORBAUM" status --porcelain)" ] \
    || halt "der Vorbaum der Welt wurde veraendert"
  PAKET="$(PYTHONPATH="$HIER/../../src" "$PY" "$HIER/paketstand.py" "$PAKET" --baum "$BAUM" --einfrieren "$WELT" --paket-sha256 "$PAKET_SHA")" || exit 2
  echo "Die Welt $WELT steht schon — das Paket wird weitergefahren."
else
  [ ! -e "$WELT" ] || halt "$WELT liegt schon, ist aber keine aufgestellte Welt — ansehen; fuer einen neuen Versuch ein anderes Verzeichnis nennen"
  mkdir -p "$WELT" || exit 1
  # Stand und Rezept stammen vor dem ersten Weltkommando aus derselben Kopie.
  PAKET="$(PYTHONPATH="$HIER/../../src" "$PY" "$HIER/paketstand.py" "$PAKET" --baum "$BAUM" --einfrieren "$WELT" --paket-sha256 "$PAKET_SHA")" || exit 2
  git clone --quiet --no-checkout "$BAUM" "$VORBAUM" && git -C "$VORBAUM" checkout --quiet -b vor-dem-fall "$VOR" \
    || halt "der Baum auf dem Stand vor dem Fall liess sich nicht anlegen ($VORBAUM)"
  echo "Stand vor dem Fall: ${VOR:0:12} als eigener Baum unter $VORBAUM"
  git clone --quiet --no-checkout "$BAUM" "$NACHBAUM" && git -C "$NACHBAUM" checkout --quiet --detach "$NACH" \
    || halt "der Baum auf dem Nachfahrstand liess sich nicht anlegen ($NACHBAUM)"
  printf '%s %s %s %s\n' "$PAKET_SHA" "$VOR" "$NACH" "$KERNSTAND_SHA256" > "$WELT/nachfahrbindung" || exit 1
  BAUM="$VORBAUM" PYTHON="$PY" SCHLUESSEL="${SCHLUESSEL:-$HOME/.plv-schluessel/$(basename "$WELT")}" \
    bash "$NACHBAUM/werkzeuge/welt/welt_aufstellen.sh" "$WELT" || exit 1
fi

echo "Stand des Falls: $NACH ($NACHBAUM)"
BAUM="$NACHBAUM" PYTHON="$PY" exec bash "$HIER/fall_nachfahren.sh" "$WELT" "$PAKET" "${HALT_BEI[@]}"
