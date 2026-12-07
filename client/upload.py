from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import requests

from client.errors import UploadError
from client.models import Record


class HmacSigner:
    def __init__(self, secret: str) -> None:
        self._secret = secret.encode("utf-8")

    def sign(self, body: bytes) -> str:
        return hmac.new(self._secret, body, hashlib.sha256).hexdigest()


class HttpUploader:
    def __init__(
        self, url: str, upload_key: str, signer: Any, session: Any | None = None
    ) -> None:
        self._url = url
        self._key = upload_key
        self._signer = signer
        self._session = session or requests.Session()

    def upload(self, batch_id: str, records: list[Record]) -> None:
        if not records:
            return
        payload = {
            "batch_id": batch_id,
            "reports": [r.to_dict() for r in records],
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Upload-Key": self._key,
            "X-Signature": self._signer.sign(body),
        }
        try:
            resp = self._session.post(
                self._url, data=body, headers=headers, timeout=60
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise UploadError(f"上传失败: {exc}") from exc

    def close(self) -> None:
        self._session.close()
