const transcriptLog = document.getElementById("transcriptLog");
const statusPill = document.getElementById("statusPill");
const voiceOrb = document.getElementById("voiceOrb");
const micBtn = document.getElementById("micBtn");
const textInput = document.getElementById("textInput");
const sendBtn = document.getElementById("sendBtn");
const browserTtsToggle = document.getElementById("browserTtsToggle");
const assistantTitle = document.getElementById("assistantTitle");

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let isListening = false;

function appendMessage(role, text, intent = "") {
  const bubble = document.createElement("div");
  bubble.className = `msg ${role}`;

  const meta = document.createElement("div");
  meta.className = "meta";
  meta.textContent = role === "user" ? "You" : intent ? `Assistant (${intent})` : "Assistant";

  const body = document.createElement("div");
  body.textContent = text;

  bubble.appendChild(meta);
  bubble.appendChild(body);
  transcriptLog.appendChild(bubble);
  transcriptLog.scrollTop = transcriptLog.scrollHeight;
}

function speakInBrowser(text) {
  if (!browserTtsToggle.checked || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const clean = text.replace(/https?:\/\/\S+/g, "").slice(0, 380);
  const utterance = new SpeechSynthesisUtterance(clean);
  utterance.rate = 1.02;
  window.speechSynthesis.speak(utterance);
}

async function sendQuery(query) {
  const trimmed = query.trim();
  if (!trimmed) return;
  appendMessage("user", trimmed);
  statusPill.textContent = "Thinking...";

  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: trimmed }),
    });
    const data = await res.json();
    if (data.response) {
      appendMessage("assistant", data.response, data.intent || "");
      speakInBrowser(data.response);
    } else if (data.error) {
      appendMessage("assistant", `Error: ${data.error}`);
    }
  } catch (err) {
    appendMessage("assistant", `Could not reach local Python bridge: ${err}`);
  } finally {
    statusPill.textContent = "Available...";
  }
}

async function loadInitialState() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    if (data.assistant) {
      assistantTitle.textContent = `${data.assistant} — AI Voice Companion`;
    }
    if (data.status) {
      statusPill.textContent = data.status;
    }
    if (Array.isArray(data.history)) {
      data.history.forEach((item) => appendMessage(item.role, item.content, item.intent));
    }
  } catch {
    appendMessage("assistant", "Connected to Web Voice UI. Start the Python server via Main.py for full backend integration.");
  }
}

if (SpeechRecognition) {
  recognition = new SpeechRecognition();
  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add("active");
    micBtn.textContent = "Stop Listening";
    voiceOrb.classList.add("listening");
    statusPill.textContent = "Listening...";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    sendQuery(transcript);
  };

  recognition.onerror = (event) => {
    statusPill.textContent = `Speech error: ${event.error}`;
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove("active");
    micBtn.textContent = "Start Voice Listening";
    voiceOrb.classList.remove("listening");
    if (statusPill.textContent === "Listening...") {
      statusPill.textContent = "Available...";
    }
  };
} else {
  micBtn.disabled = true;
  micBtn.textContent = "Web Speech API Unsupported (Use Chrome/Edge)";
}

micBtn.addEventListener("click", () => {
  if (!recognition) return;
  if (isListening) {
    recognition.stop();
  } else {
    recognition.start();
  }
});

sendBtn.addEventListener("click", () => {
  sendQuery(textInput.value);
  textInput.value = "";
});

textInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    sendQuery(textInput.value);
    textInput.value = "";
  }
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const cmd = chip.getAttribute("data-cmd");
    if (cmd) sendQuery(cmd);
  });
});

loadInitialState();
