"""Editable Deks preferences with isolated provider profiles."""


from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFontComboBox, QFormLayout,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from chat_ui import THEME, color
from providers import PROVIDERS, endpoint

VARIABLES = {"openrouter": "OPENROUTER_API_KEY", "lorebary": "LOREBARY_API_KEY"}


def connection(state, provider):
    default_model = state["model"] if provider == "ollama" else ""
    return {"url": "", "model": default_model, "key_env": VARIABLES.get(provider, "")} | state["connections"].get(provider, {})


def numeric(low, high, value, special=""):
    field = QSpinBox()
    field.setRange(low, high)
    field.setValue(value)
    if special:
        field.setSpecialValueText(special)
    return field


def edit_settings(chat):
    state = chat.state
    dialog = QDialog(chat)
    dialog.setWindowTitle("Deks Settings")
    dialog.resize(620, 550)
    outer = QVBoxLayout(dialog)
    tabs = QTabWidget()
    outer.addWidget(tabs)
    forms = {}
    for label in ("Character", "Appearance", "Connection"):
        panel = QWidget()
        forms[label] = QFormLayout(panel)
        forms[label].setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        tabs.addTab(panel, label)

    name, persona, memory = QLineEdit(state["name"]), QPlainTextEdit(state["persona"]), QPlainTextEdit(state["memory"])
    recent = numeric(0, 500, state["recent_turns"], "All saved turns")
    limit = numeric(0, 4096, state["reply_tokens"], "Provider default")
    form = forms["Character"]
    for label, field in (("Name", name), ("Persona", persona), ("Pinned memory", memory),
                         ("Recent turns", recent), ("Max reply tokens", limit)):
        form.addRow(label, field)

    theme = state["theme"].copy()
    font = QFontComboBox()
    font.setCurrentFont(QFont(theme["font"]))
    font_size = numeric(8, 34, theme["font_size"])
    transparency = numeric(0, 80, theme["transparency"])
    transparency.setSuffix("%")
    width = numeric(580, 2400, theme["width"])
    height = numeric(390, 1600, theme["height"])
    form = forms["Appearance"]
    for label, field in (("Font", font), ("Font size", font_size), ("Transparency", transparency),
                         ("Window width", width), ("Window height", height)):
        form.addRow(label, field)
    for label, key in (("Text", "text"), ("Background", "background"), ("Accent", "accent"),
                       ("Your bubble", "user_bubble"), ("Character bubble", "assistant_bubble"), ("Stage", "stage")):
        button = QPushButton(color(theme, key))

        def pick(_checked=False, key=key, button=button):
            selected = QColorDialog.getColor(QColor(theme[key]), dialog)
            if selected.isValid():
                theme[key] = selected.name()
                button.setText(selected.name())

        button.clicked.connect(pick)
        form.addRow(label, button)
    reset = QPushButton("Reset appearance")

    def reset_theme(_checked=False, appearance_form=form):
        theme.update(THEME)
        font.setCurrentFont(QFont(theme["font"]))
        for field, key in ((font_size, "font_size"), (transparency, "transparency"), (width, "width"), (height, "height")):
            field.setValue(theme[key])
        for i, key in enumerate(("text", "background", "accent", "user_bubble", "assistant_bubble", "stage"), 5):
            appearance_form.itemAt(i, QFormLayout.ItemRole.FieldRole).widget().setText(theme[key])

    reset.clicked.connect(reset_theme)
    form.addRow(reset)

    provider = QComboBox()
    for key, (label, _) in PROVIDERS.items():
        provider.addItem(label, key)
    provider.setCurrentIndex(provider.findData(state["provider"]))
    url, model, token, key_env = (QLineEdit() for _ in range(4))
    token.setEchoMode(QLineEdit.EchoMode.Password)
    context = numeric(512, 1048576, state["context"])
    notice = QLabel()
    notice.setWordWrap(True)
    draft = {key: connection(state, key) for key in PROVIDERS}
    tokens = chat.session_keys.copy()
    active = provider.currentData()

    def stash():
        draft[active].update(url=url.text().strip(), model=model.text().strip(), key_env=key_env.text().strip())
        address = url.text().strip() or PROVIDERS[active][1]
        try:
            address = endpoint(active, address)
        except ValueError:
            pass
        if token.text():
            tokens[(active, address)] = token.text()
        else:
            tokens.pop((active, address), None)

    def load_fields(key):
        profile = draft[key]
        address = profile["url"] or PROVIDERS[key][1]
        try:
            address = endpoint(key, address)
        except ValueError:
            pass
        token.setText(tokens.get((key, address), ""))
        url.setText(profile["url"])
        url.setPlaceholderText(PROVIDERS[key][1] or "Paste the exact proxy URL")
        model.setText(profile["model"])
        model.setPlaceholderText("Provider model ID")
        key_env.setText(profile["key_env"])
        context.setEnabled(key == "ollama")
        notice.setText(
            "Chat stays on your machine with the default Ollama endpoint."
            if key == "ollama" else
            "Send uses this provider and shares the current prompt, pinned memory, and selected recent turns. "
            "Keys entered here last until Deks quits. Restart Deks with an environment variable to reuse a key."
        )

    def switch():
        nonlocal active
        stash()
        active = provider.currentData()
        load_fields(active)

    def clear_key_on_url_edit():
        token.clear()

    load_fields(active)
    provider.currentIndexChanged.connect(switch)
    url.textEdited.connect(clear_key_on_url_edit)
    form = forms["Connection"]
    for label, field in (("Provider", provider), ("Endpoint URL", url), ("Model ID", model),
                         ("API key for this session", token), ("API key environment variable", key_env),
                         ("Ollama context", context)):
        form.addRow(label, field)
    form.addRow(notice)

    error = QLabel()
    error.setWordWrap(True)
    outer.addWidget(error)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)

    def accept():
        stash()
        try:
            endpoint(active, draft[active]["url"])
        except ValueError as exc:
            tabs.setCurrentIndex(2)
            error.setText(str(exc))
            return
        if not draft[active]["model"]:
            tabs.setCurrentIndex(2)
            error.setText("Enter the model ID for this connection.")
            return
        variable = draft[active]["key_env"]
        if variable and not variable.isidentifier():
            tabs.setCurrentIndex(2)
            error.setText("Enter the name of an environment variable, without a dollar sign.")
            return
        dialog.accept()

    buttons.accepted.connect(accept)
    buttons.rejected.connect(dialog.reject)
    outer.addWidget(buttons)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return
    theme.update(font=font.currentFont().family(), font_size=font_size.value(), transparency=transparency.value(),
                 width=width.value(), height=height.value())
    chat.session_keys = tokens
    state.update(name=name.text().strip() or "Companion", persona=persona.toPlainText(), memory=memory.toPlainText(),
                 context=context.value(), recent_turns=recent.value(), reply_tokens=limit.value(), provider=active,
                 connections=draft, theme=theme, model=draft["ollama"]["model"] or state["model"])
    chat.refresh()
    chat.update_theme(resize=True)
    chat.save(state)
