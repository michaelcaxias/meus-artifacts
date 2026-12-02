#!/usr/bin/env python3
"""Publica um arquivo HTML sem precisar de MCP."""
import argparse, sys, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]  # resolve() segue o link se a skill for global
sys.path.insert(0, str(REPO))
import server

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("file", type=Path)
p.add_argument("--title")
p.add_argument("--slug")
p.add_argument("--base-version", type=int)
a = p.parse_args()
try:
    m = server.publish(a.file.read_text(), a.title, a.slug, a.base_version)
except (server.Erro, OSError, UnicodeError) as e:
    sys.exit(f"erro: {e}")
print(f"slug: {m['slug']}\nversion: {m['version']}\nurl: {m['url']}")
try:
    urllib.request.urlopen(f"{server.BASE_URL}/meta/{m['slug']}", timeout=2)
except OSError:
    print(f'preview desligado; inicie com: python3 "{REPO / "server.py"}"')
