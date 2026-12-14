#!/usr/bin/env python3
"""DECK REMOTE AI - LAN-only MJPEG screencast prototype via GNOME ScreenCast portal."""
import os
import socket
import threading
import secrets
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gi
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst

BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENCAST_IFACE = "org.freedesktop.portal.ScreenCast"
REQUEST_IFACE = "org.freedesktop.portal.Request"
HTTP_PORT = 8765
JPEG_QUALITY = 75
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720

Gst.init(None)
connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
session_handle = None
pipewire_fd = None
pipeline = None
http_server = None
stop_event = threading.Event()
frame_condition = threading.Condition()
latest_jpeg = None
frame_number = 0


def unwrap(value):
    return value.unpack() if isinstance(value, GLib.Variant) else value


def portal_request(method, signature, arguments):
    loop = GLib.MainLoop()
    result_data = {}
    expected_path = None
    timeout_fired = False
    options = arguments[-1]
    options["handle_token"] = GLib.Variant("s", "deck" + secrets.token_hex(6))
    if method == "CreateSession":
        options["session_handle_token"] = GLib.Variant("s", "decksession" + secrets.token_hex(6))

    def on_response(conn, sender, object_path, interface, signal_name, params, user_data):
        if object_path != expected_path:
            return
        code, results = params.unpack()
        result_data["code"] = code
        result_data["results"] = {key: unwrap(value) for key, value in results.items()}
        loop.quit()

    def on_timeout():
        nonlocal timeout_fired
        timeout_fired = True
        loop.quit()
        return False

    subscription = connection.signal_subscribe(
        None, REQUEST_IFACE, "Response", None, None,
        Gio.DBusSignalFlags.NONE, on_response, None
    )
    timeout_id = None
    try:
        reply = connection.call_sync(
            BUS, PORTAL_PATH, SCREENCAST_IFACE, method,
            GLib.Variant(signature, arguments), None,
            Gio.DBusCallFlags.NONE, 30000, None
        )
        expected_path = reply.unpack()[0]
        timeout_id = GLib.timeout_add_seconds(40, on_timeout)
        loop.run()
    finally:
        connection.signal_unsubscribe(subscription)
        if timeout_id is not None and not timeout_fired:
            GLib.source_remove(timeout_id)
    if "code" not in result_data:
        raise RuntimeError(f"{method}: timeout waiting for portal response")
    if result_data["code"] != 0:
        raise RuntimeError(f"{method}: portal response code {result_data['code']}")
    return result_data["results"]


def open_pipewire_remote(session):
    reply, fd_list = connection.call_with_unix_fd_list_sync(
        BUS, PORTAL_PATH, SCREENCAST_IFACE, "OpenPipeWireRemote",
        GLib.Variant("(oa{sv})", (session, {})), None,
        Gio.DBusCallFlags.NONE, 30000, None, None
    )
    handle = reply.unpack()[0]
    return fd_list.get(handle)


def get_lan_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def publish_frames(appsink):
    global latest_jpeg, frame_number
    bus = pipeline.get_bus()
    while not stop_event.is_set():
        sample = appsink.emit("try-pull-sample", Gst.SECOND)
        if sample is None:
            message = bus.pop_filtered(Gst.MessageType.ERROR)
            if message:
                error, debug = message.parse_error()
                print(f"[GStreamer ERROR] {error}: {debug or ''}", flush=True)
                stop_event.set()
                break
            continue
        buffer = sample.get_buffer()
        success, mapped = buffer.map(Gst.MapFlags.READ)
        if not success:
            continue
        try:
            jpeg = bytes(mapped.data)
        finally:
            buffer.unmap(mapped)
        with frame_condition:
            latest_jpeg = jpeg
            frame_number += 1
            frame_condition.notify_all()


class MJPEGHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == f"/{ACCESS_TOKEN}/":
            page = f"""<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>DECK REMOTE AI</title><style>html,body{{margin:0;background:#111;color:#eee;font:16px sans-serif;text-align:center}}header{{padding:10px}}img{{display:block;width:100%;height:auto;max-height:88vh;object-fit:contain;background:#000}}</style></head><body><header><b>DECK REMOTE AI</b> · Vista en vivo</header><img src='/{ACCESS_TOKEN}/stream' alt='Conectando con el PC...'></body></html>""".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page)
            return

        if path != f"/{ACCESS_TOKEN}/stream":
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=deckframe")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Connection", "close")
        self.end_headers()
        last_seen = -1
        try:
            while not stop_event.is_set():
                with frame_condition:
                    frame_condition.wait_for(
                        lambda: frame_number != last_seen or stop_event.is_set(), timeout=10
                    )
                    if stop_event.is_set():
                        break
                    current_number = frame_number
                    jpeg = latest_jpeg
                if jpeg is None or current_number == last_seen:
                    continue
                self.wfile.write(
                    b"--deckframe\r\nContent-Type: image/jpeg\r\nContent-Length: "
                    + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"
                )
                self.wfile.flush()
                last_seen = current_number
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def log_message(self, fmt, *args):
        print("[HTTP] " + (fmt % args), flush=True)


ACCESS_TOKEN = secrets.token_urlsafe(18)


def create_pipeline(fd, node_id):
    global pipeline
    pipeline = Gst.Pipeline.new("deck-live-screen")
    source = Gst.ElementFactory.make("pipewiresrc", "portal-source")
    convert = Gst.ElementFactory.make("videoconvert", "convert")
    scale = Gst.ElementFactory.make("videoscale", "scale")
    capsfilter = Gst.ElementFactory.make("capsfilter", "output-size")
    encoder = Gst.ElementFactory.make("jpegenc", "jpeg-encoder")
    appsink = Gst.ElementFactory.make("appsink", "jpeg-output")
    elements = [source, convert, scale, capsfilter, encoder, appsink]
    if any(element is None for element in elements):
        raise RuntimeError("Missing GStreamer element; check gst-inspect-1.0.")

    source.set_property("fd", fd)
    source.set_property("path", str(node_id))
    source.set_property("do-timestamp", True)
    capsfilter.set_property(
        "caps", Gst.Caps.from_string(
            f"video/x-raw,width={FRAME_WIDTH},height={FRAME_HEIGHT}"
        )
    )
    encoder.set_property("quality", JPEG_QUALITY)
    appsink.set_property("emit-signals", False)
    appsink.set_property("sync", False)
    appsink.set_property("max-buffers", 2)
    appsink.set_property("drop", True)

    for element in elements:
        pipeline.add(element)
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            raise RuntimeError(f"Could not link {left.get_name()} -> {right.get_name()}")

    result = pipeline.set_state(Gst.State.PLAYING)
    if result == Gst.StateChangeReturn.FAILURE:
        raise RuntimeError("GStreamer could not start the PipeWire capture pipeline")
    return appsink


def cleanup():
    stop_event.set()
    with frame_condition:
        frame_condition.notify_all()
    if http_server:
        # serve_forever runs in the main thread; server_close avoids
        # calling shutdown() from that same thread during KeyboardInterrupt.
        http_server.server_close()
    if pipeline:
        pipeline.set_state(Gst.State.NULL)
    if pipewire_fd is not None:
        try:
            os.close(pipewire_fd)
        except OSError:
            pass
    if session_handle:
        try:
            connection.call_sync(
                BUS, session_handle, "org.freedesktop.portal.Session", "Close",
                None, None, Gio.DBusCallFlags.NONE, 5000, None
            )
        except Exception:
            pass


def main():
    global session_handle, pipewire_fd, http_server
    print("=== DECK REMOTE AI: LIVE SCREEN ===", flush=True)
    created = portal_request("CreateSession", "(a{sv})", ({},))
    session_handle = created["session_handle"]
    portal_request(
        "SelectSources", "(oa{sv})",
        (session_handle, {
            "types": GLib.Variant("u", 1),
            "multiple": GLib.Variant("b", False),
            "cursor_mode": GLib.Variant("u", 2),
        })
    )
    started = portal_request("Start", "(osa{sv})", (session_handle, "", {}))
    streams = started.get("streams", [])
    if not streams:
        raise RuntimeError("ScreenCast portal returned no video stream")
    node_id, _properties = streams[0]
    pipewire_fd = open_pipewire_remote(session_handle)
    print(f"[OK] Portal autorizado: node={node_id}, fd={pipewire_fd}", flush=True)

    appsink = create_pipeline(pipewire_fd, node_id)
    threading.Thread(target=publish_frames, args=(appsink,), daemon=True).start()

    http_server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), MJPEGHandler)
    http_server.daemon_threads = True
    ip = get_lan_ip()
    url = f"http://{ip}:{HTTP_PORT}/{ACCESS_TOKEN}/"
    print("\nTRANSMISION MJPEG ACTIVA", flush=True)
    print(f"Abre esta direccion en Chrome desde tu telefono (misma Wi-Fi):\n{url}", flush=True)
    print("Prototipo de LAN: no lo expongas a Internet. Ctrl+C para detener.", flush=True)
    http_server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDeteniendo DECK REMOTE AI...", flush=True)
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr, flush=True)
        raise
    finally:
        cleanup()
