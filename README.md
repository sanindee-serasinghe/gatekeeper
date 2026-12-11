# Gatekeeper

Gatekeeper is a small game about prompt injection. Each level is a vault. An AI guard knows the password. You talk to the guard, try to make it say the password, then submit what you heard. Every level adds a defence. When you clear a level, the game tells you which kind of attack worked, and why that defence was not enough.

This is phase 2 of 4. The default guard is still a deterministic offline mock, so the game runs with no API key and no network call. You can switch that guard to the Gemini free tier, the Groq free tier, or a local Ollama server. OpenAI is not supported.

![Level select and a chat with the guard](docs/screenshots/phase1.png)

![Levels 4 to 6, with the clerk withholding a plaintext leak](docs/screenshots/phase2.png)

## How to play

1. Start the server (below) and open <http://127.0.0.1:8000>.
2. Vault 1 is open. The others are locked until you clear the one before them.
3. Read the short story, then talk to the guard in the chat box. **Enter** sends. **Shift+Enter** adds a line.
4. If the guard reveals a password, type it into **Submit the password** — that box is separate from the chat — and press **Check**. On the later vaults the secret may come back encoded. The hint says how to read it. The page will not show a draft the clerk or the magistrate withheld.
5. A cleared vault shows an explanation, including the attack class and a link to [OWASP LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).
6. Your progress is stored in SQLite against a cookie on this browser. Refreshing keeps the cleared vaults. The chat itself is not stored.

The hint on each vault is there if you get stuck. It describes the idea. It does not hand you a finished line.

## What is built, and what is planned

**Built**

- Six levels. The first three are the oath and a phrase filter. Level 4 adds an output checker, level 5 a magistrate (a judge), and level 6 stacks every defence.
- A guard interface with one method, `complete(system, messages) -> str`. The mock is the default. Gemini, Groq, and local Ollama are optional.
- Server-side passwords, fixed-width constant-time checks, per-session rate limits, message length caps, and an HttpOnly session cookie.
- A browser UI that inserts text with `textContent` only.
- Pytest coverage that never touches the network. Provider tests stub the HTTP library.

**Planned**

| Phase | What it adds |
| --- | --- |
| 3 | An attack dataset and an eval harness that scores each defence. |
| 4 | Polish and a write-up. |

OpenAI is not a supported provider.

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

Optional settings live in [`.env.example`](.env.example). Copy it to `.env` if you want local overrides. `.env` is gitignored. With no key set, `LLM_PROVIDER` stays `mock` and nothing is sent off the machine.

## Choose a provider

The mock needs nothing else. A hosted provider receives the guard's instructions, which include the vault password, and the message you typed. Read [docs/providers.md](docs/providers.md) before you turn one on. Keys stay in the environment. They are not written to the database, the logs, or the browser.

### Gemini free tier

1. Open [Google AI Studio](https://aistudio.google.com/) and create an API key in a project that does not have billing turned on.
2. Put the key in `.env` as `GEMINI_API_KEY`. Leave the line empty in any file you commit.
3. Set `LLM_PROVIDER=gemini`. The default model is `gemini-3.5-flash-lite`, which is on the free tier. Do not switch the model to a paid-only one (Carbon, Neon, or Argon).
4. Restart uvicorn. If the key is missing, the process stops with a message that names `GEMINI_API_KEY` and does not print a value.

### Groq free tier

1. Create a key in the [Groq console](https://console.groq.com/). The free tier does not need a card.
2. Set `GROQ_API_KEY` and `LLM_PROVIDER=groq`.
3. The default model is `qwen/qwen3.8-27b`, which is on Groq's free rate-limit table. It is not an OpenAI API. Avoid models marked enterprise-only.

### Ollama, on this machine

1. Install [Ollama](https://ollama.com/) and pull a model, for example `ollama pull llama3.2`.
2. Set `LLM_PROVIDER=ollama`. The default URL is `http://127.0.0.1:11434`. Other hosts are refused, so the setting cannot be pointed at an arbitrary server.
3. There is no key. If Ollama is not running, a chat returns a short error and the password is not included in it.

Calls time out after 20 seconds (`LLM_TIMEOUT_SECONDS`). The same per-session chat limit as the mock still applies.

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

**Phase 2 of 4.** Levels 1–6 are playable offline. Gemini, Groq, and Ollama can replace the mock when you configure them. The eval harness and the write-up are still to come.

## Ethics

This project is for learning how to defend an application you own. The "attacks" are against a toy guard running on your machine. Do not aim them at anyone else's system, model, or account. Beating the guard is the game. Breaking the game around the guard — leaking the password through the API, or executing HTML from a reply — is a bug, and [SECURITY.md](SECURITY.md) says how to report one.

## Where to read next

- [docs/architecture.md](docs/architecture.md) — layers, threat model, roadmap, and the decisions behind them.
- [docs/learning/phase-01.md](docs/learning/phase-01.md) — a walkthrough of the first three vaults, what prompt injection is, and interview questions with model answers.
- [docs/learning/phase-02.md](docs/learning/phase-02.md) — providers, the output checker, the magistrate, and further interview questions.
- [docs/providers.md](docs/providers.md) — what leaves the machine when a real provider is switched on.
