#!/usr/bin/env bash
# Zwei ganze Codebaeume, eine eingefrorene Eingabe, keine Zeichnung.
#
#   kernregression.sh --alt-baum <baum> --neu-baum <baum> --linie <bereich>
#     --welt <welt> --fallquelle <fall> --out <neu> --stichtag <ISO>
#     --konvention <konvention> --begruendung <text>
#
# Statt --welt: --bestand <bundle> --config <toml>; --help zeigt alle Optionen.
# PYTHON nennt den gemeinsamen Interpreter beider ganzen Codebaeume.
set -euo pipefail
[ $# -gt 0 ] || { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 2; }
HIER="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-$HIER/../../.venv/bin/python}"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HIER/../../src"
exec "$PY" "$HIER/kernregression_start.py" "$@"
