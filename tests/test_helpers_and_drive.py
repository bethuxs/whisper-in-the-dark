import io
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import desktop_app as app


class ExecResult:
    def __init__(self, result):
        self.result = result

    def execute(self):
        return self.result


def sample_file(**overrides):
    data = {
        "id": "file1",
        "name": "video demo.mp4",
        "mime_type": "video/mp4",
        "size": 2048,
        "modified_time": "2026-07-13T10:00:00Z",
        "folder_path": "sub",
        "can_trash": True,
        "web_view_link": "https://drive.test/file1",
    }
    data.update(overrides)
    return app.DriveFile(**data)


def valid_credentials_payload():
    return {
        "installed": {
            "client_id": "client.apps.googleusercontent.com",
            "project_id": "project",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": "secret",
            "redirect_uris": ["http://localhost"],
        }
    }


def write_credentials(path: Path, payload=None):
    path.write_text(json.dumps(payload or valid_credentials_payload()), encoding="utf-8")


def test_dataclasses_and_helpers(monkeypatch, tmp_path):
    assert sample_file(folder_path="").display_path == "video demo.mp4"
    assert sample_file(folder_path="folder").display_path == "folder/video demo.mp4"
    assert app.safe_filename('  a/b:c?  name\t.mp4  ') == "a_b_c_ name_.mp4"
    assert app.safe_filename("///") == "___"
    assert app.drive_query_string("a\\b'c") == "a\\\\b\\'c"
    assert app.parse_drive_folder_id("https://drive.google.com/drive/folders/abc_DEF-123") == "abc_DEF-123"
    assert app.parse_drive_folder_id("https://drive.google.com/open?id=folder123456") == "folder123456"
    assert app.parse_drive_folder_id("folder123456") == "folder123456"
    assert app.parse_drive_target("https://drive.google.com/drive/folders/abc_DEF-123") == app.DriveTarget(
        "folder", "abc_DEF-123"
    )
    assert app.parse_drive_target(
        "https://drive.google.com/file/d/1Nmw5u0tI_L5jU69ScXu8vpU6hAd3BjuV/view?usp=drive_link"
    ) == app.DriveTarget("file", "1Nmw5u0tI_L5jU69ScXu8vpU6hAd3BjuV")
    assert app.parse_drive_target("https://drive.google.com/open?id=folder123456") == app.DriveTarget(
        "unknown", "folder123456"
    )
    assert app.parse_drive_target("folder123456") == app.DriveTarget("unknown", "folder123456")
    with pytest.raises(ValueError):
        app.parse_drive_folder_id("")
    with pytest.raises(ValueError):
        app.parse_drive_folder_id("https://example.com/no-folder")
    with pytest.raises(ValueError):
        app.parse_drive_target("https://example.com/no-drive-id")
    assert app.format_size(None) == "-"
    assert app.format_size(7) == "7 B"
    assert app.format_size(1536) == "1.5 KB"
    assert app.format_size(2 * 1024 * 1024) == "2.0 MB"
    assert app.is_media_candidate({"mimeType": "audio/mpeg", "name": "x"})
    assert app.is_media_candidate({"mimeType": "application/octet-stream", "name": "x.MP4"})
    assert not app.is_media_candidate({"mimeType": app.FOLDER_MIME, "name": "folder"})
    assert app.tail("abcdef", 3) == "def"
    assert app.extract_percent("Transcribiendo 42%") == 42
    assert app.extract_percent("0%|###| 120%") == 100
    assert app.extract_percent("sin porcentaje") is None
    assert app.progress_display(12, "Descargando 73%") == "73%"
    assert app.progress_display(150, "") == "100%"

    monkeypatch.setattr(app, "DOWNLOAD_DIR", tmp_path / "downloads")
    monkeypatch.setattr(app, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    monkeypatch.setattr(app, "STATE_DIR", tmp_path / "state")
    app.ensure_runtime_dirs()
    assert (tmp_path / "downloads").is_dir()
    assert (tmp_path / "audio").is_dir()
    assert (tmp_path / "transcripts").is_dir()
    assert (tmp_path / "state").is_dir()


def test_app_window_icon_uses_asset(monkeypatch, tmp_path, qapp):
    icon_file = tmp_path / "app_icon.png"
    icon_file.write_bytes(app.APP_ICON_PATH.read_bytes())
    monkeypatch.setattr(app, "APP_ICON_PATH", icon_file)
    assert not app.app_window_icon().isNull()


def test_state_store_tracks_new_processed_uploaded_trashed_and_modified(tmp_path):
    store = app.StateStore(tmp_path / "state.sqlite3")
    drive_file = sample_file(size=10, modified_time="2026-01-01T00:00:00Z")

    assert store.record_seen(drive_file) == "nuevo"
    assert store.record_seen(drive_file) == "sin cambios"

    store.mark_processed(drive_file, "transcripts/file.txt")
    assert store.record_seen(drive_file) == "transcrito"

    store.mark_uploaded(drive_file, "upload-id", "upload-link")
    assert store.record_seen(drive_file) == "subido"

    store.mark_trashed(drive_file)
    assert store.record_seen(drive_file) == "en papelera"

    modified = sample_file(size=11, modified_time="2026-01-02T00:00:00Z")
    assert store.record_seen(modified) == "modificado"
    record = store.get(drive_file.id)
    assert record["size"] == 11
    assert app.nullable_int(None) is None
    assert app.nullable_int("12") == 12


def test_validate_credentials_file_branches(monkeypatch, tmp_path):
    credentials = tmp_path / "credentials.json"
    monkeypatch.setattr(app, "CREDENTIALS_FILE", credentials)
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "Falta credentials.json" in message

    credentials.write_text("{", encoding="utf-8")
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "no es JSON valido" in message

    credentials.write_text(json.dumps({"web": {"client_id": "x"}}), encoding="utf-8")
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "Web app" in message

    credentials.write_text(json.dumps({"other": {}}), encoding="utf-8")
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "Desktop app" in message

    credentials.write_text(json.dumps({"installed": {"client_id": "x"}}), encoding="utf-8")
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "Faltan" in message

    write_credentials(credentials)
    valid, message = app.validate_credentials_file()
    assert valid
    assert message == "credentials.json valido"

    monkeypatch.setattr(
        app.InstalledAppFlow,
        "from_client_secrets_file",
        Mock(side_effect=RuntimeError("bad oauth")),
    )
    valid, message = app.validate_credentials_file()
    assert not valid
    assert "bad oauth" in message


def test_format_auth_error_adds_google_testing_guidance():
    original = (
        "Whisper In The Dark no completo el proceso de verification de Google. "
        "En este momento, la app se esta probando. Error 403: access_denied"
    )

    message = app.format_auth_error(RuntimeError(original))

    assert "Google Auth Platform > Audience" in message
    assert "Test users" in message
    assert app.GOOGLE_AUTH_AUDIENCE_URL in message
    assert app.SCOPES[0] in message
    assert original in message


def test_format_auth_error_leaves_unrelated_errors_unchanged():
    assert app.format_auth_error(RuntimeError("network down")) == "network down"


def test_drive_client_connect_uses_existing_valid_token(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    app.TOKEN_FILE.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))

    creds = SimpleNamespace(valid=True, expired=False, refresh_token=None, has_scopes=lambda scopes: True)
    monkeypatch.setattr(app.Credentials, "from_authorized_user_file", Mock(return_value=creds))
    flow_factory = Mock()
    monkeypatch.setattr(app.InstalledAppFlow, "from_client_secrets_file", flow_factory)

    service = Mock()
    service.about.return_value.get.return_value.execute.return_value = {
        "user": {"emailAddress": "user@example.com"}
    }
    monkeypatch.setattr(app, "build", Mock(return_value=service))

    client = app.DriveClient()
    assert client.connect() == "user@example.com"
    assert client.service is service
    flow_factory.assert_not_called()


def test_drive_client_connect_refreshes_expired_token(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    app.TOKEN_FILE.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))

    creds = Mock(valid=False, expired=True, refresh_token="refresh-token")
    creds.has_scopes.return_value = True
    creds.to_json.return_value = '{"token": "refreshed"}'
    monkeypatch.setattr(app.Credentials, "from_authorized_user_file", Mock(return_value=creds))
    service = Mock()
    service.about.return_value.get.return_value.execute.return_value = {
        "user": {"displayName": "Beto"}
    }
    monkeypatch.setattr(app, "build", Mock(return_value=service))

    assert app.DriveClient().connect() == "Beto"
    creds.refresh.assert_called_once()


def test_drive_client_connect_reauthorizes_after_invalid_grant(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    monkeypatch.setattr(app, "CREDENTIALS_FILE", tmp_path / "credentials.json")
    app.TOKEN_FILE.write_text("{}", encoding="utf-8")
    write_credentials(app.CREDENTIALS_FILE)
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))

    expired_creds = Mock(valid=False, expired=True, refresh_token="revoked-token")
    expired_creds.has_scopes.return_value = True
    expired_creds.refresh.side_effect = app.RefreshError(
        "invalid_grant: Token has been expired or revoked."
    )
    monkeypatch.setattr(
        app.Credentials,
        "from_authorized_user_file",
        Mock(return_value=expired_creds),
    )

    new_creds = Mock(valid=True)
    new_creds.to_json.return_value = '{"token": "new"}'
    flow = Mock()
    flow.run_local_server.return_value = new_creds
    monkeypatch.setattr(app.InstalledAppFlow, "from_client_secrets_file", Mock(return_value=flow))

    service = Mock()
    service.about.return_value.get.return_value.execute.return_value = {
        "user": {"emailAddress": "user@example.com"}
    }
    monkeypatch.setattr(app, "build", Mock(return_value=service))

    assert app.DriveClient().connect() == "user@example.com"
    flow.run_local_server.assert_called_once_with(port=0)
    assert app.TOKEN_FILE.read_text(encoding="utf-8") == '{"token": "new"}'


def test_drive_client_connect_removes_invalid_grant_token_noninteractive(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    app.TOKEN_FILE.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))

    creds = Mock(valid=False, expired=True, refresh_token="revoked-token")
    creds.has_scopes.return_value = True
    creds.refresh.side_effect = app.RefreshError(
        "invalid_grant: Token has been expired or revoked."
    )
    monkeypatch.setattr(app.Credentials, "from_authorized_user_file", Mock(return_value=creds))
    flow_factory = Mock()
    monkeypatch.setattr(app.InstalledAppFlow, "from_client_secrets_file", flow_factory)

    with pytest.raises(RuntimeError, match="vencio o fue revocada"):
        app.DriveClient().connect(interactive=False)

    assert not app.TOKEN_FILE.exists()
    flow_factory.assert_not_called()


def test_drive_client_connect_runs_oauth_when_token_missing_or_scope_changed(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    monkeypatch.setattr(app, "CREDENTIALS_FILE", tmp_path / "credentials.json")
    write_credentials(app.CREDENTIALS_FILE)
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))

    creds = Mock(valid=True, expired=False, refresh_token=None)
    creds.has_scopes.return_value = False
    creds.to_json.return_value = '{"token": "new"}'
    flow = Mock()
    flow.run_local_server.return_value = creds
    monkeypatch.setattr(app.InstalledAppFlow, "from_client_secrets_file", Mock(return_value=flow))
    service = Mock()
    service.about.return_value.get.return_value.execute.return_value = {"user": {}}
    monkeypatch.setattr(app, "build", Mock(return_value=service))

    assert app.DriveClient().connect() == "Google"
    assert app.TOKEN_FILE.read_text(encoding="utf-8") == '{"token": "new"}'


def test_drive_client_connect_noninteractive_does_not_open_oauth(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "missing-token.json")
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "ok"))
    flow_factory = Mock()
    monkeypatch.setattr(app.InstalledAppFlow, "from_client_secrets_file", flow_factory)

    with pytest.raises(RuntimeError, match="sesion de Google valida"):
        app.DriveClient().connect(interactive=False)

    flow_factory.assert_not_called()


def test_drive_client_requires_service():
    client = app.DriveClient()
    with pytest.raises(RuntimeError):
        client.require_service()
    client.service = "service"
    assert client.require_service() == "service"


def test_drive_client_lists_media_files_recursively():
    files_api = Mock()
    files_api.get.return_value = ExecResult({"id": "root", "name": "Root", "mimeType": app.FOLDER_MIME})
    files_api.list.side_effect = [
        ExecResult(
            {
                "files": [
                    {"id": "sub", "name": "Sub", "mimeType": app.FOLDER_MIME},
                    {
                        "id": "v1",
                        "name": "root.mp4",
                        "mimeType": "video/mp4",
                        "size": "100",
                        "modifiedTime": "2026-01-01T00:00:00Z",
                        "capabilities": {"canTrash": True},
                        "webViewLink": "root-link",
                    },
                    {"id": "doc", "name": "doc", "mimeType": "application/vnd.google-apps.document"},
                    {"id": "txt", "name": "note.txt", "mimeType": "text/plain"},
                ]
            }
        ),
        ExecResult(
            {
                "files": [
                    {
                        "id": "a1",
                        "name": "audio.m4a",
                        "mimeType": "application/octet-stream",
                        "size": "200",
                        "modifiedTime": "2026-01-02T00:00:00Z",
                        "capabilities": {"canTrash": False},
                        "webViewLink": "audio-link",
                    }
                ]
            }
        ),
    ]
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    result = client.list_media_files_recursive("root")
    assert [file.display_path for file in result] == ["Sub/audio.m4a", "root.mp4"]
    assert result[0].can_trash is False
    assert result[1].size == 100


def test_drive_client_lists_target_folder():
    client = app.DriveClient()
    client.list_media_files_recursive = Mock(return_value=[sample_file()])
    files_api = Mock()
    files_api.get.return_value = ExecResult({"id": "root", "name": "Root", "mimeType": app.FOLDER_MIME})
    service = Mock()
    service.files.return_value = files_api
    client.service = service

    files, root_id = client.list_target_files(app.DriveTarget("folder", "root"))
    assert files == [sample_file()]
    assert root_id == "root"


def test_drive_client_lists_target_single_file():
    files_api = Mock()
    files_api.get.return_value = ExecResult(
        {
            "id": "file1",
            "name": "clip.mp4",
            "mimeType": "video/mp4",
            "size": "300",
            "modifiedTime": "2026-01-03T00:00:00Z",
            "parents": ["parent-folder"],
            "capabilities": {"canTrash": True},
            "webViewLink": "file-link",
        }
    )
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    files, root_id = client.list_target_files(app.DriveTarget("file", "file1"))
    assert root_id == "parent-folder"
    assert len(files) == 1
    assert files[0].id == "file1"
    assert files[0].parent_id == "parent-folder"


def test_drive_client_lists_target_single_file_without_parent_for_local_transcription():
    files_api = Mock()
    files_api.get.return_value = ExecResult(
        {
            "id": "file1",
            "name": "clip.mp4",
            "mimeType": "video/mp4",
            "size": "300",
            "modifiedTime": "2026-01-03T00:00:00Z",
            "capabilities": {"canTrash": True},
            "webViewLink": "file-link",
        }
    )
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    files, root_id = client.list_target_files(app.DriveTarget("unknown", "file1"))
    assert root_id == ""
    assert len(files) == 1
    assert files[0].id == "file1"
    assert files[0].parent_id == ""


def test_drive_client_lists_target_rejects_mismatches_and_non_media():
    client = app.DriveClient()
    files_api = Mock()
    service = Mock()
    service.files.return_value = files_api
    client.service = service

    files_api.get.return_value = ExecResult({"id": "file1", "name": "clip.mp4", "mimeType": "video/mp4"})
    with pytest.raises(ValueError, match="parece de carpeta"):
        client.list_target_files(app.DriveTarget("folder", "file1"))

    files_api.get.return_value = ExecResult({"id": "folder", "name": "Root", "mimeType": app.FOLDER_MIME})
    with pytest.raises(ValueError, match="parece de archivo"):
        client.list_target_files(app.DriveTarget("file", "folder"))

    files_api.get.return_value = ExecResult({"id": "doc", "name": "doc.txt", "mimeType": "text/plain"})
    with pytest.raises(ValueError, match="audio/video"):
        client.list_target_files(app.DriveTarget("unknown", "doc"))


def test_drive_client_download_file(monkeypatch, tmp_path):
    class Status:
        def __init__(self, progress):
            self._progress = progress

        def progress(self):
            return self._progress

    class FakeDownloader:
        def __init__(self, handle, request, chunksize):
            self.handle = handle
            self.calls = 0

        def next_chunk(self):
            self.calls += 1
            if self.calls == 1:
                self.handle.write(b"abc")
                return Status(0.5), False
            return Status(1), True

    files_api = Mock()
    files_api.get_media.return_value = object()
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service
    monkeypatch.setattr(app, "MediaIoBaseDownload", FakeDownloader)
    progress = []
    target = tmp_path / "download.bin"

    client.download_file(sample_file(), target, progress.append)
    assert target.read_bytes() == b"abc"
    assert progress == [50, 100]


def test_drive_client_folder_lookup_and_create():
    files_api = Mock()
    files_api.list.side_effect = [
        ExecResult({"files": [{"id": "existing"}]}),
        ExecResult({"files": []}),
    ]
    files_api.create.return_value = ExecResult({"id": "created"})
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    assert client.ensure_child_folder("parent", "Child", create=False) == "existing"
    assert client.ensure_child_folder("parent", "New") == "created"
    assert files_api.list.call_count == 2
    files_api.create.assert_called_once()


def test_drive_client_upload_updates_existing_transcript(monkeypatch, tmp_path):
    transcript = tmp_path / "video demo.txt"
    transcript.write_text("texto", encoding="utf-8")
    files_api = Mock()
    files_api.list.side_effect = [
        ExecResult({"files": []}),
        ExecResult({"files": [{"id": "sub-folder"}]}),
        ExecResult({"files": [{"id": "existing-txt", "webViewLink": "old"}]}),
    ]
    files_api.create.return_value = ExecResult({"id": "trans-folder"})
    files_api.update.return_value = ExecResult({"id": "existing-txt", "webViewLink": "updated-link"})
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    result = client.upload_or_update_transcript("root", sample_file(folder_path="sub"), transcript, expected_id="existing-txt")
    assert result == {"id": "existing-txt", "link": "updated-link"}
    files_api.update.assert_called_once()


def test_drive_client_upload_creates_new_transcript(tmp_path):
    transcript = tmp_path / "video demo.txt"
    transcript.write_text("texto", encoding="utf-8")
    files_api = Mock()
    files_api.list.side_effect = [
        ExecResult({"files": [{"id": "trans-folder"}]}),
        ExecResult({"files": []}),
    ]
    files_api.create.return_value = ExecResult({"id": "new-txt", "webViewLink": "new-link"})
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    result = client.upload_or_update_transcript("root", sample_file(folder_path=""), transcript, expected_id="")
    assert result == {"id": "new-txt", "link": "new-link"}
    assert files_api.create.call_count == 1


def test_drive_client_move_to_trash():
    files_api = Mock()
    files_api.update.return_value = ExecResult({"id": "file1", "trashed": True})
    service = Mock()
    service.files.return_value = files_api
    client = app.DriveClient()
    client.service = service

    client.move_to_trash(sample_file())
    files_api.update.assert_called_once()
    assert files_api.update.call_args.kwargs["body"] == {"trashed": True}


def test_convert_to_wav_success_and_failures(monkeypatch, tmp_path):
    source = tmp_path / "in.mp4"
    source.write_text("video", encoding="utf-8")
    output = tmp_path / "out.wav"

    monkeypatch.setattr(app.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        app.convert_to_wav(source, output)

    monkeypatch.setattr(app.shutil, "which", lambda name: "/usr/bin/ffmpeg")

    def fake_run_success(command, **kwargs):
        Path(command[-1]).write_text("wav", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.subprocess, "run", fake_run_success)
    app.convert_to_wav(source, output)
    assert output.exists()

    def fake_run_failure(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, "", "ffmpeg failed")

    output.unlink()
    monkeypatch.setattr(app.subprocess, "run", fake_run_failure)
    with pytest.raises(RuntimeError, match="ffmpeg failed"):
        app.convert_to_wav(source, output)

    def fake_run_no_output(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.subprocess, "run", fake_run_no_output)
    with pytest.raises(RuntimeError, match="WAV esperado"):
        app.convert_to_wav(source, output)


@pytest.mark.parametrize("language", [None, "pt"])
def test_language_passed_to_whisper(monkeypatch, tmp_path, language):
    script = tmp_path / "trans.sh"
    script.write_bytes(app.SCRIPT_PATH.read_bytes())
    script.chmod(0o755)
    bin_dir = tmp_path / ".venv" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "activate").write_text('export PATH="$VENV_DIR/bin:$PATH"\n')
    whisper = bin_dir / "whisper"
    whisper.write_text('#!/bin/bash\nprintf "%s\\n" "$@" > args.txt\ntouch "audio de prueba.txt"\n')
    whisper.chmod(0o755)
    audio = tmp_path / "audio de prueba.wav"
    audio.touch()
    monkeypatch.setattr(app, "SCRIPT_PATH", script)
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path)

    app.run_transcription(audio, audio.with_suffix(".txt"), lambda _: None, language=language)
    args = (tmp_path / "args.txt").read_text().splitlines()
    assert args[0] == str(audio)
    if language is None:
        assert "--language" not in args
    else:
        assert args[args.index("--language") + 1] == language


def test_run_transcription_success_and_failure(monkeypatch, tmp_path):
    script = tmp_path / "trans.sh"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    audio = tmp_path / "audio.wav"
    audio.write_text("wav", encoding="utf-8")
    expected = tmp_path / "audio.txt"
    monkeypatch.setattr(app, "SCRIPT_PATH", script)
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path)

    class FakePopenSuccess:
        stdout = ["line 1\n", "line 2\n"]

        def __init__(self, command, **kwargs):
            expected.write_text("texto", encoding="utf-8")

        def wait(self):
            return 0

    logs = []
    monkeypatch.setattr(app.subprocess, "Popen", FakePopenSuccess)
    app.run_transcription(audio, expected, logs.append)
    assert logs == ["line 1", "line 2"]

    class FakePopenFailure:
        stdout = ["bad\n"]

        def __init__(self, command, **kwargs):
            pass

        def wait(self):
            return 1

    expected.unlink()
    monkeypatch.setattr(app.subprocess, "Popen", FakePopenFailure)
    with pytest.raises(RuntimeError, match="bad"):
        app.run_transcription(audio, expected, logs.append)

    missing = tmp_path / "missing.sh"
    monkeypatch.setattr(app, "SCRIPT_PATH", missing)
    with pytest.raises(FileNotFoundError):
        app.run_transcription(audio, expected, logs.append)


def test_run_transcription_reads_carriage_return_progress(monkeypatch, tmp_path):
    script = tmp_path / "trans.sh"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    audio = tmp_path / "audio.wav"
    audio.write_text("wav", encoding="utf-8")
    expected = tmp_path / "audio.txt"
    monkeypatch.setattr(app, "SCRIPT_PATH", script)
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path)

    class FakePopenProgress:
        def __init__(self, command, **kwargs):
            expected.write_text("texto", encoding="utf-8")
            self.stdout = io.StringIO("Detected language: Portuguese\n 12%|#\r 88%|########\nfinal\n")

        def wait(self):
            return 0

    logs = []
    progress = []
    monkeypatch.setattr(app.subprocess, "Popen", FakePopenProgress)
    assert app.run_transcription(audio, expected, logs.append, progress.append) == "Portuguese"
    assert progress == [12, 88]
    assert logs[-1] == "final"


def test_cleanup_temp_files(tmp_path):
    keep = Path()
    directory = tmp_path / "directory"
    directory.mkdir()
    remove = tmp_path / "remove"
    remove.write_text("x", encoding="utf-8")
    app.cleanup_temp_files(keep, directory, remove)
    assert directory.exists()
    assert not remove.exists()


def test_restore_legacy_record_and_pin_processed_version(tmp_path):
    import sqlite3

    db = tmp_path / "state.sqlite3"
    txt = tmp_path / "resultado.txt"
    txt.write_text("un resultado previo")
    file = sample_file(root_folder_id="a")
    store = app.StateStore(db)
    store.mark_processed(file, str(txt))
    with sqlite3.connect(db) as connection:
        for column in ("processed_version", "processed_root", "processed_folder",
                       "selected_language", "detected_language"):
            connection.execute(f"ALTER TABLE drive_files DROP COLUMN {column}")

    store = app.StateStore(db)
    legacy = store.restore(sample_file(root_folder_id="b"))
    assert legacy.status == "resultado anterior"
    assert legacy.language_label == "Sin registrar"
    assert legacy.readable and not legacy.can_upload
    assert store.get(file.id)["processed_version"] is None
    store.mark_processed(file, str(txt))
    recovered = store.restore(sample_file(root_folder_id="b", folder_path="otro"))
    assert recovered.can_upload
    assert (recovered.drive_file.root_folder_id, recovered.drive_file.folder_path) == ("a", "sub")
    for _ in range(2):
        changed = store.restore(sample_file(size=file.size + 1))
        assert changed.status == "original modificado"
        assert not changed.readable
    txt.unlink()
    missing = store.restore(sample_file())
    assert missing.status == "TXT no disponible" and not missing.can_upload


def test_drive_upload_rejects_unreviewed_replacement_and_ambiguous_names(tmp_path):
    client = app.DriveClient()
    files = Mock()
    client.service = Mock()
    client.service.files.return_value = files
    files.list.return_value = ExecResult({"files": []})
    assert client.ensure_transcript_folder("root", "sub", create=False) == ""
    assert client.existing_transcript("", "A.txt") == ""
    files.create.assert_not_called()
    client.ensure_transcript_folder = Mock(return_value="destino")
    files.list.return_value = ExecResult({"files": [{"id": "otro"}]})
    with pytest.raises(ValueError, match="destino cambió"):
        client.upload_or_update_transcript("root", sample_file(), tmp_path / "A.txt", expected_id="")
    files.update.assert_not_called()
    files.list.return_value = ExecResult({"files": [{"id": "a"}, {"id": "b"}]})
    with pytest.raises(ValueError, match="varios archivos"):
        client.existing_transcript("destino", "A.txt")
