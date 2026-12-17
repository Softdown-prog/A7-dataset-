"use strict";
const form = document.getElementById("model-chat");
if (form) form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.getElementById("chat-status");
  const prompt = document.getElementById("chat-prompt");
  const button = document.getElementById("chat-send");
  const input = prompt.value.trim();
  if (new TextEncoder().encode(input).length > 256) {
    status.textContent = "A mensagem precisa ter até 256 bytes.";
    return;
  }
  button.disabled = true;
  status.textContent = "Gerando…";
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: {"Content-Type": "application/json",
                "Authorization": "Bearer " + document.getElementById("chat-token").value},
      body: JSON.stringify({prompt: input})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Não foi possível gerar.");
    const item = document.createElement("li");
    const reply = document.createElement("pre");
    item.textContent = "Você: " + input;
    reply.textContent = "A7: " + (data.text || "(sem texto gerado)");
    item.append(reply);
    document.getElementById("chat-history").append(item);
    prompt.value = "";
    status.textContent = "Checkpoint " + data.step +
      (data.dropped_context_tokens ? " · começo da mensagem fora do contexto do modelo" : "");
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
