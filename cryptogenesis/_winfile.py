"""Use checked Win32 handles for desktop custody and atomic file publication."""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import msvcrt
import os
from pathlib import Path
import re
import sys


KERNEL = C.WinDLL("kernel32", use_last_error=True)
SECURITY = C.WinDLL("advapi32", use_last_error=True)
PTR = C.c_void_p
INVALID = PTR(-1).value
READ_CONTROL = 0x00020000
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
OPEN_ALWAYS = 4
FILE_SHARE_ALL = 7
REPARSE = 0x400
DIRECTORY = 0x10
BACKUP_SEMANTICS = 0x02000000
OPEN_REPARSE_POINT = 0x00200000
FILE_ATTRIBUTE_TAG_INFO = 9


def _bind(library, name, result, *arguments):
    call = getattr(library, name)
    call.restype = result
    call.argtypes = arguments
    return call


create_file = _bind(KERNEL, "CreateFileW", W.HANDLE, W.LPCWSTR, W.DWORD, W.DWORD, PTR, W.DWORD, W.DWORD, W.HANDLE)
close_handle = _bind(KERNEL, "CloseHandle", W.BOOL, W.HANDLE)
file_type = _bind(KERNEL, "GetFileType", W.DWORD, W.HANDLE)
file_info = _bind(KERNEL, "GetFileInformationByHandleEx", W.BOOL, W.HANDLE, C.c_int, PTR, W.DWORD)
process = _bind(KERNEL, "GetCurrentProcess", W.HANDLE)
local_free = _bind(KERNEL, "LocalFree", PTR, PTR)
drive_type = _bind(KERNEL, "GetDriveTypeW", W.UINT, W.LPCWSTR)
move_file = _bind(KERNEL, "MoveFileExW", W.BOOL, W.LPCWSTR, W.LPCWSTR, W.DWORD)
open_token = _bind(SECURITY, "OpenProcessToken", W.BOOL, W.HANDLE, W.DWORD, C.POINTER(W.HANDLE))
token_info = _bind(SECURITY, "GetTokenInformation", W.BOOL, W.HANDLE, C.c_int, PTR, W.DWORD, C.POINTER(W.DWORD))
sid_text = _bind(SECURITY, "ConvertSidToStringSidW", W.BOOL, PTR, C.POINTER(PTR))
security_info = _bind(SECURITY, "GetSecurityInfo", W.DWORD, W.HANDLE, C.c_int, W.DWORD,
                      C.POINTER(PTR), PTR, C.POINTER(PTR), PTR, C.POINTER(PTR))
get_ace = _bind(SECURITY, "GetAce", W.BOOL, PTR, W.DWORD, C.POINTER(PTR))


class Acl(C.Structure):
    _fields_ = (("revision", C.c_ubyte), ("reserved", C.c_ubyte), ("size", W.WORD),
                ("count", W.WORD), ("padding", W.WORD))


class Ace(C.Structure):
    _fields_ = (("kind", C.c_ubyte), ("flags", C.c_ubyte), ("size", W.WORD),
                ("mask", W.DWORD), ("sid_start", W.DWORD))


def _sid(address):
    text = PTR()
    if not sid_text(address, C.byref(text)):
        raise C.WinError(C.get_last_error())
    try:
        return C.wstring_at(text)
    finally:
        local_free(text)


def _current_user():
    token = W.HANDLE()
    if not open_token(process(), 0x0008, C.byref(token)):  # TOKEN_QUERY
        raise C.WinError(C.get_last_error())
    try:
        length = W.DWORD()
        token_info(token, 1, None, 0, C.byref(length))  # TokenUser
        if not 0 < length.value <= 4096:
            raise ValueError("cannot inspect the current Windows account")
        buffer = C.create_string_buffer(length.value)
        if not token_info(token, 1, buffer, length, C.byref(length)):
            raise C.WinError(C.get_last_error())
        return _sid(PTR.from_buffer(buffer))
    finally:
        close_handle(token)


def _private(handle):
    owner, dacl, storage = PTR(), PTR(), PTR()
    error = security_info(handle, 1, 0x5, C.byref(owner), None, C.byref(dacl), None, C.byref(storage))
    if error:
        raise C.WinError(error)
    try:
        user = _current_user()
        administrators = "S-1-5-32-544"
        owner_rights = "S-1-3-4"
        # CPython's private directory ACL grants OWNER RIGHTS, which Windows
        # resolves to this object's owner. Keep the independent owner check.
        allowed = {user, administrators, "S-1-5-18", owner_rights}
        if not dacl or not owner or _sid(owner) not in {user, administrators}:
            raise ValueError("wallet storage must belong to the current Windows account")
        count = C.cast(dacl, C.POINTER(Acl)).contents.count
        current_user_access = False
        for number in range(count):
            pointer = PTR()
            if not get_ace(dacl, number, C.byref(pointer)):
                raise C.WinError(C.get_last_error())
            ace = C.cast(pointer, C.POINTER(Ace)).contents
            if ace.kind != 0 or ace.size < Ace.sid_start.offset + 8:
                raise ValueError("wallet storage requires a private Windows access list")
            trustee = _sid(pointer.value + Ace.sid_start.offset)
            if trustee not in allowed:
                raise ValueError("wallet storage grants access to another Windows account")
            if trustee in {user, owner_rights} and not (ace.flags & 0x08):
                current_user_access = True
        if not current_user_access:
            raise ValueError("wallet storage must explicitly grant access to the current account")
    finally:
        if storage:
            local_free(storage)


def local_path(path, *, private=False):
    path = Path(os.path.abspath(path))
    if not re.fullmatch(r"[A-Za-z]:", path.drive) or os.path.isreserved(path):
        raise ValueError("choose a regular file on a local Windows volume")
    if private:
        if drive_type(path.anchor) != 3:  # DRIVE_FIXED
            raise ValueError("Windows custody needs storage on a local fixed volume")
        for parent in path.parents:
            if parent.exists() and parent.lstat().st_file_attributes & REPARSE:
                raise ValueError("wallet storage cannot descend through a Windows reparse point")
    return path


def _open(path, access, disposition, *, directory=False):
    flags = OPEN_REPARSE_POINT | (BACKUP_SEMANTICS if directory else 0)
    handle = create_file(str(path), access, FILE_SHARE_ALL, None, disposition, flags, None)
    if handle == INVALID:
        raise C.WinError(C.get_last_error())
    try:
        attributes = (W.DWORD * 2)()
        if not file_info(handle, FILE_ATTRIBUTE_TAG_INFO, attributes, C.sizeof(attributes)):
            raise C.WinError(C.get_last_error())
        if file_type(handle) != 1 or attributes[0] & REPARSE or bool(attributes[0] & DIRECTORY) != directory:
            raise ValueError("expected a regular local Windows storage object")
        return handle
    except BaseException:
        close_handle(handle)
        raise


def private_directory(path, *, create=True):
    if sys.version_info < (3, 13):
        raise ValueError("Windows wallet custody requires Python 3.13 or later")
    path = local_path(path, private=True)
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle = _open(path, READ_CONTROL | 0x80, OPEN_EXISTING, directory=True)
    try:
        _private(handle)
    finally:
        close_handle(handle)
    return path


def regular_fd(path, *, private=False, writable=False):
    path = local_path(path, private=private)
    access = GENERIC_READ | (READ_CONTROL if private else 0) | (GENERIC_WRITE if writable else 0)
    handle = _open(path, access, OPEN_ALWAYS if writable else OPEN_EXISTING)
    try:
        if private:
            _private(handle)
        mode = os.O_BINARY | os.O_NOINHERIT | (os.O_RDWR if writable else os.O_RDONLY)
        return msvcrt.open_osfhandle(handle, mode)
    except BaseException:
        close_handle(handle)
        raise


def publish(source, destination, *, replace):
    if not move_file(str(source), str(destination), 0x8 | int(replace)):  # MOVEFILE_WRITE_THROUGH
        raise C.WinError(C.get_last_error())
