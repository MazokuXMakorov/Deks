# Contributing to Deks

Contributions are welcome. You can help by testing on a different Linux desktop, improving the first-run instructions, reporting an avatar or chat bug, or opening a pull request.

## Set up a development copy

Fork the repository on GitHub and clone your fork. Substitute your username on the first line.

```bash
git clone https://github.com/YOUR-USERNAME/Deks.git
cd Deks
git switch -c descriptive-branch-name
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Fedora, you can use the system PySide6 package described in the README instead of a virtual environment. You need Ollama to try a live chat. The headless check uses a simulated response and needs neither Ollama nor Blender.

## Run the checks

```bash
bash -n start-companion.sh
bash -n install-desktop.sh
python -m py_compile *.py tests/smoke.py
QT_QPA_PLATFORM=offscreen python tests/smoke.py
```

For window-management or avatar changes, also launch the app in your desktop session and test dragging, resizing, opening chat, and quitting from the avatar menu. For changes to streaming or emotion handling, try both a reply that includes a tag and a reply where the model leaves it out. For Blender changes, tell reviewers which Blender version and render engine you used.

## Open an issue or pull request

1. Search the existing issues for similar work. For bigger changes, open a feature proposal so contributors can discuss scope.
2. Keep your pull request focused. Describe the problem, what changed, and how you tested it. Include an image or short clip if it makes a visual change easier to review.
3. Identify your distribution, desktop and session type when it affects the behavior. For local model performance, include the model tag, context size, and timing for a reply after model load.
4. Remove private content from screenshots and logs. Test with dummy messages and a separate `XDG_DATA_HOME` when possible.
5. Submit only code and assets you can contribute under the project's license. Include source and attribution for third-party materials and discuss license compatibility in the issue first.

Offer specific feedback, be respectful of other contributors, and keep reviews focused on the change.

## Starter issue ideas

| Idea | A small first contribution |
| --- | --- |
| Test another Linux desktop | Verify drag, resizing, and always-on-top on GNOME, another Wayland compositor, or X11. Document any differences with reproducible steps. |
| Improve sprite setup | Add a way to select an existing sprite directory and preview the available expressions. |
| Improve first-run help | Explain a stopped Ollama service or missing model with the exact local recovery command. |
| Improve emotion fallback | Add a reproducible example where the current response parser selects the wrong pose and propose a targeted fix. |
| Improve performance notes | Measure warm and cold replies with two local models and report the model tags, context, and GPU placement. |

For larger work such as audio, live lip sync, or real-time 3D, propose the user workflow and how to keep the existing PNG and local text chat paths working.
