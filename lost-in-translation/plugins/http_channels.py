"""HTTP-Kanäle.

Konvention: Eine Nachricht wird per HTTP POST an http://<host>:<port>/messages geschickt.
Der Body ist die UTF-8-JSON-Nachricht, Content-Type: application/json; charset=utf-8.
Der Empfänger antwortet mit 202 Accepted (die Nachricht wird danach verarbeitet)
oder mit 404 bei einem falschen Pfad.
"""

import logging
import queue
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from translator.abstractions import InputChannel, OutputChannel
from translator.errors import ChannelError


class HttpInputChannel(InputChannel):
    """Kleiner HTTP-Server. Empfangene Nachrichten kommen in eine Warteschlange für den Dienst."""

    def __init__(self, port, host="127.0.0.1", path="/messages"):
        self.host = host
        self.port = port
        self.path = path
        self.messages = queue.Queue()
        self.server = None

    def start(self):
        channel = self

        class RequestHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path != channel.path:
                    self.send_error(404, f"bitte POST {channel.path} verwenden")
                    return
                length = int(self.headers.get("Content-Length", 0))
                channel.messages.put(self.rfile.read(length))
                self.send_response(202)
                self.end_headers()

            def log_message(self, format, *args):
                pass  # nicht jeden einzelnen Request ins Log schreiben

        try:
            self.server = ThreadingHTTPServer((self.host, self.port), RequestHandler)
        except OSError as e:
            raise ChannelError(f"Port {self.host}:{self.port} kann nicht geöffnet werden: {e}")
        # der Server läuft im Hintergrund, der Dienst holt sich die Nachrichten aus der Warteschlange
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        logging.info("warte auf HTTP-Nachrichten unter http://%s:%s%s", self.host, self.port, self.path)

    def receive(self, timeout):
        try:
            return self.messages.get(timeout=timeout)
        except queue.Empty:
            return None

    def stop(self):
        if self.server is not None:
            self.server.shutdown()


class HttpOutputChannel(OutputChannel):
    """Schickt jede Nachricht per HTTP POST an die konfigurierte URL."""

    def __init__(self, url, timeout=30):
        self.url = url
        self.timeout = timeout

    def send(self, data, message_id):
        request = urllib.request.Request(self.url, data=data, method="POST",
                                         headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                logging.info("Nachricht %s an %s gesendet (HTTP %s)", message_id, self.url, response.status)
        except (urllib.error.URLError, OSError) as e:
            raise ChannelError(f"Nachricht konnte nicht an {self.url} gesendet werden: {e}")
