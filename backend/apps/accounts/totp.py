"""TOTP (RFC 6238) minimal sans dépendance externe — MFA optionnel."""
import base64
import hashlib
import hmac
import os
import struct
import time


def generate_secret():
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _decode(secret):
    pad = "=" * ((8 - len(secret) % 8) % 8)
    return base64.b32decode(secret.upper() + pad)


def totp_now(secret, step=30, digits=6, at=None):
    counter = int((at if at is not None else time.time()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(_decode(secret), msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def verify(secret, code, valid_window=1):
    if not secret or not code:
        return False
    now = time.time()
    for i in range(-valid_window, valid_window + 1):
        if hmac.compare_digest(totp_now(secret, at=now + i * 30), str(code).strip()):
            return True
    return False


def provisioning_uri(secret, email, issuer="Helpdesk ITSM"):
    from urllib.parse import quote

    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&digits=6&period=30"
