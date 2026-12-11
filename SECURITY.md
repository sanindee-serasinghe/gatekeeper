# Security policy

Gatekeeper is a learning game. The player is supposed to attack the **guard**. The software around the guard — sessions, the password store, and the browser — should still hold.

## Reporting a problem

If you find a flaw in the game's own security (the password leaking in metadata, cross-site scripting, a broken session, secrets written to logs), please report it privately through [GitHub security advisories](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) for this repository.

Describe how to reproduce it. Do not include real credentials, API keys, or a live attack against anyone else's system. This project has no bug bounty.

## Using the game

Run it on your own machine, against your own process. The techniques in the levels are for understanding defences you would build into an application you own. Do not point them at systems you do not have permission to test.

## Scope of phase 1

In scope:

- Passwords appearing anywhere other than the guard's own chat reply (and the server-side database file on your machine).
- The browser rendering guard text as HTML.
- Session cookies that JavaScript can read, or session ids chosen by the client.
- Chat text or passwords written to the attempt log.

Out of scope for this phase:

- Beating the guard. That is the game.
- Hosted model providers. They are not wired up yet.
- Attacks on a public deployment. Phase 1 is a local app.

The input filter on level 3 is a level mechanic, not the security boundary of this application.
