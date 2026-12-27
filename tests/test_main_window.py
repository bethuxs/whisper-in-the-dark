from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMessageBox, QPushButton, QTableWidget

import desktop_app as app
from tests.test_helpers_and_drive import sample_file


@pytest.fixture
def window(monkeypatch, tmp_path, qapp):
    monkeypatch.setattr(app, "TOKEN_FILE", tmp_path / "token.json")
    monkeypatch.setattr(app, "STATE_DB_PATH", tmp_path / "history.sqlite")
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (True, "Credenciales válidas"))
    monkeypatch.setattr(app.MainWindow, "_show_system_notification", Mock())
    widget = app.MainWindow()
    widget.show()
    yield widget
    widget.close()


def import_local(window, monkeypatch, *files):
    monkeypatch.setattr(app.QFileDialog, "getOpenFileNames", lambda *args: (list(map(str, files)), ""))
    window.local_files_button.click()


def test_empty_and_drive_setup(window, monkeypatch, qapp):
    assert window.windowTitle() == app.APP_NAME
    assert not window.app_icon_label.pixmap().isNull()
    assert not window.workspace.isVisible()
    assert {button.text() for button in window.findChildren(QPushButton) if button.isVisible()} == {
        "Elegir archivos", "Importar de Google Drive",
    }
    assert len(window.findChildren(QTableWidget)) == 1
    monkeypatch.setattr(app, "validate_credentials_file", lambda: (False, "Falta el JSON"))
    window.drive_button.click()
    assert window.drive_help.isVisible()
    assert not window.connect_button.isEnabled()
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    window.connect_google()
    warning.assert_called_once()
    assert "JSON" in warning.call_args.args[-1]
    window.drive_dialog.reject()
    assert window.local_files_button.isEnabled()


def test_drive_connect_and_search(window, monkeypatch, tmp_path):
    monkeypatch.setattr(app.AuthWorker, "start", Mock())
    monkeypatch.setattr(app.ListFilesWorker, "start", Mock())
    app.TOKEN_FILE.touch()
    window.drive_button.click()
    assert window.auth_worker.interactive is False
    window._auth_failed("Sesión caducada", show_dialog=False)
    assert "caducada" in window.statusBar().currentMessage()
    window.connect_button.click()
    assert window.auth_worker.interactive is True
    window.drive_client.service = object()
    window._auth_success("ana@example.com")
    assert window.folder_input.isVisible()
    assert window.connect_button.isHidden()
    warn = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warn)
    window.folder_input.setText("bad url")
    window.search_files()
    warn.assert_called_once()
    window.folder_input.setText("folder123456")
    window.search_button.click()
    assert window.list_worker.target.id == "folder123456"
    window.list_worker.failed.emit("Sin acceso")
    assert "Error buscando" in window.statusBar().currentMessage()
    window.list_worker.success.emit(([], "folder123456"))
    assert "No se encontraron" in window.statusBar().currentMessage()


def test_local_selection_and_mixed_batch(window, monkeypatch, tmp_path):
    monkeypatch.setattr(app.ProcessWorker, "start", Mock())
    one, two = tmp_path / "A.wav", tmp_path / "B.mp4"
    one.touch()
    two.touch()
    import_local(window, monkeypatch, one)
    assert window.transcribe_button.text() == "Transcribir 1 archivo"
    import_local(window, monkeypatch, one, two)
    assert window.files_table.rowCount() == 2
    assert window.transcribe_button.text() == "Transcribir 2 archivos"
    window.select_all_checkbox.click()
    assert not window.transcribe_button.isEnabled()
    window.files_table.item(1, 0).setCheckState(Qt.Checked)
    assert window.select_all_checkbox.checkState() == Qt.PartiallyChecked
    window.select_all_checkbox.click()
    assert window.select_all_checkbox.checkState() == Qt.Checked
    window.transcribe_button.click()
    a, b = window.process_worker.jobs
    assert a.drive_file.is_local
    assert not window.transcribe_button.isEnabled()
    window.process_worker.job_update.emit(a.id, {"status": "transcribiendo", "progress": 42})
    assert "42%" in window.files_table.item(0, 1).text()
    txt = tmp_path / "A.txt"
    txt.write_text("Texto de A")
    window.process_worker.job_update.emit(a.id, {
        "status": "listo", "transcript_path": str(txt), "detected_language": "Portuguese",
    })
    assert window.files_table.item(0, 2).text() == "Portugués (autodetectado)"
    assert window.files_table.item(1, 2).text() == "—"
    window.process_worker.job_update.emit(b.id, {"status": "error", "error": "Audio ilegible"})
    window.process_worker.finished.emit()
    assert window.statusBar().currentMessage() == "1 transcripción lista · 1 archivo con error"
    window.files_table.cellWidget(1, 3).click()
    assert [job.drive_file.name for job in window.process_worker.jobs] == ["B.mp4"]
    assert window._row_job(0) is a


def test_selection_keyboard_and_missing_txt(window, monkeypatch, tmp_path, qapp):
    window._files_loaded(([sample_file(), sample_file(id="f2", name="B.wav")], "a"))
    assert not window._marked_jobs()
    job = window._row_job(0)
    txt = tmp_path / "A.txt"
    txt.write_text("Sólo A")
    window.apply_job_update(job.id, {"status": "listo", "transcript_path": str(txt)})
    window.files_table.selectRow(0)
    window.activateWindow()
    window.files_table.setFocus()
    qapp.processEvents()
    QTest.keyClick(window.files_table, Qt.Key_Return)
    assert window.transcript_preview.toPlainText() == "Sólo A"
    open_url = Mock(return_value=True)
    monkeypatch.setattr(app.QDesktopServices, "openUrl", open_url)
    window.open_transcript_button.click()
    assert open_url.call_args.args[0].toLocalFile() == str(txt)
    window.files_table.selectionModel().select(window.files_table.model().index(1, 0),
        QItemSelectionModel.Select | QItemSelectionModel.Rows)
    assert window.detail_title.text() == "2 archivos seleccionados"
    assert window.transcript_preview.toPlainText() == ""
    window.files_table.selectRow(1)
    assert window.detail_title.text() == "B.wav"
    assert not window.open_transcript_button.isVisible()
    window.files_table.selectRow(0)
    txt.unlink()
    window.open_selected_transcript()
    assert window.transcript_preview.toPlainText() == ""
    assert window.open_transcript_button.isHidden()
    assert "no está disponible" in window.metadata.text()
    assert open_url.call_count == 1
    window.files_table.clearSelection()
    assert window.detail.isHidden()


def test_review_destinations_retry_and_trash(window, monkeypatch, tmp_path):
    window.drive_client.service = object()
    txt = tmp_path / "sample.txt"
    txt.write_text("Texto")
    for id_, folder in (("f1", "raiz-A"), ("f2", "raiz-B")):
        window._files_loaded(([sample_file(id=id_)], folder))
    # The same Drive file is rediscovered under a different search root.
    window._files_loaded(([sample_file(id="f1")], "raiz-C"))
    jobs = list(window.jobs.values())
    for job in jobs:
        window.apply_job_update(job.id, {"status": "listo", "transcript_path": str(txt)})
    monkeypatch.setattr(app.UploadReviewWorker, "start", Mock())
    monkeypatch.setattr(app.UploadWorker, "start", Mock())
    window.upload_ready_jobs()
    review = window.review_worker
    assert [j.drive_file.root_folder_id for j in review.jobs] == ["raiz-A", "raiz-B"]
    targets = [app.UploadTarget(j, j.drive_file.root_folder_id, "id-txt" if i == 0 else "")
               for i, j in enumerate(jobs)]
    monkeypatch.setattr(QDialog, "exec", lambda dlg: QDialog.Rejected)
    review.ready.emit(targets)
    assert window.upload_worker is None

    def approve(dialog):
        summary = dialog.findChild(app.QPlainTextEdit).toPlainText()
        assert "raiz-A\nReemplazar" in summary and "raiz-B\nCrear" in summary
        return QDialog.Accepted

    monkeypatch.setattr(QDialog, "exec", approve)
    review.ready.emit(targets)
    assert window.upload_worker.targets == targets
    window.upload_worker.job_update.emit(jobs[0].id, {"status": "error de subida", "error": "Sin espacio"})
    window.upload_worker.finished.emit()
    assert "1 con error" in window.statusBar().currentMessage()
    window.files_table.cellWidget(0, 3).click()
    assert window.transcript_preview.toPlainText() == "Texto"
    assert window.review_worker.jobs == [jobs[0]]
    window.apply_job_update(jobs[0].id, {"status": "subido", "upload_id": "subido", "error": ""})
    assert window.trash_action.isVisible()
    monkeypatch.setattr(app.TrashWorker, "start", Mock())
    confirm = Mock(return_value=QMessageBox.No)
    monkeypatch.setattr(QMessageBox, "question", confirm)
    window.trash_selected_jobs()
    assert jobs[0].drive_file.name in confirm.call_args.args[2]
    assert window.trash_worker is None
    confirm.return_value = QMessageBox.Yes
    window.trash_selected_jobs()
    assert window.trash_worker.jobs == [jobs[0]]
    jobs[0].drive_file.can_trash = False
    window._refresh_actions()
    assert not window.trash_action.isVisible()


def test_portable_layout_and_busy_states(window, monkeypatch, qapp):
    for width, height in ((1024, 700), (1200, 820)):
        window.resize(width, height)
        qapp.processEvents()
        assert window.size().toTuple() == (width, height)
    window._files_loaded(([sample_file()], "a"))
    window.resize(1024, 700)
    window.files_table.selectRow(0)
    qapp.processEvents()
    assert window.width() == 1024
    assert window.files_table.horizontalScrollBar().maximum() == 0
    assert window.files_table.cellWidget(0, 3).isVisible()
    window._show_log()
    window.append_log("Ejemplo")
    assert window.log_output.toPlainText() == "Ejemplo"
    window.log_dialog.close()
    worker = Mock()
    worker.isRunning.return_value = True
    window.process_worker = worker
    window._refresh_actions()
    assert not window.local_files_button.isEnabled()
    assert not window.files_table.cellWidget(0, 3).isEnabled()
    assert not window.close()
    window.process_worker = None


@pytest.mark.parametrize(("language", "detected", "label"), [
    ("pt", None, "Portugués (manual)"),
    (None, "Haitian Creole", "Criollo haitiano (autodetectado)"),
    (None, None, "Sin registrar"),
])
def test_restore_results_on_reopening(window, monkeypatch, tmp_path, language, detected, label):
    audio = tmp_path / "A.wav"
    audio.touch()
    txt = tmp_path / "A.txt"
    txt.write_text("Texto guardado")
    import_local(window, monkeypatch, audio)
    file = window._row_job(0).drive_file
    window.state_store.mark_processed(file, str(txt), selected_language=language, detected_language=detected)
    reopened = app.MainWindow()
    reopened.show()
    import_local(reopened, monkeypatch, audio)
    assert reopened.files_table.item(0, 2).text() == label
    assert reopened.files_table.cellWidget(0, 3).text() == "Ver texto"
    reopened.files_table.cellWidget(0, 3).click()
    assert reopened.transcript_preview.toPlainText() == "Texto guardado"
    audio.write_bytes(b"Modificado")
    import_local(reopened, monkeypatch, audio)
    assert reopened.files_table.rowCount() == 1
    assert reopened._row_job(0).status == "original modificado"
    assert reopened.files_table.item(0, 2).text() == "—"
    assert reopened.transcript_preview.toPlainText() == ""
    reopened.close()


def test_credential_help_and_local_picker_cancel_or_unsupported(window, monkeypatch, tmp_path):
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    window._open_drive()
    window._auth_failed("Google requiere activar Drive API")
    warning.assert_called_once()
    window.drive_dialog.reject()
    import_local(window, monkeypatch)
    assert window.workspace.isHidden()
    other = tmp_path / "notas.txt"
    other.write_text("Notas")
    import_local(window, monkeypatch, other)
    assert warning.call_count == 2
    assert window.files_table.rowCount() == 0


def test_notifications_once_per_terminal_state(window, monkeypatch):
    window._files_loaded(([sample_file()], "root"))
    job = window._row_job(0)
    notice = window._show_system_notification
    update = {"status": "error", "error": "Sin audio"}
    window.apply_job_update(job.id, update)
    window.apply_job_update(job.id, update)
    notice.assert_called_once()
    assert "Sin audio" in notice.call_args.args[1]


def test_job_without_parent_keeps_local_result(window, tmp_path):
    window.drive_client.service = object()
    txt = tmp_path / "texto.txt"
    txt.write_text("texto")
    window._files_loaded(([sample_file()], ""))
    job = window._row_job(0)
    window.apply_job_update(job.id, {"status": "listo", "transcript_path": str(txt)})
    window.files_table.selectRow(0)
    assert window.transcript_preview.toPlainText() == "texto"
    assert not window.upload_selected_action.isVisible()
    assert not window.upload_ready_action.isVisible()
