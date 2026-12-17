"""Validation and encoding helpers for uploaded PPE check images.

Uploads are accepted as raw bytes (JPEG or PNG). The file signature and the
decoded pixel data are both checked, so a renamed file or a corrupt image is
rejected before YOLO inference runs.
"""

from __future__ import annotations

import base64

import cv2
import numpy as np

from errors import ImageProcessingError, InvalidImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4096

JPEG_MAGIC = b'\xff\xd8\xff'
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'


def decode_uploaded_image(body: bytes) -> np.ndarray:
    """Decode a raw JPEG/PNG upload into a BGR OpenCV frame."""
    if not body:
        raise InvalidImageError('No image data was uploaded.')

    if len(body) > MAX_UPLOAD_BYTES:
        raise InvalidImageError('Image is larger than the 10 MB limit.')

    if body.startswith(JPEG_MAGIC):
        media_type = 'image/jpeg'
    elif body.startswith(PNG_MAGIC):
        media_type = 'image/png'
    else:
        raise InvalidImageError('Unsupported image content. Upload a JPEG or PNG image.')

    frame = cv2.imdecode(np.frombuffer(body, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None or frame.size == 0:
        raise InvalidImageError(f'The uploaded {media_type} file could not be decoded.')

    height, width = frame.shape[:2]
    if max(height, width) > MAX_IMAGE_DIMENSION:
        raise InvalidImageError('Image dimensions exceed the 4096 px limit.')

    return frame


def annotated_image_data_url(frame: np.ndarray, quality: int = 90) -> str:
    """Encode an annotated frame as a JPEG data URL for the dashboard."""
    success, buffer = cv2.imencode(
        '.jpg',
        frame,
        [int(cv2.IMWRITE_JPEG_QUALITY), quality],
    )
    if not success:
        raise ImageProcessingError('Could not encode the annotated image as JPEG.')

    encoded = base64.b64encode(buffer.tobytes()).decode('ascii')
    return f'data:image/jpeg;base64,{encoded}'
