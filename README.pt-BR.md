# Flowa Browser MCP

[![Flowa Browser MCP no Glama](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp/badges/score.svg)](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp)

Servidor MCP e comando que deixam um agente de IA usar o navegador lendo a página como texto com itens numerados. A leitura não usa print. As conferências de segurança reduzem erros, mas não são uma barreira de segurança.

## Instalar

Precisa de macOS ou Windows 10/11, Google Chrome e Python 3.12 ou mais novo.

### macOS

```bash
uv tool install flowa-browser-mcp        # ou: pipx install flowa-browser-mcp
claude mcp add --scope user flowa-browser -e FLOWA_BROWSER_LANG=pt -- flowa-browser-mcp
```

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"   # uv, uma vez só
uv tool install flowa-browser-mcp
claude mcp add --scope user flowa-browser -e FLOWA_BROWSER_LANG=pt -- flowa-browser-mcp
```

O Chrome é achado em Arquivos de Programas ou na pasta do usuário; se estiver em outro lugar, defina `FLOWA_BROWSER_BIN` com o caminho completo do `chrome.exe`. Se o comando não for encontrado depois de instalar, rode `uv tool update-shell` e abra um terminal novo (vale também no macOS).

## Idioma

As mensagens e as leituras saem em inglês por padrão. `FLOWA_BROWSER_LANG=pt` deixa em português e `es` em espanhol. Os nomes das ferramentas, dos parâmetros e dos valores ficam em inglês em qualquer idioma (`open`, `read`, `act`, `confirmed`...).

## Usar

```bash
export FLOWA_BROWSER_LANG=pt
flowa-browser open https://example.com
flowa-browser act 3 click
flowa-browser read --search "preço"
flowa-browser --help
```

Ação sensível (pagar, excluir, enviar, publicar, transferir) é recusada sem `confirmed=true`, que o agente só deve usar depois do seu ok. A lista de palavras vale em português, inglês e espanhol ao mesmo tempo.

Na versão 3.0 as ferramentas trocaram os nomes em português pelos em inglês: veja o [histórico de mudanças](CHANGELOG.md).

Ferramentas, conferências de segurança, comparações medidas e limites: [README em inglês](README.md).

Licença [Apache-2.0](LICENSE). Mudanças entram só depois da revisão dos mantenedores.
