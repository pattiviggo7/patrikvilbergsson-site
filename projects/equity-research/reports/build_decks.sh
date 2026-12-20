#!/bin/sh
# Rebuild the three pptx decks. pptxgenjs lives outside the repo: npm install --prefix /tmp/deckbuild pptxgenjs
set -e
cd "$(dirname "$0")"
python3 deck_data.py
NODE_PATH=${DECK_NODE_MODULES:-/tmp/deckbuild/node_modules} node make_decks.js
for f in ../docs/*-deck.pptx; do zip -dq "$f" '*/' 2>/dev/null || true; done
