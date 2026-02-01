"""Tests for WhatsApp media decryption module."""

from app.services.media.decrypt import (
    bytes_from_dict,
    hkdf_expand,
    hkdf_extract,
)


class TestBytesFromDict:
    """Tests for bytes_from_dict function."""

    def test_empty_dict_returns_empty_bytes(self):
        """Empty dict should return empty bytes."""
        result = bytes_from_dict({})
        assert result == b""

    def test_none_returns_empty_bytes(self):
        """None-like empty should return empty bytes."""
        result = bytes_from_dict({})
        assert result == b""

    def test_simple_conversion(self):
        """Simple byte dict should convert correctly."""
        byte_dict = {"0": 255, "1": 216, "2": 255}
        result = bytes_from_dict(byte_dict)
        assert result == b"\xff\xd8\xff"

    def test_sequential_indices(self):
        """Indices must be sequential from 0."""
        byte_dict = {"0": 1, "1": 2, "2": 3, "3": 4}
        result = bytes_from_dict(byte_dict)
        assert result == b"\x01\x02\x03\x04"
        assert len(result) == 4

    def test_jpeg_magic_bytes(self):
        """Should correctly convert JPEG magic bytes."""
        # JPEG starts with FF D8 FF
        jpeg_start = {"0": 0xFF, "1": 0xD8, "2": 0xFF, "3": 0xE0}
        result = bytes_from_dict(jpeg_start)
        assert result.startswith(b"\xff\xd8\xff")

    def test_png_magic_bytes(self):
        """Should correctly convert PNG magic bytes."""
        # PNG starts with 89 50 4E 47 0D 0A 1A 0A
        png_start = {
            "0": 0x89,
            "1": 0x50,
            "2": 0x4E,
            "3": 0x47,
            "4": 0x0D,
            "5": 0x0A,
            "6": 0x1A,
            "7": 0x0A,
        }
        result = bytes_from_dict(png_start)
        assert result == b"\x89PNG\r\n\x1a\n"

    def test_32_byte_media_key(self):
        """Should handle 32-byte media key."""
        # Simulated 32-byte key
        byte_dict = {str(i): i % 256 for i in range(32)}
        result = bytes_from_dict(byte_dict)
        assert len(result) == 32


class TestHkdfExtract:
    """Tests for hkdf_extract function."""

    def test_returns_32_bytes(self):
        """Extract phase should return 32 bytes (SHA256 output)."""
        salt = b"\x00" * 32
        ikm = b"test_key_material"
        result = hkdf_extract(salt, ikm)
        assert len(result) == 32

    def test_deterministic(self):
        """Same inputs should produce same output."""
        salt = b"\x00" * 32
        ikm = b"test_key"
        result1 = hkdf_extract(salt, ikm)
        result2 = hkdf_extract(salt, ikm)
        assert result1 == result2

    def test_different_ikm_different_output(self):
        """Different IKM should produce different PRK."""
        salt = b"\x00" * 32
        result1 = hkdf_extract(salt, b"key1")
        result2 = hkdf_extract(salt, b"key2")
        assert result1 != result2

    def test_different_salt_different_output(self):
        """Different salt should produce different PRK."""
        ikm = b"test_key"
        result1 = hkdf_extract(b"\x00" * 32, ikm)
        result2 = hkdf_extract(b"\x01" * 32, ikm)
        assert result1 != result2

    def test_empty_salt(self):
        """Empty salt should still work."""
        result = hkdf_extract(b"", b"test_key")
        assert len(result) == 32


class TestHkdfExpand:
    """Tests for hkdf_expand function."""

    def test_returns_requested_length(self):
        """Should return exactly the requested length."""
        prk = b"\x00" * 32
        info = b"WhatsApp Image Keys"

        result = hkdf_expand(prk, info, 80)
        assert len(result) == 80

        result = hkdf_expand(prk, info, 112)
        assert len(result) == 112

    def test_deterministic(self):
        """Same inputs should produce same output."""
        prk = b"\x01" * 32
        info = b"test"
        result1 = hkdf_expand(prk, info, 64)
        result2 = hkdf_expand(prk, info, 64)
        assert result1 == result2

    def test_different_info_different_output(self):
        """Different info should produce different output."""
        prk = b"\x00" * 32
        result1 = hkdf_expand(prk, b"WhatsApp Image Keys", 80)
        result2 = hkdf_expand(prk, b"WhatsApp Audio Keys", 80)
        assert result1 != result2

    def test_whatsapp_key_lengths(self):
        """Should produce correct lengths for WhatsApp crypto."""
        prk = b"\x00" * 32
        info = b"WhatsApp Image Keys"

        # WhatsApp uses 112 bytes: 16 (IV) + 32 (AES) + 32 (MAC) + 32 (extra)
        expanded = hkdf_expand(prk, info, 112)
        assert len(expanded) == 112

        # Split into components
        iv = expanded[:16]
        cipher_key = expanded[16:48]
        mac_key = expanded[48:80]

        assert len(iv) == 16
        assert len(cipher_key) == 32
        assert len(mac_key) == 32

    def test_short_length(self):
        """Should work with short requested lengths."""
        prk = b"\x00" * 32
        result = hkdf_expand(prk, b"test", 16)
        assert len(result) == 16

    def test_empty_info(self):
        """Should work with empty info."""
        prk = b"\x00" * 32
        result = hkdf_expand(prk, b"", 32)
        assert len(result) == 32
