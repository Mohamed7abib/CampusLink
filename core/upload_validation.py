from pathlib import Path

from django import forms
from PIL import Image, UnidentifiedImageError


MAX_UPLOAD_SIZE = 5 * 1024 * 1024


def validate_image_upload(upload, label):
    if not upload:
        return upload
    if upload.size > MAX_UPLOAD_SIZE:
        raise forms.ValidationError(f"{label} must be 5 MB or smaller.")
    if not getattr(upload, "content_type", "").startswith("image/"):
        raise forms.ValidationError(f"Upload a valid {label.lower()}.")
    try:
        image = Image.open(upload)
        image.verify()
    except (UnidentifiedImageError, OSError):
        raise forms.ValidationError(f"Upload a valid {label.lower()}.")
    finally:
        upload.seek(0)
    return upload


def validate_document_upload(upload, extensions, label):
    if not upload:
        return upload
    if upload.size > MAX_UPLOAD_SIZE:
        raise forms.ValidationError(f"{label} must be 5 MB or smaller.")
    extension = Path(upload.name).suffix.lower().lstrip(".")
    if extension not in extensions:
        raise forms.ValidationError(f"Upload a valid {label.lower()}.")
    header = upload.read(8)
    upload.seek(0)
    valid_headers = {
        "pdf": header.startswith(b"%PDF"),
        "doc": header.startswith(b"\xd0\xcf\x11\xe0"),
        "docx": header.startswith(b"PK"),
    }
    if not valid_headers.get(extension, False):
        raise forms.ValidationError(f"Upload a valid {label.lower()}.")
    return upload
