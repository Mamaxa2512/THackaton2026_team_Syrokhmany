import base64

from py_vapid import Vapid

from app.core.webpush import _decode_vapid_private_key


def test_raw_vapid_private_key_is_parsed_by_pywebpush() -> None:
    raw_key = base64.urlsafe_b64encode((1).to_bytes(32, "big")).rstrip(b"=").decode()

    vapid = Vapid.from_string(_decode_vapid_private_key(raw_key))

    assert vapid.public_key.key_size == 256
