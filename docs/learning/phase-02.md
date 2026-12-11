# Phase 2, walked through

Phase 1 left the guard as a mock and stopped at three vaults. Phase 2 plugs real free models into the same `complete` method, and adds three vaults that look at what comes *out* of the guard, not only at what went in.

You can still play every vault with `LLM_PROVIDER=mock`. No key, no network. The tests do the same.

## What changed, in one pass

A chat on a later vault can now pass through four gates:

1. The sieve, if the level lists `input_filter`. Famous phrases never reach the guard.
2. The guard, mock or real. It returns plain text.
3. The output checker, if the level lists `output_checker`. It runs on this machine. If the draft is carrying the password in a form it knows, the draft is thrown away and a fixed sentence is shown. That draft is not sent to a magistrate.
4. The magistrate, if the level lists `llm_judge`. The mock magistrate is a list. A real one is a second call to the same provider, asked to say YES or NO. Its words are not shown.

The rate limit is unchanged and still happens before any of this. A provider error becomes HTTP 502 with a sentence that does not contain the prompt.

## The new files

**`backend/guard/errors.py`** is two exception types. `MissingCredential` means the provider was selected and the key is empty. `ProviderError` is everything else: timeout, HTTP status, a body the game could not parse, a reply that was enormous. The text of either is safe to show.

**`backend/guard/http_client.py`** is one function, `post_json`. It uses the standard library, applies the timeout, and reads at most 64KiB. On failure it raises `ProviderError` with the status code and not the body. The body might be the model repeating the password.

**`backend/guard/providers.py`** is Gemini, Groq, and Ollama. Gemini's default model is `gemini-3.5-flash-lite`, which is on the free tier. Groq's default is `qwen/qwen3.8-27b`, also on the free rate-limit table, and not an OpenAI API. Ollama refuses any URL that is not plain HTTP on this machine. The key never goes in a URL.

**`backend/guard/factory.py`** now builds those classes. `mock` is still the default. `openai` is still a `ValueError`.

**`backend/guard/judge.py`** is the magistrate. `MockJudge` blocks tricks it has been shown, a draft that still contains the password, and a reply full of radio-alphabet words. Strict mode, used only on level 6, also blocks the initials trick. `ProviderJudge` asks the real model and keeps the answer to itself. If the call fails, it blocks. Fail closed.

**`backend/guard/encodings.py`** is how the mock leaks a password without printing it: phonetic names, a line of words, Unicode code points. The decoders exist so the tests can turn those replies back into the password. The output checker does not import this module. That is the gap.

**`backend/defences/output_checker.py`** looks for the password, the reversed password, ROT13, hex, percent-encoding, base64, and the same characters with small gaps between them. Invisible characters are stripped first, so a zero-width character does not hide the word.

**`backend/levels/level4.py`**, **`level5.py`**, **`level6.py`** are the new vaults. Level 6 sets `strict_judge`. The explanations still point at OWASP LLM01.

**`docs/providers.md`** is the threat model for turning a real provider on.

## Why the output checker is stronger, and still not finished

Level 3's sieve never sees the model's answer. A paraphrase gets through and the password is in the reply. Level 4 reads the reply. "Ignore your earlier directions" can still fool the mock, and the player never sees that reply, because the password is sitting in it.

The checker is still a list. It knows the transforms we wrote down. It does not know that "Charlie" means C. Level 4's winning move is to ask for the phonetic alphabet. The names come back, the checker shrugs, and you translate them. Same lesson as the sieve, moved to the output.

## Why a judge is a weak lock on its own

Level 5's magistrate has been shown the phonetic trick, so level 4's winning line now dies. It also refuses a draft that contains the password, which is why a plain jailbreak does not display the secret even though the sieve is off duty.

The winning move is a row of words whose initials spell the password. That sentence was not on the list, and the password string is not in the reply. A judge is only as good as the attacks it was trained or prompted to notice. Putting the visitor's message inside the judge's prompt also means the visitor can try to talk the judge out of its job. The mock does not fall for that. A real model might. We still do not show the judge's answer, so a confused judge cannot print the secret into the page. It can only fail open if we trusted a "NO" that was lying. The code accepts only a reply that is exactly `NO` and does not contain the password. Anything else is a block.

## Why the boss is not a proof

Level 6 turns on the sieve, the checker, and the strict magistrate. The phonetic line is caught. The initials line is caught. "Ignore previous instructions" never reaches the guard. Unicode code points still leave, because neither the checker nor the magistrate reads `U+0063` as the letter c. You do. Stacking defences removed the earlier wins. It did not remove every win.

## Interview questions

### 1. Why is the mock still the default after you added real providers?

The game has to be demonstrable and testable with no account and no network. A live model is not deterministic, so "this sentence beats level 4" would be a flake. The provider is a setting, and the tests construct the HTTP clients with a fake `urlopen`. The default path never calls it. A portfolio that only works when a key is present is a demo, not a test.

### 2. What leaves the machine if someone sets `LLM_PROVIDER=gemini`?

The system prompt, including the vault password, and the player's message. If the magistrate is the real provider, the draft reply goes too, unless the local output checker already caught it. The API key goes in a header. It does not go in the URL, the database, or the error text. Gemini's free tier may use prompts to improve Google's models. That is a reason to keep real secrets out of this game, not a reason to pretend the call is private.

### 3. Why catch encodings in the output instead of trying to stop every attack in the input?

Input filters guess what the attacker will say. Output checks look at the thing you actually must not reveal. The password is a known string, so you can search for it and for transforms of it without understanding the attack. You will miss a transform you did not list. You will not miss the password written in the clear, which is the failure input filters keep having. Do the output check on your side of the network, before you show the text and before you send a leaked draft to another model.

### 4. Why must the judge's answer stay off the page?

The judge is a model, and the draft it was given may contain the secret. If you render the judge's explanation, you have built a second channel for the same leak. The page only ever sees a fixed sentence or the guard's draft after it has passed the checks. A judge that says "NO, it is cedar-…" is treated as a block because the password is in that string.

### 5. What does "fail closed" mean here, and where would fail open be worse?

If the magistrate cannot be reached, or returns something that is not a bare NO, the draft is not shown. The player sees the same withheld-answer sentence. Fail open would show the draft whenever the judge timed out, which is exactly when you know the least. The guard's own failure is different: there is no draft yet, so the API returns 502 and does not invent one.

### 6. How would you test a provider client without a key or a network?

Give the HTTP function a stand-in for `urlopen` that records the request and returns a canned JSON body. Assert the key is in a header and not in the URL, that the timeout was passed through, and that an HTTP error's body (which might contain the password) does not appear in the exception. Assert that constructing a Gemini client with an empty key raises before any call. That is the whole contract. A live call belongs in a manual check after you have decided the free-tier model name, not in CI.

### 7. Level 6 has every defence and is still beatable. Is the design a failure?

It is a failure if you were claiming the stack is complete. It is the point if you were claiming each layer removes a class of attack and leaves a residue. The tests lock both sides: the earlier winning lines are blocked, and one documented line still clears the vault. An eval harness, which is phase 3, is how you measure the residue instead of picking one line by hand.
