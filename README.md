# Whisper In The Dark

Aplicación de escritorio para Linux que transcribe audio y vídeo con Whisper en tu equipo. Puedes elegir archivos locales o importarlos desde Google Drive. Cada transcripción se guarda como texto en el idioma del audio.

## Instalación

Necesitas Python 3.11 o posterior, Bash y FFmpeg. En Debian o Ubuntu puedes instalar FFmpeg y el módulo de entornos virtuales con `sudo apt install ffmpeg python3-venv`.

```bash
git clone https://github.com/bethuxs/whisper-in-the-dark.git
cd whisper-in-the-dark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run_app.sh
```

La configuración inicial usa el modelo multilingüe `small` y una GPU NVIDIA con CUDA. Para usar la CPU, cambia `DEVICE="cuda"` por `DEVICE="cpu"` en [trans.sh](trans.sh). La primera transcripción descarga el modelo. Después puedes procesar archivos locales sin conexión.

## Transcribir archivos

1. Pulsa **Elegir archivos** y selecciona uno o varios audios o vídeos.
2. En **Idioma del audio**, deja **Detectar automáticamente** para que Whisper reconozca el idioma de cada archivo. Si todos están en el mismo idioma, puedes elegirlo para el lote.
3. Los archivos locales quedan marcados al elegirlos. Ajusta el lote si lo necesitas y pulsa **Transcribir**. El botón indica cuántos vas a procesar.
4. Cuando termine un archivo, la columna **Idioma** mostrará, por ejemplo, **Portugués (autodetectado)** o **Portugués (manual)**. Los resultados anteriores que carecen de ese dato muestran **Sin registrar**.
5. Pulsa **Ver texto** para leer el resultado en la aplicación o **Abrir TXT** para abrirlo en el editor del sistema.

Al volver a elegir el mismo archivo, **Ver texto** recupera su TXT si el original conserva la versión procesada. Los TXT de historiales antiguos aparecen como **Resultado anterior** cuando no se puede verificar esa versión.

La aplicación guarda los TXT en `transcripts/` y el historial en `state/`. Los archivos locales originales se conservan.

## Importar desde Google Drive

1. En Google Cloud, activa Google Drive API y configura la pantalla de consentimiento OAuth. Si usas el modo de prueba, añade tu cuenta como usuario de prueba.
2. Crea un cliente OAuth de tipo **Aplicación de escritorio**. Guarda el JSON descargado como `credentials.json` en la raíz del proyecto.
3. En la aplicación, pulsa **Importar de Google Drive** y luego **Conectar Google**. Autoriza el acceso con tu cuenta.
4. Pega el enlace o ID de un archivo o carpeta y pulsa **Buscar archivos**. Marca los resultados y transcríbelos como los archivos locales.

Puedes subir un TXT o un lote desde **Más opciones**. Antes de enviar, verás la carpeta de cada archivo y si se creará o reemplazará un TXT. Si falla la subida, **Reintentar subida** reutiliza el texto local. La aplicación guarda la sesión en `token.json`. Tanto ese archivo como `credentials.json` quedan fuera de Git.

## Uso desde la terminal

```bash
./trans.sh "entrevista.mp4" "segunda entrevista.m4a"
./trans.sh --language pt "entrevista en portugués.mp4"
```

Sin `--language`, Whisper detecta el idioma de cada archivo. El script escribe los TXT en el directorio desde el que lo ejecutas.

## Pruebas

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
