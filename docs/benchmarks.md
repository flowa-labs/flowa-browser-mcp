# Benchmarks

Measured on a MacBook with Apple M1 and 8 GB of RAM, macOS, Google Chrome 158, with the code as it was before the project was renamed. Tokens are estimated as characters / 3.5. Task scripts were written by us, so these numbers measure the cost of each tool's shortest path, not how often a model gets it wrong. In the 2026-11-26 runs every tool drove the same headless Chrome over CDP; Playwright MCP ran as @playwright/mcp@latest and its exact version was not recorded. The scripts are not yet included in this repository.

## Five tasks, 2026-11-26 (headless, local pages)

| Tool | Passed | Calls | Tokens | Time |
|---|---|---|---|---|
| Flowa Browser (MCP) | 5/5 | 22 | 6,637 | 4.0 to 9.0 s |
| agent-browser 0.45.0 | 5/5 | 27 | 8,810 | 1.1 to 1.3 s |
| Chrome DevTools MCP 1.14.0 | 5/5 | 28 | 15,760 | 3.7 to 7.3 s |
| Playwright MCP | 5/5 | 38 | 21,702 | 4.9 to 5.5 s |

Full form task alone: Flowa Browser 2 calls and 261 tokens; agent-browser 8 and 332; Chrome DevTools MCP 8 and 1,456; Playwright MCP 11 and 1,623.

Times varied a lot with machine load. agent-browser was consistently the fastest.

## A model choosing the steps, 2026-11-26

Claude Haiku, 3 tasks, 2 runs each. **Small sample.** A task counts as completed when the model's final answer contains text that only appears after the action; page state was not checked independently.

| Tool | Completed | Turns (avg) | Time (avg) |
|---|---|---|---|
| Flowa Browser | 5/6 | 13.3 | 35 s |
| Playwright MCP | 5/6 | 12.8 | 40 s |
| Chrome DevTools MCP | 3/6 | 24.3 | 73 s |

## Obscura 0.2.7, 2026-11-29

1 warm-up and 7 measured rounds, run twice, machine under heavy load.

| | Flowa Browser | Obscura |
|---|---|---|
| Passed | 35/35 | 28/35 (all 7 cross-origin iframe runs failed) |
| Tokens per round | 7,465 | 12,957 |
| Time per round | 7.6 to 11.0 s | 0.9 to 1.2 s |
| Memory (macOS footprint, measured separately with 3 pages open) | about 300 to 340 MB with the browser (Chrome 283 MB measured, our Python part estimated; before the renderer limit now in the code) | about 24 MB |

On small pages Obscura returned less text; on the long list it returned about twice as much.

In single probes with this version, Obscura clicked a button covered by a banner and executed a "Pagar agora" ("Pay now") button with no confirmation; Flowa Browser refused both.
