#!/bin/bash
# Jarvis YouTube business: start or stop a Shorts test (one at a time; uses no Claude; nothing changes by itself).
cd "$(dirname "$0")"
echo "Shorts tests: one at a time, 6 Shorts each side. Uses no Claude. Nothing changes by itself."
echo
.venv/bin/python -m studio experiment status
echo
echo "  1  Very short Shorts (about 20 s) vs normal"
echo "  2  Music vs no music"
echo "  3  Bright vs dark first frame"
echo "  4  Stop the running test"
echo "  5  Just look, change nothing"
read -n 1 -r -p "Pick 1-5: " pick; echo
case "$pick" in
  1) .venv/bin/python -m studio experiment start very_short ;;
  2) .venv/bin/python -m studio experiment start music ;;
  3) .venv/bin/python -m studio experiment start first_frame ;;
  4) .venv/bin/python -m studio experiment stop ;;
esac
echo
read -n 1 -s -r -p "Press any key to close."
