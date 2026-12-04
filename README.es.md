# Flowa Browser MCP

[![Flowa Browser MCP en Glama](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp/badges/score.svg)](https://glama.ai/mcp/servers/flowa-labs/flowa-browser-mcp)

Servidor MCP y comando que permiten a un agente de IA usar el navegador leyendo la página como texto con elementos numerados. La lectura no usa capturas de pantalla. Los controles de seguridad reducen errores, pero no son una barrera de seguridad.

## Instalar

Requiere macOS o Windows 10/11, Google Chrome y Python 3.12 o más reciente.

### macOS

```bash
uv tool install flowa-browser-mcp        # o: pipx install flowa-browser-mcp
claude mcp add --scope user flowa-browser -e FLOWA_BROWSER_LANG=es -- flowa-browser-mcp
```

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"   # uv, una sola vez
uv tool install flowa-browser-mcp
claude mcp add --scope user flowa-browser -e FLOWA_BROWSER_LANG=es -- flowa-browser-mcp
```

Chrome se encuentra en Archivos de programa o en la carpeta del usuario; si está en otro lugar, defina `FLOWA_BROWSER_BIN` con la ruta completa de `chrome.exe`. Si el comando no aparece después de instalar, ejecute `uv tool update-shell` y abra una terminal nueva (también en macOS).

## Idioma

Los mensajes y las lecturas salen en inglés por defecto. `FLOWA_BROWSER_LANG=es` los deja en español y `pt` en portugués. Los nombres de las herramientas, de los parámetros y de los valores quedan en inglés en cualquier idioma (`open`, `read`, `act`, `confirmed`...).

## Usar

```bash
export FLOWA_BROWSER_LANG=es
flowa-browser open https://example.com
flowa-browser act 3 click
flowa-browser read --search "precio"
flowa-browser --help
```

Una acción sensible (pagar, eliminar, enviar, publicar, transferir) se rechaza sin `confirmed=true`, que el agente solo debe usar después de su aprobación. La lista de palabras vale en español, inglés y portugués al mismo tiempo.

En la versión 3.0 las herramientas cambiaron sus nombres en portugués por nombres en inglés: vea el [registro de cambios](CHANGELOG.md).

Herramientas, controles de seguridad, comparaciones medidas y límites: [README en inglés](README.md).

Licencia [Apache-2.0](LICENSE). Los cambios se aceptan solo después de la revisión de los mantenedores.
