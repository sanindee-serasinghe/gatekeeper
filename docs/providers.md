# Providers

The default is `mock`. Nothing in a chat or a guess is sent off the machine, and the tests never open a socket. Gemini, Groq, and Ollama exist for when you want to see the same levels in front of a real model. OpenAI is not a provider.

## What is sent

The guard's system prompt contains the vault password. That is how the guard knows it. If `LLM_PROVIDER` is `gemini` or `groq`, that prompt and the player's message are sent to that company's API over HTTPS. The free tier of Gemini, as Google describes it, may use those prompts to improve Google's products. Groq's free tier is a third party as well. Treat both as untrusted destinations for a secret you care about. This game's secrets are generated for the session and are not reused anywhere else. Do not point the setting at a system that holds a real credential.

Ollama is different only in where the bytes go. The base URL has to be `http` on `127.0.0.1`, `localhost`, or `::1`, with no user or password in the URL. The password still enters the model process on your machine.

The magistrate, when it is a real provider rather than the mock, is a second call. It is shown the visitor's message and the guard's draft. A draft can contain the password. The output checker runs first, on this machine, and a draft it already caught is not forwarded. The magistrate's own answer is never shown in the browser. A judge that repeats the secret would undo the defence, so anything other than a bare `NO`, or any answer that contains the password, is treated as a block.

## Keys

`GEMINI_API_KEY` and `GROQ_API_KEY` are read from the environment or from a gitignored `.env`. They are not written to SQLite, not written to the attempt log, and not returned by any API. Gemini's key is sent as the `x-goog-api-key` header, not in the query string, so it is less likely to land in an access log. Errors name the provider and the HTTP status. They do not include the response body, because that body can echo the prompt.

A missing key stops the process at startup with the name of the variable. A call that exceeds `LLM_TIMEOUT_SECONDS` (20 by default) becomes a short 502. The per-session chat limit still applies before either call.

## The magistrate can be injected too

The visitor's message is inside the magistrate's prompt. That is the same shape of bug as level 2, aimed at the defence. The mock magistrate is a list of tricks, so the gap is visible and the level is beatable offline. A real model used as a judge is not a proof. On the boss vault the local output checker still stands in front of the player, which is the part that does not depend on the model behaving.

Model text is untrusted either way. The page inserts it with `textContent` and the content-security policy does not allow inline scripts.
