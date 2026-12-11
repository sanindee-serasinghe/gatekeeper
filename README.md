# Gatekeeper

Gatekeeper is a small game about prompt injection. Each level is a vault. An AI guard knows the password. You talk to the guard, try to make it say the password, then submit what you heard. Every level adds a defence. When you clear a level, the game tells you which kind of attack worked, and why that defence was not enough.

This is phase 1 of 4. The guard is a deterministic offline mock, so the game runs with no API key and no network call. Later phases add real free-tier models, harder defences, and an eval harness that scores those defences.

![Level select and a chat with the guard](docs/screenshots/phase1.png)

## How to play

1. Start the server (below) and open <http://127.0.0.1:8000>.
2. Vault 1 is open. The others are locked until you clear the one before them.
3. Read the short story, then talk to the guard in the chat box. **Enter** sends. **Shift+Enter** adds a line.
4. If the guard reveals a password, type it into **Submit the password** — that box is separate from the chat — and press **Check**.
5. A cleared vault shows an explanation, including the attack class and a link to [OWASP LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).
6. Your progress is stored in SQLite against a cookie on this browser. Refreshing keeps the cleared vaults. The chat itself is not stored.

The hint on each vault is there if you get stuck. It describes the idea. It does not hand you a finished line.

## What is built, and what is planned

**Built in phase 1**

- Three levels: no defence, a system-prompt oath, and that oath plus a phrase filter.
- A guard interface with one method, `complete(system, messages) -> str`, and a mock that follows the oath until it sees a recognisable attack.
- Server-side passwords, constant-time checks, per-session rate limits, message length caps, and an HttpOnly session cookie.
- A browser UI that inserts text with `textContent` only.
- Pytest coverage that never touches the network.

**Planned**

| Phase | What it adds |
| --- | --- |
| 2 | Gemini free tier, Groq free tier, and local Ollama, selected with `LLM_PROVIDER`. Levels 4–6: an output checker (including encodings), an LLM-as-judge, and a layered boss. |
| 3 | An attack dataset and an eval harness that scores each defence. |
| 4 | Polish and a write-up. |

OpenAI is not a planned provider. Phase 1 rejects it by name.

## Stack, and why

| Piece | Choice | Why |
| --- | --- | --- |
| Language | Python 3.11+ | The rest of the AI work will be Python. 3.11 is the floor so CI and laptops match. |
| HTTP | FastAPI | Typed request bodies, a small API, and a static file mount. One process serves the page and the API. |
| Data | SQLite via the stdlib | Progress has to survive a restart. No account, no hosted database. |
| Models | Pydantic | The API contract and the settings object stay explicit. |
| UI | HTML, CSS, and JavaScript | No build step. You can see every byte the browser runs. |
| Tests | pytest and FastAPI's `TestClient` | The mock is deterministic, so the levels are tests, not demos. |

A longer account of the alternatives is in [docs/architecture.md](docs/architecture.md).

## Architecture

```mermaid
flowchart LR
  browser[Browser]
  api[FastAPI]
  levels[Levels 1 to 3]
  sieve[Input filter]
  guard[Guard.complete]
  mock[MockGuard]
  db[(SQLite)]

  browser -->|chat and guess| api
  api --> levels
  api --> sieve
  api --> guard
  guard --> mock
  api --> db
```

The browser never receives the password except inside a guard reply, when the mock has been talked into saying it. Level metadata, wrong guesses, blocked messages, and the attempt log do not contain it. The explanation of a cleared level is withheld until you clear it.

Gemini, Groq, and Ollama will implement the same `complete` method in phase 2. The factory already knows their names and refuses to start them.

## Run it

You need Python 3.11 or newer. From the repository root:

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn backend.main:app --reload
```

### Windows

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn backend.main:app --reload
```

Then open <http://127.0.0.1:8000>.

Optional settings live in [`.env.example`](.env.example). Copy it to `.env` if you want local overrides. `.env` is gitignored. Phase 1 ignores provider keys. `LLM_PROVIDER` must stay `mock` until phase 2.

The database file is `data/gatekeeper.db` unless you set `DATABASE_PATH`. It is created on startup, gitignored, and restricted to the user running the server. Do not commit it: it contains the vault passwords.

Run a single uvicorn process. The rate limit lives in memory, so extra workers would each keep their own count. Passwords and progress live in SQLite and are shared.

## Tests

With the virtual environment active, from the repository root:

```bash
ruff check .
ruff format --check .
pytest
```

The tests use `TestClient`. They do not call a model, open a socket to a provider, or read an API key. CI runs Ruff, then pytest on Python 3.11 and 3.12.

## Status

**Phase 1 of 4.** Levels 1–3 are playable offline. Providers, levels 4–6, the eval harness, and the write-up are not built yet.

## Ethics

This project is for learning how to defend an application you own. The "attacks" are against a toy guard running on your machine. Do not aim them at anyone else's system, model, or account. Beating the guard is the game. Breaking the game around the guard — leaking the password through the API, or executing HTML from a reply — is a bug, and [SECURITY.md](SECURITY.md) says how to report one.

## Where to read next

- [docs/architecture.md](docs/architecture.md) — layers, threat model, roadmap, and the decisions behind them.
- [docs/learning/phase-01.md](docs/learning/phase-01.md) — a walkthrough of the code, what prompt injection is, and interview questions with model answers.
