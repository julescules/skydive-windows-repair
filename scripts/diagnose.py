"""Windows x64 Skydive diagnostics. No frame acquisition or preference edits."""
import argparse
import ctypes as c
import os
from pathlib import Path
import sqlite3
import sys
import uuid
if sys.platform != "win32" or c.sizeof(c.c_void_p) != 8:
    raise SystemExit("Windows x64 Python required")
import winreg

P, U, by = c.c_void_p, c.c_uint32, c.byref


def identity(pid):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = P
    handle = P(kernel.OpenProcess(0x1000, False, pid))
    if not handle:
        raise c.WinError(c.get_last_error())
    try:
        size, buf = U(32768), c.create_unicode_buffer(32768)
        if not kernel.QueryFullProcessImageNameW(handle, 0, buf, by(size)):
            raise c.WinError(c.get_last_error())
        if Path(buf.value).name.lower() != "skydive.exe":
            raise ValueError("PID does not correspond to Skydive.exe")
        if args.local_details:
            print("image", buf.value)
        size.value = len(buf)
        status = kernel.GetApplicationUserModelId(handle, by(size), buf)
        if status:
            print("GetApplicationUserModelId status", status)
            return
        if args.local_details:
            print("AUMID", buf.value)
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\DirectX\UserGpuPreferences") as key:
                pref, _ = winreg.QueryValueEx(key, buf.value)
                print("GPU preference", "power-saving" if "GpuPreference=1" in str(pref).split(";") else "other")
        except FileNotFoundError:
            print("GPU preference absent")
    finally:
        kernel.CloseHandle(handle)


def sessions(pid):
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    if args.local_details:
        print("home", home, "resolved", home.resolve())
    files = list((home / "skydive" / "tasks").rglob("primary.sqlite3"))
    print("databases", len(files))
    for index, path in enumerate(files, 1):
        # Avoid creating WAL sidecars in a profile with no active writer.
        if Path(str(path) + "-wal").exists() and not Path(str(path) + "-shm").exists():
            print(index, "WAL without SHM, skipped")
            continue
        try:
            db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
            try:
                db.execute("PRAGMA query_only=ON")
                db.execute("PRAGMA temp_store=MEMORY")
                print(index, "quick_check", "ok" if db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok" else "failed")
                rows = db.execute("SELECT number,confirmed,writer_pid FROM history_session")
                for number, confirmed, writer in rows:
                    if args.local_details:
                        print(index, "session", number, "writer_pid", writer)
                    print(index, "confirmed", confirmed == 1,
                          "matches_pid", writer == pid if pid else "unknown")
            finally:
                db.close()
        except (OSError, sqlite3.Error) as exc:
            print(index, "database check incomplete:", type(exc).__name__)


def guid(value):
    return c.create_string_buffer(uuid.UUID(value).bytes_le)


def invoke(obj, slot, *args):
    address = c.cast(obj, c.POINTER(c.POINTER(P)))[0][slot]
    method = c.WINFUNCTYPE(U, P, *[t for t, _ in args])(address)
    return method(obj, *[v for _, v in args])


def release(obj):
    if obj:
        invoke(obj, 2)


def enumerate_com(parent, slot):
    for index in range(64):
        item = P()
        hr = invoke(parent, slot, (U, index), (P, by(item)))
        if hr == 0x887A0002:  # DXGI_ERROR_NOT_FOUND
            return
        if hr:
            print("enumeration failed", hex(hr))
            return
        try:
            yield item
        finally:
            release(item)


def test_output(adapter, output):
    output1, device, duplicate = P(), P(), P()
    try:
        iid = guid("00cddea8-939b-4b83-a340-a685226666cc")
        hr = invoke(output, 0, (P, iid), (P, by(output1)))
        if hr:
            print("QueryInterface", hex(hr))
            return
        hr = c.windll.d3d11.D3D11CreateDevice(
            adapter, 0, None, 32, None, 0, 7, by(device), None, None)
        if hr:
            print("D3D11CreateDevice", hex(hr & 0xffffffff))
            return
        hr = invoke(output1, 22, (P, device), (P, by(duplicate)))
        print(f"DuplicateOutput 0x{hr:08X}")
    finally:
        for obj in (duplicate, device, output1):
            release(obj)


def adapters(probe):
    factory = P()
    iid = guid("770aae78-f26f-4dba-a829-253c83d1b387")
    hr = c.windll.dxgi.CreateDXGIFactory1(iid, by(factory))
    if hr:
        raise OSError(f"CreateDXGIFactory1 0x{hr & 0xffffffff:08X}")
    try:
        for index, adapter in enumerate(enumerate_com(factory, 12), 1):
            desc = c.create_string_buffer(512)
            if invoke(adapter, 10, (P, desc)):
                print("GetDesc1 unavailable")
                continue
            # DXGI_ADAPTER_DESC1 on x64: LUID follows three SIZE_T fields.
            lo, hi = U.from_buffer(desc, 296).value, U.from_buffer(desc, 300).value
            print("adapter", index)
            if args.local_details:
                print(c.wstring_at(desc), f"luid_0x{hi:08X}_0x{lo:08X}")
            if probe:
                for output in enumerate_com(adapter, 7):
                    info = c.create_string_buffer(256)
                    if invoke(output, 7, (P, info)) or not U.from_buffer(info, 80).value:
                        continue
                    if args.local_details:
                        print("attached", c.wstring_at(info))
                    test_output(adapter, output)
    finally:
        release(factory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int)
    parser.add_argument("--probe", action="store_true", help="test DXGI without reading frames")
    parser.add_argument("--local-details", action="store_true",
                        help="show local paths, app and device identifiers; do not post this output")
    args = parser.parse_args()
    try:
        if args.pid is not None:
            if not 0 < args.pid <= 0xffffffff:
                raise ValueError("Invalid PID")
            identity(args.pid)
        sessions(args.pid)
        adapters(args.probe)
    except (OSError, ValueError, RuntimeError) as exc:
        if args.local_details:
            raise
        raise SystemExit(f"Diagnostic incomplete: {type(exc).__name__}; check PID and permissions") from None
