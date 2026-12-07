import hashlib
import hmac
import json

import pytest
import requests

from client.errors import UploadError
from client.models import Record
from client.upload import HmacSigner, HttpUploader


class FakeResponse:
    status_code = 200

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self):
        self.posts = []

    def post(self, url, data=None, headers=None, timeout=None):
        self.posts.append((url, data, headers))
        return FakeResponse()


def _record():
    return Record(
        board="attack", attacker="a", defender="b", alliance="c", coord="d",
        generals=[], troop_types=[], skills=[], occurred_at="e", result="f", casualties="g",
    )


def test_signer_matches_hmac():
    signer = HmacSigner("secret")
    body = b"hello"
    expected = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert signer.sign(body) == expected


def test_upload_posts_batch_with_signature():
    session = FakeSession()
    uploader = HttpUploader(
        "https://x/api/batch", "key", HmacSigner("secret"), session=session
    )
    uploader.upload("b1", [_record()])
    url, data, headers = session.posts[0]
    assert url == "https://x/api/batch"
    assert headers["X-Upload-Key"] == "key"
    assert headers["X-Signature"] == hmac.new(
        b"secret", data, hashlib.sha256
    ).hexdigest()
    body = json.loads(data)
    assert body["batch_id"] == "b1"
    assert body["reports"][0]["attacker"] == "a"


def test_empty_batch_does_not_post():
    session = FakeSession()
    uploader = HttpUploader(
        "https://x/api/batch", "key", HmacSigner("secret"), session=session
    )
    uploader.upload("b1", [])
    assert session.posts == []


class BoomSession:
    def post(self, url, data=None, headers=None, timeout=None):
        raise requests.RequestException("down")


def test_upload_error_wrapped_as_upload_error():
    uploader = HttpUploader(
        "https://x", "key", HmacSigner("secret"), session=BoomSession()
    )
    with pytest.raises(UploadError):
        uploader.upload("b1", [_record()])
