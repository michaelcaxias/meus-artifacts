# Meus Artifacts

Servidor local que publica HTML gerado por IAs e mostra o preview em `http://localhost:8787`.

## Publicar páginas

Siga a skill em [`.agents/skills/meus-artifacts/SKILL.md`](.agents/skills/meus-artifacts/SKILL.md).

## Mexer no código

- `server.py`: tudo (web, API REST e MCP). Só biblioteca padrão do Python.
- Rode `python3 test.py` antes de dar uma mudança por pronta.
- Mantenha o servidor em `127.0.0.1` e o iframe sem `allow-same-origin`.
- Nunca versione `data/` (contém o token).
- Textos para o usuário em português do Brasil.
