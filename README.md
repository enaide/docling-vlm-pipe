# docling-vlm-pipe

OCR de un PDF página a página usando el **pipeline VLM de Docling** con un modelo de visión servido por
**Ollama** en local. Dos scripts, dos configuraciones.

Laboratorio, 07/2025. Sin licencia declarada.

---

## 1. Qué hace

El pipeline VLM de Docling no analiza el PDF con reglas de maquetación: convierte cada página en imagen y le
pide a un modelo de visión que la transcriba. Estos scripts comparan dos configuraciones de ese enfoque.

| Script | Modelo | Prompt | Salida |
|---|---|---|---|
| `lab-vlm-00.py` | `gemma3:4b` | `"OCR the full page to markdown."` | `./output.md` (relativa) |
| `lab-vlm-01.py` | `granite3.3:latest` (`max_tokens` 8192, `temperature` 0.0) | `"Convert this page to markdown. Do not miss any text and only output the bare markdown!"` | ruta absoluta codificada en el código |

Ambos usan `VlmPipeline` + `ApiVlmOptions` contra `http://127.0.0.1:11434/v1/chat/completions`, con
`timeout = 300`, `response_format = ResponseFormat.MARKDOWN` y `enable_remote_services=True`.

`lab-vlm-01.py` añade, antes de convertir:

- comprobación de que Ollama responde en `/api/tags`;
- listado de modelos disponibles;
- detección de modelos de visión por palabra clave (`llava`, `gemma`, `vision`, `granite`), con salida temprana
  si no hay ninguno.

Entrada: `input/2408.09869v4.pdf`.

## 2. Stack

| Pieza | Valor |
|---|---|
| Conversión | `docling` (`DocumentConverter`, `VlmPipeline`, `VlmPipelineOptions`, `ApiVlmOptions`) |
| Inferencia | Ollama en `127.0.0.1:11434` (endpoint compatible con la API de chat de OpenAI) |
| Utilidades | `requests`, `python-dotenv`, `PIL`, `pydantic` |
| Python | 3.10.18 (`.python-version`) |

**Nota de reproducibilidad**: el `pyproject.toml` declara `dependencies = []` y el `uv.lock` solo contiene el
proyecto. Las dependencias reales son:

```bash
pip install docling requests python-dotenv pillow pydantic
```

Pendiente declararlas (ver §5).

## 3. Puesta en marcha

```bash
# 1. Modelos en Ollama (según el script)
ollama pull gemma3:4b
ollama pull granite3.3
ollama serve

# 2. Dependencias
python3.10 -m venv .venv && source .venv/bin/activate
pip install docling requests python-dotenv pillow pydantic

# 3. Ejecución desde la raíz del proyecto
python lab-vlm-00.py
python lab-vlm-01.py
```

En una máquina distinta, ajusta `ollama_host` en `lab-vlm-01.py` y la URL de `ollama_vlm_options()` en
`lab-vlm-00.py`.

## 4. Decisiones de diseño

- **Modelo por HTTP, no embebido**: Docling solo necesita una URL y un prompt; el modelo vive fuera del proceso.
  Cambiar de modelo es cambiar dos líneas, sin reinstalar nada.
- **Formato de respuesta Markdown**: se pide Markdown explícitamente (`ResponseFormat.MARKDOWN`) en lugar de
  dejar el formato al criterio del modelo.
- **Verificación previa del host**: `lab-vlm-01.py` falla rápido si Ollama no responde o si no hay modelos de
  visión, en lugar de esperar el timeout de 300 s por página.
- **Timeout largo**: 300 s por página es deliberado; una página densa en un modelo de 4B puede tardar.

## 5. Limitaciones

- **Dependencias no declaradas**: `pyproject.toml` vacío y `uv.lock` sin paquetes.
- **Exportación incompleta**: `lab-vlm-01.py` incluye `export_results()` (Markdown, HTML y JSON) y
  `print_statistics()` (páginas, caracteres, palabras, líneas y tamaño por formato), pero **ambas están
  comentadas**: la ejecución real solo escribe un Markdown. El HTML y el JSON, además, se construían de forma
  simplificada, como advierte un comentario del propio código.
- **Ruta de salida de otra máquina**: `output_dir` en `lab-vlm-01.py` apunta a
  `/home/enaide/Documents/projects/python/...`, que no coincide con la ubicación actual del proyecto; hay que
  ajustarla antes de ejecutar.
- **Sin comparación con el pipeline clásico**: no hay medición de calidad ni de tiempo frente al pipeline de
  maquetación de Docling.
- Sin pruebas automatizadas ni integración continua.

## 6. Estructura

```
.
├── lab-vlm-00.py        pipeline VLM mínimo con gemma3:4b
├── lab-vlm-01.py        pipeline VLM con verificación de Ollama y utilidades de exportación
├── input/
│   └── 2408.09869v4.pdf
├── pyproject.toml       dependencias (vacías)
└── uv.lock
```

## 7. Trabajo pendiente

1. Declarar `docling`, `requests`, `python-dotenv`, `pillow` y `pydantic`, y regenerar el lock.
2. Parametrizar host, modelo, prompt y rutas.
3. Reactivar `export_results()` y `print_statistics()` con rutas relativas.
4. Medir tiempo y calidad frente al pipeline clásico de Docling sobre el mismo PDF.
