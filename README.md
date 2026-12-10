# Deks

[![Headless smoke check](https://github.com/MazokuXMakorov/Deks/actions/workflows/checks.yml/badge.svg)](https://github.com/MazokuXMakorov/Deks/actions/workflows/checks.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Deks is an open-source desktop companion for Linux. Keep a resizable avatar on your desktop or open a fullscreen stage with streaming chat. Use the built-in robot or add your own animated avatar, and connect Deks to local Ollama or an OpenAI-compatible provider.

![Deks chat window showing Mika, the built-in robot, next to a sample conversation](docs/deks-chat.png)

[Install](#install-on-fedora-kde) · [Connect a model](#connect-a-model) · [Add an avatar](#add-your-own-avatar) · [Contribute](CONTRIBUTING.md)

## Install on Fedora KDE

Fedora KDE Plasma is the reference desktop. Deks uses Python 3.11 or newer and PySide6 6.6 or newer within the Qt 6 series. Blender is optional and is only used to create avatar assets.

```bash
sudo dnf install git python3-pyside6
git clone https://github.com/MazokuXMakorov/Deks.git
cd Deks
bash ./start-companion.sh --chat
```

Run `bash ./install-desktop.sh` to add **Deks** to the KDE application menu. Run it again if you move the source folder. You can also start Deks from any working directory by passing the full path to `start-companion.sh` to Bash.

<details>
<summary>Install PySide6 in a virtual environment</summary>

From the repository folder, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash ./start-companion.sh --chat
```

Use the activated environment when launching from a terminal. The KDE launcher uses the system Python on its `PATH`.

</details>

## Connect a model

Open **Settings → Connection** and choose a provider. Enter the model ID shown by that provider. Changes apply to the next message.

| Provider | Setup |
| --- | --- |
| Local Ollama | Use the default `http://127.0.0.1:11434/api/chat` and an installed model tag from `ollama list`. |
| OpenRouter | Use the default endpoint and an OpenRouter model ID. Supply a session key or set `OPENROUTER_API_KEY` before starting Deks. |
| LoreBary proxy | Enter the proxy's full HTTPS endpoint and model ID. Supply a key if the proxy requires one. |
| Custom OpenAI-compatible endpoint | Enter the HTTPS chat-completions endpoint, model ID, and a Bearer key if required. Deks expands a base URL ending in `/v1` to `/v1/chat/completions`. HTTP is supported on loopback. |

### Run with Ollama

If Ollama is installed, run `ollama list`. If it cannot connect, run `ollama serve` in a separate terminal. Pull a model if needed, then open Deks:

```bash
ollama pull qwen3:4b
bash ./start-companion.sh --chat
```

For a shortcut that downloads and selects `qwen3:4b` when needed, run `bash ./start-companion.sh --fast --chat`. To select another installed model, use its exact tag with `--model`, for example `bash ./start-companion.sh --model dolphin3:8b --chat`. Both options switch Deks to Ollama and save the model selection. [Install Ollama on Linux](https://docs.ollama.com/linux)

## Use and customize Deks

| Action | Control |
| --- | --- |
| Move or resize the floating avatar | Drag it, Ctrl+scroll over it, or choose **Avatar size** from the right-click menu. |
| Enter or leave fullscreen | Press **F11** to toggle the stage or **Esc** to leave fullscreen. Drag the divider to resize the avatar and chat panels. |
| Preview a reaction | Right-click the avatar or stage and choose **Preview reaction**. No model connection is needed. |
| Change the look | Use **Settings → Appearance** for fonts, text size, colors, bubbles, transparency, and window dimensions. |
| Customize the character | Use **Settings → Character** to edit the name, persona, pinned memory, recent turns, and reply length. |
| Find editable files | Right-click and choose **Open app folder**, **Open data folder**, or **Open avatar folder**. |

### Chat history and privacy

Deks saves settings and completed conversations in `${XDG_DATA_HOME:-$HOME/.local/share}/desktop-companion/state.json`. Close Deks and older companion builds before editing or backing up the shared state file. The default local Ollama profile sends chat to your machine. With a remote profile active, sending a message shares the message, persona, pinned memory, and selected recent turns with that provider.

The session API key stays in memory until Deks quits. If you use an environment variable, Deks saves its name in settings. Keep the state file private, especially when a proxy URL contains an access identifier. The defaults send up to eight recent turns and request up to 384 reply tokens. Ollama starts with a 4,096-token context. **All saved turns** still uses the provider's available context.

## Add your own avatar

Choose **Open avatar folder** from the avatar menu. Deks checks `sprites/` in your data folder first, then `sprites/` alongside `companion.py`. It uses the built-in robot when neither location contains a usable pack. Restart Deks after changing the images.

```text
sprites/
├── motions/
│   ├── neutral/frame-000001.png
│   └── happy/frame-000001.png
└── expressions/
    ├── neutral.png
    └── happy.png
```

- **Motion clips** use numbered transparent PNGs. Supported reaction folders are `happy`, `excited`, `embarrassed`, `angry`, `sad`, `annoyed`, `surprised`, and `thinking`. The `neutral` clip loops at idle. Put each reaction's strongest pose near the midpoint, where Deks holds it briefly.
- **Still expressions** use files such as `expressions/neutral.png` and `expressions/happy.png`. A simple `sprites/frame-*.png` loop also works. Use matching framing across images.
- **Blender export** starts with one transparent preview frame. Set an active camera in a copy of your Blender file and run the exporter from the Deks folder:

  ```bash
  blender --background --disable-autoexec "/path/to/character.blend" \
    --threads 2 --python-exit-code 1 --python render_sprites.py -- \
    --out avatar-preview --start 1 --end 1 --size 256
  ```

  Once the preview is framed correctly, choose a fresh output folder and increase the frame range. Deks plays the images directly. Only redistribute artwork and renders you have permission to share.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Deks reports that PySide6 is missing | Install `python3-pyside6` on Fedora or activate the virtual environment before running the launcher. |
| Ollama refuses the connection | Run `ollama list` and verify that Ollama is serving. Check the endpoint in **Settings → Connection**. |
| A local model is missing or slow | Match the tag from `ollama list`. The first reply can include model load time. Compare a warm reply and run `ollama ps` to check CPU/GPU placement. Try a smaller model or a shorter context if needed. |
| A proxy rejects the request | Check the full endpoint, credentials, model ID, and the provider's chat-completions support. |
| The avatar is hidden behind other windows | In KDE **Window Rules**, apply **Keep Above** to the **Desktop Companion** window. |
| A custom pack does not appear | Check the active sprite folder, supported mood names, PNG transparency, and restart Deks. |

## Development

| Path | Purpose |
| --- | --- |
| `companion.py` | Qt windows, conversation state, emotion handling, and avatar playback |
| `chat_ui.py` and `settings_ui.py` | Transcript, visual themes, and settings |
| `providers.py` | Request formats and streaming response parsing |
| `render_sprites.py` | Optional Blender export tool |
| `tests/smoke.py` | Headless UI, state, and simulated provider checks |
| `start-companion.sh` and `install-desktop.sh` | App launcher and KDE menu registration |

Run `QT_QPA_PLATFORM=offscreen python3 tests/smoke.py` to exercise the stage and streaming adapters with simulated responses. For a pull request, see the [contribution guide](CONTRIBUTING.md). Maintainers can follow the [publishing guide](docs/PUBLISHING.md).

Deks is released under the [MIT License](LICENSE). Model weights, provider services, and independently sourced avatars have their own terms.
