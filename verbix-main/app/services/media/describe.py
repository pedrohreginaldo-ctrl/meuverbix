#!/usr/bin/env python3
"""Image description using OpenAI Vision API."""

import base64

from openai import OpenAI

from app.config import settings

client = OpenAI(api_key=settings.openai_api_key.get_secret_value())


def detect_mime_type_from_base64(image_b64: str) -> str:
    """Detect MIME type from base64-encoded image data by checking magic bytes."""
    try:
        # Decode just the first few bytes to check the file signature
        image_data = base64.b64decode(image_b64[:20])

        # PNG signature: 89 50 4E 47 0D 0A 1A 0A
        if image_data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"

        # JPEG signature: FF D8 FF
        if image_data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"

        # WebP signature: RIFF...WEBP
        if image_data.startswith(b"RIFF") and b"WEBP" in image_data[:12]:
            return "image/webp"

        # GIF signature: GIF87a or GIF89a
        if image_data.startswith(b"GIF87a") or image_data.startswith(b"GIF89a"):
            return "image/gif"

    except Exception:
        pass

    # Default fallback
    return "image/jpeg"


def describe_image_from_base64(
    image_b64: str,
    mime_type: str = None,
    prompt: str = "Descreva esta imagem em um parágrafo conciso. Se houver um iPhone na imagem, tente também fornecer informações sobre ele.",
) -> str:
    """Describe an image from base64-encoded string. Returns the description text.

    If mime_type is None, it will be automatically detected from the image data.
    """
    if mime_type is None:
        mime_type = detect_mime_type_from_base64(image_b64)

    data_url = f"data:{mime_type};base64,{image_b64}"

    # Call the Responses API with vision model settings from config
    vision = settings.vision_model
    response = client.responses.create(
        model=vision.model,
        reasoning={"effort": vision.reasoning_effort},
        text={"verbosity": vision.verbosity},
        service_tier=vision.service_tier,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt},
                    {
                        "type": "input_image",
                        "image_url": data_url,
                    },
                ],
            }
        ],
    )

    # Extract the model's text output
    if not hasattr(response, "output") or response.output is None:
        raise ValueError("Response missing 'output' field")

    if len(response.output) == 0:
        raise ValueError("Response.output is empty")

    # Find the message item (skip reasoning items)
    message_item = None
    for output_item in response.output:
        item_type = getattr(output_item, "type", None)

        # Skip reasoning items, look for message items
        if item_type == "message" or (
            hasattr(output_item, "content") and output_item.content is not None
        ):
            message_item = output_item
            break

    if message_item is None:
        raise ValueError("No message item found in response")

    # Extract content from message item
    if not hasattr(message_item, "content") or message_item.content is None:
        raise ValueError("Message item missing 'content' field")

    if len(message_item.content) == 0:
        raise ValueError("Content is empty")

    # Find text content
    description = None
    for content_item in message_item.content:
        if hasattr(content_item, "text") and content_item.text is not None:
            description = content_item.text
            break

    if description is None:
        raise ValueError("No text content found in message")

    # Return the description as a single paragraph
    result = description.replace("\n", " ").strip()
    return result
