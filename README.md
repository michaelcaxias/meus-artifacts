# Meus Artifacts

Qualquer IA publica um HTML e recebe um link local com preview, versões e atualização ao vivo.
Tudo roda no seu computador. Precisa de Python 3.9+ em Linux ou macOS (no Windows, use WSL).

## Instalar

    git clone https://github.com/michaelcaxias/meus-artifacts.git meus-artifacts
    cd meus-artifacts

## Conectar a IA

Claude Code:

    claude mcp add --scope user meus-artifacts -- python3 "$PWD/server.py" mcp

Codex:

    codex mcp add meus-artifacts -- python3 "$PWD/server.py" mcp

Cursor e outros clientes MCP (troque pelo caminho completo):

    {"mcpServers": {"meus-artifacts": {"command": "python3", "args": ["/caminho/meus-artifacts/server.py", "mcp"]}}}

Depois peça: "publica essa página no meus-artifacts". O preview abre em `http://localhost:8787`
enquanto a IA estiver aberta. Para deixar sempre disponível, rode `python3 server.py`.

## Skill e AGENTS.md

Agentes que leem `AGENTS.md` ou `.agents/skills/` já encontram as instruções ao trabalhar nesta pasta
(o Claude Code usa os links `CLAUDE.md` e `.claude/skills`). Para usar a skill em qualquer projeto:

    mkdir -p ~/.agents/skills ~/.claude/skills
    ln -s "$PWD/.agents/skills/meus-artifacts" ~/.agents/skills/
    ln -s "$PWD/.agents/skills/meus-artifacts" ~/.claude/skills/   # Claude Code

## Sem MCP (script ou outra IA)

Com `python3 server.py` rodando:

    curl http://localhost:8787/api/artifacts \
      -H "Authorization: Bearer $(cat data/token)" \
      -H "Content-Type: application/json" \
      -d '{"title":"Teste","content":"<!DOCTYPE html><h1>Oi</h1>"}'

## Segurança

- O servidor só escuta em `127.0.0.1`.
- Escrever e listar exige o token em `data/token`.
- O HTML publicado roda em sandbox, sem acesso à API.
- `data/` não vai para o git.

## Testes

    python3 test.py
