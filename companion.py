#!/usr/bin/env python3
"""Deks desktop companion."""
import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, QSizeF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QCursor, QDesktopServices, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QSizePolicy,
    QSplitter, QVBoxLayout, QWidget,
)

from chat_ui import THEME, Transcript, apply_theme, color
from providers import PROVIDERS, endpoint, parse_event, request_body
from settings_ui import connection, edit_settings

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "desktop-companion"
STATE_FILE = DATA_DIR / "state.json"
FAST_MODEL = "qwen3:4b"
CHARACTER_NAME = "Aemeath" if (ROOT / "sprites" / "motions" / "neutral").is_dir() else "Mika"
DEFAULT_PERSONA = "You are {}, a small desktop companion. Match the user's tone and favor concise replies."
DEFAULTS = {
    "name": CHARACTER_NAME,
    "model": FAST_MODEL,
    "context": 4096,
    "recent_turns": 8,
    "reply_tokens": 384,
    "avatar_size": 340,
    "persona": DEFAULT_PERSONA.format(CHARACTER_NAME),
    "memory": "",
    "messages": [],
    "theme": THEME,
    "provider": "ollama",
    "connections": {},
}
MOODS = ("neutral", "happy", "excited", "sad", "surprised", "annoyed", "thinking", "embarrassed", "angry")
ROBOT_COLORS = {
    "happy": "#b8ffbb",
    "excited": "#ffe18f",
    "sad": "#a5c9ff",
    "surprised": "#fff6c2",
    "annoyed": "#ff9d9f",
    "angry": "#ff786f",
    "embarrassed": "#ffb0db",
    "thinking": "#c3b0ff",
}
MOOD_PREFIX = "[emotion:"
MOOD_FORMAT = re.compile(r"^\[emotion:\s*([a-z]+)\s*\]", re.IGNORECASE)
MOOD_CUES = (
    ("embarrassed", r"\b(i'm embarrassed|how embarrassing|i'm blushing|that's awkward)\b|😳"),
    ("angry", r"\b(i'm furious|i'm angry|that makes me angry)\b|😡"),
    ("sad", r"\b(i'm sorry|i am sorry|that sounds (?:painful|hard|rough)|my condolences)\b|😢|💔"),
    ("surprised", r"\b(no way|i didn't expect|wait, really|oh wow|i'm surprised)\b|😮|😲"),
    ("excited", r"\b(so excited|can't wait|that's amazing|woohoo|congratulations)\b|🎉|🤩"),
    ("annoyed", r"\b(i'm (?:annoyed|frustrated)|that gets on my nerves|ugh)\b|😤|😠"),
    ("happy", r"\b(i'm (?:glad|happy)|so happy|that's wonderful|that's great|yay|haha)\b|😊|😄|❤️"),
    ("thinking", r"\b(let me think|i wonder|hmm)\b|🤔"),
)


def read_mood_prefix(text, final=False):
    """Return the tone and visible text, or None while a split tag is incomplete."""
    stripped = text.lstrip()
    if match := MOOD_FORMAT.match(stripped):
        tone = match[1].lower()
        if tone == "overjoyed":
            tone = "excited"
        return tone if tone in MOODS else None, stripped[match.end():].lstrip()
    if not final and len(stripped) < 32:
        lead = stripped.lower()
        if MOOD_PREFIX.startswith(lead) or (
            lead.startswith(MOOD_PREFIX) and "]" not in lead and "\n" not in lead
        ):
            return None
    return None, text


def infer_mood(reply):
    start = reply[:360].replace("’", "'").lower()
    return next((mood for mood, cue in MOOD_CUES if re.search(cue, start)), "neutral")


class Chat(QWidget):
    def __init__(self, state):
        super().__init__()
        self.setWindowTitle("Deks")
        self.setObjectName("deksChat")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.state = DEFAULTS | state
        self.state["theme"] = THEME | self.state["theme"]
        self.session_keys = {}
        self.network = QNetworkAccessManager(self)
        self.network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.reply = None
        self.pending = ""
        self.answer = ""
        self.buffer = b""
        self.done = False
        self.error = ""
        self.mood = "neutral"
        self.mood_at = time.monotonic()
        self.last_text_at = 0.0
        self.avatar = None
        self.transcript = Transcript()
        self.input = QLineEdit(placeholderText="Write a message…")
        self.send = QPushButton("Send")
        self.send.setObjectName("sendButton")
        self.stop = QPushButton("Stop")
        self.stop.setEnabled(False)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setObjectName("chatHeading")
        self.heading.setStyleSheet("font-size: 20px;")
        self.full_button = QPushButton("Fullscreen")
        settings = QPushButton("Settings")
        settings.clicked.connect(self.settings)
        self.full_button.clicked.connect(self.toggle_fullscreen)

        top = QHBoxLayout()
        top.addWidget(self.heading, 1)
        top.addWidget(settings)
        top.addWidget(self.full_button)
        row = QHBoxLayout()
        row.addWidget(self.input, 1)
        row.addWidget(self.stop)
        row.addWidget(self.send)

        panel = QWidget()
        conversation = QVBoxLayout(panel)
        conversation.setContentsMargins(2, 1, 0, 1)
        conversation.addWidget(self.transcript, 1)
        conversation.addWidget(self.status)
        conversation.addLayout(row)
        self.divider = QSplitter()
        self.stage = Avatar(self, embedded=True)
        self.divider.addWidget(self.stage)
        self.divider.addWidget(panel)
        self.divider.setChildrenCollapsible(False)
        self.divider.setStretchFactor(0, 2)
        self.divider.setStretchFactor(1, 3)
        self.divider.setSizes([370, 550])
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.divider, 1)
        self.send.clicked.connect(self.request)
        self.input.returnPressed.connect(self.request)
        self.stop.clicked.connect(self.cancel)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.exit_fullscreen)
        self.refresh()
        self.update_theme(resize=True)

    def update_theme(self, resize=False):
        apply_theme(self, self.state["theme"])
        if resize and not self.isFullScreen():
            self.resize(self.state["theme"]["width"], self.state["theme"]["height"])
        self.update()

    def paintEvent(self, _event):
        theme = self.state["theme"]
        background = QColor(color(theme, "background"))
        background.setAlpha(255 - round(255 * theme["transparency"] / 100))
        painter = QPainter(self)
        painter.fillRect(self.rect(), background)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            if self.avatar:
                self.avatar.hide()
            self.showFullScreen()
            self.full_button.setText("Exit fullscreen")
            self.update_theme()

    def exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            if self.avatar:
                self.avatar.show()
            self.full_button.setText("Fullscreen")
            self.update_theme()

    def closeEvent(self, event):
        self.exit_fullscreen()
        super().closeEvent(event)

    def provider_label(self):
        name = self.state["provider"]
        return f'{PROVIDERS[name][0]} · {connection(self.state, name)["model"]}'

    def set_mood(self, mood):
        if self.mood != mood:
            self.mood = mood
            self.mood_at = time.monotonic()

    def refresh(self):
        self.transcript.clear()
        for message in self.state["messages"]:
            self.append_message(message["role"], message["content"])
        self.heading.setText(self.state["name"])
        self.status.setText(self.provider_label())

    def append_message(self, role, message):
        name = "You" if role == "user" else self.state["name"]
        self.transcript.append(name, role, message)

    def save(self, state):
        temporary_path = None
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=STATE_FILE.parent, delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(state, temporary, ensure_ascii=False, indent=2)
                temporary.flush()
                os.fsync(temporary.fileno())
            temporary_path.replace(STATE_FILE)
            return True
        except OSError as exc:
            self.status.setText(f"Could not save locally. {exc}")
            return False
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def request(self):
        if self.reply is not None or not (message := self.input.text().strip()):
            return
        system_text = self.state["persona"].strip()
        if memory := self.state["memory"].strip():
            system_text = f"{system_text}\n\nPinned memory\n{memory}".strip()
        direction = (
            "Start every reply with one emotion tag, then one space and your reply. "
            "Allowed tags are " + ", ".join(f"[emotion:{mood}]" for mood in MOODS) + ". "
            "Pick the tag for the feeling you are expressing, and make the wording match that feeling. "
            "For example, '[emotion:excited] You did it! Tell me how it happened.' "
            "Do not explain the tag. Speak as your character and keep casual exchanges brief."
        )
        messages = [{"role": "system", "content": f"{system_text}\n\n{direction}".strip()}]
        turns = self.state["recent_turns"]
        messages.extend(self.state["messages"][-2 * turns:] if turns else self.state["messages"])
        messages.append({"role": "user", "content": message})
        provider = self.state["provider"]
        profile = connection(self.state, provider)
        try:
            address = endpoint(provider, profile["url"])
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        if not profile["model"]:
            self.status.setText("Set a model ID in Settings → Connection.")
            return
        payload = request_body(provider, profile["model"], messages, self.state["context"], self.state["reply_tokens"])
        request = QNetworkRequest(QUrl(address))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        if provider != "ollama":
            request.setRawHeader(b"Accept", b"text/event-stream, application/json")
        token = self.session_keys.get((provider, address)) or os.environ.get(profile["key_env"], "")
        if token and "\n" not in token and "\r" not in token:
            request.setRawHeader(b"Authorization", ("Bearer " + token).encode("utf-8"))
        self.active_provider = provider
        self.active_token = token
        request.setTransferTimeout(120000)
        self.pending, self.answer, self.buffer = message, "", b""
        self.done, self.error = False, ""
        self.request_at = time.monotonic()
        self.first_text_at = None
        self.last_text_at = 0.0
        self.tag_buffer = ""
        self.read_tag = True
        self.model_mood = None
        self.metrics = {}
        self.set_mood("thinking")
        self.input.clear()
        self.append_message("user", message)
        self.append_message("assistant", "")
        self.send.setEnabled(False)
        self.stop.setEnabled(True)
        self.status.setText(f"Waiting for {PROVIDERS[provider][0]}…")
        self.reply = self.network.post(request, QByteArray(json.dumps(payload).encode("utf-8")))
        self.reply.readyRead.connect(self.read_stream)
        self.reply.finished.connect(self.finish)

    def read_stream(self, final=False):
        self.buffer += bytes(self.reply.readAll())
        *lines, self.buffer = self.buffer.split(b"\n")
        if final and self.buffer.strip():
            lines.append(self.buffer)
            self.buffer = b""
        for line in lines:
            if line.strip():
                self.read_event(line)

    def read_event(self, line):
        event = parse_event(self.active_provider, line)
        if event.error:
            self.error = event.error.replace(self.active_token, "[redacted]") if self.active_token else event.error
            return
        self.done |= event.done
        if event.metrics:
            self.metrics.update(event.metrics)
        self.show_chunk(event.text, final=event.done)

    def show_chunk(self, chunk, final=False):
        if self.read_tag:
            self.tag_buffer += chunk
            parsed = read_mood_prefix(self.tag_buffer, final=final)
            if parsed is None:
                return
            self.model_mood, chunk = parsed
            self.tag_buffer = ""
            self.read_tag = False
            if self.model_mood:
                self.set_mood(self.model_mood)
        if not self.answer and self.model_mood:
            chunk = chunk.lstrip()
        if not chunk:
            return
        self.answer += chunk
        self.last_text_at = time.monotonic()
        if self.first_text_at is None and self.answer.strip():
            self.first_text_at = self.last_text_at
        self.set_mood(self.model_mood or infer_mood(self.answer))
        self.status.setText("Replying…")
        self.transcript.append_chunk(chunk)

    def show_reply_timing(self):
        details = [self.provider_label()]
        if self.first_text_at is not None:
            details.append(f"first text {self.first_text_at - self.request_at:.1f}s")
        load = self.metrics.get("load_duration", 0)
        if isinstance(load, (int, float)) and load >= 1_000_000_000:
            details.append(f"model load {load / 1e9:.1f}s")
        duration, count = (self.metrics.get(key, 0) for key in ("eval_duration", "eval_count"))
        if isinstance(duration, (int, float)) and isinstance(count, (int, float)) and duration > 0:
            details.append(f"{count * 1e9 / duration:.1f} tokens/s")
        if self.metrics.get("done_reason") == "length":
            details.append("reply limit reached")
        self.status.setText(" · ".join(details))

    def cancel(self):
        if self.reply is not None:
            self.error = "Reply stopped."
            self.reply.abort()

    def finish(self):
        self.read_stream(final=True)
        reply, self.reply = self.reply, None
        self.send.setEnabled(True)
        self.stop.setEnabled(False)
        if self.done and self.answer.strip() and not self.error:
            self.state["messages"].extend([
                {"role": "user", "content": self.pending},
                {"role": "assistant", "content": self.answer},
            ])
            self.refresh()
            if self.save(self.state):
                self.show_reply_timing()
        else:
            self.set_mood("neutral")
            self.refresh()
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if status and 300 <= status < 400:
                failure = "The provider redirected this request. Enter the final endpoint URL."
            elif reply.error():
                failure = f"{self.provider_label()} could not complete the request"
                failure += f" (HTTP {status})." if status else ". Check the endpoint and connection."
            else:
                failure = "The provider returned no complete reply."
            self.status.setText(self.error or failure)
            if not self.input.text():
                self.input.setText(self.pending)
        reply.deleteLater()

    def settings(self):
        if self.reply is not None:
            self.status.setText("Finish or stop the reply before changing settings.")
            self.show()
            return
        edit_settings(self)

    def preview_reaction(self, mood):
        if self.reply is not None:
            return
        self.mood = mood
        self.mood_at = time.monotonic()


def open_folder(path):
    path.mkdir(parents=True, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class Avatar(QWidget):
    def __init__(self, chat, embedded=False):
        flags = (
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(None, Qt.WindowType.Widget if embedded else flags)
        self.chat = chat
        self.embedded = embedded
        self.setWindowTitle("Desktop Companion")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if embedded:
            self.setObjectName("avatarStage")
            self.setMinimumWidth(175)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            self.setToolTip("Right-click to preview a reaction")
            sprites = DATA_DIR / "sprites"
            if not sprites.is_dir() or not any(sprites.iterdir()):
                sprites = ROOT / "sprites"
            self.frames = self.load_frames(sprites)
            self.expressions = {
                path.stem: frame for path in (sprites / "expressions").glob("*.png")
                if not (frame := QPixmap(str(path))).isNull()
            }
            self.motion = {
                mood: frames for mood in (*MOODS, "blink", "speaking")
                if (frames := self.load_frames(sprites / "motions" / mood))
            }
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.setToolTip("Drag to move · Ctrl+scroll to resize · Right-click for options")
            self.chat_button = QPushButton("Chat", self)
            self.chat_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.chat_button.clicked.connect(self.open_chat)
            self.chat_button.hide()
            self.change_size(chat.state["avatar_size"], save=False)
            self.frames, self.expressions, self.motion = chat.stage.frames, chat.stage.expressions, chat.stage.motion
        self.pose = self.previous_pose = "neutral"
        self.pose_at = time.monotonic()
        self.tick = 0
        self.timer = QTimer(self, interval=40 if self.motion else 83)
        self.timer.timeout.connect(self.advance)
        self.timer.start()

    def advance(self):
        if not self.isVisible():
            return
        self.tick = (self.tick + 1) % (len(self.frames) if len(self.frames) > 1 else 144)
        self.update()

    @staticmethod
    def load_frames(folder):
        return [
            frame for path in sorted(folder.glob("frame-*.png"))
            if not (frame := QPixmap(str(path))).isNull()
        ]

    def change_size(self, size, save=True):
        screen = self.screen().availableGeometry()
        maximum = max(160, min(720, screen.width() - 24, screen.height() - 24))
        size = max(160, min(maximum, size))
        self.setFixedSize(size, size)
        self.chat_button.setGeometry((size - 68) // 2, size - 35, 68, 29)
        if save:
            self.chat.state["avatar_size"] = size
            if not self.chat.save(self.chat.state):
                self.open_chat()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if not self.embedded and event.modifiers() & Qt.KeyboardModifier.ControlModifier and delta:
            self.change_size(self.width() + (32 if delta > 0 else -32))
            event.accept()
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        if not self.embedded and event.button() == Qt.MouseButton.LeftButton:
            self.windowHandle().startSystemMove()

    def enterEvent(self, event):
        if not self.embedded:
            self.chat_button.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.embedded:
            self.chat_button.hide()
        super().leaveEvent(event)

    def open_chat(self):
        if not self.chat.isFullScreen():
            self.chat.showNormal()
        self.chat.raise_()
        self.chat.activateWindow()
        self.chat.input.setFocus()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        if not self.embedded:
            menu.addAction("Open chat", self.open_chat)
            sizes = menu.addMenu("Avatar size")
            for label, size in (("Small", 220), ("Medium", 340), ("Large", 460), ("Extra large", 580)):
                action = sizes.addAction(f"{label} · {size} px")
                action.setCheckable(True)
                action.setChecked(self.width() == size)
                action.triggered.connect(lambda _checked=False, size=size: self.change_size(size))
        reactions = menu.addMenu("Preview reaction")
        for mood in MOODS:
            action = reactions.addAction(mood.capitalize())
            action.triggered.connect(lambda _checked=False, mood=mood: self.chat.preview_reaction(mood))
        menu.addAction("Settings", self.chat.settings)
        menu.addAction("Open app folder", lambda: open_folder(ROOT))
        menu.addAction("Open data folder", lambda: open_folder(DATA_DIR))
        menu.addAction("Open avatar folder", lambda: open_folder(DATA_DIR / "sprites"))
        menu.addSeparator()
        menu.addAction("Quit companion", QApplication.instance().quit)
        menu.exec(QCursor.pos())

    def expression_at(self, now):
        if self.chat.reply is not None:
            if self.chat.mood == "neutral" and now - self.chat.last_text_at < 0.45:
                if self.tick % 3 != 0:
                    return "speaking"
            return self.chat.mood
        if now - self.chat.mood_at < 12 and self.chat.mood != "neutral":
            return self.chat.mood
        return "blink" if self.tick % 49 == 17 else "neutral"

    def paint_frame(self, painter, frame, bob=0.0):
        bounds = self.size() - QSize(6, 6)
        size = frame.size().scaled(bounds, Qt.AspectRatioMode.KeepAspectRatio)
        origin = QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2 + bob)
        painter.drawPixmap(QRectF(origin, QSizeF(size)), frame, QRectF(frame.rect()))

    def current_motion(self, elapsed, mood):
        if self.chat.reply is not None and mood == "thinking":
            elapsed = min(1.4, elapsed)
        frames = self.motion.get(mood)
        if frames and mood != "neutral" and elapsed < 2.3:
            peak = len(frames) // 2
            if elapsed < .5:
                index = min(peak, int(elapsed * (peak + 1) / .5))
            elif elapsed < 1.55:
                index = peak
            else:
                index = min(len(frames) - 1, peak + int((elapsed - 1.55) * len(frames) / .85))
            return frames[index]
        now = time.monotonic()
        if self.chat.reply is None and self.motion.get("blink") and now % 5.6 < .14:
            return self.motion["blink"][0]
        if (self.chat.reply is not None and mood == "neutral" and self.motion.get("speaking")
                and now - self.chat.last_text_at < .42 and int(now * 9) % 2):
            return self.motion["speaking"][0]
        idle = self.motion.get("neutral", [])
        if idle:
            return idle[int(now * 5) % len(idle)]
        return None

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        if self.embedded:
            base = QColor(self.chat.state["theme"]["stage"])
            if not base.isValid():
                base = QColor(THEME["stage"])
            base.setAlpha(255 - round(255 * self.chat.state["theme"]["transparency"] / 100))
            gradient = QLinearGradient(0, 0, self.width(), self.height())
            gradient.setColorAt(0, base.lighter(155))
            gradient.setColorAt(.7, base)
            gradient.setColorAt(1, base.darker(165))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gradient)
            painter.drawRoundedRect(QRectF(self.rect()), 13, 13)
        if frame := self.current_motion(time.monotonic() - self.chat.mood_at, self.chat.mood):
            self.paint_frame(painter, frame)
            return
        if "neutral" in self.expressions:
            now = time.monotonic()
            pose = self.expression_at(now)
            if pose != self.pose:
                self.previous_pose, self.pose = self.pose, pose
                self.pose_at = now
            elapsed = now - self.pose_at
            bob = 1.8 * math.sin(math.tau * self.tick / 48)
            neutral = self.expressions["neutral"]
            quick = {"blink", "speaking"}
            if elapsed < 0.16 and not quick.intersection((self.pose, self.previous_pose)):
                self.paint_frame(painter, self.expressions.get(self.previous_pose, neutral), bob)
                painter.setOpacity(elapsed / 0.16)
            self.paint_frame(painter, self.expressions.get(self.pose, neutral), bob)
            return
        if self.frames:
            frame = self.frames[self.tick % len(self.frames)]
            bob = 1.6 * math.sin(math.tau * self.tick / 48) if len(self.frames) == 1 else 0
            self.paint_frame(painter, frame, bob)
            return

        self.paint_robot(painter)

    def paint_robot(self, painter):
        side = min(self.width(), self.height())
        painter.translate((self.width() - side) / 2, (self.height() - side) / 2)
        painter.scale(side / 180, side / 180)
        bob = 4 * math.sin(math.tau * self.tick / 36)
        emotion = self.expression_at(time.monotonic())
        accent = QColor(ROBOT_COLORS.get(emotion, "#d9ffeb"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(31, 19, 65, 70))
        painter.drawEllipse(QRectF(46, 150, 88, 12))
        painter.translate(0, bob)
        painter.setPen(QPen(QColor("#c1aeff"), 4))
        painter.drawLine(QPointF(90, 51), QPointF(99, 29))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawEllipse(QRectF(92, 20, 14, 14))
        body = QLinearGradient(42, 47, 139, 145)
        body.setColorAt(0, QColor("#eee7ff"))
        body.setColorAt(1, QColor("#8464e8"))
        painter.setBrush(body)
        painter.drawRoundedRect(QRectF(27, 46, 126, 99), 35, 35)
        painter.setBrush(QColor("#262044"))
        painter.drawRoundedRect(QRectF(40, 57, 100, 68), 24, 24)
        painter.setBrush(accent)
        heights = {"blink": 3, "happy": 12, "excited": 22, "sad": 12, "surprised": 26,
                   "annoyed": 9, "angry": 9, "embarrassed": 13}
        height = heights.get(emotion, 18)
        for x in (65, 105):
            width = 14 if emotion == "surprised" else 10
            offset = -4 if emotion == "thinking" and x == 105 else 0
            painter.drawRoundedRect(QRectF(x, 84 + offset - height / 2, width, height), 5, 5)
        if emotion in {"surprised", "speaking"}:
            size = 10 if emotion == "surprised" else 6
            painter.drawEllipse(QRectF(90 - size / 2, 100, size, size))
        else:
            curve = {"happy": 9, "excited": 14, "sad": -8, "annoyed": -4, "angry": -9,
                     "embarrassed": 4}.get(emotion, 0)
            smile = QPainterPath(QPointF(80, 102))
            smile.quadTo(90, 102 + curve, 100, 102)
            painter.setPen(QPen(accent, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(smile)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#e6daff"))
        painter.drawRoundedRect(QRectF(64, 134, 52, 4), 2, 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Select an installed Ollama model and save the selection.")
    parser.add_argument("--chat", action="store_true", help="Open the main Deks window on launch.")
    options = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Deks")
    app.setDesktopFileName("deks")
    app.setQuitOnLastWindowClosed(False)
    state = DEFAULTS | {"messages": []}
    load_error = ""
    if STATE_FILE.exists():
        try:
            saved = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            state.update(saved)
        except (OSError, ValueError, TypeError) as exc:
            load_error = f"Could not read your local chat data. {exc}"
    if CHARACTER_NAME == "Aemeath" and state["name"] == "Mika" and state["persona"] == DEFAULT_PERSONA.format("Mika"):
        state.update(name=CHARACTER_NAME, persona=DEFAULTS["persona"])
    if options.model:
        state["model"] = options.model
        state["provider"] = "ollama"
        profile = connection(state, "ollama")
        state["connections"] = state["connections"] | {"ollama": profile | {"model": options.model}}
    chat = Chat(state)
    state = chat.state
    if options.model and not load_error:
        chat.save(state)
    avatar = Avatar(chat)
    chat.avatar = avatar
    avatar.show()
    if load_error or options.chat:
        avatar.open_chat()
    if load_error:
        chat.status.setText(load_error)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
