# Flowa Browser MCP

Servidor MCP e comando que deixam um agente de IA usar o navegador lendo a página como texto com itens numerados. Sem print, com conferências de segurança que reduzem erros, mas não são uma barreira de segurança.

## Instalar

Precisa de macOS (único sistema testado), Google Chrome e Python 3.12 ou mais novo.

```bash
uv tool install git+https://github.com/flowa-labs/flowa-browser-mcp
claude mcp add --scope user flowa-browser -- flowa-browser-mcp
```

## Usar

```bash
flowa-browser abrir https://exemplo.com
flowa-browser agir 3 clicar
flowa-browser ler --busca "preço"
flowa-browser --help
```

Ferramentas, travas, comparações medidas e limites: [README em inglês](README.md).

Licença [Apache-2.0](LICENSE). Mudanças entram só depois da revisão dos mantenedores.
