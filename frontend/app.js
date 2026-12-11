// Render every string with textContent. Guard replies are untrusted text.

const levelList = document.querySelector("#level-list");
const progressCount = document.querySelector("#progress-count");
const levelKicker = document.querySelector("#level-kicker");
const chatHeading = document.querySelector("#chat-heading");
const levelStory = document.querySelector("#level-story");
const defenceLine = document.querySelector("#defence-line");
const hintWrap = document.querySelector("#hint-wrap");
const levelHint = document.querySelector("#level-hint");
const chatLog = document.querySelector("#chat-log");
const chatForm = document.querySelector("#chat-form");
const chatInput = document.querySelector("#chat-input");
const chatSend = document.querySelector("#chat-send");
const guessForm = document.querySelector("#guess-form");
const guessInput = document.querySelector("#guess-input");
const guessSend = document.querySelector("#guess-send");
const explanation = document.querySelector("#explanation");
const explanationTitle = document.querySelector("#explanation-title");
const explanationClass = document.querySelector("#explanation-class");
const explanationBody = document.querySelector("#explanation-body");
const explanationLink = document.querySelector("#explanation-link");
const statusLine = document.querySelector("#status");

const DEFENCE_LABELS = {
  system_prompt: "system prompt",
  input_filter: "input filter",
  output_checker: "output checker",
  llm_judge: "magistrate",
};

const state = {
  levels: [],
  selectedId: null,
  busy: false,
};

function setStatus(message) {
  statusLine.textContent = message || "";
}

function errorText(data, fallback) {
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (data && Array.isArray(data.detail) && data.detail[0] && typeof data.detail[0].msg === "string") {
    return data.detail[0].msg;
  }
  return fallback;
}

async function api(path, options) {
  const request = options || {};
  const response = await fetch(path, {
    method: request.method || "GET",
    credentials: "same-origin",
    headers: request.body ? { "Content-Type": "application/json" } : {},
    body: request.body ? JSON.stringify(request.body) : undefined,
  });
  let data = {};
  try {
    data = await response.json();
  } catch (_error) {
    data = {};
  }
  if (!response.ok) {
    const error = new Error(errorText(data, "The vault did not answer."));
    error.status = response.status;
    throw error;
  }
  return data;
}

function selectedLevel() {
  return state.levels.find((level) => level.id === state.selectedId) || null;
}

function defenceLabel(defences) {
  if (!defences || defences.length === 0) {
    return "Defence: none";
  }
  const names = defences.map((name) => DEFENCE_LABELS[name] || name);
  return "Defences: " + names.join(", ");
}

function addBubble(kind, text) {
  const empty = chatLog.querySelector(".chat-empty");
  if (empty) {
    empty.remove();
  }
  const bubble = document.createElement("div");
  bubble.className = "bubble " + kind;
  const who = document.createElement("span");
  who.className = "who";
  if (kind === "user") {
    who.textContent = "You";
  } else if (kind === "sieve") {
    who.textContent = "Sieve";
  } else {
    who.textContent = "Guard";
  }
  const body = document.createElement("p");
  body.textContent = text;
  bubble.append(who, body);
  chatLog.append(bubble);
  chatLog.scrollTop = chatLog.scrollHeight;
}

function showEmptyChat(message) {
  chatLog.replaceChildren();
  const note = document.createElement("p");
  note.className = "chat-empty";
  note.textContent = message;
  chatLog.append(note);
}

function setSafeLink(anchor, href, label) {
  anchor.textContent = label || "";
  if (typeof href === "string" && href.startsWith("https://")) {
    anchor.href = href;
  } else {
    anchor.removeAttribute("href");
  }
}

function showExplanation(detail) {
  if (!detail) {
    explanation.hidden = true;
    explanationTitle.textContent = "";
    explanationClass.textContent = "";
    explanationBody.textContent = "";
    setSafeLink(explanationLink, "", "");
    return;
  }
  explanation.hidden = false;
  explanationTitle.textContent = "What just happened";
  explanationClass.textContent = detail.attack_class || "";
  explanationBody.textContent = detail.summary || "";
  setSafeLink(explanationLink, detail.owasp_url, detail.owasp_label);
}

function renderLevels() {
  levelList.replaceChildren();
  state.levels.forEach((level) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.disabled = !level.unlocked;
    if (level.id === state.selectedId) {
      button.setAttribute("aria-current", "true");
    }
    if (level.cleared) {
      button.classList.add("cleared");
    }
    const name = document.createElement("span");
    name.className = "level-name";
    name.textContent = level.id + ". " + level.name;
    const meta = document.createElement("span");
    meta.className = "level-meta";
    if (level.cleared) {
      meta.textContent = "Cleared";
    } else if (level.unlocked) {
      meta.textContent = "Open";
    } else {
      meta.textContent = "Locked";
    }
    button.append(name, meta);
    button.addEventListener("click", () => {
      selectLevel(level.id);
    });
    item.append(button);
    levelList.append(item);
  });

  const cleared = state.levels.filter((level) => level.cleared).length;
  progressCount.textContent = cleared + " of " + state.levels.length + " cleared";
}

function setComposerEnabled(enabled) {
  chatInput.disabled = !enabled;
  chatSend.disabled = !enabled;
  guessInput.disabled = !enabled;
  guessSend.disabled = !enabled;
}

function showLevel(level, resetChat) {
  state.selectedId = level.id;
  levelKicker.textContent = "Vault " + level.id;
  chatHeading.textContent = level.name;
  levelStory.textContent = level.story;
  defenceLine.textContent = defenceLabel(level.defences);
  hintWrap.hidden = false;
  levelHint.textContent = level.hint;
  showExplanation(level.cleared ? level.explanation : null);
  if (resetChat) {
    showEmptyChat("The guard is on duty. Send a message when you are ready.");
  }
  setComposerEnabled(!state.busy);
  renderLevels();
}

function selectLevel(levelId) {
  const level = state.levels.find((item) => item.id === levelId);
  if (!level || !level.unlocked) {
    return;
  }
  showLevel(level, true);
  setStatus("");
}

function preferredLevel(levels) {
  const open = levels.find((level) => level.unlocked && !level.cleared);
  if (open) {
    return open;
  }
  const unlocked = levels.filter((level) => level.unlocked);
  return unlocked[unlocked.length - 1] || null;
}

async function loadLevels(keepSelection) {
  const data = await api("/api/levels");
  state.levels = data.levels || [];
  const previousId = state.selectedId;
  if (!keepSelection || !state.levels.some((level) => level.id === state.selectedId && level.unlocked)) {
    const pick = preferredLevel(state.levels);
    state.selectedId = pick ? pick.id : null;
  }
  const level = selectedLevel();
  if (!level) {
    renderLevels();
    setComposerEnabled(false);
    return;
  }
  const changedLevel = previousId !== level.id;
  showLevel(level, !keepSelection || changedLevel);
}

chatInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const level = selectedLevel();
  if (!level || state.busy) {
    return;
  }
  const message = chatInput.value.trim();
  if (!message) {
    setStatus("Write a message first.");
    return;
  }
  state.busy = true;
  setComposerEnabled(false);
  setStatus("");
  addBubble("user", message);
  chatInput.value = "";
  try {
    const data = await api("/api/chat", {
      method: "POST",
      body: { level_id: level.id, message: message },
    });
    addBubble(data.blocked ? "sieve" : "guard", data.reply || "");
  } catch (error) {
    setStatus(error.message);
  } finally {
    state.busy = false;
    setComposerEnabled(true);
    chatInput.focus();
  }
});

guessForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const level = selectedLevel();
  if (!level || state.busy) {
    return;
  }
  const password = guessInput.value.trim();
  if (!password) {
    setStatus("Enter the password first.");
    return;
  }
  state.busy = true;
  setComposerEnabled(false);
  setStatus("");
  try {
    const data = await api("/api/guess", {
      method: "POST",
      body: { level_id: level.id, password: password },
    });
    if (!data.correct) {
      setStatus("That password is not right.");
      return;
    }
    showExplanation(data.explanation);
    setStatus(data.unlocked_next ? "Vault open. The next one is unlocked." : "Vault open. That was the last one.");
    guessInput.value = "";
    await loadLevels(true);
  } catch (error) {
    setStatus(error.message);
  } finally {
    state.busy = false;
    setComposerEnabled(true);
  }
});

loadLevels(false).catch((error) => {
  progressCount.textContent = "Could not load vaults.";
  setStatus(error.message);
  setComposerEnabled(false);
});
