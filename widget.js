(function () {
  const API_URL = "http://localhost:8000/chat";

  const style = document.createElement("style");
  style.textContent = `
    #rag-chat-toggle {
      position: fixed;
      bottom: 24px;
      right: 24px;
      width: 56px;
      height: 56px;
      border-radius: 50%;
      background: #2563eb;
      color: #ffffff;
      border: none;
      box-shadow: 0 8px 24px rgba(37, 99, 235, 0.35);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 24px;
      z-index: 99999;
      transition: transform 0.2s ease, background 0.2s ease;
    }
    #rag-chat-toggle:hover {
      background: #1d4ed8;
      transform: scale(1.05);
    }
    #rag-chat-window {
      position: fixed;
      bottom: 92px;
      right: 24px;
      width: 360px;
      max-width: calc(100vw - 32px);
      height: 500px;
      max-height: calc(100vh - 120px);
      background: #ffffff;
      border-radius: 16px;
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.16);
      display: none;
      flex-direction: column;
      overflow: hidden;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      z-index: 99999;
      border: 1px solid #e5e7eb;
    }
    #rag-chat-window.open {
      display: flex;
    }
    #rag-chat-header {
      background: #2563eb;
      color: #ffffff;
      padding: 16px;
      font-weight: 600;
      font-size: 15px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    #rag-chat-close {
      background: transparent;
      border: none;
      color: #ffffff;
      font-size: 20px;
      cursor: pointer;
      line-height: 1;
    }
    #rag-chat-messages {
      flex: 1;
      padding: 16px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 10px;
      background: #f9fafb;
    }
    .rag-msg {
      max-width: 82%;
      padding: 10px 14px;
      border-radius: 12px;
      font-size: 14px;
      line-height: 1.45;
      word-wrap: break-word;
      white-space: pre-wrap;
    }
    .rag-msg.user {
      align-self: flex-end;
      background: #2563eb;
      color: #ffffff;
      border-bottom-right-radius: 4px;
    }
    .rag-msg.bot {
      align-self: flex-start;
      background: #ffffff;
      color: #111827;
      border: 1px solid #e5e7eb;
      border-bottom-left-radius: 4px;
    }
    .rag-typing {
      align-self: flex-start;
      color: #6b7280;
      font-size: 13px;
      font-style: italic;
      padding: 4px 8px;
    }
    #rag-chat-form {
      display: flex;
      padding: 12px;
      gap: 8px;
      border-top: 1px solid #e5e7eb;
      background: #ffffff;
    }
    #rag-chat-input {
      flex: 1;
      padding: 10px 12px;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      font-size: 14px;
      outline: none;
    }
    #rag-chat-input:focus {
      border-color: #2563eb;
    }
    #rag-chat-send {
      background: #2563eb;
      color: #ffffff;
      border: none;
      border-radius: 8px;
      padding: 0 16px;
      font-size: 14px;
      font-weight: 500;
      cursor: pointer;
    }
    #rag-chat-send:disabled {
      background: #93c5fd;
      cursor: not-allowed;
    }
  `;
  document.head.appendChild(style);

  const toggleBtn = document.createElement("button");
  toggleBtn.id = "rag-chat-toggle";
  toggleBtn.setAttribute("aria-label", "Open chat");
  toggleBtn.textContent = "💬";

  const chatWindow = document.createElement("div");
  chatWindow.id = "rag-chat-window";
  chatWindow.innerHTML = `
    <div id="rag-chat-header">
      <span>Support Assistant</span>
      <button id="rag-chat-close" aria-label="Close chat">&times;</button>
    </div>
    <div id="rag-chat-messages">
      <div class="rag-msg bot">Hi! Ask me anything about our company, plans, or policies.</div>
    </div>
    <form id="rag-chat-form">
      <input id="rag-chat-input" type="text" placeholder="Type your message..." autocomplete="off" required />
      <button id="rag-chat-send" type="submit">Send</button>
    </form>
  `;

  document.body.appendChild(toggleBtn);
  document.body.appendChild(chatWindow);

  const closeBtn = chatWindow.querySelector("#rag-chat-close");
  const messagesEl = chatWindow.querySelector("#rag-chat-messages");
  const formEl = chatWindow.querySelector("#rag-chat-form");
  const inputEl = chatWindow.querySelector("#rag-chat-input");
  const sendBtn = chatWindow.querySelector("#rag-chat-send");

  toggleBtn.addEventListener("click", () => {
    chatWindow.classList.toggle("open");
    if (chatWindow.classList.contains("open")) {
      inputEl.focus();
    }
  });

  closeBtn.addEventListener("click", () => {
    chatWindow.classList.remove("open");
  });

  function appendMessage(text, sender) {
    const msg = document.createElement("div");
    msg.className = `rag-msg ${sender}`;
    msg.textContent = text;
    messagesEl.appendChild(msg);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  formEl.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = inputEl.value.trim();
    if (!text) return;

    appendMessage(text, "user");
    inputEl.value = "";
    inputEl.disabled = true;
    sendBtn.disabled = true;

    const typingEl = document.createElement("div");
    typingEl.className = "rag-typing";
    typingEl.textContent = "Typing...";
    messagesEl.appendChild(typingEl);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });

      const data = await response.json();
      typingEl.remove();

      if (!response.ok) {
        appendMessage(data.detail || "Sorry, something went wrong.", "bot");
      } else {
        appendMessage(data.reply, "bot");
      }
    } catch (err) {
      typingEl.remove();
      appendMessage("Unable to reach the server. Please try again later.", "bot");
    } finally {
      inputEl.disabled = false;
      sendBtn.disabled = false;
      inputEl.focus();
    }
  });
})();
