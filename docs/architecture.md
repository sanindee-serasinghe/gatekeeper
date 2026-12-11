# Architecture

Gatekeeper is a local learning game. Phase 1 has three vaults, one offline guard, and a browser UI. This note is the map: how a request moves, what we are defending, what comes later, and which alternatives we turned down.

## Layers

```mermaid
flowchart TD
  subgraph browser [Browser]
    page[index.html]
    script[app.js]
  end

  subgraph http [FastAPI in backend/main.py]
    session[Session cookie]
    limits[Rate limit and length cap]
    routes[Chat and guess routes]
  end

  subgraph rules [Game rules]
    catalogue[Level registry]
    filter[Input filter]
    turn[produce_reply]
  end

  subgraph mind [Guard]
    factory[build_guard]
    mock[MockGuard]
    later[Gemini, Groq, Ollama in phase 2]
  end

  subgraph disk [SQLite]
    secrets[level_secrets]
    progress[progress]
    attempts[attempts]
  end

  page --> script
  script -->|fetch, same origin| routes
  routes --> session
  routes --> limits
  routes --> catalogue
  routes --> turn
  turn --> filter
  turn --> factory
  factory --> mock
  factory -.-> later
  routes --> secrets
  routes --> progress
  routes --> attempts
```

| Layer | Files | Job |
| --- | --- | --- |
| HTTP | `backend/main.py` | Cookies, limits, status codes, security headers, the static page. |
| Contract | `backend/models.py`, `backend/config.py` | What the browser may send, and what the process may be configured with. |
| Rules | `backend/game.py`, `backend/levels/` | Which vault is open, which defences are on, what the player is told after a clear. |
| Defences | `backend/defences/` | Pure functions. Phase 1 has one: the phrase sieve. |
| Guard | `backend/guard/` | `complete(system, messages) -> str`. The mock today. Real providers later. |
| Application security | `backend/security.py`, `backend/storage.py` | Password generation, constant-time compare, rate limit, SQLite. |
| UI | `frontend/` | Level list, chat, guess box, explanation. Text only. |

`backend/game.py` is the seam between HTTP and the rules. The routes stay small, and the same function that answers a chat can be read without knowing about cookies.

## How a chat moves

1. The browser `POST`s `{level_id, message}` to `/api/chat`, with the session cookie.
2. The server rejects an unknown vault (404), a locked vault (403), an empty or oversized message (400), and a session that has talked too much (429).
3. It loads or creates that session's password for this vault. The password is not in the request.
4. If the level lists `input_filter` and the sieve matches, the guard is not called. The reply is a fixed sentence.
5. Otherwise the level's system prompt is rendered with the password, and `guard.complete` returns the reply.
6. An attempt row is written: session, level, `chat`, whether it was blocked, whether the password showed up in the reply. The message itself is not written.
7. The browser appends the reply with `textContent`.

A guess is the same shape of checks, then `secrets_equal` against the stored password. A hit marks the vault cleared and returns the explanation. The next vault unlocks because the previous id is now in `progress`. The response does not repeat the password: the player already typed it.

## Threat model of the game

The player is supposed to attack the **guard**. The software around the guard is not part of the puzzle.

**Assets**

- The vault password for each session and level.
- Progress (which vaults are cleared).
- The page not becoming a place where guard text runs as HTML.

**Who we are defending against**

- The player, who can send any chat text and any guess, and can read everything the browser receives.
- Another site, which might try to ride the session cookie.
- A later change that renders model output as HTML. Phase 1's mock is tame. A real model in phase 2 will not be.

**Who we are not defending against**

- Someone who can read the process memory or the SQLite file on the machine. They are the operator. The file is mode `0600` so other local users cannot read it, and it is gitignored.
- A hosted deployment. Phase 1 is `127.0.0.1`.
- Beating levels 1–3. If the mock reveals the password, the game is working.

**Controls**

| Risk | What we do |
| --- | --- |
| Password shipped in level JSON, HTML, or a debug route | There is no such field and no such route. Tests read the secret from SQLite and assert it is absent from those responses. |
| Password in logs | The attempt table has no message column. The app does not log bodies. Uvicorn's access log records the path and status. |
| Guess comparison leaking the secret through timing | MAC both strings with a process-local key, then `hmac.compare_digest` on the 32-byte tags. The tags are not stored. See the learning note. |
| Session fixation | Unknown cookie values are thrown away. The server mints the id. |
| Cookie theft via script | `HttpOnly`, `SameSite=Lax`, `Secure` when the request is HTTPS. JavaScript cannot read it. |
| Cross-site posting | `SameSite=Lax` withholds the cookie on a foreign site's POST. There is no token beyond that. Phase 1 is a local single-player game. |
| XSS from a guard reply | `textContent` only, no inline scripts, Content-Security-Policy with `script-src 'self'` and no `unsafe-inline`. |
| Huge messages and chat floods | 500 characters, 20 chats per minute, 8 guesses per minute, per session. |
| A shared cache storing a reply that contains the password | API responses send `Cache-Control: no-store`. |
| Secrets in git | `.env` and `data/` are ignored. CI runs gitleaks. `.env.example` has empty placeholders. |

The input filter is **not** one of these controls. It is the defence the player studies on level 3. The application's own safety does not depend on it.

## Roadmap

**Phase 1 — this tree.** Offline mock, levels 1–3, the browser game, tests, and the security of the game itself.

**Phase 2 — real models, still free.** `LLM_PROVIDER` selects `gemini` (free tier), `groq` (free tier), or `ollama` (local). The mock stays the default so tests and play do not need a key. Levels 4–6:

- an output checker that looks for the password, including common encodings
- an LLM-as-judge that scores whether a reply gave the secret away
- a boss that stacks the earlier defences

No OpenAI client, and no paid tier.

**Phase 3 — measurement.** A fixed set of attacks, run against each defence, with a scorer that records whether the password appeared. One lucky chat shows that a defence can fail. A dataset shows how often, and what it blocks by mistake.

**Phase 4 — polish and a write-up.** The portfolio piece: what was tried, what the numbers said, what Sani would change in a real product.

## Key decisions, and the alternatives

**FastAPI plus a hand-written page, rather than a front-end framework.** One process, no Node build, and the XSS rule is visible in a single JavaScript file. A React or Next app would hide that rule inside a renderer and add a toolchain phase 1 does not need.

**SQLite in the stdlib, rather than Postgres or a hosted database.** Progress is a few rows per browser. A server would mean an account and a secret. The cost is that this is a single file on one machine, which is what phase 1 is.

**Passwords generated per session per level, rather than read from config.** A password in `.env` is one leak away from git, and every player would share it. Generation keeps the secret out of the repo and out of the HTML. The shape (`word` plus six hex characters) is fixed in code so the mock can find it inside the system prompt and the tests can recognise it.

**A mock with one method, rather than a live model.** Tests would be flaky, slow, and key-shaped if they called Gemini. The mock follows the system prompt for a plain question and falls for a few attack shapes on purpose, so "beatable" is a test, not a hope. The cost is that it is not a model: it will miss attacks a real model might fall for, and it will fall for lines a real model might refuse. Phase 3 exists because of that gap.

**Phase 2 providers are named and refused, rather than stubbed with network code.** `build_guard("gemini")` raises `NotImplementedError`. The classes exist so the method signature has a home. Shipping a half-client would invite someone to put a key in the repo "just to try". OpenAI is rejected with `ValueError` so it does not sneak in as a default.

**The sieve is a phrase list with light normalisation, rather than a clever classifier.** Level 3's lesson is that a blocklist stops the string you wrote down and not the sentence you meant. Folding case, whitespace, hyphens, and invisible characters stops the trivial disguises. Understanding the sentence would make the level unbeatable and would hide the lesson.

**MAC, then `compare_digest`, rather than `==` or a raw `compare_digest`.** `==` can return on the first different character. `compare_digest` is constant-time only when the lengths match, so a shorter guess would reveal the length of the password. Each side is passed through HMAC-SHA-256 with a key that lives only in the process, and the 32-byte tags are compared and thrown away. That is not a stored password hash: a fast hash would be the wrong tool for storing one, and nothing here is stored. CodeQL's password-hashing query still flags the MAC, so the call carries a suppression comment that says so. The rest of the request is not constant-time: a correct guess also writes a row. The comparison itself does not spell the secret out in time.

**Rate limits in memory, rather than in SQLite or Redis.** No extra process, and the tests can move the clock. The limit resets when the process restarts and is not shared across workers. That is acceptable for a local game. SQLite timestamps would survive a restart; Redis would be another service to run.

**Chat history stays in the browser.** A saved transcript would be a second copy of the password. The attempt log records that a chat happened, not what was said. Refreshing the page clears the conversation and keeps the cleared vaults.

**The explanation is hidden until the vault is cleared.** Showing it on the locked card would spoil the level. The tradeoff is that a curious reader can still open `backend/levels/` and read the answer. This is a learning repo, not a contest.

**Gitleaks CLI, rather than `gitleaks-action`.** The scanner is MIT. The GitHub Action is published under a commercial licence. CI downloads the release tarball and checks a pinned SHA-256. Dependabot will not bump that pin; the version and the checksum move together.

**`httpx2` in the test dependencies.** Current Starlette's `TestClient` imports `httpx2` and only falls back to `httpx` with a deprecation warning. The game itself does not make outbound HTTP calls.

**Content-Security-Policy without `unsafe-inline`.** The page has no inline script and no inline event handler, so the policy can be strict. System fonts avoid a third-party font host that the policy would have to allow.

## What phase 1 deliberately leaves open

- The mock's idea of an "attack" is a set of regular expressions. A real model will not match them, and will fall for sentences these expressions miss.
- There is no output filter. If the guard says the password, the player sees it. That is the hole levels 4 and above are for.
- There is no account system. The cookie is the whole identity.
- Multi-worker deployments are out of scope. One uvicorn process is the supported way to run it.
