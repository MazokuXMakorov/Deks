"""Headless checks for stage, preferences and both streaming adapters."""

import json
import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QByteArray, QObject, Signal
from PySide6.QtWidgets import QApplication
import companion
from providers import endpoint, parse_event


class Reply(QObject):
    readyRead = Signal()
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.data = QByteArray()

    def readAll(self):
        data, self.data = self.data, QByteArray()
        return data

    def feed(self, data):
        self.data.append(data)
        self.readyRead.emit()

    def abort(self):
        self.finished.emit()

    def error(self):
        return False

    def attribute(self, _):
        return 200


class Network:
    def post(self, request, body):
        self.address = request.url().toString()
        self.authentication = bytes(request.rawHeader("Authorization"))
        self.payload = json.loads(bytes(body))
        self.reply = Reply()
        return self.reply


def main():
    app = QApplication([])
    with tempfile.TemporaryDirectory() as scratch:
        companion.STATE_FILE = Path(scratch) / "state.json"
        chat = companion.Chat(companion.DEFAULTS | {"messages": []})
        avatar = companion.Avatar(chat)
        chat.avatar = avatar
        avatar.show()
        chat.show()
        app.processEvents()
        avatar.change_size(460)
        assert avatar.width() == 460 and chat.stage.isVisible()
        chat.toggle_fullscreen()
        assert chat.isFullScreen() and not avatar.isVisible()
        chat.exit_fullscreen()
        assert not chat.isFullScreen() and avatar.isVisible()
        chat.state["theme"].update(font_size=15, transparency=30, width=950)
        chat.update_theme(resize=True)
        assert chat.width() == 950 and chat.font().pointSize() == 15
        chat.preview_reaction("embarrassed")
        assert chat.mood == "embarrassed"

        chat.network = Network()
        chat.input.setText("Greetings")
        chat.request()
        assert chat.network.address == "http://127.0.0.1:11434/api/chat"
        assert chat.network.payload["options"]["num_ctx"] == 4096
        chat.network.reply.feed(b'{"message":{"content":"[emotion:excited]"},"done":false}\n')
        assert chat.mood == "excited"
        chat.network.reply.feed(b'{"message":{"content":" Hello!"},"done":true}\n')
        chat.network.reply.finished.emit()
        assert chat.state["messages"][-1]["content"] == "Hello!"

        chat.state.update(provider="openrouter", connections={"openrouter": {"model": "example/model"}})
        address = "https://openrouter.ai/api/v1/chat/completions"
        chat.session_keys[("openrouter", address)] = "test-secret"
        chat.input.setText("<example>")
        chat.request()
        assert chat.network.address == address
        assert chat.network.authentication == b"Bearer test-secret"
        assert chat.network.payload["model"] == "example/model"
        assert "options" not in chat.network.payload
        chat.network.reply.feed(b': ping\r\ndata: {"choices":[{"delta":{"content":"[emotion:angry] Geez"}}]}\r\n')
        chat.network.reply.feed(b'data: [DONE]\n\n')
        chat.network.reply.finished.emit()
        assert chat.state["messages"][-1]["content"] == "Geez"
        assert chat.mood == "angry"
        raw = companion.STATE_FILE.read_text()
        assert "test-secret" not in raw
        assert json.loads(raw)["theme"]["font_size"] == 15

        chat.input.setText("Again")
        chat.request()
        chat.network.reply.feed(b'data: {"error":{"message":"wrong test-secret"}}\n')
        chat.network.reply.finished.emit()
        assert chat.status.text() == "wrong [redacted]"
        assert chat.input.text() == "Again"

        exact = "https://api.lorebary.com/literouter"
        assert endpoint("lorebary", exact) == exact
        assert endpoint("custom", "https://gateway.example/v1") == "https://gateway.example/v1/chat/completions"
        try:
            endpoint("custom", "http://gateway.example/v1")
        except ValueError:
            pass
        else:
            raise AssertionError("Expected a secure remote endpoint")
        assert parse_event("custom", b'{"choices":[{"message":{"content":"plain response"}}]}').done

    print("Deks headless smoke check passed.")


if __name__ == "__main__":
    main()
