#!/usr/bin/env python3
from __future__ import annotations

import json
import io
import mimetypes
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from PySide6.QtCore import QFileSystemWatcher, QSignalBlocker, QSize, QThread, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSizePolicy,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,

    QVBoxLayout,
    QWidget,
)

try:
    import qtawesome as qta
except ImportError:
    qta = None

BASE_DIR = Path(__file__).resolve().parent
SCRIPT_PATH = BASE_DIR / "trans.sh"
CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"
DOWNLOAD_DIR = BASE_DIR / "downloads"
AUDIO_DIR = BASE_DIR / "audio"
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"
STATE_DIR = BASE_DIR / "state"
STATE_DB_PATH = STATE_DIR / "whisper_in_the_dark.sqlite3"
APP_ICON_PATH = BASE_DIR / "assets" / "app_icon.png"
APP_NAME = "Whisper In The Dark"

SCOPES = ["https://www.googleapis.com/auth/drive"]
FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_APP_PREFIX = "application/vnd.google-apps."
TRANSCRIPTS_FOLDER_NAME = "Transcripciones"

CREATE_CREDENTIALS_URL = "https://console.cloud.google.com/apis/credentials"
ENABLE_DRIVE_API_URL = "https://console.cloud.google.com/apis/library/drive.googleapis.com"
GOOGLE_AUTH_AUDIENCE_URL = "https://console.cloud.google.com/auth/audience"
GOOGLE_GUIDE_URL = "https://developers.google.com/workspace/drive/api/quickstart/python"

# Whisper imprime el nombre inglés al detectar el idioma.
LANGUAGE_NAMES = {
    "Afrikaans": "Afrikáans", "Albanian": "Albanés", "Amharic": "Amárico",
    "Arabic": "Árabe", "Armenian": "Armenio", "Assamese": "Asamés",
    "Azerbaijani": "Azerí", "Bashkir": "Baskir", "Basque": "Euskera",
    "Belarusian": "Bielorruso", "Bengali": "Bengalí", "Bosnian": "Bosnio",
    "Breton": "Bretón", "Bulgarian": "Búlgaro", "Cantonese": "Cantonés",
    "Catalan": "Catalán", "Chinese": "Chino", "Croatian": "Croata",
    "Czech": "Checo", "Danish": "Danés", "Dutch": "Neerlandés",
    "English": "Inglés", "Estonian": "Estonio", "Faroese": "Feroés",
    "Finnish": "Finés", "French": "Francés", "Galician": "Gallego",
    "Georgian": "Georgiano", "German": "Alemán", "Greek": "Griego",
    "Gujarati": "Guyaratí", "Haitian Creole": "Criollo haitiano", "Hausa": "Hausa",
    "Hawaiian": "Hawaiano", "Hebrew": "Hebreo", "Hindi": "Hindi",
    "Hungarian": "Húngaro", "Icelandic": "Islandés", "Indonesian": "Indonesio",
    "Italian": "Italiano", "Japanese": "Japonés", "Javanese": "Javanés",
    "Kannada": "Canarés", "Kazakh": "Kazajo", "Khmer": "Jemer",
    "Korean": "Coreano", "Lao": "Lao", "Latin": "Latín", "Latvian": "Letón",
    "Lingala": "Lingala", "Lithuanian": "Lituano", "Luxembourgish": "Luxemburgués",
    "Macedonian": "Macedonio", "Malagasy": "Malgache", "Malay": "Malayo",
    "Malayalam": "Malabar", "Maltese": "Maltés", "Maori": "Maorí",
    "Marathi": "Maratí", "Mongolian": "Mongol", "Myanmar": "Birmano",
    "Nepali": "Nepalí", "Norwegian": "Noruego", "Nynorsk": "Noruego nynorsk",
    "Occitan": "Occitano", "Pashto": "Pastún", "Persian": "Persa", "Polish": "Polaco",
    "Portuguese": "Portugués", "Punjabi": "Punyabí", "Romanian": "Rumano",
    "Russian": "Ruso", "Sanskrit": "Sánscrito", "Serbian": "Serbio",
    "Shona": "Shona", "Sindhi": "Sindhi", "Sinhala": "Cingalés",
    "Slovak": "Eslovaco", "Slovenian": "Esloveno", "Somali": "Somalí",
    "Spanish": "Español", "Sundanese": "Sondanés", "Swahili": "Suajili",
    "Swedish": "Sueco", "Tagalog": "Tagalo", "Tajik": "Tayiko",
    "Tamil": "Tamil", "Tatar": "Tártaro", "Telugu": "Telugu", "Thai": "Tailandés",
    "Tibetan": "Tibetano", "Turkish": "Turco", "Turkmen": "Turcomano",
    "Ukrainian": "Ucraniano", "Urdu": "Urdu", "Uzbek": "Uzbeko",
    "Vietnamese": "Vietnamita", "Welsh": "Galés", "Yiddish": "Yidis", "Yoruba": "Yoruba",
}

MANUAL_LANGUAGES = {
    "de": "German", "ar": "Arabic", "ca": "Catalan", "zh": "Chinese", "ko": "Korean",
    "es": "Spanish", "eu": "Basque", "fr": "French", "gl": "Galician", "en": "English",
    "it": "Italian", "ja": "Japanese", "pt": "Portuguese", "ru": "Russian",
}

MEDIA_EXTENSIONS = {
    ".3gp",
    ".aac",
    ".aiff",
    ".avi",
    ".flac",
    ".m4a",
    ".mkv",
    ".mov",
    ".mp3",
    ".mp4",
    ".mpeg",
    ".mpg",
    ".oga",
    ".ogg",
    ".opus",
    ".wav",
    ".webm",
    ".wma",
}

ROYAL_BLUE = "#4169E1"
ROYAL_DARK = "#2849AC"

APP_STYLESHEET = """
QWidget { font-size: 14px; }
QLabel { background: transparent; }
QLabel#appTitle { font-size: 22px; font-weight: 700; color: palette(window-text); }
QFrame#emptyCard { background: palette(base); border: 1px solid #CED8EF; border-radius: 14px; }
QLabel#emptyTitle { font-size: 27px; font-weight: 650; }
QLabel#detailTitle { font-size: 18px; font-weight: 650; }
QLabel#muted, QStatusBar { color: #475879; }
QPushButton, QLineEdit, QComboBox {
    background: palette(base); border: 1px solid #8799BE; border-radius: 6px;
    min-height: 34px; padding: 0 12px;
}
QPushButton { color: palette(link); }
QPushButton:hover, QComboBox:hover { background: #EAF0FF; border-color: palette(highlight); }
QPushButton:pressed { background: #DCE5FF; }
QPushButton[role="primary"] { background: palette(highlight); color: white; border-color: palette(highlight); }
QPushButton[role="primary"]:hover { background: palette(link); }
QPushButton[role="primary"]:pressed { background: #1C3681; }
QPushButton:disabled, QComboBox:disabled, QLineEdit:disabled, QPushButton[role="primary"]:disabled {
    background: #E8EDF8; color: #596884; border-color: #CED8EF;
}
QPushButton:focus, QPushButton[role="primary"]:focus, QLineEdit:focus, QCheckBox:focus,
QComboBox:focus, QTableWidget:focus, QPlainTextEdit:focus { border: 2px solid #233F93; }
QPushButton::menu-indicator { subcontrol-position: right center; right: 3px; }
QTableWidget, QPlainTextEdit, QMenu, QComboBox QAbstractItemView {
    background: palette(base); alternate-background-color: palette(alternate-base);
    border: 1px solid #CED8EF; border-radius: 6px;
    selection-background-color: #DBE5FF; selection-color: #17274D;
}
QHeaderView::section { background: #EAF0FF; color: #354B78; border: none; padding: 8px; }
QMenu::item { padding: 7px 18px; }
QMenu::item:selected { background: #DBE5FF; color: #17274D; }
QPlainTextEdit { padding: 8px; }
"""


@dataclass(slots=True)
class DriveFile:
    id: str
    name: str
    mime_type: str
    size: int | None
    modified_time: str
    folder_path: str
    can_trash: bool
    web_view_link: str
    parent_id: str = ""
    local_path: str = ""
    root_folder_id: str = ""

    @classmethod
    def from_local(cls, path: Path) -> DriveFile:
        stat = path.stat()
        seconds, nanos = divmod(stat.st_mtime_ns, 1_000_000_000)
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
        return cls(
            id=f"local:{path}", name=path.name,
            mime_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            size=stat.st_size, modified_time=f"{timestamp}.{nanos:09d}Z",
            folder_path=str(path.parent), can_trash=False, web_view_link="", local_path=str(path),
        )

    @property
    def version(self) -> str:
        return json.dumps([self.modified_time, self.size, self.mime_type]) if self.modified_time else ""

    @property
    def display_path(self) -> str:
        if self.local_path:
            return self.local_path
        if not self.folder_path:
            return self.name
        return f"{self.folder_path}/{self.name}"

    @property
    def is_local(self) -> bool:
        return bool(self.local_path)


@dataclass(slots=True)
class TranscriptionJob:
    id: str
    drive_file: DriveFile
    status: str = "pendiente"
    message: str = ""
    progress: int = 0
    transcript_path: str = ""
    upload_id: str = ""
    upload_link: str = ""
    trashed: bool = False
    error: str = ""
    language: str | None = None
    detected_language: str | None = None

    @property
    def language_label(self) -> str:
        if self.language:
            name = MANUAL_LANGUAGES.get(self.language, self.language)
            return f"{LANGUAGE_NAMES.get(name, name)} (manual)"
        if self.detected_language:
            name = LANGUAGE_NAMES.get(self.detected_language, self.detected_language)
            return f"{name} (autodetectado)"
        return "Sin registrar" if self.transcript_path else "—"

    @property
    def readable(self) -> bool:
        return bool(self.transcript_path and Path(self.transcript_path).is_file()
                    and os.access(self.transcript_path, os.R_OK))

    @property
    def can_upload(self) -> bool:
        return bool(self.drive_file.root_folder_id and not self.drive_file.is_local
                    and self.readable and not self.upload_id
                    and self.status in {"listo", "error de subida"})

    @property
    def can_trash(self) -> bool:
        return bool(self.upload_id and self.drive_file.can_trash and not self.trashed
                    and not self.drive_file.is_local)


@dataclass(slots=True)
class DriveTarget:
    kind: str
    id: str


@dataclass(frozen=True)
class SavedTranscript:
    name: str
    path: Path
    saved_at: float


class StateStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or STATE_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS drive_files (
                    drive_file_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    mime_type TEXT,
                    size INTEGER,
                    modified_time TEXT,
                    folder_path TEXT,
                    web_view_link TEXT,
                    transcript_path TEXT,
                    uploaded_file_id TEXT,
                    uploaded_link TEXT,
                    trashed INTEGER NOT NULL DEFAULT 0,
                    last_seen_at TEXT NOT NULL,
                    last_processed_at TEXT,
                    uploaded_at TEXT,
                    trashed_at TEXT
                )
                """
            )

            # Existing rows lack a snapshot of the version that produced their TXT.
            connection.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(drive_files)")}
            for name in ("processed_version", "processed_root", "processed_folder",
                         "selected_language", "detected_language"):
                if name not in columns:
                    connection.execute(f"ALTER TABLE drive_files ADD COLUMN {name} TEXT")

    def saved_transcripts(self) -> list[SavedTranscript]:
        # The database keeps the latest result per source; earlier TXT files can still exist.
        entries: dict[Path, SavedTranscript] = {}
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT name, transcript_path, CAST(strftime('%s', last_processed_at) AS INTEGER) AS saved_at
                FROM drive_files WHERE COALESCE(transcript_path, '') <> ''
                ORDER BY last_processed_at
            """)
            for row in rows:
                path = (BASE_DIR / row["transcript_path"]).resolve()
                entries[path] = SavedTranscript(row["name"], path, row["saved_at"] or 0)
        for path in TRANSCRIPTS_DIR.glob("*.txt"):
            path = path.resolve()
            if path in entries or not path.is_file():
                continue
            try:
                saved_at = path.stat().st_mtime
            except FileNotFoundError:
                continue
            name = re.sub(r"^(?:[0-9a-f]{32}|\d{14}_[0-9a-f]{8})_", "", path.stem)
            entries[path] = SavedTranscript(name, path, saved_at)
        return sorted(entries.values(), key=lambda entry: (-entry.saved_at, entry.name.casefold(), str(entry.path)))

    def restore(self, file: DriveFile) -> TranscriptionJob:
        self.record_seen(file)
        row = self.get(file.id)
        job = TranscriptionJob(uuid.uuid4().hex, file)
        if not row["last_processed_at"]:
            return job
        version = row["processed_version"]
        if version and version != file.version:
            job.status = "original modificado"
            return job
        job.transcript_path = row["transcript_path"] or ""
        job.language = row["selected_language"]
        job.detected_language = row["detected_language"]
        if not job.readable:
            job.status = "TXT no disponible"
        elif not version:
            job.status = "resultado anterior"
        else:
            file.root_folder_id = row["processed_root"] or ""
            file.folder_path = row["processed_folder"] or ""
            job.upload_id = row["uploaded_file_id"] or ""
            job.upload_link = row["uploaded_link"] or ""
            job.trashed = bool(row["trashed"])
            job.status = "en papelera" if job.trashed else ("subido" if job.upload_id else "listo")
            job.progress = 100
        return job

    def record_seen(self, drive_file: DriveFile) -> str:
        existing = self.get(drive_file.id)
        state = self.classify(drive_file, existing)
        now = timestamp_now()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO drive_files (
                    drive_file_id, name, mime_type, size, modified_time, folder_path,
                    web_view_link, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(drive_file_id) DO UPDATE SET
                    name = excluded.name,
                    mime_type = excluded.mime_type,
                    size = excluded.size,
                    modified_time = excluded.modified_time,
                    folder_path = excluded.folder_path,
                    web_view_link = excluded.web_view_link,
                    last_seen_at = excluded.last_seen_at
                """,
                (
                    drive_file.id,
                    drive_file.name,
                    drive_file.mime_type,
                    drive_file.size,
                    drive_file.modified_time,
                    drive_file.folder_path,
                    drive_file.web_view_link,
                    now,
                ),
            )
        return state

    def classify(self, drive_file: DriveFile, record: sqlite3.Row | None = None) -> str:
        record = record if record is not None else self.get(drive_file.id)
        if record is None:
            return "nuevo"
        changed = (
            record["modified_time"] != drive_file.modified_time
            or nullable_int(record["size"]) != drive_file.size
            or record["mime_type"] != drive_file.mime_type
        )
        if changed:
            return "modificado"
        if record["trashed"]:
            return "en papelera"
        if record["uploaded_file_id"]:
            return "subido"
        if record["last_processed_at"]:
            return "transcrito"
        return "sin cambios"

    def get(self, drive_file_id: str) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute(
                "SELECT * FROM drive_files WHERE drive_file_id = ?",
                (drive_file_id,),
            ).fetchone()

    def mark_processed(
        self, drive_file: DriveFile, transcript_path: str, *,
        selected_language: str | None = None, detected_language: str | None = None,
    ) -> None:
        self.record_seen(drive_file)
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE drive_files
                SET processed_version = ?, processed_root = ?, processed_folder = ?,
                    selected_language = ?, detected_language = ?,
                    transcript_path = ?, last_processed_at = ?, uploaded_file_id = NULL,
                    uploaded_link = NULL, uploaded_at = NULL, trashed = 0, trashed_at = NULL
                WHERE drive_file_id = ?
                """,
                (drive_file.version, drive_file.root_folder_id, drive_file.folder_path,
                 selected_language, detected_language, transcript_path, timestamp_now(), drive_file.id),
            )

    def mark_uploaded(self, drive_file: DriveFile, upload_id: str, upload_link: str) -> None:
        self.record_seen(drive_file)
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE drive_files
                SET uploaded_file_id = ?, uploaded_link = ?, uploaded_at = ?
                WHERE drive_file_id = ?
                """,
                (upload_id, upload_link, timestamp_now(), drive_file.id),
            )

    def mark_trashed(self, drive_file: DriveFile) -> None:
        self.record_seen(drive_file)
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE drive_files
                SET trashed = 1, trashed_at = ?
                WHERE drive_file_id = ?
                """,
                (timestamp_now(), drive_file.id),
            )


def nullable_int(value) -> int | None:
    if value is None:
        return None
    return int(value)


def timestamp_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def ensure_runtime_dirs() -> None:
    for path in (DOWNLOAD_DIR, AUDIO_DIR, TRANSCRIPTS_DIR, STATE_DIR):
        path.mkdir(parents=True, exist_ok=True)


def safe_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "archivo"


def drive_query_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def parse_drive_folder_id(text: str) -> str:
    value = text.strip()
    if not value:
        raise ValueError("Pega una URL o ID de carpeta de Drive.")

    patterns = [
        r"/folders/([A-Za-z0-9_-]+)",
        r"[?&]id=([A-Za-z0-9_-]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, value)
        if match:
            return match.group(1)

    if re.fullmatch(r"[A-Za-z0-9_-]{10,}", value):
        return value

    raise ValueError("No pude extraer el ID de carpeta de esa URL.")


def parse_drive_target(text: str) -> DriveTarget:
    value = text.strip()
    if not value:
        raise ValueError("Pega una URL o ID de carpeta/archivo de Drive.")

    folder_match = re.search(r"/folders/([A-Za-z0-9_-]+)", value)
    if folder_match:
        return DriveTarget("folder", folder_match.group(1))

    file_match = re.search(r"/file/d/([A-Za-z0-9_-]+)", value)
    if file_match:
        return DriveTarget("file", file_match.group(1))

    id_match = re.search(r"[?&]id=([A-Za-z0-9_-]+)", value)
    if id_match:
        return DriveTarget("unknown", id_match.group(1))

    if re.fullmatch(r"[A-Za-z0-9_-]{10,}", value):
        return DriveTarget("unknown", value)

    raise ValueError("No pude extraer el ID de esa direccion de Drive.")


def format_size(size: int | None) -> str:
    if size is None:
        return "-"
    amount = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024
    return f"{amount:.1f} TB"


def is_media_candidate(item: dict[str, Any]) -> bool:
    mime_type = item.get("mimeType", "")
    name = item.get("name", "")
    suffix = Path(name).suffix.lower()
    if mime_type.startswith(("audio/", "video/")):
        return True
    if mime_type == "application/octet-stream" and suffix in MEDIA_EXTENSIONS:
        return True
    return suffix in MEDIA_EXTENSIONS


def tail(text: str, limit: int = 4000) -> str:
    return text[-limit:].strip()


def extract_percent(text: str) -> int | None:
    matches = re.findall(r"(\d{1,3})%", text)
    if not matches:
        return None
    return max(0, min(100, int(matches[-1])))


def progress_display(progress: int, message: str = "") -> str:
    percent = extract_percent(message)
    if percent is not None:
        return f"{percent}%"
    return f"{max(0, min(100, progress))}%"


def validate_credentials_file() -> tuple[bool, str]:
    if not CREDENTIALS_FILE.exists():
        return (
            False,
            "Falta credentials.json. Usa Crear credenciales y guarda el JSON en esta carpeta.",
        )

    try:
        data = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, f"credentials.json no es JSON valido: {exc}"
    except OSError as exc:
        return False, f"No pude leer credentials.json: {exc}"

    if "web" in data and "installed" not in data:
        return (
            False,
            "credentials.json es de tipo Web app. Crea un ID de cliente OAuth de tipo Desktop app.",
        )
    if "installed" not in data:
        return False, "credentials.json no parece ser un OAuth Client de tipo Desktop app."

    installed = data["installed"]
    required = ("client_id", "client_secret", "auth_uri", "token_uri", "redirect_uris")
    missing = [key for key in required if not installed.get(key)]
    if missing:
        return False, f"credentials.json esta incompleto. Faltan: {', '.join(missing)}"

    try:
        InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
    except Exception as exc:
        return False, f"No pude cargar credentials.json como OAuth Desktop: {exc}"

    return True, "credentials.json valido"


def format_auth_error(error: Exception) -> str:
    original = str(error).strip() or "No pude conectar con Google."
    lowered = original.lower()
    access_denied = "access_denied" in lowered or "error 403" in lowered
    verification_error = any(
        phrase in lowered
        for phrase in (
            "verification",
            "verificacion",
            "verificaci",
            "test users",
            "testing",
            "probando",
            "verificadores",
        )
    )
    if not (access_denied and verification_error):
        return original

    return (
        "Google bloqueo el acceso porque la app OAuth esta en pruebas o no completo "
        "la verificacion.\n\n"
        "Para probarla ahora:\n"
        "1. Abre Google Cloud Console > Google Auth Platform > Audience.\n"
        "2. En Test users agrega la cuenta de Google con la que estas entrando.\n"
        "3. Guarda los cambios, cierra la ventana de Google y vuelve a conectar.\n\n"
        f"Acceso directo: {GOOGLE_AUTH_AUDIENCE_URL}\n\n"
        f"Esta app pide el scope {SCOPES[0]}, que Google clasifica como restringido. "
        "Si la app sera usada por personas fuera de la lista de prueba, hay que "
        "publicarla y completar la verificacion OAuth de Google.\n\n"
        f"Detalle original:\n{original}"
    )


def is_invalid_grant_error(error: Exception) -> bool:
    return "invalid_grant" in str(error).lower()


class DriveClient:
    def __init__(self) -> None:
        self.service = None
        self.user_label = ""


    def connect(self, interactive: bool = True) -> str:
        valid_credentials, message = validate_credentials_file()
        if not valid_credentials:
            raise ValueError(message)

        creds = None
        if TOKEN_FILE.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
            except Exception as exc:
                if not interactive:
                    raise ValueError(
                        "No pude leer la sesion guardada. Pulsa Conectar Google para iniciar sesion de nuevo."
                    ) from exc
                TOKEN_FILE.unlink(missing_ok=True)
                creds = None
            if creds and not creds.has_scopes(SCOPES):
                TOKEN_FILE.unlink(missing_ok=True)
                creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except RefreshError as exc:
                    if not is_invalid_grant_error(exc):
                        raise
                    TOKEN_FILE.unlink(missing_ok=True)
                    creds = None
                    if not interactive:
                        raise RuntimeError(
                            "La sesion de Google vencio o fue revocada. "
                            "Pulsa Conectar Google para iniciar sesion de nuevo."
                        ) from exc
            else:
                creds = None
            if creds is None:
                if not interactive:
                    raise RuntimeError(
                        "No hay una sesion de Google valida guardada. Pulsa Conectar Google."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
                creds = flow.run_local_server(port=0)
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

        self.service = build("drive", "v3", credentials=creds, cache_discovery=False)
        about = self.service.about().get(fields="user(displayName,emailAddress)").execute()
        user = about.get("user", {})
        self.user_label = user.get("emailAddress") or user.get("displayName") or "Google"
        return self.user_label

    def require_service(self):
        if self.service is None:
            raise RuntimeError("Primero conecta Google.")
        return self.service

    def list_target_files(self, target: DriveTarget) -> tuple[list[DriveFile], str]:
        service = self.require_service()
        metadata = (
            service.files()
            .get(
                fileId=target.id,
                fields=(
                    "id,name,mimeType,size,modifiedTime,parents,"
                    "capabilities(canTrash),webViewLink"
                ),
                supportsAllDrives=True,
            )
            .execute()
        )

        mime_type = metadata.get("mimeType", "")
        if target.kind == "folder" and mime_type != FOLDER_MIME:
            raise ValueError("La URL parece de carpeta, pero Drive devolvio un archivo.")
        if target.kind == "file" and mime_type == FOLDER_MIME:
            raise ValueError("La URL parece de archivo, pero Drive devolvio una carpeta.")

        if mime_type == FOLDER_MIME:
            return self.list_media_files_recursive(target.id), target.id

        if mime_type.startswith(GOOGLE_APP_PREFIX) or not is_media_candidate(metadata):
            raise ValueError(f"El archivo no parece ser audio/video compatible: {metadata.get('name', target.id)}")

        parents = metadata.get("parents") or []
        root_folder_id = parents[0] if parents else ""

        return [self._drive_file_from_item(metadata, "")], root_folder_id

    def list_media_files_recursive(self, folder_id: str) -> list[DriveFile]:
        service = self.require_service()
        service.files().get(
            fileId=folder_id,
            fields="id,name,mimeType",
            supportsAllDrives=True,
        ).execute()

        files: list[DriveFile] = []

        def walk(parent_id: str, folder_path: str) -> None:
            page_token = None
            while True:
                query = f"'{drive_query_string(parent_id)}' in parents and trashed = false"
                response = (
                    service.files()
                    .list(
                        q=query,
                        spaces="drive",
                        corpora="allDrives",
                        includeItemsFromAllDrives=True,
                        supportsAllDrives=True,
                        pageSize=1000,
                        pageToken=page_token,
                        orderBy="folder,name",
                        fields=(
                            "nextPageToken, files("
                            "id,name,mimeType,size,modifiedTime,parents,"
                            "capabilities(canTrash),webViewLink)"
                        ),
                    )
                    .execute()
                )

                for item in response.get("files", []):
                    mime_type = item.get("mimeType", "")
                    name = item.get("name", "")
                    if mime_type == FOLDER_MIME:
                        next_path = f"{folder_path}/{name}" if folder_path else name
                        walk(item["id"], next_path)
                        continue
                    if mime_type.startswith(GOOGLE_APP_PREFIX) or not is_media_candidate(item):
                        continue

                    files.append(self._drive_file_from_item(item, folder_path))

                page_token = response.get("nextPageToken")
                if not page_token:
                    break

        walk(folder_id, "")
        return files

    def _drive_file_from_item(self, item: dict[str, Any], folder_path: str) -> DriveFile:
        capabilities = item.get("capabilities", {})
        size_value = item.get("size")
        parents = item.get("parents") or []
        return DriveFile(
            id=item["id"],
            name=item.get("name", item["id"]),
            mime_type=item.get("mimeType", ""),
            size=int(size_value) if size_value else None,
            modified_time=item.get("modifiedTime", ""),
            folder_path=folder_path,
            can_trash=bool(capabilities.get("canTrash")),
            web_view_link=item.get("webViewLink", ""),
            parent_id=parents[0] if parents else "",
        )

    def download_file(self, file: DriveFile, target_path: Path, progress=None) -> None:
        service = self.require_service()
        request = service.files().get_media(fileId=file.id, supportsAllDrives=True)
        with target_path.open("wb") as handle:
            downloader = MediaIoBaseDownload(handle, request, chunksize=1024 * 1024)
            done = False
            while not done:
                status, done = downloader.next_chunk()
                if progress and status:
                    progress(int(status.progress() * 100))

    def ensure_transcript_folder(self, root_folder_id: str, relative_folder: str, create: bool = True) -> str:
        parent_id = root_folder_id
        for segment in [TRANSCRIPTS_FOLDER_NAME, *filter(None, relative_folder.split("/"))]:
            parent_id = self.ensure_child_folder(parent_id, segment, create)
            if not parent_id:
                break
        return parent_id

    def ensure_child_folder(self, parent_id: str, name: str, create: bool = True) -> str:
        service = self.require_service()

        query = (
            f"'{drive_query_string(parent_id)}' in parents and "
            f"name = '{drive_query_string(name)}' and "
            f"mimeType = '{FOLDER_MIME}' and trashed = false"
        )
        response = (
            service.files()
            .list(
                q=query,
                spaces="drive",
                corpora="allDrives",
                includeItemsFromAllDrives=True,
                supportsAllDrives=True,
                pageSize=10,
                fields="files(id,name)",
            )
            .execute()
        )
        existing = response.get("files", [])
        if len(existing) > 1:
            raise ValueError(f"Hay varias carpetas llamadas {name} bajo el mismo destino de Drive.")
        if existing:
            folder_id = existing[0]["id"]
        elif not create:
            return ""
        else:
            folder = (
                service.files()
                .create(
                    body={"name": name, "mimeType": FOLDER_MIME, "parents": [parent_id]},
                    fields="id",
                    supportsAllDrives=True,
                )
                .execute()
            )
            folder_id = folder["id"]

        return folder_id

    def existing_transcript(self, folder_id: str, name: str) -> str:
        if not folder_id:
            return ""
        service = self.require_service()
        query = (
            f"'{drive_query_string(folder_id)}' in parents and "
            f"name = '{drive_query_string(name)}' and trashed = false"
        )
        found = (
            service.files()
            .list(
                q=query,
                spaces="drive",
                corpora="allDrives",
                includeItemsFromAllDrives=True,
                supportsAllDrives=True,
                pageSize=2,
                fields="files(id,webViewLink)",
            )
            .execute()
            .get("files", [])
        )

        if len(found) > 1:
            raise ValueError(f"Hay varios archivos llamados {name} en esta carpeta de Drive.")
        return found[0]["id"] if found else ""

    def upload_or_update_transcript(
        self, root_folder_id: str, drive_file: DriveFile, transcript_path: Path,
        *, expected_id: str,
    ) -> dict[str, str]:
        service = self.require_service()
        target_folder_id = self.ensure_transcript_folder(root_folder_id, drive_file.folder_path)
        upload_name = transcript_name(drive_file)
        existing_id = self.existing_transcript(target_folder_id, upload_name)
        if expected_id != existing_id:
            raise ValueError("El destino cambió. Revisa la subida de nuevo.")
        media = MediaFileUpload(str(transcript_path), mimetype="text/plain", resumable=True)
        if existing_id:
            result = (
                service.files()
                .update(
                    fileId=existing_id,
                    media_body=media,
                    fields="id,webViewLink",
                    supportsAllDrives=True,
                )
                .execute()
            )
        else:
            result = (
                service.files()
                .create(
                    body={"name": upload_name, "parents": [target_folder_id]},
                    media_body=media,
                    fields="id,webViewLink",
                    supportsAllDrives=True,
                )
                .execute()
            )

        return {"id": result["id"], "link": result.get("webViewLink", "")}

    def move_to_trash(self, file: DriveFile) -> None:
        service = self.require_service()
        service.files().update(
            fileId=file.id,
            body={"trashed": True},
            fields="id,trashed",
            supportsAllDrives=True,
        ).execute()


class AuthWorker(QThread):
    success = Signal(str)
    failed = Signal(str)

    def __init__(self, drive_client: DriveClient, interactive: bool = True) -> None:
        super().__init__()
        self.drive_client = drive_client
        self.interactive = interactive

    def run(self) -> None:
        try:
            self.success.emit(self.drive_client.connect(interactive=self.interactive))
        except Exception as exc:
            self.failed.emit(format_auth_error(exc))


class ListFilesWorker(QThread):
    success = Signal(object)
    failed = Signal(str)

    def __init__(self, drive_client: DriveClient, target: DriveTarget) -> None:
        super().__init__()
        self.drive_client = drive_client
        self.target = target

    def run(self) -> None:
        try:
            self.success.emit(self.drive_client.list_target_files(self.target))
        except Exception as exc:
            self.failed.emit(format_exception(exc))


class ProcessWorker(QThread):
    job_update = Signal(str, object)
    log = Signal(str)
    finished_ok = Signal()

    def __init__(
        self,
        drive_client: DriveClient,
        jobs: list[TranscriptionJob],
        state_store: StateStore | None = None,
    ) -> None:
        super().__init__()
        self.drive_client = drive_client
        self.jobs = jobs
        self.state_store = state_store or StateStore()

    def run(self) -> None:
        ensure_runtime_dirs()
        for job in self.jobs:
            download_path = Path()
            audio_path = Path()
            try:
                stem = safe_filename(Path(job.drive_file.name).stem)
                suffix = Path(job.drive_file.name).suffix or ".bin"
                prefix = f"{job.id}_{stem}"
                input_path = Path(job.drive_file.local_path) if job.drive_file.is_local else DOWNLOAD_DIR / f"{prefix}{suffix}"
                audio_path = AUDIO_DIR / f"{prefix}.wav"
                expected_transcript = TRANSCRIPTS_DIR / f"{audio_path.stem}.txt"

                source = job.drive_file
                if source.is_local:
                    if not input_path.is_file():
                        raise FileNotFoundError(f"No existe el archivo local: {input_path}")
                    source = DriveFile.from_local(input_path)
                    self._update(job.id, status="preparando", message="Leyendo archivo local", progress=0)
                else:
                    download_path = input_path
                    self._update(
                        job.id,
                        status="descargando",
                        message="Descargando de Drive",
                        progress=0,
                    )
                    self.drive_client.download_file(
                        job.drive_file,
                        download_path,
                        progress=lambda pct: self._update(
                            job.id,
                            status="descargando",
                            message=f"Descargando {pct}%",
                            progress=pct,
                        ),
                    )

                self._update(job.id, status="convirtiendo", message="Convirtiendo a WAV", progress=0)
                convert_to_wav(input_path, audio_path)
                if source.is_local and DriveFile.from_local(input_path).version != source.version:
                    raise ValueError("El original cambió durante la conversión. Reintenta la transcripción.")

                self._update(job.id, status="transcribiendo", message="Transcribiendo 0%", progress=0)
                detected_language = run_transcription(
                    audio_path,
                    expected_transcript,
                    self.log.emit,
                    lambda pct: self._update(
                        job.id,
                        status="transcribiendo",
                        message=f"Transcribiendo {pct}%",
                        progress=pct,
                    ),
                    language=job.language,
                )

                self.state_store.mark_processed(
                    source, str(expected_transcript), selected_language=job.language,
                    detected_language=detected_language,
                )
                self._update(
                    job.id,
                    status="listo",
                    drive_file=source,
                    message="Transcripción lista",
                    progress=100,
                    transcript_path=str(expected_transcript),
                    detected_language=detected_language,
                    error="",
                )
            except Exception as exc:
                self._update(
                    job.id,
                    status="error",
                    message="Fallo el procesamiento",
                    error=format_exception(exc),
                )
            finally:
                cleanup_temp_files(download_path, audio_path)

        self.finished_ok.emit()

    def _update(self, job_id: str, **changes: Any) -> None:
        self.job_update.emit(job_id, changes)


def transcript_name(file: DriveFile) -> str:
    return f"{safe_filename(Path(file.name).stem)}.txt"


@dataclass(frozen=True)
class UploadTarget:
    job: TranscriptionJob
    folder_label: str
    existing_id: str


class UploadReviewWorker(QThread):
    ready = Signal(object)
    failed = Signal(str)

    def __init__(self, client: DriveClient, jobs: list[TranscriptionJob]) -> None:
        super().__init__()
        self.client = client
        self.jobs = jobs

    def run(self) -> None:
        try:
            targets = []
            names = set()
            roots = {}
            for job in self.jobs:
                file = job.drive_file
                name = transcript_name(file)
                key = (file.root_folder_id, file.folder_path, name)
                if key in names:
                    raise ValueError(f"Dos originales comparten el destino {name}. Súbelos por separado.")
                names.add(key)
                if file.root_folder_id not in roots:
                    metadata = self.client.require_service().files().get(
                        fileId=file.root_folder_id, fields="id,name", supportsAllDrives=True,
                    ).execute()
                    roots[file.root_folder_id] = metadata["name"]
                folder = self.client.ensure_transcript_folder(file.root_folder_id, file.folder_path, create=False)
                existing_id = self.client.existing_transcript(folder, name)
                label = f"{roots[file.root_folder_id]} [{file.root_folder_id}] / {TRANSCRIPTS_FOLDER_NAME}"
                if file.folder_path:
                    label += f" / {file.folder_path}"
                targets.append(UploadTarget(job, label, existing_id))
            self.ready.emit(targets)
        except Exception as exc:
            self.failed.emit(format_exception(exc))


class UploadWorker(QThread):
    job_update = Signal(str, object)
    finished_ok = Signal()

    def __init__(
        self,
        drive_client: DriveClient,
        targets: list[UploadTarget],
        state_store: StateStore | None = None,
    ) -> None:
        super().__init__()
        self.drive_client = drive_client
        self.targets = targets
        self.state_store = state_store or StateStore()

    def run(self) -> None:
        for target in self.targets:
            job = target.job
            try:
                transcript_path = Path(job.transcript_path)
                if not transcript_path.exists():
                    raise FileNotFoundError(f"No existe el TXT local: {transcript_path}")
                self.job_update.emit(
                    job.id,
                    {
                        "status": "subiendo",
                        "message": "Subiendo transcripcion a Drive",
                        "progress": 0,
                    },
                )
                result = self.drive_client.upload_or_update_transcript(
                    job.drive_file.root_folder_id,
                    job.drive_file,
                    transcript_path,
                    expected_id=target.existing_id,
                )
                self.state_store.mark_uploaded(job.drive_file, result["id"], result["link"])
                self.job_update.emit(
                    job.id,
                    {
                        "status": "subido",
                        "message": "Transcripcion subida",
                        "progress": 100,
                        "upload_id": result["id"],
                        "upload_link": result["link"],
                        "error": "",
                    },
                )
            except Exception as exc:
                self.job_update.emit(
                    job.id,
                    {
                        "status": "error de subida",
                        "message": "Fallo la subida",
                        "error": format_exception(exc),
                    },
                )
        self.finished_ok.emit()


class TrashWorker(QThread):
    job_update = Signal(str, object)
    finished_ok = Signal()

    def __init__(
        self,
        drive_client: DriveClient,
        jobs: list[TranscriptionJob],
        state_store: StateStore | None = None,
    ) -> None:
        super().__init__()
        self.drive_client = drive_client
        self.jobs = jobs
        self.state_store = state_store or StateStore()

    def run(self) -> None:
        for job in self.jobs:
            try:
                self.drive_client.move_to_trash(job.drive_file)
                self.state_store.mark_trashed(job.drive_file)
                self.job_update.emit(
                    job.id,
                    {
                        "status": "en papelera",
                        "message": "Original movido a la papelera",
                        "progress": 100,
                        "trashed": True,
                        "error": "",
                    },
                )
            except Exception as exc:
                self.job_update.emit(
                    job.id,
                    {
                        "message": "No se pudo mover a papelera",
                        "error": format_exception(exc),
                    },
                )
        self.finished_ok.emit()


def convert_to_wav(input_path: Path, output_path: Path) -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("No encontre ffmpeg en PATH.")

    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(output_path),
    ]
    result = subprocess.run(
        command,
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(tail(result.stderr or result.stdout))
    if not output_path.exists():
        raise RuntimeError("ffmpeg termino sin crear el WAV esperado.")


def run_transcription(
    audio_path: Path, expected_transcript: Path, log_callback, progress_callback=None,
    *, language: str | None = None,
) -> str | None:
    """Devuelve el idioma anunciado por Whisper durante la detección automática."""
    if not SCRIPT_PATH.exists():
        raise FileNotFoundError(f"No existe {SCRIPT_PATH}")

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    command = [str(SCRIPT_PATH)]
    if language:
        command.extend(["--language", language])
    command.append(str(audio_path))
    process = subprocess.Popen(
        command,
        cwd=str(TRANSCRIPTS_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    captured: list[str] = []
    assert process.stdout is not None

    detected_language = None

    def emit_output(segment: str) -> None:
        nonlocal detected_language
        clean = segment.strip()
        if not clean:
            return
        if language is None and clean.startswith("Detected language: "):
            detected_language = clean.removeprefix("Detected language: ").strip() or None
        captured.append(clean + "\n")
        log_callback(clean)
        percent = extract_percent(clean)
        if progress_callback and percent is not None:
            progress_callback(percent)

    if hasattr(process.stdout, "read"):
        buffer = ""
        while True:
            chunk = process.stdout.read(1)
            if chunk == "":
                break
            if chunk in ("\r", "\n"):
                emit_output(buffer)
                buffer = ""
            else:
                buffer += chunk
        emit_output(buffer)
    else:
        for line in process.stdout:
            emit_output(line)

    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(tail("".join(captured)) or "trans.sh fallo.")
    if not expected_transcript.exists():
        raise RuntimeError(f"No se genero el TXT esperado: {expected_transcript}")
    return detected_language


def cleanup_temp_files(*paths: Path) -> None:
    for path in paths:
        if path and path.is_file():
            path.unlink(missing_ok=True)


def format_exception(exc: Exception) -> str:
    if isinstance(exc, HttpError):
        try:
            return tail(exc.content.decode("utf-8", errors="replace"))
        except Exception:
            return str(exc)
    return str(exc)


def make_icon(name: str, color: str = ROYAL_DARK) -> QIcon:
    if qta is None:
        return QIcon()
    try:
        return qta.icon(name, color=color)
    except Exception:
        return QIcon()


def app_window_icon() -> QIcon:
    if APP_ICON_PATH.exists():
        return QIcon(str(APP_ICON_PATH))
    return make_icon("fa5s.file-audio", ROYAL_BLUE)


def app_icon_pixmap(size: int = 56):
    return app_window_icon().pixmap(QSize(size, size))


def configure_button(
    button: QPushButton,
    icon_name: str,
    role: str = "default",
    tooltip: str = "",
) -> None:
    icon_color = "#ffffff" if role in {"primary", "success", "danger"} else ROYAL_DARK
    button.setProperty("role", role)
    button.setIcon(make_icon(icon_name, icon_color))
    button.setIconSize(QSize(17, 17))
    button.setMinimumHeight(38)
    button.setCursor(Qt.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)


def configure_table(table: QTableWidget) -> None:
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(38)
    table.horizontalHeader().setHighlightSections(False)


def apply_desktop_theme(application: QApplication) -> None:
    application.setStyle("Fusion")
    palette = application.style().standardPalette()
    role = QPalette.ColorRole
    for color_role, color in {
        role.Window: "#F4F7FF", role.WindowText: "#17274D",
        role.Base: "#FFFFFF", role.AlternateBase: "#F5F8FF", role.Text: "#17274D",
        role.Button: "#EAF0FF", role.ButtonText: ROYAL_DARK,
        role.Highlight: ROYAL_BLUE, role.HighlightedText: "#FFFFFF", role.Accent: ROYAL_BLUE,
        role.Link: ROYAL_DARK, role.LinkVisited: "#233F93", role.PlaceholderText: "#596884",
        role.ToolTipBase: "#17274D", role.ToolTipText: "#FFFFFF",
    }.items():
        palette.setColor(color_role, QColor(color))
    for color_role in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, color_role, QColor("#596884"))
    application.setPalette(palette)
    application.setStyleSheet(APP_STYLESHEET)


class CopyTranscriptButton(QPushButton):
    def __init__(self) -> None:
        super().__init__("Copiar")
        configure_button(self, "fa5s.copy", tooltip="Copiar la transcripción completa")
        self.set_transcript("")
        self.clicked.connect(self._copy)

    def set_transcript(self, text: str) -> None:
        self._text = text
        self.setEnabled(bool(text))
        self.setText("Copiar")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._text)
        self.setText("Copiado")


class TranscriptHistoryDialog(QDialog):
    def __init__(self, store: StateStore, parent: QWidget) -> None:
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Transcripciones guardadas")
        self.setWindowIcon(app_window_icon())
        self.resize(880, 540)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setAccessibleName(self.windowTitle())
        self.table.setHorizontalHeaderLabels(["Archivo", "Fecha"])
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        configure_table(self.table)
        layout.addWidget(self.table, 1)
        heading = QHBoxLayout()
        self.title = QLabel()
        self.title.setObjectName("detailTitle")
        self.title.setTextFormat(Qt.PlainText)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        heading.addWidget(self.title, 1)
        self.open_button = QPushButton("Abrir TXT")
        configure_button(self.open_button, "fa5s.external-link-alt", "primary")
        self.open_button.clicked.connect(self._open_txt)
        heading.addWidget(self.open_button)
        self.copy_button = CopyTranscriptButton()
        heading.addWidget(self.copy_button)
        layout.addLayout(heading)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setAccessibleName("Texto guardado")
        layout.addWidget(self.preview, 1)
        self.table.itemSelectionChanged.connect(self._preview_selection)

    def show_history(self) -> None:
        entries = self.store.saved_transcripts()
        with QSignalBlocker(self.table):
            self.table.clearContents()
            self.table.setRowCount(len(entries))
            for row, entry in enumerate(entries):
                name = QTableWidgetItem(entry.name)
                name.setToolTip(str(entry.path))
                name.setData(Qt.UserRole, str(entry.path))
                self.table.setItem(row, 0, name)
                date = time.strftime("%d/%m/%Y %H:%M", time.localtime(entry.saved_at)) if entry.saved_at else "—"
                self.table.setItem(row, 1, QTableWidgetItem(date))
            if entries:
                self.table.selectRow(0)
        self.table.setVisible(bool(entries))
        self.preview.setVisible(bool(entries))
        self.open_button.setVisible(bool(entries))
        self.copy_button.setVisible(bool(entries))
        self._preview_selection()
        self.open()
        self.table.setFocus()

    def _preview_selection(self) -> Path | None:
        self.preview.clear()
        self.copy_button.set_transcript("")
        self.open_button.setEnabled(False)
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            self.title.setText("Selecciona una transcripción." if self.table.rowCount()
                               else "Todavía no hay transcripciones guardadas.")
            return None
        item = self.table.item(selected[0].row(), 0)
        self.title.setText(item.text())
        path = Path(item.data(Qt.UserRole))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            self.preview.setPlaceholderText(f"No se puede leer el TXT. Comprueba que existe y tienes acceso a {path}.")
            return None
        self.preview.setPlaceholderText("El TXT está vacío.")
        self.preview.setPlainText(text)
        self.copy_button.set_transcript(text)
        self.open_button.setEnabled(True)
        return path

    def _open_txt(self) -> None:
        path = self._preview_selection()
        if path and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self, "Abrir TXT", "El sistema no pudo abrir un editor para este archivo.")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_window_icon())
        self.resize(1024, 700)

        self.drive_client = DriveClient()
        self.state_store = StateStore()
        self.history_dialog: TranscriptHistoryDialog | None = None
        self.rows: dict[str, int] = {}
        self.jobs: dict[str, TranscriptionJob] = {}
        self.review_worker: UploadReviewWorker | None = None
        self.credentials_valid = False
        self.auth_worker: AuthWorker | None = None
        self.list_worker: ListFilesWorker | None = None
        self.process_worker: ProcessWorker | None = None
        self.upload_worker: UploadWorker | None = None
        self.trash_worker: TrashWorker | None = None
        self.notified_events: set[tuple[str, str]] = set()
        self.tray_icon = self._create_tray_icon()

        self._build_ui()
        self._refresh_actions()

    def _create_tray_icon(self) -> QSystemTrayIcon:
        tray_icon = QSystemTrayIcon(app_window_icon(), self)
        tray_icon.setToolTip(APP_NAME)
        if QSystemTrayIcon.isSystemTrayAvailable():
            tray_icon.show()
        return tray_icon

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 20, 28, 14)
        layout.setSpacing(14)
        header = QHBoxLayout()
        self.app_icon_label = QLabel()
        self.app_icon_label.setPixmap(app_icon_pixmap(40))
        self.app_title_label = QLabel(APP_NAME)
        self.app_title_label.setObjectName("appTitle")
        header.addWidget(self.app_icon_label)
        header.addWidget(self.app_title_label)
        header.addStretch()
        self.history_button = QPushButton("Transcripciones guardadas")
        configure_button(self.history_button, "fa5s.history")
        self.history_button.clicked.connect(self._show_history)
        header.addWidget(self.history_button)
        layout.addLayout(header)

        self.empty = QFrame()
        self.empty.setObjectName("emptyCard")
        hero = QVBoxLayout(self.empty)
        hero.setSpacing(14)
        hero.addStretch()
        symbol = QLabel()
        symbol.setPixmap(make_icon("fa5s.file-audio", ROYAL_BLUE).pixmap(48, 48))
        hero.addWidget(symbol, alignment=Qt.AlignCenter)
        title = QLabel("Elige un audio o vídeo para transcribir")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        hero.addWidget(title)
        self.empty_buttons = QHBoxLayout()
        hero.addLayout(self.empty_buttons)
        hero.addStretch()
        layout.addWidget(self.empty, 1)

        self.workspace = QWidget()
        work = QVBoxLayout(self.workspace)
        work.setContentsMargins(0, 0, 0, 0)
        work.setSpacing(12)
        self.toolbar = QHBoxLayout()
        work.addLayout(self.toolbar)
        self.select_all_checkbox = QCheckBox("Seleccionar todo")
        self.select_all_checkbox.clicked.connect(self._toggle_all_clicked)
        self.transcribe_button = QPushButton()
        configure_button(self.transcribe_button, "fa5s.play", "primary")
        self.transcribe_button.clicked.connect(self.start_transcription)
        selection = QHBoxLayout()
        selection.addWidget(self.select_all_checkbox)
        selection.addStretch()
        language_label = QLabel("Idioma del audio")
        self.language_combo = QComboBox()
        language_label.setBuddy(self.language_combo)
        self.language_combo.addItem("Detectar automáticamente", None)
        for code, name in MANUAL_LANGUAGES.items():
            self.language_combo.addItem(LANGUAGE_NAMES[name], code)
        selection.addWidget(language_label)
        selection.addWidget(self.language_combo)
        selection.addWidget(self.transcribe_button)
        self.more_button = QPushButton("Más opciones")
        menu = QMenu(self.more_button)
        self.upload_selected_action = menu.addAction("Subir selección a Drive", self.upload_selected_jobs)
        self.upload_ready_action = menu.addAction("Subir todos los TXT listos", self.upload_ready_jobs)
        self.trash_action = menu.addAction("Mover original a la papelera", self.trash_selected_jobs)
        menu.addSeparator()
        menu.addAction("Ver registro de la sesión", self._show_log)
        self.more_button.setMenu(menu)
        selection.addWidget(self.more_button)
        work.addLayout(selection)

        self.files_table = QTableWidget(0, 4)
        self.files_table.setAccessibleName("Archivos para transcribir")
        self.files_table.setHorizontalHeaderLabels(["Archivo", "Estado", "Idioma", "Acción"])
        head = self.files_table.horizontalHeader()
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        head.setSectionResizeMode(0, QHeaderView.Stretch)
        head.resizeSection(1, 210)
        head.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        head.resizeSection(3, 215)
        self.files_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.files_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.files_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        configure_table(self.files_table)
        self.files_table.verticalHeader().setDefaultSectionSize(44)
        self.files_table.itemChanged.connect(self._check_changed)
        self.files_table.itemSelectionChanged.connect(self._selection_changed)
        enter = QShortcut(QKeySequence(Qt.Key_Return), self.files_table)
        enter.setContext(Qt.WidgetShortcut)
        enter.activated.connect(self._activate_selected)
        work.addWidget(self.files_table, 3)

        self.detail = QWidget()
        detail = QVBoxLayout(self.detail)
        detail.setContentsMargins(0, 0, 0, 0)
        detail_header = QHBoxLayout()
        self.detail_title = QLabel()
        self.detail_title.setTextFormat(Qt.PlainText)
        self.detail_title.setObjectName("detailTitle")
        self.detail_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        detail_header.addWidget(self.detail_title, 1)
        self.open_transcript_button = QPushButton("Abrir TXT")
        self.open_transcript_button.clicked.connect(self.open_selected_transcript)
        detail_header.addWidget(self.open_transcript_button)
        self.copy_transcript_button = CopyTranscriptButton()
        detail_header.addWidget(self.copy_transcript_button)
        detail.addLayout(detail_header)
        self.metadata = QLabel()
        self.metadata.setTextFormat(Qt.PlainText)
        self.metadata.setWordWrap(True)
        self.metadata.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.metadata.setObjectName("muted")
        detail.addWidget(self.metadata)
        self.transcript_preview = QPlainTextEdit()
        self.transcript_preview.setAccessibleName("Texto de la transcripción")
        self.transcript_preview.setReadOnly(True)
        detail.addWidget(self.transcript_preview)
        self.detail.hide()
        work.addWidget(self.detail, 2)
        self.workspace.hide()
        layout.addWidget(self.workspace, 1)

        self.local_files_button = QPushButton("Elegir archivos")
        self.local_files_button.clicked.connect(self.select_local_files)
        self.drive_button = QPushButton("Importar de Google Drive")
        configure_button(self.drive_button, "fa5b.google-drive")
        self.drive_button.clicked.connect(self._open_drive)
        self.empty_buttons.addStretch()
        self.empty_buttons.addWidget(self.local_files_button)
        self.empty_buttons.addWidget(self.drive_button)
        self.empty_buttons.addStretch()
        configure_button(self.local_files_button, "fa5s.folder-open", "primary")
        self.setCentralWidget(root)
        self._build_drive_dialog()
        self.preview_watcher = QFileSystemWatcher(self)
        self.preview_watcher.fileChanged.connect(self._selection_changed)
        self.log_dialog = QDialog(self)
        self.log_dialog.setWindowTitle("Registro de la sesión")
        self.log_dialog.resize(660, 380)
        log_layout = QVBoxLayout(self.log_dialog)
        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.document().setMaximumBlockCount(4000)
        log_layout.addWidget(self.log_output)
        self.local_files_button.setFocus()

    def _show_history(self) -> None:
        if self.history_dialog is None:
            self.history_dialog = TranscriptHistoryDialog(self.state_store, self)
        self.history_dialog.show_history()

    def _show_workspace(self) -> None:
        if not self.workspace.isHidden():
            return
        for button in (self.local_files_button, self.drive_button):
            self.empty_buttons.removeWidget(button)
            self.toolbar.addWidget(button)
        configure_button(self.local_files_button, "fa5s.folder-open")
        self.local_files_button.style().unpolish(self.local_files_button)
        self.local_files_button.style().polish(self.local_files_button)
        self.local_files_button.setText("Añadir archivos")
        self.toolbar.addStretch()
        self.empty.hide()
        self.workspace.show()
        self.local_files_button.show()
        self.drive_button.show()

    def _build_drive_dialog(self) -> None:
        self.drive_dialog = QDialog(self)
        self.drive_dialog.setWindowTitle("Importar de Google Drive")
        self.drive_dialog.resize(580, 180)
        layout = QVBoxLayout(self.drive_dialog)
        self.auth_status_label = QLabel("Sin conectar")
        self.auth_status_label.setWordWrap(True)
        self.auth_status_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.auth_status_label)
        self.connect_button = QPushButton("Conectar Google")
        self.connect_button.clicked.connect(self.connect_google)
        layout.addWidget(self.connect_button)
        self.drive_help = QWidget()
        help_layout = QVBoxLayout(self.drive_help)
        self.credentials_hint = QLabel()
        self.credentials_hint.setWordWrap(True)
        help_layout.addWidget(self.credentials_hint)
        links = QHBoxLayout()
        for label, url in (("Crear credenciales", CREATE_CREDENTIALS_URL),
                           ("Activar Drive API", ENABLE_DRIVE_API_URL), ("Guía de Google", GOOGLE_GUIDE_URL)):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, url=url: QDesktopServices.openUrl(QUrl(url)))
            links.addWidget(button)
        help_layout.addLayout(links)
        layout.addWidget(self.drive_help)
        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText("Enlace o ID de un archivo o carpeta de Drive")
        self.folder_input.setAccessibleName("Enlace o ID de Drive")
        self.folder_input.returnPressed.connect(self.search_files)
        self.search_button = QPushButton("Buscar archivos")
        self.search_button.clicked.connect(self.search_files)
        layout.addWidget(self.folder_input)
        layout.addWidget(self.search_button)

    def _open_drive(self) -> None:
        self._refresh_credentials_hint()
        self.drive_dialog.open()
        if self.drive_client.service is None:
            self._auto_connect_if_possible()
        else:
            self.folder_input.setFocus()

    def _show_log(self) -> None:
        self.log_dialog.show()
        self.log_dialog.raise_()

    def _refresh_credentials_hint(self) -> None:
        self.credentials_valid, message = validate_credentials_file()
        self.credentials_hint.setText(message)
        self._refresh_actions()

    def _auto_connect_if_possible(self) -> None:
        if self.credentials_valid and TOKEN_FILE.exists():
            self.connect_google(auto=True)

    def connect_google(self, auto: bool = False) -> None:
        if self.auth_worker and self.auth_worker.isRunning():
            return
        self._refresh_credentials_hint()
        if not self.credentials_valid:
            if not auto:
                QMessageBox.warning(self, "Credenciales", self.credentials_hint.text())
            return
        if auto and not TOKEN_FILE.exists():
            self._refresh_actions()
            return
        self.connect_button.setEnabled(False)
        self.search_button.setEnabled(False)
        self.auth_status_label.setText("Reconectando..." if auto else "Conectando...")
        self.auth_worker = AuthWorker(self.drive_client, interactive=not auto)
        self.auth_worker.success.connect(self._auth_success)
        self.auth_worker.failed.connect(lambda error: self._auth_failed(error, show_dialog=not auto))
        self.auth_worker.finished.connect(self._refresh_actions)
        self.auth_worker.start()
        self._refresh_actions()

    def _auth_success(self, user_label: str) -> None:
        self.auth_status_label.setText(f"Conectado: {user_label}")
        self.statusBar().showMessage("Google conectado")
        self._refresh_actions()

    def _auth_failed(self, error: str, show_dialog: bool = True) -> None:
        self.auth_status_label.setText(f"No se pudo conectar. {error}")
        if show_dialog:
            QMessageBox.warning(self, "Google", error)
            self._refresh_credentials_hint()
        else:
            self.statusBar().showMessage(error)
        self._refresh_actions()

    def search_files(self) -> None:
        if self.drive_client.service is None:
            QMessageBox.information(self, "Google", "Primero conecta Google.")
            return
        try:
            target = parse_drive_target(self.folder_input.text())
        except ValueError as exc:
            QMessageBox.warning(self, "Drive", str(exc))
            return

        if self._busy():
            return
        self.search_button.setEnabled(False)
        if target.kind == "file":
            self.statusBar().showMessage("Cargando archivo de Drive...")
        else:
            self.statusBar().showMessage("Buscando archivos recursivamente...")
        self.list_worker = ListFilesWorker(self.drive_client, target)
        self.list_worker.success.connect(self._files_loaded)
        self.list_worker.failed.connect(self._files_failed)
        self.list_worker.finished.connect(self._refresh_actions)
        self.list_worker.start()
        self._refresh_actions()

    def _files_loaded(self, result) -> None:
        files, root = result
        for file in files:
            old_row = self.rows.get(file.id)
            if old_row is not None:
                current = self._row_job(old_row)
                if current.drive_file.version == file.version:
                    current.drive_file.can_trash = file.can_trash
                    if file.is_local:
                        self.files_table.item(old_row, 0).setCheckState(Qt.Checked)
                    self._paint_job(current)
                    continue
                del self.jobs[current.id]
            file.root_folder_id = root
            job = self.state_store.restore(file)
            self.jobs[job.id] = job
            if old_row is None:
                row = self.files_table.rowCount()
                self.files_table.insertRow(row)
                self.rows[file.id] = row
            else:
                row = old_row
            with QSignalBlocker(self.files_table):
                name = QTableWidgetItem(file.name)
                name.setData(Qt.UserRole, job.id)
                name.setToolTip(file.display_path)
                name.setFlags(name.flags() | Qt.ItemIsUserCheckable)
                name.setCheckState(Qt.Checked if file.is_local else Qt.Unchecked)
                self.files_table.setItem(row, 0, name)
                self.files_table.setItem(row, 1, QTableWidgetItem())
                self.files_table.setItem(row, 2, QTableWidgetItem())
                action = QPushButton()
                action.clicked.connect(lambda checked=False, row=row: self._row_action(row))
                self.files_table.setCellWidget(row, 3, action)
                self._paint_job(job)
        if self.rows:
            self._show_workspace()
        if not self.drive_dialog.isHidden():
            self.drive_dialog.accept()
        count = len(files)
        message = "1 archivo encontrado" if count == 1 else f"{count} archivos encontrados"
        self.statusBar().showMessage(message if count else "No se encontraron archivos de audio o vídeo.")
        self._selection_changed()

    def select_local_files(self) -> None:
        patterns = " ".join(f"*{extension}" for extension in sorted(MEDIA_EXTENSIONS))
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Elegir archivos de audio o video",
            str(Path.home()),
            f"Audio y video ({patterns});;Todos los archivos (*)",
        )
        if not paths:
            return

        files: list[DriveFile] = []
        for value in paths:
            path = Path(value).expanduser().resolve()
            if not path.is_file() or path.suffix.lower() not in MEDIA_EXTENSIONS:
                continue
            try:
                files.append(DriveFile.from_local(path))
            except OSError as exc:
                self.append_log(f"{path.name} · {exc}")

        if not files:
            QMessageBox.warning(self, "Archivos locales", "No seleccionaste archivos de audio o video compatibles.")
            return
        self._files_loaded((files, ""))
        self.transcribe_button.setFocus()

    def _files_failed(self, error: str) -> None:
        QMessageBox.warning(self, "Drive", error)
        self.statusBar().showMessage("Error buscando archivos")
        self._refresh_actions()

    def _row_job(self, row: int) -> TranscriptionJob:
        return self.jobs[self.files_table.item(row, 0).data(Qt.UserRole)]

    def selected_jobs(self) -> list[TranscriptionJob]:
        return [self._row_job(index.row()) for index in self.files_table.selectionModel().selectedRows()]

    def _marked_jobs(self) -> list[TranscriptionJob]:
        return [self._row_job(row) for row in range(self.files_table.rowCount())
                if self.files_table.item(row, 0).checkState() == Qt.Checked]

    def _check_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 0:
            self._refresh_actions()

    def _toggle_all_clicked(self) -> None:
        checked = self.select_all_checkbox.checkState() != Qt.Unchecked
        with QSignalBlocker(self.files_table):
            for row in range(self.files_table.rowCount()):
                self.files_table.item(row, 0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self._refresh_actions()

    def _selection_changed(self) -> None:
        self.show_selected_transcript()
        self._refresh_actions()

    def _activate_selected(self) -> None:
        jobs = self.selected_jobs()
        if len(jobs) == 1:
            self._row_action(self.rows[jobs[0].drive_file.id])

    def _row_action(self, row: int) -> None:
        action = self.files_table.cellWidget(row, 3).text()
        self.files_table.selectRow(row)
        job = self._row_job(row)
        if action == "Reintentar subida":
            self._start_upload([job] if job.can_upload else [])
        elif action == "Ver texto":
            self.show_selected_transcript()
            self.transcript_preview.setFocus()
        elif not self._busy():
            self._process([job])

    def start_transcription(self) -> None:
        self._process(self._marked_jobs())

    def _process(self, selected: list[TranscriptionJob]) -> None:
        if self._busy() or not selected:
            return
        jobs = []
        with QSignalBlocker(self.files_table):
            for old in selected:
                file = old.drive_file
                row = self.rows[file.id]
                del self.jobs[old.id]
                job = TranscriptionJob(uuid.uuid4().hex, file, status="en cola",
                                       language=self.language_combo.currentData())
                self.jobs[job.id] = job
                jobs.append(job)
                item = self.files_table.item(row, 0)
                item.setData(Qt.UserRole, job.id)
                item.setCheckState(Qt.Unchecked)
                self._paint_job(job)
        self.process_worker = ProcessWorker(self.drive_client, jobs, self.state_store)
        self.process_worker.job_update.connect(self.apply_job_update)
        self.process_worker.log.connect(self.append_log)
        self.process_worker.finished.connect(self._processing_finished)
        self.process_worker.start()
        self.statusBar().showMessage("Procesando archivos…")
        self._selection_changed()

    def apply_job_update(self, job_id: str, changes: dict[str, Any]) -> None:
        job = self.jobs.get(job_id)
        if job is None:
            return
        previous = job.status
        for key, value in changes.items():
            if hasattr(job, key):
                setattr(job, key, value)
        self._paint_job(job)
        if previous != job.status or "error" in changes:
            if job.error:
                self.append_log(f"{job.drive_file.name} · {job.error}")
            self._notify_terminal_job(job)
            if job in self.selected_jobs():
                self.show_selected_transcript()
            self._refresh_actions()

    def _paint_job(self, job: TranscriptionJob) -> None:
        row = self.rows[job.drive_file.id]
        state = "TXT no disponible" if job.transcript_path and not job.readable else job.status.capitalize()
        if job.status in {"transcribiendo", "descargando"}:
            state += " · " + progress_display(job.progress, job.message)
        self.files_table.item(row, 1).setText(state)
        self.files_table.item(row, 2).setText(job.language_label)
        action = self.files_table.cellWidget(row, 3)
        if job.status == "error de subida" and job.can_upload:
            label = "Reintentar subida"
        elif job.readable:
            label = "Ver texto"
        elif job.status in {"error", "TXT no disponible", "listo", "subido", "error de subida"}:
            label = "Reintentar transcripción"
        else:
            label = "Transcribir"
        action.setText(label)
        action.setAccessibleName(f"{label} · {job.drive_file.name}")
        action.setEnabled(label == "Ver texto" or not self._busy())

    def _notify_terminal_job(self, job: TranscriptionJob) -> None:
        if job.status not in {"listo", "subido", "en papelera", "error", "error de subida"}:
            return
        event_key = (job.id, job.status)
        if event_key in self.notified_events:
            return
        self.notified_events.add(event_key)

        title_by_status = {
            "listo": "Transcripcion lista",
            "subido": "Transcripcion subida",
            "en papelera": "Original movido a la papelera",
            "error": "Tarea con error",
            "error de subida": "No se pudo subir el TXT",
        }
        message = job.drive_file.display_path
        if job.status == "error" and job.error:
            message = f"{job.drive_file.display_path}\n{job.error[:220]}"
        self._show_system_notification(title_by_status[job.status], message)

    def _show_system_notification(self, title: str, message: str) -> None:
        if self.tray_icon and QSystemTrayIcon.supportsMessages():
            self.tray_icon.showMessage(
                title,
                message,
                QSystemTrayIcon.Information,
                7000,
            )
            return

        notify_send = shutil.which("notify-send")
        if notify_send:
            command = [notify_send, "-a", APP_NAME, title, message]
            if APP_ICON_PATH.exists():
                command[1:1] = ["-i", str(APP_ICON_PATH)]
            try:
                subprocess.Popen(command)
            except Exception:
                pass

    def _processing_finished(self) -> None:
        batch = self.process_worker.jobs
        ready = sum(bool(job.transcript_path) for job in batch)
        failed = len(batch) - ready
        parts = []
        if ready:
            parts.append("1 transcripción lista" if ready == 1 else f"{ready} transcripciones listas")
        if failed:
            parts.append("1 archivo con error" if failed == 1 else f"{failed} archivos con error")
        self.statusBar().showMessage(" · ".join(parts))
        self._refresh_actions()

    def append_log(self, line: str) -> None:
        if line:
            self.log_output.appendPlainText(line)

    def upload_selected_jobs(self) -> None:
        self._start_upload([job for job in self.selected_jobs() if job.can_upload])

    def upload_ready_jobs(self) -> None:
        self._start_upload([job for job in self.jobs.values() if job.can_upload])

    def _start_upload(self, jobs: list[TranscriptionJob]) -> None:
        if self._busy() or not jobs or self.drive_client.service is None:
            return
        self.review_worker = UploadReviewWorker(self.drive_client, jobs)
        self.review_worker.ready.connect(self._confirm_upload)
        self.review_worker.failed.connect(self._review_failed)
        self.review_worker.finished.connect(self._refresh_actions)
        self.review_worker.start()
        self.statusBar().showMessage("Comprobando destinos en Drive…")
        self._refresh_actions()

    def _review_failed(self, message: str) -> None:
        self.statusBar().showMessage("No se pudo preparar la subida")
        QMessageBox.warning(self, "Revisar subida", message)

    def _confirm_upload(self, targets: list[UploadTarget]) -> None:
        groups = {}
        for target in targets:
            operation = "Reemplazar" if target.existing_id else "Crear"
            groups.setdefault(target.folder_label, []).append(f"{operation} · {transcript_name(target.job.drive_file)}")
        review = QDialog(self)
        review.setWindowTitle("Revisar subida a Drive")
        review.resize(580, 360)
        layout = QVBoxLayout(review)
        layout.addWidget(QLabel(f"Archivos para subir: {len(targets)}"))
        summary = QPlainTextEdit()
        summary.setReadOnly(True)
        summary.setPlainText("\n\n".join(folder + "\n" + "\n".join(files) for folder, files in groups.items()))
        layout.addWidget(summary)
        buttons = QDialogButtonBox()
        buttons.addButton("Subir a Drive", QDialogButtonBox.AcceptRole)
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.RejectRole)
        cancel.setDefault(True)
        buttons.accepted.connect(review.accept)
        buttons.rejected.connect(review.reject)
        layout.addWidget(buttons)
        if not review.exec():
            self.statusBar().showMessage("Subida cancelada")
            return
        self.upload_worker = UploadWorker(self.drive_client, targets, self.state_store)
        self.upload_worker.job_update.connect(self.apply_job_update)
        self.upload_worker.finished.connect(self._upload_finished)
        self.upload_worker.start()
        self.statusBar().showMessage("Subiendo transcripciones…")
        self._refresh_actions()

    def _upload_finished(self) -> None:
        failures = sum(target.job.status == "error de subida" for target in self.upload_worker.targets)
        message = f"Subida terminada · {failures} con error" if failures else "Subida terminada"
        self.statusBar().showMessage(message)
        self._refresh_actions()

    def trash_selected_jobs(self) -> None:
        jobs = [job for job in self.selected_jobs() if job.can_trash]
        if self._busy() or not jobs or self.drive_client.service is None:
            return
        names = "\n".join(job.drive_file.display_path for job in jobs)
        answer = QMessageBox.question(
            self, "Mover a la papelera", f"¿Mover estos originales a la papelera de Drive?\n\n{names}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.trash_worker = TrashWorker(self.drive_client, jobs, self.state_store)
        self.trash_worker.job_update.connect(self.apply_job_update)
        self.trash_worker.finished.connect(self._refresh_actions)
        self.trash_worker.start()
        self._refresh_actions()

    def open_selected_transcript(self) -> None:
        jobs = self.selected_jobs()
        if len(jobs) == 1 and self.show_selected_transcript():
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(jobs[0].transcript_path)):
                self.statusBar().showMessage("No se pudo abrir el TXT en el editor del sistema.")

    def show_selected_transcript(self) -> bool:
        jobs = self.selected_jobs()
        watched = self.preview_watcher.files()
        if watched:
            self.preview_watcher.removePaths(watched)
        self.transcript_preview.clear()
        self.transcript_preview.hide()
        self.open_transcript_button.hide()
        self.copy_transcript_button.hide()
        self.copy_transcript_button.set_transcript("")
        self.metadata.clear()
        self.detail.setVisible(bool(jobs))
        if len(jobs) != 1:
            self.detail_title.setText(f"{len(jobs)} archivos seleccionados" if jobs else "")
            return False
        job = jobs[0]
        file = job.drive_file
        self.detail_title.setText(file.name)
        self.detail_title.setToolTip(file.name)
        info = f"{file.display_path} · {file.mime_type} · {format_size(file.size)}"
        if job.error:
            info += "\n" + job.error.splitlines()[-1][:240]
        if job.transcript_path:
            try:
                text = Path(job.transcript_path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                self.metadata.setText(info + "\nEl TXT ya no está disponible o no se puede leer.")
                self._paint_job(job)
                return False
            self.preview_watcher.addPath(job.transcript_path)
            self.transcript_preview.setPlainText(text)
            self.transcript_preview.show()
            self.open_transcript_button.show()
            self.copy_transcript_button.set_transcript(text)
            self.copy_transcript_button.show()
        if job.status == "resultado anterior":
            info += "\nResultado anterior · La versión del original no se pudo verificar."
        elif job.status == "original modificado":
            info += "\nEl original ha cambiado desde la última transcripción."
        elif job.status == "TXT no disponible":
            info += "\nEl TXT guardado no está disponible."
        self.metadata.setText(info)
        return bool(job.transcript_path)

    def _busy(self) -> bool:
        return any(worker and worker.isRunning() for worker in
                   (self.process_worker, self.upload_worker, self.review_worker, self.trash_worker, self.list_worker))

    def _refresh_actions(self) -> None:
        busy = self._busy()
        connected = self.drive_client.service is not None
        auth_running = bool(self.auth_worker and self.auth_worker.isRunning())
        self.connect_button.setVisible(not connected)
        self.connect_button.setEnabled(self.credentials_valid and not auth_running)
        self.drive_help.setVisible(not connected and not self.credentials_valid)
        self.folder_input.setVisible(connected)
        self.search_button.setVisible(connected)
        self.search_button.setEnabled(connected and not busy and not auth_running)
        self.local_files_button.setEnabled(not busy)
        self.drive_button.setEnabled(not busy)
        self.language_combo.setEnabled(not busy)
        count = len(self._marked_jobs())
        total = self.files_table.rowCount()
        with QSignalBlocker(self.select_all_checkbox):
            partial = 0 < count < total
            self.select_all_checkbox.setTristate(partial)
            self.select_all_checkbox.setCheckState(
                Qt.PartiallyChecked if partial else (Qt.Checked if count else Qt.Unchecked)
            )
        self.transcribe_button.setText("Transcribir 1 archivo" if count == 1 else f"Transcribir {count} archivos")
        self.transcribe_button.setEnabled(bool(count) and not busy)
        selected = self.selected_jobs()
        can_upload = any(job.can_upload for job in selected)
        upload_count = sum(job.can_upload for job in selected)
        upload_label = f"Subir {upload_count} TXT seleccionados" if upload_count > 1 else "Subir el TXT seleccionado"
        if len(selected) == 1 and selected[0].status == "error de subida":
            upload_label = "Reintentar subida"
        self.upload_selected_action.setText(upload_label)
        self.upload_selected_action.setVisible(connected and can_upload)
        self.upload_ready_action.setVisible(connected and any(job.can_upload for job in self.jobs.values()))
        self.trash_action.setVisible(connected and any(job.can_trash for job in selected))
        for action in (self.upload_selected_action, self.upload_ready_action, self.trash_action):
            action.setEnabled(not busy)
        for job in self.jobs.values():
            button = self.files_table.cellWidget(self.rows[job.drive_file.id], 3)
            button.setEnabled(not busy or button.text() == "Ver texto")

    def closeEvent(self, event) -> None:
        if self._busy() or (self.auth_worker and self.auth_worker.isRunning()):
            self.statusBar().showMessage("Espera a que termine la operación para cerrar la aplicación.")
            event.ignore()
            return
        super().closeEvent(event)


def main() -> int:
    ensure_runtime_dirs()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    apply_desktop_theme(app)
    app.setWindowIcon(app_window_icon())
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
