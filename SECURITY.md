# Security policy

## Reporting

Please report vulnerabilities privately through GitHub: **Security** tab, **Report a vulnerability**. Do not open a public issue.

## Threat model

Flowa Browser lets an AI agent control a web browser, possibly with logged-in accounts. Web pages are untrusted and may try to instruct the agent. The tool wraps page text as data, refuses changed or covered items, and requires confirmation for actions it recognises as sensitive. Recognition is based on names and attributes and can be bypassed by pages that disguise their controls. It is not a sandbox: any local process, from any user account, can connect to the dedicated browser's debugging port and control it, including logged-in sessions. Confirmation is a flag set by the agent; it prevents accidental actions, not a prompt-injected agent. The covered-item check runs inside the page and a hostile page can defeat it. Script mode runs arbitrary Python.

## Scope

In scope: bypass of the safety checks, file upload and screenshot paths, password leakage through network, console or page output, command or script injection, access to the daemon by other users.
Out of scope: behaviour of third-party sites, of Google Chrome, or of the browser-harness engine itself.

## Supported versions

The latest release.
