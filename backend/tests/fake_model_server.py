"""A test double for a local model server. It speaks the Ollama and the
OpenAI-compatible HTTP protocols, but contains no model: `reply` decides what it says."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def cite_first_source(request):
    """Default behaviour: repeat the first source and cite it."""
    match = re.search(r'<source id="1"[^>]*>(.*?)</source>', request["messages"][-1]["content"], re.S)
    return [match.group(1).strip()[:300], " [1]"] if match else ["No sources given."]


class FakeModelServer:
    def __init__(self):
        self.models = ["test-text:latest", "test-vision:latest"]
        self.reset()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def send_json(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/api/tags":
                    self.send_json(200, {"models": [{"name": m} for m in outer.models]})
                elif self.path == "/v1/models":
                    self.send_json(200, {"data": [{"id": m} for m in outer.models]})
                else:
                    self.send_json(404, {"error": "not found"})

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(request)
                if request["model"] not in outer.models:
                    return self.send_json(404, {"error": f"model '{request['model']}' not found"})
                ollama = self.path == "/api/chat"
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                try:
                    for part in outer.reply(request):
                        for line in (self.ollama(part) if ollama else self.openai(part)):
                            self.chunk(line)
                        time.sleep(outer.delay)
                    if outer.drop_connection:
                        self.close_connection = True
                        return self.connection.close()
                    self.chunk(json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop"}) + "\n"
                               if ollama else 'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
                    self.wfile.write(b"0\r\n\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def chunk(self, text):
                data = text.encode()
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()

            def ollama(self, part):
                if isinstance(part, dict):
                    message = {"role": "assistant", "content": "", "tool_calls": [{"function": part}]}
                else:
                    message = {"role": "assistant", "content": part}
                yield json.dumps({"message": message, "done": False}) + "\n"

            def openai(self, part):
                def event(delta):
                    return "data: " + json.dumps({"choices": [{"index": 0, "delta": delta}]}) + "\n\n"
                if not isinstance(part, dict):
                    yield event({"content": part})
                    return
                args = json.dumps(part["arguments"])
                yield event({"tool_calls": [{"index": 0, "id": "call_1", "function": {"name": part["name"], "arguments": ""}}]})
                yield event({"tool_calls": [{"index": 0, "function": {"arguments": args[:4]}}]})
                yield event({"tool_calls": [{"index": 0, "function": {"arguments": args[4:]}}]})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def reset(self):
        self.requests = []
        self.reply = cite_first_source
        self.delay = 0
        self.drop_connection = False
