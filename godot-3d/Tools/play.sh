#!/bin/bash
# Manual entry only. Import and build before playing on a clean checkout.
source "$(dirname "$0")/env.sh"
bash Tools/check.sh
"$engine" --headless --path Game --import
exec "$engine" --path Game "$@"
