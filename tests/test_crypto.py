"""Tests for zzodrive.crypto — encrypt/decrypt/tamper detection."""
import pytest
from cryptography.exceptions import InvalidSignature

from zzodrive import crypto


@pytest.fixture
def payload_file(tmp_path):
    def make(content: bytes):
        p = tmp_path / "plain.bin"
        p.write_bytes(content)
        return p
    return make


def test_roundtrip_small(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"hello world")
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "secret")
    crypto.decrypt_file(enc, dec, "secret")
    assert dec.read_bytes() == b"hello world"


def test_roundtrip_empty(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"")
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "secret")
    crypto.decrypt_file(enc, dec, "secret")
    assert dec.read_bytes() == b""


def test_roundtrip_persian(tmp_path, fast_crypto, payload_file):
    text = "سلام دنیا — این یک تست است".encode("utf-8")
    src = payload_file(text)
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "رمز من")
    crypto.decrypt_file(enc, dec, "رمز من")
    assert dec.read_bytes() == text


def test_roundtrip_binary(tmp_path, fast_crypto, payload_file):
    content = bytes(range(256)) * 100
    src = payload_file(content)
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "secret")
    crypto.decrypt_file(enc, dec, "secret")
    assert dec.read_bytes() == content


def test_roundtrip_large(tmp_path, fast_crypto, payload_file):
    content = b"A" * (2 * crypto.CHUNK + 12345)
    src = payload_file(content)
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "secret")
    crypto.decrypt_file(enc, dec, "secret")
    assert dec.read_bytes() == content


def test_wrong_password(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"hello")
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "correct")
    with pytest.raises(InvalidSignature):
        crypto.decrypt_file(enc, dec, "wrong")
    assert not dec.exists()


def test_tampering(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"hello world " * 100)
    enc = tmp_path / "enc.bin"
    dec = tmp_path / "dec.bin"
    crypto.encrypt_file(src, enc, "secret")
    data = bytearray(enc.read_bytes())
    data[len(data) // 2] ^= 0x01
    enc.write_bytes(bytes(data))
    with pytest.raises(InvalidSignature):
        crypto.decrypt_file(enc, dec, "secret")


def test_unique_iv_per_encrypt(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"same content")
    enc1 = tmp_path / "enc1.bin"
    enc2 = tmp_path / "enc2.bin"
    crypto.encrypt_file(src, enc1, "secret")
    crypto.encrypt_file(src, enc2, "secret")
    assert enc1.read_bytes() != enc2.read_bytes()


def test_is_encrypted(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"plain")
    enc = tmp_path / "enc.bin"
    crypto.encrypt_file(src, enc, "secret")
    assert crypto.is_encrypted(enc) is True
    assert crypto.is_encrypted(src) is False


def test_detect_version(tmp_path, fast_crypto, payload_file):
    src = payload_file(b"data")
    enc = tmp_path / "enc.bin"
    crypto.encrypt_file(src, enc, "secret")
    assert crypto.detect_version(enc) == 2
    assert crypto.detect_version(src) is None


def test_decrypt_garbage_file(tmp_path, fast_crypto):
    bad = tmp_path / "not_encrypted.bin"
    bad.write_bytes(b"random data that is not encrypted at all")
    dec = tmp_path / "dec.bin"
    with pytest.raises(ValueError, match="Not a zzoDrive"):
        crypto.decrypt_file(bad, dec, "secret")
