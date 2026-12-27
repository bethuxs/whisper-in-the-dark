# Whisper In The Dark

Whisper In The Dark is a Linux desktop application that transcribes audio and video on your computer using OpenAI Whisper. Choose local files or import them from Google Drive. Each transcript is saved as plain text in the language spoken in the recording.

## Installation

You need Python 3.11 or later, Bash, and FFmpeg. On Debian or Ubuntu, install FFmpeg and Python's virtual environment support with `sudo apt install ffmpeg python3-venv`.

```bash
git clone https://github.com/bethuxs/whisper-in-the-dark.git
cd whisper-in-the-dark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run_app.sh
```

By default, the application uses the multilingual `small` model on an NVIDIA GPU with CUDA. To run on the CPU, change `DEVICE="cuda"` to `DEVICE="cpu"` in [trans.sh](trans.sh). The first transcription downloads the model. After that, you can transcribe local files offline.

## Transcribing files

The desktop interface is in Spanish. The steps below use the labels shown in the application.

1. Click **Elegir archivos** and choose one or more audio or video files.
2. Under **Idioma del audio**, leave **Detectar automáticamente** selected to detect the language of each file. If all recordings use the same language, you can select it for the batch.
3. Local files are checked when you add them. Adjust the selection and click **Transcribir**. The button shows how many files will be processed.
4. When a file finishes, the **Idioma** column shows the language and how it was chosen, for example **Portugués (autodetectado)** or **Portugués (manual)**. Older results without language metadata show **Sin registrar**.
5. Click **Ver texto** to read the transcript in the application or **Abrir TXT** to open it in your system's text editor.

Click **“Transcripciones guardadas”** on the start screen or above the workspace to browse previous results, newest first. Select a row to read the text, or click **“Abrir TXT”** to open it in your editor. This works without the original recording or a Google connection. The list includes transcripts recorded in the local history and additional TXT files in `transcripts/`.

When you select a source file again, **Ver texto** retrieves the saved transcript if the source still matches the processed version. Older transcripts appear as **Resultado anterior** when the source version cannot be verified.

Transcripts are stored in `transcripts/` and processing history in `state/`. The application preserves your original local files.

## Importing from Google Drive

1. Enable the Google Drive API in Google Cloud and configure the OAuth consent screen. If your project is in testing mode, add your account as a test user.
2. Create an OAuth client of type **Desktop app**. Save the downloaded JSON as `credentials.json` in the project root.
3. Click **Importar de Google Drive**, then **Conectar Google**, and authorize access with your Google account.
4. Paste a file or folder link or ID, then click **Buscar archivos**. Select the results and transcribe them as you would local files.

Use **Más opciones** to upload one transcript or a batch. Before uploading, review each destination folder and whether the upload will create or replace a text file. If an upload fails, **Reintentar subida** retries with the saved transcript. The application stores your session in `token.json`. Git ignores both `token.json` and `credentials.json`.

## Command-line use

```bash
./trans.sh "interview.mp4" "second interview.m4a"
./trans.sh --language pt "interview in Portuguese.mp4"
```

Omit `--language` to detect the language of each file. The script writes the transcripts to the directory from which you run it.

## Contributing

Write commit messages, code, and documentation in English. See [AGENTS.md](AGENTS.md) for the project's language, design, and stack guidelines.

## Tests

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
