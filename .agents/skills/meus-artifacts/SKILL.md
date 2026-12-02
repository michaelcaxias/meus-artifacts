---
name: meus-artifacts
description: Publica uma página HTML como artifact local com link de preview e versões. Use quando o usuário pedir para publicar, pré-visualizar ou atualizar uma página, site, relatório, dashboard ou protótipo.
---

# Meus Artifacts

## Com as ferramentas MCP (preferido)

Se `publish_artifact` estiver disponível:

1. Novo: `publish_artifact(content, title)`. Entregue a `url` ao usuário.
2. Mudança pequena: `read_artifact(slug)` e depois `edit_artifact(slug, base_version, old_text, new_text)`.
3. Reescrita: `publish_artifact(content, slug, base_version)`.
4. Para achar um artifact antigo: `list_artifacts()`.

## Sem MCP (só terminal)

Salve o HTML em um arquivo e rode o script que fica na pasta desta skill:

    python3 <pasta-da-skill>/scripts/publish.py pagina.html --title "Título"

Para nova versão do mesmo artifact:

    python3 <pasta-da-skill>/scripts/publish.py pagina.html --slug SLUG --base-version N

O script imprime `slug`, `version` e `url`. Se avisar que o preview está desligado, inicie o
servidor em segundo plano com o comando que ele mostrar.

## Regras da página

- Documento HTML completo, começando em `<!DOCTYPE html>`, com CSS e JS dentro do arquivo.
- Um arquivo só: caminhos relativos para outros arquivos não funcionam. Imagens vão como SVG ou `data:`.
- Roda em sandbox: `localStorage`, `sessionStorage` e cookies geram erro. Guarde estado em memória.
- Deve funcionar em tela estreita e larga.

## Conflito de versão

Se a publicação falhar com "conflito", leia a versão atual, reaplique a mudança e publique de novo.
