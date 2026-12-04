# Flowa Browser MCP

[![Flowa Browser MCP no Glama](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp/badges/score.svg)](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp)

Servidor MCP e comando que deixam um agente de IA usar o navegador lendo a página como texto com itens numerados. A leitura não usa print. As conferências de segurança reduzem erros, mas não são uma barreira de segurança.

## Instalar

Precisa de macOS (único sistema testado), Google Chrome e Python 3.12 ou mais novo.

```bash
uv tool install flowa-browser-mcp        # ou: pipx install flowa-browser-mcp
claude mcp add --scope user flowa-browser -- flowa-browser-mcp
```

## Usar

```bash
flowa-browser abrir https://example.com
flowa-browser agir 3 clicar
flowa-browser ler --busca "preço"
flowa-browser --help
```

Ferramentas, conferências de segurança, comparações medidas e limites: [README em inglês](README.md).

Licença [Apache-2.0](LICENSE). Mudanças entram só depois da revisão dos mantenedores.
