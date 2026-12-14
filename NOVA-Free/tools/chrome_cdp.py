
import websocket
import json
import time

class ChromeCDP:
    def __init__(self, host="127.0.0.1", port=9222):
        self.url = f"ws://{host}:{port}/devtools/page/"

    def _send(self, ws, method, params=None):
        msg = {
            "id": int(time.time() * 1000),
            "method": method,
            "params": params or {}
        }
        ws.send(json.dumps(msg))
        return ws.recv()

    def execute_js(self, ws_url, js):
        ws = websocket.create_connection(ws_url)
        result = self._send(ws, "Runtime.evaluate", {
            "expression": js
        })
        ws.close()
        return result
