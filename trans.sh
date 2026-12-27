#!/usr/bin/env bash

# No uso set -e para que, si falla un archivo, siga con los demás
set -u

# Configuración por defecto
MODEL="small"
LANGUAGE=""
language_args=()
DEVICE="cuda"
OUTPUT_FORMAT="txt"
OUTPUT_DIR="$(pwd)"

# Carpeta donde está este script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

# Validar argumentos
if [[ ${1:-} == "--language" ]]; then
    if [[ -z ${2:-} ]]; then
        echo "Falta el idioma después de --language." >&2
        exit 1
    fi
    LANGUAGE=$2
    language_args=(--language "$LANGUAGE")
    shift 2
fi

if [ "$#" -eq 0 ]; then
    echo "Uso:"
    echo "  ./trans.sh [--language idioma] archivo1.mp3 [archivo2.m4a ...]"
    echo ""
    echo "Ejemplo:"
    echo "  ./trans.sh --language pt \"$HOME/Descargas/audio 1.mp3\""
    exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "Error: no encontré el entorno virtual en:"
    echo "$VENV_DIR"
    exit 1
fi

# Activar entorno virtual
source "$VENV_DIR/bin/activate"

# Evitar el aviso molesto de CUDA disponible pero usando CPU
export PYTHONWARNINGS="ignore:Performing inference on CPU when CUDA is available"

echo "Archivos recibidos: $#"
echo "Modelo: $MODEL"
echo "Idioma: ${LANGUAGE:-detección automática por archivo}"
echo "Dispositivo: $DEVICE"
echo "Salida: $OUTPUT_DIR"
echo ""

FAILED=0

for AUDIO_FILE in "$@"; do
    echo "----------------------------------------"
    echo "Transcribiendo:"
    echo "$AUDIO_FILE"
    echo ""

    if [ ! -f "$AUDIO_FILE" ]; then
        echo "Error: el archivo no existe:"
        echo "$AUDIO_FILE"
        FAILED=1
        continue
    fi

    if whisper "$AUDIO_FILE" \
        "${language_args[@]}" \
        --model "$MODEL" \
        --device "$DEVICE" \
        --fp16 False \
        --output_format "$OUTPUT_FORMAT" \
        --output_dir "$OUTPUT_DIR"; then

        echo ""
        echo "Listo:"
        echo "$AUDIO_FILE"
    else
        echo ""
        echo "Falló la transcripción de:"
        echo "$AUDIO_FILE"
        FAILED=1
    fi

    echo ""
done

echo "----------------------------------------"

if [ "$FAILED" -eq 0 ]; then
    echo "Todas las transcripciones terminaron correctamente."
else
    echo "Algunas transcripciones fallaron. Revisa los mensajes anteriores."
fi

echo "Archivos generados en:"
echo "$OUTPUT_DIR"

exit "$FAILED"
