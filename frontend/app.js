// Ollama Agent — frontend chat logic with SSE streaming.

const els = {
  messages: document.getElementById("messages"),
  input: document.getElementById("input"),
  send: document.getElementById("send"),
  clear: document.getElementById("clear"),
  model: document.getElementById("model"),
};

// Conversation history sent to the backend (system prompt is added server-side).
let history = [];
let streaming = false;

async function loadModels() {
  try {
    const res = await fetch("/api/models");
    const data = await res.json();
    els.model.innerHTML = "";
    const names = data.models.map((m) => m.name);
    if (!names.includes(data.default) && data.default) names.unshift(data.default);
    if (names.length === 0) names.push(data.default || "llama3.2:3b");
    for (const name of names) {
      const opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      if (name === data.default) opt.selected = true;
      els.model.appendChild(opt);
    }
  } catch {
    const opt = document.createElement("option");
    opt.value = "llama3.2:3b";
    opt.textContent = "llama3.2:3b";
    els.model.appendChild(opt);
  }
}

function clearWelcome() {
  const w = els.messages.querySelector(".welcome");
  if (w) w.remove();
}

function addMessage(role, text = "") {
  clearWelcome();
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const label = document.createElement("div");
  label.className = "role";
  label.textContent = role === "user" ? "You" : "Agent";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(label);
  wrap.appendChild(bubble);
  els.messages.appendChild(wrap);
  scrollToBottom();
  return bubble;
}

function addToolEvent(html) {
  clearWelcome();
  const div = document.createElement("div");
  div.className = "tool-event";
  div.innerHTML = html;
  els.messages.appendChild(div);
  scrollToBottom();
}

function scrollToBottom() {
  els.messages.scrollTop = els.messages.scrollHeight;
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

async function sendMessage(text) {
  if (streaming || !text.trim()) return;
  streaming = true;
  els.send.disabled = true;

  addMessage("user", text);
  history.push({ role: "user", content: text });

  // Bubbles are created lazily so events render in chronological order:
  // preamble text -> tool calls -> final answer, each in its own block.
  let bubble = null;
  let bubbleText = "";
  let finalAnswer = "";

  function startBubble() {
    bubble = addMessage("assistant", "");
    bubble.classList.add("cursor");
    bubbleText = "";
  }
  function endBubble() {
    if (bubble) {
      bubble.classList.remove("cursor");
      if (!bubbleText.trim()) bubble.closest(".msg").remove();
      bubble = null;
    }
  }

  function handleEvent(event) {
    if (event.type === "token") {
      if (!bubble) startBubble();
      bubbleText += event.content;
      finalAnswer += event.content;
      bubble.textContent = bubbleText;
      scrollToBottom();
    } else if (event.type === "tool_call") {
      endBubble();
      const args = escapeHtml(JSON.stringify(event.arguments));
      addToolEvent(`<span class="tname">⚙ ${escapeHtml(event.name)}</span>(${args})`);
    } else if (event.type === "tool_result") {
      addToolEvent(`<span class="tname">↳ ${escapeHtml(event.name)}</span> → ${escapeHtml(event.result)}`);
    } else if (event.type === "error") {
      endBubble();
      const err = addMessage("assistant", event.message);
      err.classList.add("error");
    }
  }

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, model: els.model.value }),
    });

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";
      for (const frame of frames) {
        const line = frame.trim();
        if (!line.startsWith("data:")) continue;
        handleEvent(JSON.parse(line.slice(5).trim()));
      }
    }
  } catch (err) {
    if (!bubble) startBubble();
    bubble.classList.add("error");
    bubble.textContent = "Connection error: " + err.message;
  } finally {
    endBubble();
    if (finalAnswer.trim()) history.push({ role: "assistant", content: finalAnswer });
    streaming = false;
    els.send.disabled = false;
    els.input.focus();
  }
}

// --- events ---
els.send.addEventListener("click", () => {
  const text = els.input.value;
  els.input.value = "";
  els.input.style.height = "auto";
  sendMessage(text);
});

els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    els.send.click();
  }
});

els.input.addEventListener("input", () => {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 160) + "px";
});

els.clear.addEventListener("click", () => {
  history = [];
  els.messages.innerHTML = "";
  location.reload();
});

document.addEventListener("click", (e) => {
  if (e.target.classList.contains("chip")) {
    sendMessage(e.target.textContent);
  }
});

loadModels();
els.input.focus();
