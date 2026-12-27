from pathlib import Path
from unittest.mock import Mock

import pytest

import desktop_app as app
from tests.test_helpers_and_drive import sample_file


def collect_signal(signal):
    values = []
    signal.connect(lambda *args: values.append(args))
    return values


def test_auth_worker_success_and_failure(qapp):
    ok_client = Mock()
    ok_client.connect.return_value = "user@example.com"
    worker = app.AuthWorker(ok_client)
    successes = collect_signal(worker.success)
    failures = collect_signal(worker.failed)
    worker.run()
    assert successes == [("user@example.com",)]
    assert failures == []

    bad_client = Mock()
    bad_client.connect.side_effect = RuntimeError("no auth")
    worker = app.AuthWorker(bad_client)
    failures = collect_signal(worker.failed)
    worker.run()
    assert failures == [("no auth",)]


def test_list_files_worker_success_and_failure(qapp):
    files = [sample_file()]
    ok_client = Mock()
    ok_client.list_target_files.return_value = (files, "folder")
    worker = app.ListFilesWorker(ok_client, app.DriveTarget("folder", "folder"))
    successes = collect_signal(worker.success)
    worker.run()
    assert successes == [((files, "folder"),)]

    bad_client = Mock()
    bad_client.list_target_files.side_effect = RuntimeError("bad folder")
    worker = app.ListFilesWorker(bad_client, app.DriveTarget("folder", "folder"))
    failures = collect_signal(worker.failed)
    worker.run()
    assert failures == [("bad folder",)]


def test_process_worker_success(monkeypatch, tmp_path, qapp):
    monkeypatch.setattr(app, "DOWNLOAD_DIR", tmp_path / "downloads")
    monkeypatch.setattr(app, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    job = app.TranscriptionJob(id="job1", drive_file=sample_file())
    client = Mock()

    def fake_download(file, target, progress):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("video", encoding="utf-8")
        progress(25)

    def fake_convert(download_path, audio_path):
        assert download_path.exists()
        audio_path.write_text("wav", encoding="utf-8")

    def fake_transcribe(audio_path, expected_transcript, log_callback, progress_callback=None, *, language):
        assert language is None
        assert audio_path.exists()
        expected_transcript.parent.mkdir(parents=True, exist_ok=True)
        expected_transcript.write_text("texto", encoding="utf-8")
        log_callback("ok")
        progress_callback(77)
        return "Portuguese"

    client.download_file.side_effect = fake_download
    monkeypatch.setattr(app, "convert_to_wav", fake_convert)
    monkeypatch.setattr(app, "run_transcription", fake_transcribe)
    state_store = app.StateStore(tmp_path / "state.sqlite3")

    worker = app.ProcessWorker(client, [job], state_store)
    updates = collect_signal(worker.job_update)
    logs = collect_signal(worker.log)
    finished = collect_signal(worker.finished_ok)
    worker.run()

    assert [update[1]["status"] for update in updates if "status" in update[1]][-1] == "listo"
    assert updates[-1][1]["transcript_path"].endswith(".txt")
    assert updates[-1][1]["detected_language"] == "Portuguese"
    assert state_store.restore(job.drive_file).language_label == "Portugués (autodetectado)"
    assert any(update[1].get("progress") == 25 for update in updates)
    assert any(update[1].get("progress") == 77 for update in updates)
    assert updates[-1][1]["progress"] == 100
    assert logs == [("ok",)]
    assert finished == [()]
    assert state_store.get(job.drive_file.id)["last_processed_at"]
    assert list((tmp_path / "downloads").glob("*")) == []
    assert list((tmp_path / "audio").glob("*")) == []


def test_process_worker_failure(monkeypatch, tmp_path, qapp):
    monkeypatch.setattr(app, "DOWNLOAD_DIR", tmp_path / "downloads")
    monkeypatch.setattr(app, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    job = app.TranscriptionJob(id="job1", drive_file=sample_file())
    client = Mock()

    def fake_download(file, target, progress):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("video", encoding="utf-8")

    client.download_file.side_effect = fake_download
    monkeypatch.setattr(app, "convert_to_wav", Mock(side_effect=RuntimeError("convert bad")))

    worker = app.ProcessWorker(client, [job], app.StateStore(tmp_path / "state.sqlite3"))
    updates = collect_signal(worker.job_update)
    worker.run()
    assert updates[-1][1]["status"] == "error"
    assert "convert bad" in updates[-1][1]["error"]


def test_upload_worker_success_and_missing_transcript(tmp_path, qapp):
    ready = tmp_path / "ready.txt"
    ready.write_text("texto", encoding="utf-8")
    job_ok = app.TranscriptionJob(id="ok", drive_file=sample_file(), transcript_path=str(ready))
    job_bad = app.TranscriptionJob(
        id="bad",
        drive_file=sample_file(id="file2"),
        transcript_path=str(tmp_path / "missing.txt"),
    )
    client = Mock()
    client.upload_or_update_transcript.return_value = {"id": "txt1", "link": "link"}
    state_store = app.StateStore(tmp_path / "state.sqlite3")
    targets = [app.UploadTarget(job_ok, "Root", ""), app.UploadTarget(job_bad, "Root", "")]
    worker = app.UploadWorker(client, targets, state_store)
    updates = collect_signal(worker.job_update)
    finished = collect_signal(worker.finished_ok)

    worker.run()
    assert updates[0] == (
        "ok",
        {"status": "subiendo", "message": "Subiendo transcripcion a Drive", "progress": 0},
    )
    assert updates[1][1]["status"] == "subido"
    assert updates[1][1]["upload_id"] == "txt1"
    assert updates[1][1]["progress"] == 100
    assert updates[2][0] == "bad"
    assert updates[2][1]["status"] == "error de subida"
    assert finished == [()]
    assert state_store.get(job_ok.drive_file.id)["uploaded_file_id"] == "txt1"


def test_process_worker_uses_local_file_without_downloading(monkeypatch, tmp_path, qapp):
    monkeypatch.setattr(app, "DOWNLOAD_DIR", tmp_path / "downloads")
    monkeypatch.setattr(app, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(app, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    source = tmp_path / "source.mp3"
    source.write_bytes(b"original")
    drive_file = sample_file(id=f"local:{source}", name=source.name, local_path=str(source))
    job = app.TranscriptionJob(id="local-job", drive_file=drive_file, language="pt")
    client = Mock()

    def fake_convert(input_path, audio_path):
        assert input_path == source
        audio_path.write_bytes(b"wav")

    def fake_transcribe(audio_path, transcript_path, log_callback, progress_callback=None, *, language):
        assert language == "pt"
        transcript_path.parent.mkdir(parents=True, exist_ok=True)
        transcript_path.write_text("texto", encoding="utf-8")

    monkeypatch.setattr(app, "convert_to_wav", fake_convert)
    monkeypatch.setattr(app, "run_transcription", fake_transcribe)
    worker = app.ProcessWorker(client, [job], app.StateStore(tmp_path / "state.sqlite3"))
    updates = collect_signal(worker.job_update)
    worker.run()

    client.download_file.assert_not_called()
    assert source.read_bytes() == b"original"
    assert worker.state_store.restore(job.drive_file).language_label == "Portugués (manual)"
    assert updates[-1][1]["status"] == "listo"


def test_trash_worker_success_and_failure(tmp_path, qapp):
    job_ok = app.TranscriptionJob(id="ok", drive_file=sample_file())
    job_bad = app.TranscriptionJob(id="bad", drive_file=sample_file(id="bad"))
    client = Mock()
    client.move_to_trash.side_effect = [None, RuntimeError("denied")]
    state_store = app.StateStore(tmp_path / "state.sqlite3")
    worker = app.TrashWorker(client, [job_ok, job_bad], state_store)
    updates = collect_signal(worker.job_update)
    finished = collect_signal(worker.finished_ok)

    worker.run()
    assert updates[0][1]["status"] == "en papelera"
    assert updates[0][1]["trashed"] is True
    assert "denied" in updates[1][1]["error"]
    assert finished == [()]
    assert state_store.get(job_ok.drive_file.id)["trashed"] == 1
