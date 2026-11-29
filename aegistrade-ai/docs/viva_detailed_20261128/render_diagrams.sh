#!/bin/sh
# Render every diagrams/*.mmd to PNG with mermaid-cli, then rebuild the .docx files with embedded images.
# Run from this folder:  sh render_diagrams.sh
set -e
cd "$(dirname "$0")"
python3 build_docs.py   # refresh .mmd sources
for f in diagrams/*.mmd; do
  npx -y @mermaid-js/mermaid-cli@11 -i "$f" -o "${f%.mmd}.png" -s 2 -b white
done
python3 build_docs.py   # rebuild .docx with PNGs embedded
