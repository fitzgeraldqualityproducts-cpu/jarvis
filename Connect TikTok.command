#!/bin/bash
# Lets Jarvis read the views of your posted cartoons from TikTok (reading only, free).
cd "$(dirname "$0")"
.venv/bin/python -m builder.tiktok connect
