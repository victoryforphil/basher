"""Local simulator transport: JSON lines with length-prefixed RGB payloads."""
import json
import subprocess


class BasherClient:
    def __init__(self, binary):
        self.proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def request(self, op, **args):
        message = json.dumps(dict(op=op, **args), allow_nan=False)
        self.proc.stdin.write((message + "\n").encode())
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("Basher exited before replying")
        reply = json.loads(line)
        if "error" in reply:
            raise ValueError(reply["error"])
        return reply

    def frame(self, width, height):
        reply = self.request("render", width=width, height=height)
        data = self.proc.stdout.read(reply["bytes"])
        if len(data) != reply["bytes"]:
            raise RuntimeError("incomplete FPV frame")
        return data

    def close(self):
        if not self.proc.stdin.closed:
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc.wait()
