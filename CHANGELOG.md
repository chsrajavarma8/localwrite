# Changelog

All notable changes to LocalWrite. Versions follow [semantic versioning](https://semver.org/).

## 1.1.0 - 2026-12-23

### Added
- **LocalWrite update notice.** With **Check online for updates** turned on (off by default), LocalWrite asks GitHub for the latest release and shows a dismissible notice on the Home page with a link to download it. The status also appears in Settings. Nothing about you or your writing is sent.
- **Releases link** on the About page.

### Security and privacy
- Logs never include exception messages, which could quote the text being corrected. Tracebacks keep only the file, line, function and error type.
- The setup guide escapes the AI's sample answer and model names before showing them as rich text.
- LocalWrite looks for Ollama in its official install folders before `PATH`, and never uses an `ollama.exe` from the current folder.
- Dependency audit: no known vulnerabilities in PySide6-Essentials, requests or their dependencies.

### Changed
- The setup guide's system check shows Python and library checks only when LocalWrite runs from source; the installed app checks Windows and Ollama.
- Clearer wording: correct singular and plural ("1 model installed"), consistent "For example:" hints, and the online update setting now covers both Ollama and LocalWrite.
- The executable no longer bundles the unused `resources` folder (icons are drawn in code).
- Success and error marks (✓ / ✗) now render in the message colour instead of as colour emoji, and command names on the About page are no longer shown in a tiny font.
- Settings: the update row covers both Ollama and LocalWrite, and the Local AI engine section now says that your *text* is never sent online.

### Removed
- Unused code: an unread real-time counter and helper functions that nothing called.

### Developer
- `pyproject.toml` with the ruff lint configuration; the codebase passes `ruff check .`.
- New tests for the update check, the update notice and log privacy.

## 1.0.2 - 2026-12-22

### Fixed
- "AI error" right after selecting text when LocalWrite was set up before Ollama or a model was installed. LocalWrite now picks an installed model automatically (recommended `qwen2.5:3b` first) and remembers it; a model you chose is never changed.
- When the text couldn't be replaced and LocalWrite said "the corrected text is on your clipboard", Ctrl+V pasted the old clipboard instead (#1).

### Changed
- The installer installs for the current user only (no "all users" option).

## 1.0.1 - 2026-12-22

### Added
- Windows installer, `LocalWrite-Setup.exe`, built with `build_installer.bat`.

### Changed
- Depends on PySide6-Essentials instead of the full PySide6 bundle (about 175 MB less to download).

## 1.0.0

- First release: global shortcuts, selected-text capture, Ollama-powered writing modes, floating correction popup with safe replacement, Writing Assistant, system tray, setup guide and settings. No correction history is stored.
