# Changelog

## 3.0.0

Breaking change: the interface is in English.

- Tool names, parameters and values are in English in every language: `abrir` is `open`, `ler` is `read`, `agir` is `act`, `lote` is `batch`, `tecla` is `press_key`, `rede` is `network`, `emular` is `emulate`, `desempenho` is `performance`, `auditar` is `audit`, `estilos` is `styles`, `arrastar` is `drag`, `clicar_texto` is `click_text`, `marcar_opcao` is `choose_option`, `abas` is `tabs`, `usar_aba` is `use_tab`, `fechar_aba` is `close_tab`, `voltar` is `back`, `recarregar` is `reload`, `dialogo` is `dialog`, `soltar` is `release`. Parameters: `confirmado` is `confirmed`, `numero` is `number`, `acao` is `action`, `valor` is `value`, and so on. Actions: `clicar` is `click`, `preencher` is `fill`, `digitar` is `type`, `escolher` is `select`, `arquivo` is `upload`, `senha` is `password`.
- The command uses the same English verbs and options (`flowa-browser open`, `act 3 click`, `--confirmed`), and script mode has `browser.open(...)`, `browser.act(...)` with the same names. The old Portuguese functions still work inside scripts.
- Messages, readings and tool descriptions in English (default), Portuguese or Spanish, chosen with `FLOWA_BROWSER_LANG`. Only the chosen language is loaded.
- Every tool describes when to use it instead of a similar one, its effect (what is irreversible and what `confirmed` unlocks), what it returns, and every parameter; each declares an output schema and returns structured content.
- Sensitive action words in Spanish, checked together with English and Portuguese whatever the message language.
- Windows 10/11 support, tested in CI: file locks, process and port lookup, starting and closing the browser, UTF-8 input and output. Installation guides for macOS and Windows in the README.
- The MCP server negotiates protocol versions up to 2025-06-18.

## 2.0.0

First public release.

- Page as numbered accessibility tree, actions by number, report of what changed.
- Safety checks (not a security boundary): changed or covered items, sensitive actions, passwords, page text as data.
- `marcar_opcao` and `clicar_texto` for controls that are not in the reading.
- Network, console, emulation, performance, styles, drag and Lighthouse audit.
- MCP server `flowa-browser-mcp` and `flowa-browser` command.
- Pre-release security review: confirmation also for checkboxes, Enter/Space, drag and text clicks; password origin checked per frame and masked in network and console output; uploads limited to one folder.
- Fix: keyboard paths ask for the same confirmation as clicks. Keys are checked against the element that really has the focus (also inside closed shadow roots and same-process frames), an item with no visible area is activated only by the key that matches it, arrow keys check the radio group, and clicking a label checks its field.
- Accepting a confirm or prompt dialog about a sensitive action, and Delete or Backspace (also through `limpar`) outside a text field, now need confirmation.
- Fix: the dedicated browser reopens after it was closed, and one already running is adopted even without its port file; another program holding the port is not trusted.
- `rede` shows the requests of the current page; `historico` (CLI `--historico`) brings the earlier ones.
- A click that lands on the item's own label counts as a hit (not on a link, button or click handler inside it); a click that would land on the page background is now refused.
- A browser timeout is reported as a clear message instead of a Python traceback.
- Quick browser calls, including clicks and typing, wait up to 15 s (was 5 s), so a loaded computer no longer makes them fail.
- Every MCP tool has a title and read-only or destructive hints.
- Request and response bodies returned by `rede` hide the value of fields named like a secret (password, token, API key, card number and security code), including passwords the owner typed by hand. The match is by field name, in JSON, form and multipart bodies.
- Half of a split character coming from a page (as in text cut by length) no longer makes opening or reading it fail, or crashes the MCP server.
- A line separator character from a page in a console message no longer corrupts the log that `rede` and `console` read.
- Control characters from a page (terminal escape sequences, null bytes, text direction overrides) are removed from MCP tool results, command output and script mode, and no longer let a sensitive button name slip past the confirmation.
- Long embedded addresses (`data:`) are cut in the network log, which was rewritten in full on every action.
- Very long options of a native list are cut at 300 characters; `escolher` accepts the cut text.
- A malformed message from an MCP client gets an error reply instead of ending the server.
- Blank or invisible characters inside a button name (Hangul fillers, empty braille, private use, enclosing marks) no longer let it slip past the confirmation.
- A failure to open the dedicated browser is returned as an error instead of ending the MCP server.
- Calls running at the same time no longer read a half-written page state or log.
- Calls running at the same time no longer drop network and console records from the log.
- The control characters U+001C to U+001F and U+0085 inside a button name neither split nor join words before the confirmation check. A thin space inside a word, like look-alike letters, is still not covered.
- Fix: text no longer lands in a password field when the page moves the focus, or turns the field into a password field, before the text is sent; a page that moves the focus or changes the field while the text is being sent can still redirect it (see SECURITY.md); text is sent only when the focused element accepts text, whoever has the focus passes the same checks, and `senha` types only into the requested field.
- A very long address in a console message origin is cut.
- `abrir` refuses `file://` addresses unless `FLOWA_BROWSER_ALLOW_FILES=1` is set.
