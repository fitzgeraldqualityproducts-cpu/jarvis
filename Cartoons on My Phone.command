#!/bin/bash
# Lets your phone open the cartoon page, through Tailscale (free, private to your own devices).
cd "$(dirname "$0")"
.venv/bin/python -m builder.phone
