from __future__ import annotations

import base64
import ctypes
from ctypes import POINTER, Structure, byref, cast
from ctypes import wintypes

LPBYTE = POINTER(ctypes.c_ubyte)


class DATA_BLOB(Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", LPBYTE)]


_crypt32 = ctypes.windll.crypt32
_kernel32 = ctypes.windll.kernel32

_crypt32.CryptProtectData.argtypes = [
    POINTER(DATA_BLOB),
    wintypes.LPCWSTR,
    POINTER(DATA_BLOB),
    wintypes.LPVOID,
    wintypes.LPVOID,
    wintypes.DWORD,
    POINTER(DATA_BLOB),
]
_crypt32.CryptProtectData.restype = wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    POINTER(DATA_BLOB),
    POINTER(wintypes.LPWSTR),
    POINTER(DATA_BLOB),
    wintypes.LPVOID,
    wintypes.LPVOID,
    wintypes.DWORD,
    POINTER(DATA_BLOB),
]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL

_kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
_kernel32.LocalFree.restype = wintypes.HLOCAL


def _make_blob(data: bytes) -> tuple[DATA_BLOB, ctypes.Array[ctypes.c_char]]:
    buffer = ctypes.create_string_buffer(data)
    blob = DATA_BLOB(len(data), cast(buffer, LPBYTE))
    return blob, buffer


def _blob_to_bytes(blob: DATA_BLOB) -> bytes:
    return ctypes.string_at(blob.pbData, blob.cbData)


def protect_text(text: str) -> str:
    payload = text.encode("utf-8")
    input_blob, input_buffer = _make_blob(payload)
    output_blob = DATA_BLOB()

    if not _crypt32.CryptProtectData(
        byref(input_blob),
        "LZU Auto Login",
        None,
        None,
        None,
        0,
        byref(output_blob),
    ):
        raise ctypes.WinError()

    try:
        return base64.b64encode(_blob_to_bytes(output_blob)).decode("ascii")
    finally:
        _kernel32.LocalFree(output_blob.pbData)
        del input_buffer


def unprotect_text(protected_text: str) -> str:
    payload = base64.b64decode(protected_text.encode("ascii"))
    input_blob, input_buffer = _make_blob(payload)
    output_blob = DATA_BLOB()

    if not _crypt32.CryptUnprotectData(
        byref(input_blob),
        None,
        None,
        None,
        None,
        0,
        byref(output_blob),
    ):
        raise ctypes.WinError()

    try:
        return _blob_to_bytes(output_blob).decode("utf-8")
    finally:
        _kernel32.LocalFree(output_blob.pbData)
        del input_buffer

