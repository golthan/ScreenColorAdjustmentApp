"""Everything that talks to Windows about one display. No policy here: see apply.py."""
import ctypes as C
import ctypes.wintypes as W
import os
import subprocess
import time
import winreg
from dataclasses import dataclass, field
from pathlib import Path

u32, g32 = C.WinDLL("user32"), C.WinDLL("gdi32")
mscms, dxva2 = C.WinDLL("mscms"), C.WinDLL("dxva2", use_last_error=True)
k32 = C.WinDLL("kernel32")
k32.LocalFree.argtypes = [C.c_void_p]

Ramp = W.WORD * 768  # R, G, B x 256
SCOPE_SYSTEM, SCOPE_USER = 0, 1
CPST_SDR = 7
CLASS_MONITOR = 0x6D6E7472  # 'mntr'
VCP = {"brightness": 0x10, "contrast": 0x12, "red": 0x16, "green": 0x18, "blue": 0x1A, "saturation": 0x8A, "hue": 0x90,
       "preset": 0x14}  # preset last: it goes back after the values that belong to it
VCP_MORE = {0x72: "gamma", 0x0C: "temperature", 0x59: "red saturation", 0x5A: "yellow saturation",
            0x5B: "green saturation", 0x5C: "cyan saturation", 0x5D: "blue saturation", 0x5E: "magenta saturation",
            0x9B: "red hue", 0x9C: "yellow hue", 0x9D: "green hue", 0x9E: "cyan hue", 0x9F: "blue hue",
            0xA0: "magenta hue", 0xDC: "picture mode", 0xDF: "version"}
NOT_OFFERED = 0xC0262584  # the monitor answered that it does not have this control
CONNECTORS = {0: "VGA", 4: "DVI", 5: "HDMI", 10: "DisplayPort", 11: "Laptop panel", 0x80000000: "Laptop panel"}
INTERNAL = (6, 11, 13, 0x80000000)
COLOR_DIR = Path(os.environ["SystemRoot"], "System32", "spool", "drivers", "color")


class LUID(C.Structure):
    _fields_ = [("low", W.DWORD), ("high", W.LONG)]


class PathSource(C.Structure):
    _fields_ = [("adapter", LUID), ("id", W.UINT), ("mode", W.UINT), ("status", W.UINT)]


class PathTarget(C.Structure):
    _fields_ = [("adapter", LUID), ("id", W.UINT), ("mode", W.UINT), ("tech", W.UINT),
                ("rotation", W.UINT), ("scaling", W.UINT), ("num", W.UINT), ("den", W.UINT),
                ("scan", W.UINT), ("available", W.BOOL), ("status", W.UINT)]


class PathInfo(C.Structure):
    _fields_ = [("source", PathSource), ("target", PathTarget), ("flags", W.UINT)]


class ModeInfo(C.Structure):  # contents unused, only the size matters
    _fields_ = [("raw", C.c_uint64 * 8)]


class Header(C.Structure):
    _fields_ = [("type", W.UINT), ("size", W.UINT), ("adapter", LUID), ("id", W.UINT)]


class SourceName(C.Structure):
    _fields_ = [("h", Header), ("gdi", W.WCHAR * 32)]


class TargetName(C.Structure):
    _fields_ = [("h", Header), ("flags", W.UINT), ("tech", W.UINT), ("mfg", W.WORD),
                ("product", W.WORD), ("connector", W.UINT), ("name", W.WCHAR * 64),
                ("path", W.WCHAR * 128)]


class AdvColor(C.Structure):
    _fields_ = [("h", Header), ("value", W.UINT), ("encoding", W.UINT), ("bpc", W.UINT)]


class VcgtCaps(C.Structure):
    _fields_ = [("size", W.UINT), ("ok", W.BOOL)]


class Mhc2Caps(C.Structure):
    _fields_ = [("size", W.UINT), ("ok", W.BOOL), ("lut", W.UINT), ("rows", W.UINT), ("cols", W.UINT)]


class PhysicalMonitor(C.Structure):
    _fields_ = [("handle", W.HANDLE), ("desc", W.WCHAR * 128)]


class MonitorInfo(C.Structure):
    _fields_ = [("size", W.DWORD), ("rect", W.RECT), ("work", W.RECT), ("flags", W.DWORD),
                ("dev", W.WCHAR * 32)]


class DisplayDevice(C.Structure):
    _fields_ = [("cb", W.DWORD), ("name", W.WCHAR * 32), ("string", W.WCHAR * 128),
                ("flags", W.DWORD), ("id", W.WCHAR * 128), ("key", W.WCHAR * 128)]


assert C.sizeof(PathInfo) == 72 and C.sizeof(ModeInfo) == 64

g32.CreateDCW.restype = W.HDC
g32.CreateDCW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, C.c_void_p]
g32.DeleteDC.argtypes = [W.HDC]
g32.GetDeviceGammaRamp.argtypes = g32.SetDeviceGammaRamp.argtypes = [W.HDC, C.c_void_p]
u32.GetMonitorInfoW.argtypes = [W.HMONITOR, C.c_void_p]
u32.EnumDisplayDevicesW.argtypes = [W.LPCWSTR, W.DWORD, C.c_void_p, W.DWORD]
MONPROC = C.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, C.POINTER(W.RECT), W.LPARAM)
u32.EnumDisplayMonitors.argtypes = [W.HDC, C.c_void_p, MONPROC, W.LPARAM]
dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [W.HMONITOR, W.DWORD, C.c_void_p]
dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [W.HMONITOR, C.POINTER(W.DWORD)]
dxva2.DestroyPhysicalMonitor.argtypes = [W.HANDLE]
dxva2.GetVCPFeatureAndVCPFeatureReply.argtypes = [
    W.HANDLE, W.BYTE, C.c_void_p, C.POINTER(W.DWORD), C.POINTER(W.DWORD)]
dxva2.SetVCPFeature.argtypes = [W.HANDLE, W.BYTE, W.DWORD]
dxva2.GetCapabilitiesStringLength.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
dxva2.CapabilitiesRequestAndCapabilitiesReply.argtypes = [W.HANDLE, C.c_char_p, W.DWORD]
mscms.ColorProfileGetDeviceCapabilities.argtypes = [C.c_int, LUID, W.UINT, C.c_int, C.c_void_p]
mscms.ColorProfileGetDisplayDefault.argtypes = [
    C.c_int, LUID, W.UINT, C.c_int, C.c_int, C.POINTER(C.c_void_p)]
mscms.ColorProfileGetDisplayList.argtypes = [
    C.c_int, LUID, W.UINT, C.POINTER(C.POINTER(W.LPWSTR)), C.POINTER(W.DWORD)]
mscms.ColorProfileAddDisplayAssociation.argtypes = [C.c_int, W.LPCWSTR, LUID, W.UINT, W.BOOL, W.BOOL]
mscms.ColorProfileRemoveDisplayAssociation.argtypes = [C.c_int, W.LPCWSTR, LUID, W.UINT, W.BOOL]
mscms.ColorProfileSetDisplayDefaultAssociation.argtypes = [
    C.c_int, W.LPCWSTR, C.c_int, C.c_int, LUID, W.UINT]
mscms.InstallColorProfileW.argtypes = [W.LPCWSTR, W.LPCWSTR]
mscms.UninstallColorProfileW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.BOOL]
mscms.WcsSetUsePerUserProfiles.argtypes = [W.LPCWSTR, W.DWORD, W.BOOL]
mscms.WcsGetUsePerUserProfiles.argtypes = [W.LPCWSTR, W.DWORD, C.POINTER(W.BOOL)]


@dataclass
class Display:
    key: str        # stable identity: model + serial, or model + connector when there is no usable serial
    path: str
    model: str
    port: str
    label: str
    gdi: str
    adapter: LUID
    source: int
    hmon: int
    devkey: str     # registry key name the older WCS calls want
    connector: str
    mode: str
    internal: bool
    hdr: bool
    ramp_ok: bool
    mhc2_ok: bool
    edid: dict
    rect: tuple = (0, 0, 1920, 1080)  # left, top, width, height in real pixels
    levels: dict = field(default_factory=dict)  # name -> [raw value, raw maximum]


# --- enumeration --------------------------------------------------------------

def _device_info(cls, kind, adapter, id_):
    info = cls()
    info.h = Header(kind, C.sizeof(cls), adapter, id_)
    if err := u32.DisplayConfigGetDeviceInfo(C.byref(info)):
        raise C.WinError(err)
    return info


def _active_paths():
    for _ in range(5):  # the layout can change between the two calls
        n, m = W.UINT(), W.UINT()
        if err := u32.GetDisplayConfigBufferSizes(2, C.byref(n), C.byref(m)):
            raise C.WinError(err)
        paths, modes = (PathInfo * n.value)(), (ModeInfo * m.value)()
        err = u32.QueryDisplayConfig(2, C.byref(n), paths, C.byref(m), modes, None)
        if err == 0:
            return list(paths[:n.value])
        if err != 122:  # ERROR_INSUFFICIENT_BUFFER
            break
    raise C.WinError(err)


def _monitors():
    out = {}

    @MONPROC
    def cb(h, _dc, _rect, _p):
        mi = MonitorInfo()
        mi.size = C.sizeof(mi)
        if u32.GetMonitorInfoW(h, C.byref(mi)):
            r = mi.rect
            out[mi.dev] = (h, r.left, r.top, r.right - r.left, r.bottom - r.top)
        return True

    u32.EnumDisplayMonitors(None, None, cb, 0)
    return out


def parse_edid(b):
    if len(b) < 128 or b[:8] != b"\x00\xff\xff\xff\xff\xff\xff\x00":
        return {}
    m = b[8] << 8 | b[9]
    size = (b[21] ** 2 + b[22] ** 2) ** .5 / 2.54 if b[21] and b[22] else None
    return {"maker": "".join(chr(64 + (m >> s & 31)) for s in (10, 5, 0)),
            "serial": int.from_bytes(b[12:16], "little"), "year": 1990 + b[17],
            "size_in": round(size, 1) if size else None,
            "gamma": round(b[23] / 100 + 1, 2) if b[23] != 255 else None}


def _read_edid(path):
    _, model, instance, _ = path.split("#")
    key = rf"SYSTEM\CurrentControlSet\Enum\DISPLAY\{model}\{instance}\Device Parameters"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
            return parse_edid(winreg.QueryValueEx(k, "EDID")[0])
    except OSError:
        return {}


def display_keys(items):
    """[(model, serial, port)] -> identities. Placeholder or duplicated serials fall back to the port."""
    usable = [(m, s) for m, s, _ in items if s not in (0, 0x01010101, 0xFFFFFFFF, None)]
    return [f"{m}-{s}" if usable.count((m, s)) == 1 else f"{m}@{p}" for m, s, p in items]


def adopt(table, displays):
    """Re-key entries whose display now has another identity: moved to another port, or its twin came or went."""
    here = {d.key for d in displays}

    def spare(d):  # two different real serials are two different monitors
        return [k for k in table if k not in here and k.startswith((f"{d.model}-", f"{d.model}@"))
                and not (k.startswith(f"{d.model}-") and d.key.startswith(f"{d.model}-"))]

    new = [d for d in displays if d.key not in table]
    for d in list(new):
        old = next((k for k in spare(d) if k == f"{d.model}@{d.port}" or table[k].get("port") == d.port), None)
        if old:
            table[d.key] = table.pop(old)
            new.remove(d)
    for d in new:
        old = spare(d)
        if len(old) == 1 and sum(n.model == d.model for n in new) == 1:
            table[d.key] = table.pop(old[0])


def enumerate_displays():
    mons, rows = _monitors(), []
    for p in _active_paths():
        s, t = p.source, p.target
        gdi = _device_info(SourceName, 1, s.adapter, s.id).gdi
        if gdi not in mons or any(r.gdi == gdi for r in rows):  # mirrored displays share one output
            continue
        name = _device_info(TargetName, 2, t.adapter, t.id)
        try:
            hdr = bool(_device_info(AdvColor, 9, t.adapter, t.id).value & 2)
        except OSError:
            hdr = False
        vcgt, mhc2 = VcgtCaps(C.sizeof(VcgtCaps)), Mhc2Caps(C.sizeof(Mhc2Caps))
        mscms.ColorProfileGetDeviceCapabilities(SCOPE_USER, s.adapter, s.id, 1, C.byref(vcgt))
        mscms.ColorProfileGetDeviceCapabilities(SCOPE_USER, s.adapter, s.id, 2, C.byref(mhc2))
        dd = DisplayDevice()
        dd.cb = C.sizeof(dd)
        u32.EnumDisplayDevicesW(gdi, 0, C.byref(dd), 0)
        hmon, x, y, w, h = mons[gdi]
        d = Display(key="", path=name.path, model=name.path.split("#")[1], port=name.path.split("#")[2],
                    label=name.name or name.path.split("#")[1], gdi=gdi,
                    adapter=s.adapter, source=s.id, hmon=hmon, devkey=dd.key,
                    connector=CONNECTORS.get(t.tech, "Other port"),
                    mode=f"{w}×{h}, {round(t.num / max(t.den, 1))} Hz",
                    internal=t.tech in INTERNAL, rect=(x, y, w, h), hdr=hdr, ramp_ok=bool(vcgt.ok) and not hdr,
                    mhc2_ok=bool(mhc2.ok) and mhc2.rows == 3 and not hdr, edid=_read_edid(name.path))
        d.levels = read_levels(d)
        rows.append(d)
    keys = display_keys([(d.model, d.edid.get("serial"), d.port) for d in rows])
    for d, key in zip(rows, keys):
        d.key = key
    return rows


# --- gamma ramp ---------------------------------------------------------------

def _with_dc(gdi, call, ramp):
    dc = g32.CreateDCW(gdi, gdi, None, None)
    if not dc:
        return False
    try:
        return bool(call(dc, ramp))
    finally:
        g32.DeleteDC(dc)


def read_ramp(d):
    ramp = Ramp()
    return list(ramp) if _with_dc(d.gdi, g32.GetDeviceGammaRamp, ramp) else None


def write_ramp(d, values):
    return _with_dc(d.gdi, g32.SetDeviceGammaRamp, Ramp(*values))


# --- controls inside the monitor -------------------------------

def _ddc(d, action):
    n = W.DWORD()
    if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(d.hmon, C.byref(n)) or not n.value:
        return None
    arr = (PhysicalMonitor * n.value)()
    if not dxva2.GetPhysicalMonitorsFromHMONITOR(d.hmon, n, arr):
        return None
    try:
        return action(arr[0].handle)
    finally:
        for pm in arr:
            dxva2.DestroyPhysicalMonitor(pm.handle)


def _get_vcp(handle, code):
    cur, top = W.DWORD(), W.DWORD()
    for _ in range(6):  # measured: a monitor can miss several requests in a row now and then
        if dxva2.GetVCPFeatureAndVCPFeatureReply(handle, code, None, C.byref(cur), C.byref(top)):
            return [cur.value, top.value] if top.value else None
        if C.get_last_error() & 0xFFFFFFFF == NOT_OFFERED:
            return None
        time.sleep(0.1)
    return None


def _wmi(script, d):
    """Laptop panel brightness. The instance name is the device path with other separators."""
    model, instance = d.path.split("#")[1:3]
    find = (f"Get-CimInstance -Namespace root/wmi -ClassName {{0}} | "
            f"Where-Object {{{{ $_.InstanceName -like 'DISPLAY\\{model}\\{instance}*' }}}}")
    q = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script(find)],
                       capture_output=True, text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    return q.stdout.strip() if q.returncode == 0 else ""


def read_levels(d):
    if d.internal:
        out = _wmi(lambda f: f"({f.format('WmiMonitorBrightness')}).CurrentBrightness", d)
        return {"brightness": [int(out), 100]} if out.isdigit() else {}
    found = _ddc(d, lambda h: {n: _get_vcp(h, c) for n, c in VCP.items()}) or {}
    return {n: v for n, v in found.items() if v}


def write_level(d, name, raw):
    if d.internal:
        _wmi(lambda f: f"{f.format('WmiMonitorBrightnessMethods')} | Invoke-CimMethod -MethodName "
                       f"WmiSetBrightness -Arguments @{{Timeout=[uint32]0; Brightness=[byte]{int(raw)}}}", d)
        return read_levels(d).get(name, [None])[0] == raw

    def action(h):
        for _ in range(3):
            dxva2.SetVCPFeature(h, VCP[name], raw)
            time.sleep(0.12)  # monitors need time before the next command
            if (_get_vcp(h, VCP[name]) or [None])[0] == raw:
                return True
        return False
    return bool(_ddc(d, action))


def check(d):
    """Everything a monitor says about its own controls. Only reads. None when it does not answer."""
    def ask(h):
        said, n = "", W.DWORD()
        for _ in range(3):
            if dxva2.GetCapabilitiesStringLength(h, C.byref(n)) and n.value:
                text = C.create_string_buffer(n.value)
                if dxva2.CapabilitiesRequestAndCapabilitiesReply(h, text, n):
                    said = text.value.decode("latin1")
                    break
            time.sleep(.1)
        return {**{n: _get_vcp(h, c) for n, c in VCP.items()}, **{n: _get_vcp(h, c) for c, n in VCP_MORE.items()}}, said
    return None if d.internal else _ddc(d, ask)


# --- ICC associations ---------------------------------------------------------

def per_user(d):
    v = W.BOOL()
    mscms.WcsGetUsePerUserProfiles(d.devkey, CLASS_MONITOR, C.byref(v))
    return bool(v.value)


def set_per_user(d, on):
    return bool(mscms.WcsSetUsePerUserProfiles(d.devkey, CLASS_MONITOR, on))


def default_profile(d):
    """The user's default profile file name, or None."""
    p = C.c_void_p()
    code = mscms.ColorProfileGetDisplayDefault(SCOPE_USER, d.adapter, d.source, 0, CPST_SDR, C.byref(p))
    try:
        return C.wstring_at(p.value) if code == 0 and p.value else None
    finally:
        if p.value:
            k32.LocalFree(p)


def set_default_profile(d, name):
    return mscms.ColorProfileSetDisplayDefaultAssociation(
        SCOPE_USER, name, 0, CPST_SDR, d.adapter, d.source) == 0


def associated_profiles(d):
    arr, count = C.POINTER(W.LPWSTR)(), W.DWORD()
    code = mscms.ColorProfileGetDisplayList(SCOPE_USER, d.adapter, d.source, C.byref(arr), C.byref(count))
    names = [arr[i] for i in range(count.value)] if code == 0 and arr else []
    if arr:
        k32.LocalFree(arr)
    return names


def add_profile(d, file):
    """Install the ICC file and make it this display's default for the current user."""
    # Without the per-user switch Windows reports success but ignores the association.
    return (bool(mscms.InstallColorProfileW(None, str(file))) and set_per_user(d, True)
            and mscms.ColorProfileAddDisplayAssociation(
                SCOPE_USER, Path(file).name, d.adapter, d.source, True, False) == 0)


def remove_profile(d, name):
    return mscms.ColorProfileRemoveDisplayAssociation(SCOPE_USER, name, d.adapter, d.source, False) == 0


def uninstall_profile(name):
    return bool(mscms.UninstallColorProfileW(None, name, True))
