#!/bin/bash
# Start zzoDrive so phones on the same Wi-Fi can use it (token required).
cd "$(dirname "$0")"
[ -d .venv ] || bash install.sh
source .venv/bin/activate
exec python run.py --mobile
