"use strict";

const apiStatus = document.getElementById("api-status");
let activeSessionId = null;
let activeSessionDeviceId = null;
let latestOperationId = null;
let operationQueue = Promise.resolve();
let pointerActive = false;
let lastPointer = null;
let pendingMove = {dx: 0, dy: 0};
let moveTimer = null;
let remoteStreamPath = "";
let remoteStreamDeviceId = null;
let remoteStreamGeneration = 0;
let remoteStreamRetryTimer = null;
let remoteStreamRetryAttempt = 0;
const MAX_STREAM_RETRIES = 5;

function hideRemoteScreen() {
  const image = document.getElementById("remote-screen");
  if (remoteStreamRetryTimer !== null) {
    clearTimeout(remoteStreamRetryTimer);
    remoteStreamRetryTimer = null;
  }
  remoteStreamGeneration += 1;
  remoteStreamRetryAttempt = 0;
  image.removeAttribute("src");
  delete image.dataset.deviceId;
  delete image.dataset.streamPath;
  document.getElementById("remote-screen-status").textContent = "";
  document.getElementById("remote-screen-container").hidden = true;
  remoteStreamPath = "";
  remoteStreamDeviceId = null;
}

function connectRemoteScreen(streamPath, deviceId, retry = false) {
  const image = document.getElementById("remote-screen");
  const container = document.getElementById("remote-screen-container");
  const status = document.getElementById("remote-screen-status");
  remoteStreamPath = streamPath;
  remoteStreamDeviceId = deviceId;
  container.hidden = false;
  status.textContent = "Conectando con Ubuntu...";
  if (!retry && image.dataset.streamPath === streamPath && image.getAttribute("src")) return;
  if (remoteStreamRetryTimer !== null) {
    clearTimeout(remoteStreamRetryTimer);
    remoteStreamRetryTimer = null;
  }
  if (!retry) remoteStreamRetryAttempt = 0;
  remoteStreamGeneration += 1;
  image.dataset.streamGeneration = String(remoteStreamGeneration);
  image.dataset.deviceId = String(deviceId);
  image.dataset.streamPath = streamPath;
  image.src = streamPath + (streamPath.includes("?") ? "&" : "?") + "t=" + Date.now();
}

function getCookie(name) {
  const cookie = document.cookie.split("; ").find(value => value.startsWith(name + "="));
  return cookie ? decodeURIComponent(cookie.split("=").slice(1).join("=")) : "";
}

async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = {...options.headers};
  if (options.body) headers["Content-Type"] = "application/json";
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    headers["X-CSRFToken"] = getCookie("csrftoken");
  }
  const response = await fetch(path, {
    ...options,
    method,
    credentials: "same-origin",
    headers
  });
  const text = await response.text();
  let result = {};
  try {
    result = text ? JSON.parse(text) : {};
  } catch (_) {
    throw new Error("Respuesta inválida del servidor");
  }
  if (!response.ok) {
    const fieldErrors = result && typeof result === "object"
      ? Object.values(result).flat().filter(value => typeof value === "string").join(" ")
      : "";
    const error = new Error(result.error || result.detail || fieldErrors || "Error HTTP " + response.status);
    error.status = response.status;
    error.data = result;
    throw error;
  }
  return result;
}

function renderDevice(device) {
  const card = document.createElement("article");
  card.className = "device";
  const title = document.createElement("strong");
  title.textContent = device.name;
  const details = document.createElement("p");
  details.textContent = `${device.status} · ${device.platform}`;
  card.append(title, details);

  const start = document.createElement("button");
  start.type = "button";
  start.textContent = "Iniciar sesión";
  start.addEventListener("click", async () => {
    start.disabled = true;
    try {
      const session = await api("/api/sessions/", {
        method: "POST",
        body: JSON.stringify({device: device.id})
      });
      activeSessionId = session.id;
      await loadSessions();
      await loadDevices();
      apiStatus.textContent = "Sesión iniciada.";
    } catch (error) {
      apiStatus.textContent = error.message;
    } finally {
      start.disabled = false;
    }
  });
  card.append(start);

  if (device.mjpeg_url) {
    const screen = document.createElement("button");
    screen.type = "button";
    screen.textContent = "Ver pantalla";
    screen.addEventListener("click", () => {
      if (!activeSessionId || activeSessionDeviceId !== device.id) {
        apiStatus.textContent = "Inicia una sesión antes de ver la pantalla.";
        return;
      }
      connectRemoteScreen(device.mjpeg_url, device.id);
    });
    card.append(screen);
  }
  return card;
}

async function loadDevices() {
  try {
    const devices = await api("/api/devices/");
    const container = document.getElementById("devices");
    container.replaceChildren();
    if (
      remoteStreamDeviceId !== null
      && !devices.some(device => device.id === remoteStreamDeviceId && device.mjpeg_url)
    ) {
      hideRemoteScreen();
    }
    if (!devices.length) {
      container.textContent = "No hay dispositivos registrados.";
      return;
    }
    devices.forEach(device => container.append(renderDevice(device)));
  } catch (error) {
    apiStatus.textContent = error.message;
  }
}

async function loadSessions() {
  try {
    const sessions = await api("/api/sessions/");
    const container = document.getElementById("sessions");
    container.replaceChildren();
    const active = sessions.find(session => session.status === "active");
    const nextDeviceId = active ? active.device : null;
    if (activeSessionDeviceId !== nextDeviceId) hideRemoteScreen();
    activeSessionId = active ? active.id : null;
    activeSessionDeviceId = nextDeviceId;
    if (!sessions.length) {
      container.textContent = "No hay sesiones abiertas.";
      return null;
    }
    sessions.forEach(session => {
      const card = document.createElement("article");
      card.className = "device";
      const label = document.createElement("strong");
      label.textContent = `Sesión #${session.id} · ${session.device_name}`;
      const details = document.createElement("p");
      details.textContent = session.status;
      card.append(label, details);
      if (session.status === "active") {
        const close = document.createElement("button");
        close.type = "button";
        close.textContent = "Cerrar sesión";
        close.addEventListener("click", async () => {
          try {
            await api(`/api/sessions/${session.id}/`, {method: "DELETE"});
            await loadSessions();
            await loadDevices();
          } catch (error) {
            apiStatus.textContent = error.message;
          }
        });
        card.append(close);
      }
      container.append(card);
    });
    return active || null;
  } catch (error) {
    apiStatus.textContent = error.message;
    return null;
  }
}

async function sendOperation(
  action,
  payload = {},
  sessionId = activeSessionId,
  trackResult = true,
  retryStaleStatus = true
) {
  if (!sessionId) {
    apiStatus.textContent = "Inicia una sesión antes de solicitar operaciones.";
    return false;
  }
  const targetDeviceId = activeSessionDeviceId;
  try {
    const request = operationQueue.catch(() => {}).then(() => {
      if (sessionId !== activeSessionId) {
        const error = new Error("La sesión remota cambió antes de enviar la operación.");
        error.staleSession = true;
        throw error;
      }
      return api("/api/operations/", {
        method: "POST",
        body: JSON.stringify({session: sessionId, action, payload})
      });
    });
    operationQueue = request;
    const operation = await request;
    latestOperationId = operation.id;
    apiStatus.textContent = `Operación #${operation.id} en cola para el agente.`;
    if (trackResult) pollOperation(operation.id);
    return true;
  } catch (error) {
    const invalidSession = error.staleSession
      || (error.status === 400 && error.data && Object.prototype.hasOwnProperty.call(error.data, "session"));
    if (invalidSession) {
      const active = await loadSessions();
      if (
        action === "status"
        && retryStaleStatus
        && active
        && active.device === targetDeviceId
        && active.id !== sessionId
      ) {
        return sendOperation(action, payload, active.id, trackResult, false);
      }
      apiStatus.textContent = "La sesión remota se cerró o expiró. Inicia una sesión antes de operar.";
      return false;
    }
    apiStatus.textContent = error.message;
    return false;
  }
}

async function pollOperation(operationId) {
  for (let attempt = 0; attempt < 15; attempt += 1) {
    await new Promise(resolve => setTimeout(resolve, 1000));
    if (operationId !== latestOperationId) return;
    try {
      const operation = await api(`/api/operations/${operationId}/`);
      if (operation.status === "succeeded" || operation.status === "failed") {
        apiStatus.textContent = `Operación #${operationId} ${operation.status}: ${JSON.stringify(operation.result)}`;
        return;
      }
    } catch (error) {
      apiStatus.textContent = error.message;
      return;
    }
  }
  if (operationId === latestOperationId) {
    apiStatus.textContent = `Operación #${operationId} continúa pendiente del agente.`;
  }
}

document.getElementById("logout").addEventListener("click", async () => {
  hideRemoteScreen();
  try {
    await api("/api/auth/logout/", {method: "POST"});
    location.href = "/login/";
  } catch (error) {
    apiStatus.textContent = `No se pudo cerrar la sesión: ${error.message}`;
  }
});

document.getElementById("register-device").addEventListener("click", async () => {
  const name = prompt("Nombre del dispositivo:");
  if (!name?.trim()) return;
  try {
    const device = await api("/api/devices/", {
      method: "POST",
      body: JSON.stringify({name: name.trim(), platform: "linux"})
    });
    const credentials = document.getElementById("agent-credentials");
    credentials.textContent = `Guarda estas credenciales ahora; el token no volverá a mostrarse.\nDECK_AGENT_ID=${device.agent_id}\nDECK_AGENT_TOKEN=${device.agent_token}`;
    credentials.hidden = false;
    await loadDevices();
  } catch (error) {
    apiStatus.textContent = error.message;
  }
});

document.querySelectorAll("[data-action]").forEach(button => {
  button.addEventListener("click", () => sendOperation(button.dataset.action));
});

document.getElementById("send-text").addEventListener("click", async () => {
  const input = document.getElementById("remote-text");
  if (!input.value) return;
  if (await sendOperation("text", {text: input.value})) input.value = "";
});

document.getElementById("remote-screen").addEventListener("pointerdown", event => {
  if (!activeSessionId || Number(event.currentTarget.dataset.deviceId) !== activeSessionDeviceId) {
    apiStatus.textContent = "Inicia una sesión antes de controlar el puntero.";
    return;
  }
  pointerActive = true;
  lastPointer = {x: event.clientX, y: event.clientY};
  event.currentTarget.setPointerCapture(event.pointerId);
  sendOperation("button", {button: "left", state: 1}, activeSessionId, false);
});

document.getElementById("remote-screen").addEventListener("load", () => {
  const image = document.getElementById("remote-screen");
  if (Number(image.dataset.streamGeneration) !== remoteStreamGeneration) return;
  if (remoteStreamRetryTimer !== null) {
    clearTimeout(remoteStreamRetryTimer);
    remoteStreamRetryTimer = null;
  }
  remoteStreamRetryAttempt = 0;
  document.getElementById("remote-screen-status").textContent =
    "Flujo MJPEG abierto (fotograma recibido; este evento no confirma continuidad).";
});

document.getElementById("remote-screen").addEventListener("error", () => {
  const image = document.getElementById("remote-screen");
  if (Number(image.dataset.streamGeneration) !== remoteStreamGeneration) return;
  if (remoteStreamRetryTimer !== null) return;
  if (!remoteStreamPath || remoteStreamDeviceId === null || remoteStreamRetryAttempt >= MAX_STREAM_RETRIES) {
    document.getElementById("remote-screen-status").textContent =
      "El flujo MJPEG se interrumpió. Comprueba el agente o usa Reconectar vídeo.";
    return;
  }
  const generation = remoteStreamGeneration;
  const delay = Math.min(1000 * (2 ** remoteStreamRetryAttempt), 15000);
  remoteStreamRetryAttempt += 1;
  document.getElementById("remote-screen-status").textContent =
    `Flujo interrumpido; reintento ${remoteStreamRetryAttempt}/${MAX_STREAM_RETRIES} en ${delay / 1000}s.`;
  remoteStreamRetryTimer = window.setTimeout(() => {
    remoteStreamRetryTimer = null;
    if (generation === remoteStreamGeneration) {
      connectRemoteScreen(remoteStreamPath, remoteStreamDeviceId, true);
    }
  }, delay);
});

document.getElementById("retry-remote-screen").addEventListener("click", () => {
  if (!remoteStreamPath || remoteStreamDeviceId === null) return;
  if (!activeSessionId || activeSessionDeviceId !== remoteStreamDeviceId) {
    hideRemoteScreen();
    apiStatus.textContent = "Inicia una sesión antes de reconectar el vídeo.";
    return;
  }
  remoteStreamRetryAttempt = 0;
  connectRemoteScreen(remoteStreamPath, remoteStreamDeviceId, true);
});

document.getElementById("remote-screen").addEventListener("pointermove", event => {
  if (!pointerActive || !lastPointer) return;
  const image = event.currentTarget;
  pendingMove.dx += (event.clientX - lastPointer.x) * (image.naturalWidth / image.clientWidth);
  pendingMove.dy += (event.clientY - lastPointer.y) * (image.naturalHeight / image.clientHeight);
  lastPointer = {x: event.clientX, y: event.clientY};
  if (moveTimer === null) {
    moveTimer = setTimeout(() => {
      const movement = pendingMove;
      pendingMove = {dx: 0, dy: 0};
      moveTimer = null;
      if (movement.dx || movement.dy) sendOperation("move", movement, activeSessionId, false);
    }, 80);
  }
});

async function releasePointer() {
  if (!pointerActive) return;
  pointerActive = false;
  lastPointer = null;
  if (moveTimer !== null) {
    clearTimeout(moveTimer);
    moveTimer = null;
  }
  const movement = pendingMove;
  pendingMove = {dx: 0, dy: 0};
  const sessionId = activeSessionId;
  if (movement.dx || movement.dy) await sendOperation("move", movement, sessionId, false);
  await sendOperation("button", {button: "left", state: 0}, sessionId, false);
}

document.getElementById("remote-screen").addEventListener("pointerup", releasePointer);
document.getElementById("remote-screen").addEventListener("pointercancel", releasePointer);

async function initialize() {
  try {
    const user = await api("/api/auth/me/");
    document.getElementById("user-name").textContent = user.username;
    await Promise.all([loadDevices(), loadSessions()]);
  } catch (_) {
    location.href = "/login/";
  }
}

initialize();
window.addEventListener("pagehide", hideRemoteScreen);
window.setInterval(() => {
  if (!document.hidden) loadDevices();
}, 15000);
