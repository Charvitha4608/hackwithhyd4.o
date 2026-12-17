"""A tiny multipart/form-data reader for POST /voice/intent, using only the standard library.

Why: FastAPI's ``Form``/``UploadFile`` need ``python-multipart``, which is not an approved
dependency (AGENTS.md 3). The voice route receives two small fields (``audio``, ``elder_id``)
with a hard size cap, so the stdlib ``email`` parser is enough.
"""

from __future__ import annotations

from dataclasses import dataclass
from email.parser import BytesParser
from email.policy import HTTP


@dataclass(frozen=True)
class FormPart:
    data: bytes
    content_type: str | None
    filename: str | None


class MultipartError(ValueError):
    """The body is not a readable multipart/form-data document."""


def parse_form(body: bytes, content_type: str) -> dict[str, FormPart]:
    """``{field name: FormPart}`` (first occurrence wins). Raises MultipartError."""
    if not content_type.lower().startswith("multipart/form-data") or "boundary=" not in content_type:
        raise MultipartError("expected multipart/form-data with a boundary")
    head = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
    message = BytesParser(policy=HTTP).parsebytes(head + body)
    if not message.is_multipart():
        raise MultipartError("no parts found")
    out: dict[str, FormPart] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name or name in out:
            continue
        payload = part.get_payload(decode=True) or b""
        ctype = part.get_content_type() if part.get("content-type") else None
        out[str(name)] = FormPart(data=payload, content_type=ctype if ctype else None,
                                  filename=part.get_filename())
    return out
