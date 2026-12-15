#!/usr/bin/env python3
"""DECK REMOTE AI - remote input via GNOME RemoteDesktop portal over HTTPS."""
import json
import math
import secrets
import threading
import sys
import os
import platform
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from agent.security.tls import create_server_context
from agent.integrations.backend_client import BackendClient
from agent.communication.network import get_bind_address, is_allowed_browser_origin, redact_token

import gi
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib

BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.RemoteDesktop"
REQUEST_IFACE = "org.freedesktop.portal.Request"
HTTP_PORT = 8766
HTTP_BIND_ADDRESS = get_bind_address()
CONTROL_PUBLIC_BASE_URL = os.getenv("DECK_AGENT_CONTROL_PUBLIC_BASE_URL", "")
TOKEN = secrets.token_urlsafe(24)
conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
session = None
allowed_devices = 0
lock = threading.Lock()


def portal_request(method, signature, args):
    loop = GLib.MainLoop()
    result = {}
    expected = None
    options = args[-1]
    options["handle_token"] = GLib.Variant("s", "deck" + secrets.token_hex(8))
    if method == "CreateSession":
        options["session_handle_token"] = GLib.Variant("s", "decksession" + secrets.token_hex(8))

    def response(_c, _sender, path, _iface, _signal, params, _data):
        if path != expected:
            return
        code, values = params.unpack()
        result["code"] = code
        result["values"] = {k: (v.unpack() if isinstance(v, GLib.Variant) else v)
                            for k, v in values.items()}
        loop.quit()

    sub = conn.signal_subscribe(None, REQUEST_IFACE, "Response", None, None,
                                Gio.DBusSignalFlags.NONE, response, None)
    try:
        reply = conn.call_sync(BUS, PORTAL_PATH, IFACE, method,
                               GLib.Variant(signature, args), None,
                               Gio.DBusCallFlags.NONE, 30000, None)
        expected = reply.unpack()[0]
        GLib.timeout_add_seconds(45, lambda: (loop.quit(), False)[1])
        loop.run()
    finally:
        conn.signal_unsubscribe(sub)
    if "code" not in result:
        raise RuntimeError(f"{method}: portal response timeout")
    if result["code"] != 0:
        raise RuntimeError(f"{method}: user denied or portal error ({result['code']})")
    return result["values"]


def portal_call(method, signature, values):
    return conn.call_sync(BUS, PORTAL_PATH, IFACE, method,
                          GLib.Variant(signature, values), None,
                          Gio.DBusCallFlags.NONE, 5000, None)


def send_motion(dx, dy):
    portal_call("NotifyPointerMotion", "(oa{sv}dd)", (session, {}, float(dx), float(dy)))


def send_button(button, state):
    # Linux evdev: BTN_LEFT=0x110, BTN_RIGHT=0x111, BTN_MIDDLE=0x112
    codes = {"left": 0x110, "right": 0x111, "middle": 0x112}
    if button not in codes:
        raise ValueError("invalid button")
    portal_call("NotifyPointerButton", "(oa{sv}iu)", (session, {}, codes[button], int(state)))


def send_keysym(keysym, state):
    portal_call("NotifyKeyboardKeysym", "(oa{sv}iu)", (session, {}, int(keysym), int(state)))


def tap_keysym(keysym):
    try:
        send_keysym(keysym, 1)
    finally:
        send_keysym(keysym, 0)


PAGE = r'''<!doctype html><html lang="es"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>DECK REMOTE AI</title>
<style>body{margin:0;background:#101319;color:#f4f5f7;font:16px system-ui}header{padding:12px;text-align:center;background:#1d2430;font-weight:700}.wrap{padding:10px;max-width:900px;margin:auto}input,button{font:inherit;border:0;border-radius:9px;padding:12px}input{box-sizing:border-box;width:100%;background:#252d3a;color:white;margin:5px 0}button{background:#35445a;color:white;margin:3px;touch-action: manipulation}.screen{width:100%;max-height:48vh;object-fit:contain;background:#000;display:block;margin:8px auto}.pad{height:190px;border:2px solid #52647c;border-radius:14px;background:#1b2430;display:flex;align-items:center;justify-content:center;touch-action:none;user-select:none;color:#aab8ca}.row{display:flex;justify-content:center;gap:8px;flex-wrap:wrap}.row button{flex:1}.status{font-size:13px;color:#aab8ca;text-align:center;padding:5px}#text{font-size:18px}</style>
<header>DECK REMOTE AI · CONTROL REMOTO</header><main class="wrap"><label>Dirección de transmisión de pantalla</label><input id="streamUrl" placeholder="Pega aquí la URL MJPEG que ya funciona"><button id="connect">Conectar pantalla</button><img id="screen" class="screen" alt="Transmisión desconectada"><div class="status" id="status">Control autorizado por GNOME. Mantén esta página abierta.</div><div class="pad" id="pad">DESLIZA AQUÍ PARA MOVER EL PUNTERO</div><div class="row"><button data-button="left">Clic izquierdo</button><button data-button="right">Clic derecho</button><button data-button="middle">Clic central</button></div><label>Teclado</label><input id="text" autocomplete="off" autocapitalize="off" placeholder="Escribe aquí y pulsa Enviar texto"><div class="row"><button id="sendText">Enviar texto</button><button id="clearRemote">Borrar campo activo en PC</button></div><div class="row"><button data-key="0xff0d">Enter</button><button data-key="0xff08">Retroceso</button><button data-key="0xffff">Suprimir</button><button data-key="0xff1b">Esc</button><button data-key="0xff09">Tab</button></div><div class="row"><button data-key="0xff52">Arriba</button></div><div class="row"><button data-key="0xff51">Izquierda</button><button data-key="0xff54">Abajo</button><button data-key="0xff53">Derecha</button></div></main>
<script>
"use strict";

const token = location.pathname.split("/")[1];
const api = "/" + token + "/api/";
const status = document.getElementById("status");
const screen = document.getElementById("screen");
const streamInput = document.getElementById("streamUrl");
const pad = document.getElementById("pad");
const textInput = document.getElementById("text");

async function post(action, data) {
    const response = await fetch(api + action, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    if (!response.ok) {
        throw new Error(result.error || "HTTP " + response.status);
    }
    return result;
}

screen.onload = () => {
    status.textContent = "Transmisión recibida correctamente";
};

screen.onerror = () => {
    status.textContent = "Error al cargar la transmisión";
};

function connectScreen() {
    try {
        const url = new URL(streamInput.value.trim());

        if (url.protocol !== "https:") {
            throw new Error("Se requiere HTTPS");
        }
        if (url.hostname !== location.hostname || (url.port && !["8765", "8443"].includes(url.port))) {
            throw new Error("Usa el host de este PC y los puertos HTTPS 8765 o 8443");
        }
        if (!/^\/[^/]+\/stream$/.test(url.pathname)) {
            throw new Error("La ruta debe terminar en /TOKEN/stream");
        }

        localStorage.setItem("deckStream", url.href);
        status.textContent = "Conectando pantalla...";
        screen.src = url.href + (url.search ? "&" : "?") + "t=" + Date.now();

    } catch (error) {
        status.textContent = "Error: " + error.message;
    }
}

document.getElementById("connect").addEventListener("click", connectScreen);

try {
    const saved = localStorage.getItem("deckStream") || "";
    streamInput.value = saved;
    if (saved) connectScreen();
} catch (_) {
    status.textContent = "Introduce la URL MJPEG";
}

/* Movimiento del puntero */
let active = false;
let lastX = 0;
let lastY = 0;
let dx = 0;
let dy = 0;
let moving = false;
let scheduled = false;

async function flushMotion() {
    if (moving || (!dx && !dy)) return;

    const x = dx;
    const y = dy;
    dx = 0;
    dy = 0;
    moving = true;

    try {
        await post("move", {dx: x, dy: y});
    } catch (error) {
        status.textContent = "Error de movimiento: " + error.message;
    } finally {
        moving = false;
        if (dx || dy) flushMotion();
    }
}

function scheduleMotion() {
    if (scheduled) return;
    scheduled = true;

    setTimeout(() => {
        scheduled = false;
        flushMotion();
    }, 30);
}

pad.addEventListener("pointerdown", event => {
    active = true;
    lastX = event.clientX;
    lastY = event.clientY;
    pad.setPointerCapture(event.pointerId);
});

pad.addEventListener("pointermove", event => {
    if (!active) return;

    dx += (event.clientX - lastX) * 1.8;
    dy += (event.clientY - lastY) * 1.8;
    lastX = event.clientX;
    lastY = event.clientY;
    scheduleMotion();
});

function stopPointer() {
    active = false;
    flushMotion();
}

pad.addEventListener("pointerup", stopPointer);
pad.addEventListener("pointercancel", stopPointer);

/* Clic izquierdo, derecho y central */
document.querySelectorAll("[data-button]").forEach(button => {
    button.addEventListener("click", async () => {
        const name = button.dataset.button;

        try {
            await post("button", {button: name, state: 1});
        } catch (error) {
            status.textContent = "Error de clic: " + error.message;
        } finally {
            try {
                await post("button", {button: name, state: 0});
            } catch (error) {
                status.textContent = "Error al liberar clic: " + error.message;
            }
        }
    });
});

/* Cola para evitar que las teclas se mezclen */
let inputQueue = Promise.resolve();

function enqueue(task) {
    inputQueue = inputQueue
        .catch(() => {})
        .then(task)
        .catch(error => {
            status.textContent = "Error de teclado: " + error.message;
        });

    return inputQueue;
}

async function tapKey(keysym) {
    try {
        await post("key", {keysym, state: 1});
    } finally {
        await post("key", {keysym, state: 0});
    }
}

document.querySelectorAll("[data-key]").forEach(button => {
    button.addEventListener("click", () => {
        enqueue(() => tapKey(Number(button.dataset.key)));
    });
});

/* Envío explícito de texto */
document.getElementById("sendText").addEventListener("click", () => {
    const value = textInput.value;
    if (!value) return;

    enqueue(async () => {
        await post("text", {text: value});
        textInput.value = "";
        status.textContent = "Texto enviado";
    });
});

/* Borrar el contenido del campo activo en Ubuntu */
document.getElementById("clearRemote").addEventListener("click", () => {
    enqueue(async () => {
        await post("clear", {});
        status.textContent = "Borrado solicitado";
    });
});
</script></html>'''


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != f"/{TOKEN}/":
            self.send_error(404); return
        body = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "img-src https:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        if not self.path.startswith(f"/{TOKEN}/api/"):
            self.send_error(404); return
        if not is_allowed_browser_origin(
            self.headers.get("Origin"),
            self.headers.get("Host", ""),
            CONTROL_PUBLIC_BASE_URL,
        ):
            self.send_error(403, "Invalid request origin")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 4096: raise ValueError("invalid request size")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("JSON request must be an object")
            action = self.path.rsplit("/", 1)[-1]
            with lock:
                if action == "move":
                    dx, dy = data.get("dx"), data.get("dy")
                    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 5000 for v in (dx, dy)):
                        raise ValueError("dx and dy must be finite values within range")
                    send_motion(dx, dy)
                elif action == "button":
                    button, state = data.get("button"), data.get("state")
                    if button not in ("left", "right", "middle") or isinstance(state, bool) or state not in (0, 1):
                        raise ValueError("invalid button or state")
                    send_button(button, state)
                elif action == "key":
                    keysym, state = data.get("keysym"), data.get("state")
                    if isinstance(keysym, bool) or not isinstance(keysym, int) or not 0 <= keysym <= 0x1FFFFFF:
                        raise ValueError("invalid keysym")
                    if isinstance(state, bool) or state not in (0, 1):
                        raise ValueError("invalid key state")
                    send_keysym(keysym, state)
                elif action == "text":
                    value = data.get("text")
                    if not isinstance(value, str) or len(value) > 512:
                        raise ValueError("text must be a string of at most 512 characters")
                    for char in value:
                        cp = ord(char)
                        sym = cp if cp < 0x100 else (0x01000000 | cp)
                        tap_keysym(sym)
                elif action == "clear":
                    send_keysym(0xffe3, 1)
                    try:
                        tap_keysym(0x61)
                    finally:
                        send_keysym(0xffe3, 0)
                    tap_keysym(0xff08)
                else: raise ValueError("unknown action")
            payload = b'{"ok":true}'
            self.send_response(200)
        except (ValueError, KeyError, TypeError) as exc:
            payload = json.dumps({"error": str(exc)}).encode()
            self.send_response(400)
        except Exception as exc:
            print(f"[ERROR] Remote input operation failed: {exc}", file=sys.stderr, flush=True)
            payload = b'{"error":"operation failed"}'
            self.send_response(500)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(payload)

    def log_message(self, fmt, *args):
        message = redact_token(fmt % args, TOKEN)
        print("[HTTP] " + message, flush=True)


def execute_backend_operation(operation):
    action = operation["action"]
    payload = operation.get("payload") or {}
    with lock:
        if action == "move":
            send_motion(float(payload["dx"]), float(payload["dy"]))
            return {"executed": action}
        elif action == "button":
            send_button(payload["button"], int(payload["state"]))
            return {"executed": action}
        elif action == "key":
            send_keysym(int(payload["keysym"]), int(payload["state"]))
            return {"executed": action}
        elif action == "text":
            value = payload["text"]
            if not isinstance(value, str) or len(value) > 512:
                raise ValueError("invalid text payload")
            for char in value:
                cp = ord(char)
                sym = cp if cp < 0x100 else (0x01000000 | cp)
                tap_keysym(sym)
            return {"executed": action, "characters": len(value)}
        elif action == "clear":
            send_keysym(0xffe3, 1)
            try:
                tap_keysym(0x61)
            finally:
                send_keysym(0xffe3, 0)
            tap_keysym(0xff08)
            return {"executed": action}
        elif action == "status":
            load = os.getloadavg() if hasattr(os, "getloadavg") else None
            return {
                "hostname": platform.node(),
                "system": platform.system(),
                "release": platform.release(),
                "architecture": platform.machine(),
                "load_average": load,
            }
        else:
            raise ValueError("operation not allowed")


def start_backend_operations():
    if not os.getenv("DECK_AGENT_ID") or not os.getenv("DECK_AGENT_TOKEN"):
        return None

    client = BackendClient()
    stop = threading.Event()

    def operation_loop():
        while not stop.wait(1):
            try:
                heartbeat = client.heartbeat(include_operations=True)
                for operation in heartbeat.get("operations", []):
                    operation_id = operation["id"]
                    try:
                        result = execute_backend_operation(operation)
                        client.operation_result(
                            operation_id,
                            "succeeded",
                            result,
                        )
                    except Exception as exc:
                        client.operation_result(
                            operation_id,
                            "failed",
                            {"error": str(exc)},
                        )
            except Exception as exc:
                print(f"[BACKEND] Operaciones no disponibles: {exc}", file=sys.stderr, flush=True)

    thread = threading.Thread(target=operation_loop, daemon=True)
    thread.start()
    print("[OK] Cola de operaciones autenticada activada.", flush=True)
    return stop


def main():
    global session, allowed_devices
    print("=== DECK REMOTE AI: REMOTE INPUT ===", flush=True)
    server = None
    backend_stop = None
    try:
        created = portal_request("CreateSession", "(a{sv})", ({},))
        session = created["session_handle"]
        portal_request("SelectDevices", "(oa{sv})", (session, {"types": GLib.Variant("u", 3)}))
        started = portal_request("Start", "(osa{sv})", (session, "", {}))
        allowed_devices = int(started.get("devices", 0))
        if (allowed_devices & 3) != 3:
            raise RuntimeError(f"GNOME did not grant both keyboard and pointer (devices={allowed_devices})")
        server = ThreadingHTTPServer((HTTP_BIND_ADDRESS, HTTP_PORT), Handler)
        server.socket = create_server_context().wrap_socket(
            server.socket, server_side=True
        )
        print(f"[OK] Teclado y puntero autorizados (devices={allowed_devices}).", flush=True)
        print("Las operaciones se envían mediante sesiones autenticadas del panel.", flush=True)
        print("No publiques el endpoint de control directamente; conserva el listener en loopback.", flush=True)
        backend_stop = start_backend_operations()
        server.serve_forever()
    finally:
        if backend_stop:
            backend_stop.set()
        if server:
            server.server_close()
        if session:
            try:
                conn.call_sync(
                    BUS,
                    session,
                    "org.freedesktop.portal.Session",
                    "Close",
                    None,
                    None,
                    Gio.DBusCallFlags.NONE,
                    5000,
                    None,
                )
            except Exception as exc:
                print(f"[WARN] No se pudo cerrar la sesión GNOME: {exc}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: print("\nControl remoto detenido.", flush=True)
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr, flush=True); raise
