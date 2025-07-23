import logging
import os
from pathlib import Path
import requests
from dotenv import load_dotenv
from docling.datamodel.base_models import InputFormat
from pydantic import AnyUrl
from docling.datamodel.pipeline_options import (
    ApiVlmOptions,
    ResponseFormat,
    VlmPipelineOptions
)
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from io import BytesIO
from PIL import Image

def ollama_vlm_options(model: str, prompt: str):
    options = ApiVlmOptions(
        url = AnyUrl("http://127.0.0.1:11434/v1/chat/completions"),  # Default to ollama
        params=dict(
            model=model,
        ),
        prompt=prompt,
        timeout=300,  # Increased timeout to 300 seconds
        scale=1.0,
        response_format=ResponseFormat.MARKDOWN,
    )
    return options

logger = logging.getLogger(__name__)  # Get the logger


def api_image_request(url: str, prompt: str, image_data: bytes, timeout: int) -> str:
    """
    Sends an image and prompt to a VLM API and returns the text response.

    Args:
        url: The URL of the VLM API endpoint.
        prompt: The text prompt to send with the image.
        image_data: The image data as bytes.
        timeout: The timeout for the request in seconds.

    Returns:
        The text response from the API.

    Raises:
        requests.exceptions.HTTPError: If the API returns an HTTP error.
        Exception: For other errors during the API call.
    """
    try:
        logger.debug(f"api_image_request: Sending request to URL: {url}")  # Log URL
        logger.debug(f"api_image_request: Prompt: {prompt[:50]}...")  # Log first 50 chars of prompt
        logger.debug(f"api_image_request: Image data length: {len(image_data)} bytes")  # Log image size

        r = requests.post(
            url,
            headers={"Content-Type": "multipart/form-data"},
            files={
                "image": ("image.jpg", image_data, "image/jpeg"),
                "prompt": (None, prompt),
            },
            timeout=timeout,
        )

        logger.debug(f"api_image_request: Response status code: {r.status_code}")  # Log status code
        logger.debug(f"api_image_request: Response text: {r.text[:100]}...")  # Log first 100 chars of response

        r.raise_for_status()
        return r.text
    except requests.exceptions.HTTPError as e:
        logger.error(f"api_image_request: HTTPError: {e}, Response text: {e.response.text}")
        raise e
    except Exception as e:
        logger.error(f"api_image_request: Exception: {e}")
        raise e

def main():
    logging.basicConfig(level=logging.INFO)
    input_doc_path = Path("./input/2408.09869v4.pdf")
    output_file_path = Path("output.md")  # Define the output file

    pipeline_options = VlmPipelineOptions(
        enable_remote_services=True
    )

    pipeline_options.vlm_options = ollama_vlm_options(
        model="gemma3:4b",
        prompt="OCR the full page to markdown.",
    )

    doc_converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline_options,
                pipeline_cls=VlmPipeline,
            )
        }
    )

    try:
        result = doc_converter.convert(input_doc_path)
        markdown_content = result.document.export_to_markdown()

        # Write the markdown content to a file
        with open(output_file_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)
        logging.info(f"Markdown output written to {output_file_path}")
    except Exception as e:
        logging.error(f"An error occurred: {e}")  # catch any error
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
