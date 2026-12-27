# Whisper In The Dark

Estas pautas se aplican a la aplicación de escritorio y a sus recursos gráficos.

<!-- codebase-memory-mcp:start -->
For structural codebase exploration, use the installed `codebase-memory` skill.
<!-- codebase-memory-mcp:end -->

## Diseño

- Mantén el estilo Material de la aplicación. Usa superficies claras, títulos breves, iconos planos y una acción principal por vista. Escribe los controles y mensajes en español.
- Usa **azul royal `#4169E1`** para el logo, los botones principales y el acento de Qt. El logo es una cabeza de perfil gritando con dos trazos de voz. Conserva la transparencia y una sola tinta. La fuente es `assets/app_icon_source.png` y el PNG que carga la aplicación es `assets/app_icon.png` (512 × 512). Comprueba su legibilidad a 16, 24 y 40 px.
- Usa blanco sobre el botón principal. Para acciones secundarias, iconos y enlaces usa azul oscuro `#2849AC`. El fondo de ventana es `#F4F7FF`, las superficies son blancas y el texto principal es azul marino `#17274D`. Las filas seleccionadas usan `#DBE5FF` con texto marino.
- Centraliza los colores en `desktop_app.py`. Usa `apply_desktop_theme` y `QPalette` para los roles de Qt, y `APP_STYLESHEET` para el aspecto y los estados de los controles. Reutiliza `configure_button`, `configure_table` y `app_window_icon` en las vistas y diálogos nuevos.
- Conserva el foco de teclado visible, las etiquetas de las acciones y los mensajes de error con su causa. Al cambiar el diseño, comprueba la pantalla inicial, la tabla con una fila seleccionada y los diálogos a 1024 × 700.

## Stack y flujo de trabajo

- La interfaz es nativa de escritorio para Linux, en Python 3.11+ con PySide6, Qt Widgets, estilo Fusion y QtAwesome. `desktop_app.py` contiene la ventana, los diálogos y los trabajadores en segundo plano. Comunica su progreso a la interfaz con señales de Qt.
- FFmpeg convierte los medios a WAV. `trans.sh` invoca la CLI local de OpenAI Whisper con el modelo multilingüe `small` y CUDA por defecto. Conserva la detección automática por archivo y pasa `--language` cuando el usuario seleccione el idioma.
- `StateStore` guarda el historial en SQLite. Mantén la compatibilidad con las bases existentes al añadir campos. La integración opcional de Google Drive usa Google API Client y OAuth de escritorio. El flujo local funciona sin credenciales de Google.
- Las dependencias de ejecución están en `requirements.txt` y las de pruebas en `requirements-dev.txt`. Usa el entorno `.venv` y arranca la aplicación con `./run_app.sh`.
- Ejecuta `.venv/bin/python -m pytest`. La suite usa pytest, pytest-cov y Qt en modo `offscreen`. El umbral de cobertura de `desktop_app.py` está configurado en `pyproject.toml` al 90 %.
