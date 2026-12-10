"""Theme settings and a selectable, scrollable conversation view."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

THEME = {
    "font": "Sans Serif", "font_size": 11, "text": "#f3f0fb",
    "background": "#171421", "accent": "#9e83ff", "user_bubble": "#302653",
    "assistant_bubble": "#242032", "stage": "#292039",
    "transparency": 0, "width": 920, "height": 630,
}


def color(theme, name):
    candidate = QColor(theme[name])
    return candidate.name() if candidate.isValid() else THEME[name]


class Transcript(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setObjectName("transcript")
        self.content = QWidget()
        self.stack = QVBoxLayout(self.content)
        self.stack.setContentsMargins(9, 7, 9, 10)
        self.stack.setSpacing(11)
        self.stack.addStretch()
        self.setWidget(self.content)
        self.current = None

    def clear(self):
        while self.stack.count() > 1:
            self.stack.takeAt(0).widget().deleteLater()
        self.current = None

    def append(self, name, role, text):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        bubble = QWidget()
        bubble.setObjectName("userBubble" if role == "user" else "assistantBubble")
        bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        body = QVBoxLayout(bubble)
        body.setContentsMargins(14, 10, 14, 11)
        body.setSpacing(4)
        title = QLabel(name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setObjectName("speaker")
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(title)
        body.addWidget(label)
        if role == "user":
            layout.addStretch(1)
        layout.addWidget(bubble, 5)
        if role != "user":
            layout.addStretch(1)
        self.stack.insertWidget(self.stack.count() - 1, row)
        self.current = label
        self.scroll_to_end()

    def append_chunk(self, text):
        if self.current:
            bar = self.verticalScrollBar()
            follow = bar.maximum() - bar.value() < 32
            self.current.setText(self.current.text() + text)
            if follow:
                self.scroll_to_end()

    def scroll_to_end(self):
        QTimer.singleShot(0, self, lambda: self.verticalScrollBar().setValue(self.verticalScrollBar().maximum()))


def apply_theme(window, theme):
    font = QFont(theme["font"])
    font.setPointSize(int(theme["font_size"]))
    window.setFont(font)
    fg, accent, user, assistant, stage = (
        color(theme, x) for x in ("text", "accent", "user_bubble", "assistant_bubble", "stage")
    )
    window.setStyleSheet(f"""
        QWidget#deksChat {{ color: {fg}; }}
        QScrollArea#transcript, QScrollArea#transcript > QWidget,
        QScrollArea#transcript > QWidget > QWidget {{ background: transparent; color: {fg}; }}
        QLabel {{ color: {fg}; background: transparent; }}
        QWidget#avatarStage {{ background: {stage}; border-radius: 12px; }}
        QWidget#userBubble {{ background: {user}; border-radius: 12px; }}
        QWidget#assistantBubble {{ background: {assistant}; border-radius: 12px; }}
        QLabel#speaker {{ color: {accent}; font-weight: bold; }}
        QLabel#chatHeading {{ font-weight: bold; }}
        QLineEdit {{ background: {assistant}; color: {fg}; border: 1px solid {stage};
                     border-radius: 9px; padding: 9px; }}
        QLineEdit:focus {{ border-color: {accent}; }}
        QPushButton {{ background: {assistant}; color: {fg}; border: 1px solid {stage};
                       border-radius: 8px; padding: 7px 12px; }}
        QPushButton:hover, QPushButton:focus {{ border-color: {accent}; }}
        QPushButton:disabled {{ color: #888498; }}
        QPushButton#sendButton {{ background: {accent}; color: #161127; font-weight: bold; }}
        QScrollArea#transcript {{ border: none; }}
    """)
