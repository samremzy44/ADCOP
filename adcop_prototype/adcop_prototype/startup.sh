#!/usr/bin/env bash
set -euo pipefail

export ADCOP_ENV="${ADCOP_ENV:-production}"
export ADCOP_DB="${ADCOP_DB:-/home/data/adcop.sqlite3}"
export ADCOP_HOST="${ADCOP_HOST:-0.0.0.0}"
mkdir -p "$(dirname "$ADCOP_DB")"

exec python -m app
