import http.client
import threading
import unittest

try:
    from agent.communication import deck_mjpeg_server as mjpeg_server
except (ImportError, ModuleNotFoundError) as exc:
    mjpeg_server = None
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None


@unittest.skipIf(mjpeg_server is None, f"GI runtime unavailable: {IMPORT_ERROR}")
class MjpegServerTests(unittest.TestCase):
    def setUp(self):
        self.previous_frame_number = mjpeg_server.frame_number
        self.previous_jpeg = mjpeg_server.latest_jpeg
        self.was_stopped = mjpeg_server.stop_event.is_set()
        self.previous_capture_failure = mjpeg_server.capture_failure_reason
        mjpeg_server.stop_event.clear()
        mjpeg_server.capture_failure_reason = None
        with mjpeg_server.frame_condition:
            mjpeg_server.frame_number = 0
            mjpeg_server.latest_jpeg = None

        self.server = mjpeg_server.CaptureSupervisedHTTPServer(
            ("127.0.0.1", 0), mjpeg_server.MJPEGHandler
        )
        self.server.daemon_threads = True
        self.server_errors = []

        def serve():
            try:
                self.server.serve_forever()
            except RuntimeError as exc:
                self.server_errors.append(exc)

        self.server_thread = threading.Thread(target=serve, daemon=True)
        self.server_thread.start()
        self.connection = None
        self.response = None
        self.addCleanup(self.cleanup)

    def cleanup(self):
        mjpeg_server.stop_event.set()
        with mjpeg_server.frame_condition:
            mjpeg_server.frame_condition.notify_all()
        if self.response is not None:
            self.response.close()
        if self.connection is not None:
            self.connection.close()
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        with mjpeg_server.frame_condition:
            mjpeg_server.frame_number = self.previous_frame_number
            mjpeg_server.latest_jpeg = self.previous_jpeg
        mjpeg_server.capture_failure_reason = self.previous_capture_failure
        if not self.was_stopped:
            mjpeg_server.stop_event.clear()

    @staticmethod
    def read_part(response):
        boundary = response.readline()
        headers = {}
        while True:
            line = response.readline()
            if line in (b"\r\n", b"\n", b""):
                break
            name, value = line.decode("ascii").split(":", 1)
            headers[name.lower()] = value.strip()
        content = response.read(int(headers["content-length"]))
        trailer = response.read(2)
        return boundary, headers, content, trailer

    def publish(self, frame_number, jpeg):
        with mjpeg_server.frame_condition:
            mjpeg_server.frame_number = frame_number
            mjpeg_server.latest_jpeg = jpeg
            mjpeg_server.frame_condition.notify_all()

    def test_one_persistent_connection_receives_multiple_complete_jpeg_parts(self):
        frames = (
            b"\xff\xd8frame-one\xff\xd9",
            b"\xff\xd8frame-two\xff\xd9",
        )
        self.publish(1, frames[0])

        self.connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        self.connection.request("GET", f"/{mjpeg_server.ACCESS_TOKEN}/stream")
        self.response = self.connection.getresponse()

        self.assertEqual(self.response.status, 200)
        self.assertEqual(
            self.response.getheader("Content-Type"),
            "multipart/x-mixed-replace; boundary=deckframe",
        )
        first = self.read_part(self.response)
        self.publish(2, frames[1])
        second = self.read_part(self.response)

        for part, expected in zip((first, second), frames):
            boundary, headers, content, trailer = part
            self.assertEqual(boundary, b"--deckframe\r\n")
            self.assertEqual(headers["content-type"], "image/jpeg")
            self.assertEqual(int(headers["content-length"]), len(expected))
            self.assertTrue(content.startswith(b"\xff\xd8"))
            self.assertTrue(content.endswith(b"\xff\xd9"))
            self.assertEqual(content, expected)
            self.assertEqual(trailer, b"\r\n")

    def test_capture_pipeline_error_stops_http_service(self):
        mjpeg_server.capture_failure_reason = "not-negotiated"
        self.server_thread.join(timeout=2)

        self.assertFalse(self.server_thread.is_alive())
        self.assertEqual(len(self.server_errors), 1)
        self.assertIn("not-negotiated", str(self.server_errors[0]))
