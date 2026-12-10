# Publishing Deks

This guide covers updates and tagged releases for [MazokuXMakorov/Deks](https://github.com/MazokuXMakorov/Deks). For development setup and pull requests, see [Contributing to Deks](../CONTRIBUTING.md).

## Review a change before publishing

1. Review the files changed by the pull request or commit. Include only redistributable assets and document their source and license. Keep personal avatars, Blender originals, chat history, API keys, model files, and private logs outside Git.
2. From the repository root, check both shell scripts and run the headless suite:

   ```bash
   bash -n start-companion.sh
   bash -n install-desktop.sh
   python3 -m py_compile *.py tests/smoke.py
   QT_QPA_PLATFORM=offscreen python3 tests/smoke.py
   ```

3. Check the [GitHub Actions results](https://github.com/MazokuXMakorov/Deks/actions) for the exact commit. For a release, also try a clean clone on Fedora KDE. Check launching from the terminal and application menu, resizing the floating avatar, switching fullscreen, previewing a reaction, and sending a live Ollama message. Test affected remote providers separately with your own credentials.
4. Update the [README](../README.md) if the change affects setup, supported features, or contributor instructions. Use sample messages and the built-in avatar for public screenshots.

## Publish a tagged release

1. In [GitHub Releases](https://github.com/MazokuXMakorov/Deks/releases), draft a release and create a version tag such as `v0.1.0` at the tested commit on `main`.
2. Summarize changes, installation steps, and any relevant limitations. Link to the setup guide and distinguish local tests from CI results if they cover different behavior.
3. Preview the release, check that the tag points to the intended commit, and publish it. GitHub provides source archives for the tag. If you attach a packaged build, verify its staged contents and test the extracted archive first.

## Keep contribution entry points current

Check the [bug and feature templates](../.github/ISSUE_TEMPLATE) when the setup or diagnostic information changes. Use focused starter issues with a reproducible baseline and a clear expected outcome. Keep larger ideas such as voice or live 3D open for design discussion before implementation.
