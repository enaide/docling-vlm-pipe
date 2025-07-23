import os
import json
import time
import subprocess
import requests
from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling.datamodel.pipeline_options import VlmPipelineOptions, ResponseFormat
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions

def format_bytes(byte_count):
    """Formats bytes into a human-readable string (KB, MB, etc.)."""
    if byte_count is None:
        return "N/A"
    power = 1024
    n = 0
    power_labels = {0: '', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
    while byte_count >= power and n < len(power_labels):
        byte_count /= power
        n += 1
    return f"{byte_count:.1f} {power_labels[n]}"

def export_results(doc, output_dir):
    """Exports the document to Markdown, HTML, and JSON formats."""
    print("Exporting to different formats...")
    os.makedirs(output_dir, exist_ok=True)

    base_filename = os.path.splitext(os.path.basename(doc.name or "docling_output"))[0]

    # Define output paths
    paths = {
        'md': os.path.join(output_dir, f"{base_filename}.md"),
        'html': os.path.join(output_dir, f"{base_filename}.html"),
        'json': os.path.join(output_dir, f"{base_filename}.json")
    }

    # Export Markdown
    with open(paths['md'], 'w', encoding='utf-8') as f:
        f.write(doc.texts)
    print(f"Markdown exported to: {paths['md']}")

    # Export HTML (assuming a simple conversion for this example)
    html_content = f"<html><head><title>{doc.title}</title></head><body><pre>{doc.texts}</pre></body></html>"
    with open(paths['html'], 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"HTML exported to: {paths['html']}")

    # Export JSON
    # NOTE: A real 'doc' object might have a .to_dict() or .to_json() method.
    # We simulate it here for a complete example.
    json_data = {
        'title': doc.name,
        'pages': len(doc.pages),
        'text': doc.texts
    }
    with open(paths['json'], 'w', encoding='utf-8') as f:
        json.dump(json_data, f, indent=4)
    print(f"JSON exported to: {paths['json']}")

    return paths

def check_ollama_status(ollama_host):
    """
    Check if a remote Ollama instance is running and if vision models are available
    by making API calls.

    :param ollama_host: The base URL of the Ollama host (e.g., "http://192.168.1.55:11434")
    :return: True if the host is reachable and has a vision model, False otherwise.
    """
    print(f"Checking Ollama status at remote host: {ollama_host}...")

    # El endpoint de la API para listar los modelos locales es /api/tags
    api_url = f"{ollama_host}/api/tags"

    try:
        # Hacemos una petición GET al endpoint de la API
        response = requests.get(api_url, timeout=10)  # Timeout de 10 segundos

        # Esto lanzará un error si la respuesta es 4xx o 5xx (ej. 404 Not Found)
        response.raise_for_status()

        # Si la petición fue exitosa, el host está activo
        print(f"✅ Host Ollama responded successfully from {ollama_host}")

        # Extraemos la lista de modelos del JSON de la respuesta
        models_data = response.json().get('models', [])
        if not models_data:
            print("⚠️ Ollama is running, but no models are installed.")
            return False

        model_names = [model['name'] for model in models_data]

        print("Available models:")
        print("\n".join(f"  - {name}" for name in model_names))

        # Comprobamos si alguno de los nombres de modelo contiene palabras clave de visión
        vision_keywords = ['llava', 'gemma', 'vision', 'granite']
        for name in model_names:
            if any(keyword in name.lower() for keyword in vision_keywords):
                print("\n✅ Vision model detected!")
                return True

        # Si el bucle termina, no se encontraron modelos de visión
        print("\n❌ No vision models detected on the remote host.")
        print("To install a vision model on the host, run: ollama pull llava:7b")
        return False

    except requests.exceptions.ConnectionError:
        print(f"❌ Error: Could not connect to Ollama at {ollama_host}.")
        print("   Please ensure the host address is correct and Ollama is running on it.")
        return False
    except requests.exceptions.Timeout:
        print(f"❌ Error: Connection to {ollama_host} timed out.")
        return False
    except requests.exceptions.RequestException as e:
        print(f"❌ An error occurred while communicating with the Ollama API: {e}")
        return False

def print_statistics(doc, total_time, pdf_path, output_paths, model_options):
    """Calculates and prints detailed processing statistics."""
    num_pages = len(doc.pages)
    num_chars = len(doc.text)
    num_words = len(doc.text.split())
    num_lines = len(doc.text.splitlines())

    # File Sizes
    pdf_size = os.path.getsize(pdf_path)
    md_size = os.path.getsize(output_paths['md'])
    html_size = os.path.getsize(output_paths['html'])
    json_size = os.path.getsize(output_paths['json'])

    # Efficiency
    avg_time_per_page = total_time / num_pages if num_pages > 0 else 0
    chars_per_second = num_chars / total_time if total_time > 0 else 0
    pages_per_minute = num_pages / (total_time / 60) if total_time > 0 else 0

    # Compression
    compression_ratio = pdf_size / md_size if md_size > 0 else 0

    print("\n\n" + "=" * 50)
    print("📊 PROCESSING STATISTICS")
    print("=" * 50)
    print(f"📄 Document: {doc.title}")
    print(f"📖 Total Pages: {num_pages}")
    print(f"⏱️  Total Processing Time: {total_time:.2f} seconds")
    print(f"⚡ Average Time per Page: {avg_time_per_page:.2f} seconds")

    print("\n📊 Content Statistics:")
    print(f"  - Characters: {num_chars:,}")
    print(f"  - Words: {num_words:,}")
    print(f"  - Lines: {num_lines:,}")

    print("\n🗂️  File Sizes:")
    print(f"  - Original PDF: {format_bytes(pdf_size)} ({pdf_size:,} bytes)")
    print(f"  - Markdown: {format_bytes(md_size)} ({md_size:,} bytes)")
    print(f"  - HTML: {format_bytes(html_size)} ({html_size:,} bytes)")
    print(f"  - JSON: {format_bytes(json_size)} ({json_size:,} bytes)")

    print("\n🚀 Processing Efficiency:")
    print(f"  - Characters/second: {int(chars_per_second)}")
    print(f"  - Pages/minute: {pages_per_minute:.1f}")

    print("\n🤖 Model Information:")
    print(f"  - Model: {model_options['name']}")
    print(f"  - Endpoint: {model_options['endpoint']}")
    print(f"  - Response Format: {model_options['format'].name}")  # .name to get string from Enum

    print(f"\n🔄 Compression Ratio: {compression_ratio:.1f}x (PDF to Markdown)")


def main():
    ollama_host = "http://127.0.0.1:11434"  # <-- Cambia esto por la IP de tu host
    pdf_path = "./input/2408.09869v4.pdf"
    output_dir = "/home/enaide/Documents/projects/python/docling/docling-vlm-pipe/results/output.md"
    model_name = "granite3.3:latest"

    if not os.path.exists(pdf_path):
        print(f"Error: PDF file not found at {pdf_path}")
        return

    if not check_ollama_status(ollama_host):
        return
    print(f"Processing PDF file: {pdf_path}")
    print("Setting up Docling converter with Ollama VLM pipeline...")

    # --- Pipeline Setup ---
    api_vlm_options = ApiVlmOptions(
        url="http://127.0.0.1:11434/v1/chat/completions",
        params={"model": model_name, "max_tokens": 8192, "temperature": 0.0},
        prompt="Convert this page to markdown. Do not miss any text and only output the bare markdown!",
        timeout=300,
        response_format=ResponseFormat.MARKDOWN,
    )
    pipeline_options = VlmPipelineOptions(
        vlm_options=api_vlm_options,
        generate_page_images=True,
        enable_remote_services=True,
    )
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_cls=VlmPipeline,
                pipeline_options=pipeline_options,
            )
        }
    )

    try:
        # --- Conversion ---
        print(f"Converting PDF document using Ollama model: {model_name}...")
        start_time = time.time()
        result = converter.convert(source=pdf_path)
        markdown_content = result.document.export_to_markdown()
        with open(output_dir, "w", encoding="utf-8") as f:
            f.write(markdown_content)
        #doc = result.document
        # Manually set a document title for statistics if not automatically inferred
        #if not hasattr(doc, 'title') or not doc.name:
        #    doc.name = os.path.splitext(os.path.basename(pdf_path))[0]

        #conversion_time = time.time() - start_time

        # --- Output and Statistics ---
        print("\nConversion completed successfully!")
        #print(f"Document title: {doc.name}")
        #print(f"Number of pages: {len(doc.pages)}")

        #output_paths = export_results(doc, output_dir)

        #print("\n\n" + "=" * 50)
        #print("MARKDOWN PREVIEW (first 500 characters):")
        #print("=" * 50)
        #print(doc.text[:500] + "...")

        model_info = {
            'name': model_name,
            'endpoint': 'http://localhost:11434',
            'format': api_vlm_options.response_format
        }
        #print_statistics(doc, conversion_time, pdf_path, output_paths, model_info)

        #print("\n\n" + "=" * 50)
        #print("✅ PROCESSING COMPLETE!")
        #print("=" * 50 + "\n")

    except Exception as e:
        print(f"\n--- An error occurred during conversion ---")
        print(str(e))
if __name__ == "__main__":
    main()