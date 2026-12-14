#!/usr/bin/env python3
"""DECK REMOTE AI - LAN remote input prototype using GNOME RemoteDesktop portal."""
import json
import secrets
import threading
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gi
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib

BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.RemoteDesktop"
REQUEST_IFACE = "org.freedesktop.portal.Request"
HTTP_PORT = 8766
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


PAGE = r'''<!doctype html><html lang="es"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>DECK REMOTE AI</title>
<style>body{margin:0;background:#101319;color:#f4f5f7;font:16px system-ui}header{padding:12px;text-align:center;background:#1d2430;font-weight:700}.wrap{padding:10px;max-width:900px;margin:auto}input,button{font:inherit;border:0;border-radius:9px;padding:12px}input{box-sizing:border-box;width:100%;background:#252d3a;color:white;margin:5px 0}button{background:#35445a;color:white;margin:3px;touch-action: manipulation}.screen{width:100%;max-height:48vh;object-fit:contain;background:#000;display:block;margin:8px auto}.pad{height:190px;border:2px solid #52647c;border-radius:14px;background:#1b2430;display:flex;align-items:center;justify-content:center;touch-action:none;user-select:none;color:#aab8ca}.row{display:flex;justify-content:center;gap:8px;flex-wrap:wrap}.row button{flex:1}.status{font-size:13px;color:#aab8ca;text-align:center;padding:5px}#text{font-size:18px}</style>
<header>DECK REMOTE AI · CONTROL REMOTO</header><main class="wrap"><label>Dirección de transmisión de pantalla</label><input id="streamUrl" placeholder="Pega aquí la URL MJPEG que ya funciona"><button id="connect">Conectar pantalla</button><img id="screen" class="screen" alt="Transmisión desconectada"><div class="status" id="status">Control autorizado por GNOME. Mantén esta página abierta.</div><div class="pad" id="pad">DESLIZA AQUÍ PARA MOVER EL PUNTERO</div><div class="row"><button data-button="left">Clic izquierdo</button><button data-button="right">Clic derecho</button><button data-button="middle">Clic central</button></div><label>Teclado</label><input id="text" autocomplete="off" autocapitalize="off" placeholder="Toca aquí y escribe en tu PC"><div class="row"><button data-key="13">Enter</button><button data-key="8">Retroceso</button><button data-key="27">Esc</button><button data-key="9">Tab</button></div></main>
<script>
const api='/'+location.pathname.split('/')[1]+'/api/'; const status=document.getElementById('status');
async function post(action,data){try{let r=await fetch(api+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let j=await r.json();if(!r.ok)throw Error(j.error||r.status);status.textContent='Control conectado';}catch(e){status.textContent='Error: '+e.message;}}
document.getElementById('connect').onclick=()=>{let u=document.getElementById('streamUrl').value.trim();if(u){document.getElementById('screen').src=u;localStorage.deckStream=u;}};
let saved=localStorage.deckStream||'';document.getElementById('streamUrl').value=saved;if(saved)document.getElementById('screen').src=saved;
const pad=document.getElementById('pad');let active=false,lastX=0,lastY=0;
pad.addEventListener('pointerdown',e=>{active=true;lastX=e.clientX;lastY=e.clientY;pad.setPointerCapture(e.pointerId)});
pad.addEventListener('pointermove',e=>{if(!active)return;let dx=e.clientX-lastX,dy=e.clientY-lastY;lastX=e.clientX;lastY=e.clientY;if(dx||dy)post('move',{dx:dx*1.8,dy:dy*1.8})});
['pointerup','pointercancel'].forEach(n=>pad.addEventListener(n,()=>active=false));
document.querySelectorAll('[data-button]').forEach(b=>b.onclick=()=>{let button=b.dataset.button;post('button',{button,state:1}).then(()=>post('button',{button,state:0}));});
document.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>{let k=Number(b.dataset.key);post('key',{keysym:k,state:1}).then(()=>post('key',{keysym:k,state:0}));});
const text=document.getElementById('text');let previous='';text.addEventListener('input',()=>{let now=text.value;let old=previous;let common=0;while(common<old.length&&common<now.length&&old[common]===now[common])common++;let removed=old.length-common,added=now.slice(common);for(let i=0;i<removed;i++)post('key',{keysym:0xff08,state:1}).then(()=>post('key',{keysym:0xff08,state:0}));for(const ch of added){let cp=ch.codePointAt(0),sym=cp<0x100?cp:(0x01000000|cp);post('key',{keysym:sym,state:1}).then(()=>post('key',{keysym:sym,state:0}));}previous=now;});
</script></html>'''


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != f"/{TOKEN}/":
            self.send_error(404); return
        body = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        if not self.path.startswith(f"/{TOKEN}/api/"):
            self.send_error(404); return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 4096: raise ValueError("invalid request size")
            data = json.loads(self.rfile.read(size))
            action = self.path.rsplit("/", 1)[-1]
            with lock:
                if action == "move": send_motion(data["dx"], data["dy"])
                elif action == "button": send_button(data["button"], data["state"])
                elif action == "key": send_keysym(data["keysym"], data["state"])
                else: raise ValueError("unknown action")
            payload = b'{"ok":true}'
            self.send_response(200)
        except Exception as exc:
            payload = json.dumps({"error": str(exc)}).encode()
            self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print("[HTTP] " + fmt % args, flush=True)


def main():
    global session, allowed_devices
    print("=== DECK REMOTE AI: REMOTE INPUT ===", flush=True)
    created = portal_request("CreateSession", "(a{sv})", ({},))
    session = created["session_handle"]
    portal_request("SelectDevices", "(oa{sv})", (session, {"types": GLib.Variant("u", 3)}))
    started = portal_request("Start", "(osa{sv})", (session, "", {}))
    allowed_devices = int(started.get("devices", 0))
    if (allowed_devices & 3) != 3:
        raise RuntimeError(f"GNOME did not grant both keyboard and pointer (devices={allowed_devices})")
    server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler)
    print(f"[OK] Teclado y puntero autorizados (devices={allowed_devices}).", flush=True)
    print(f"Abre en el teléfono: http://<IP-DE-ESTE-PC>:{HTTP_PORT}/{TOKEN}/", flush=True)
    print("En la página pega la URL MJPEG actual en el campo de transmisión.", flush=True)
    print("Solo red local; no exponer a Internet. Ctrl+C para detener.", flush=True)
    try: server.serve_forever()
    finally:
        server.server_close()
        try: conn.call_sync(BUS, session, "org.freedesktop.portal.Session", "Close", None, None, Gio.DBusCallFlags.NONE, 5000, None)
        except Exception: pass


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: print("\nControl remoto detenido.", flush=True)
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr, flush=True); raise
