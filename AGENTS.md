# Whisper In The Dark

These guidelines apply to the desktop application, its assets, and its documentation.

<!-- codebase-memory-mcp:start -->
For structural codebase exploration, use the installed `codebase-memory` skill.
<!-- codebase-memory-mcp:end -->

## Language

- Write every commit message in English, including the subject and body.
- Write code in English, including identifiers, comments, docstrings, test names, and scripts.
- Write all project documentation in English. When describing the Spanish interface, quote the labels users see on screen.

## Design

- Follow the application's Material style. Use light surfaces, short headings, flat icons, and one primary action per view. Keep user-facing controls and messages in Spanish.
- Use **royal blue `#4169E1`** for the logo, primary buttons, and Qt accent. The logo shows a shouting head in profile with two sound marks. Use a single color on a transparent background. The source is `assets/app_icon_source.png` and the application loads `assets/app_icon.png` (512 × 512). Check legibility at 16, 24, and 40 px.
- Use white text on primary buttons and dark blue `#2849AC` for secondary actions, icons, and links. Use `#F4F7FF` for window backgrounds, white for surfaces, and navy `#17274D` for body text. Selected rows use `#DBE5FF` with navy text.
- Keep theme colors in `desktop_app.py`. Use `apply_desktop_theme` and `QPalette` for Qt color roles, and `APP_STYLESHEET` for widget styling and states. Reuse `configure_button`, `configure_table`, and `app_window_icon` in new views and dialogs.
- Keep keyboard focus visible, give actions clear labels, and explain the cause of errors. When changing the layout, check the initial screen, the table with a selected row, and the dialogs at 1024 × 700.

## Stack and workflow

- The native Linux desktop interface uses Python 3.11+, PySide6, Qt Widgets, the Fusion style, and QtAwesome. The main window, dialogs, and background workers live in `desktop_app.py`. Use Qt signals to report worker progress to the interface.
- FFmpeg converts media to WAV. The Bash script `trans.sh` runs the local OpenAI Whisper CLI with the multilingual `small` model and CUDA by default. Preserve automatic language detection for each file and pass `--language` when the user selects a language.
- `StateStore` stores processing history in SQLite. Keep existing databases readable when adding fields. The optional Google Drive integration uses the Google API client and desktop OAuth. Local transcription works without Google credentials.
- Runtime dependencies are in `requirements.txt` and test dependencies are in `requirements-dev.txt`. Use the `.venv` environment and launch the application with `./run_app.sh`.
- Run `.venv/bin/python -m pytest`. The suite uses pytest, pytest-cov, and Qt's `offscreen` platform. The coverage threshold for `desktop_app.py` is set to 90% in `pyproject.toml`.
