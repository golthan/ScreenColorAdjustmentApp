"""Phase 0, read-only: what can each display do? Prints JSON. Changes nothing."""
import ctypes as C
import ctypes.wintypes as W
import json
import sys
import winreg

C.windll.shcore.SetProcessDpiAwareness(2)
u32, g32 = C.WinDLL("user32"), C.WinDLL("gdi32")
mscms, dxva2 = C.WinDLL("mscms"), C.WinDLL("dxva2", use_last_error=True)
ole32 = C.WinDLL("ole32")
ole32.CoTaskMemFree.argtypes = [C.c_void_p]
k32 = C.WinDLL("kernel32")
k32.LocalFree.argtypes = [C.c_void_p]

Ramp = W.WORD * 768  # R, G, B x 256
SCOPE_SYSTEM, SCOPE_USER = 0, 1
CPST_SDR, CPST_HDR = 7, 8


class LUID(C.Structure):
    _fields_ = [("low", W.DWORD), ("high", W.LONG)]


class PathSource(C.Structure):
    _fields_ = [("adapter", LUID), ("id", W.UINT), ("mode", W.UINT), ("status", W.UINT)]


class PathTarget(C.Structure):
    _fields_ = [("adapter", LUID), ("id", W.UINT), ("mode", W.UINT), ("tech", W.UINT),
                ("rotation", W.UINT), ("scaling", W.UINT), ("num", W.UINT), ("den", W.UINT),
                ("scan", W.UINT), ("available", W.BOOL), ("status", W.UINT)]


class Path(C.Structure):
    _fields_ = [("source", PathSource), ("target", PathTarget), ("flags", W.UINT)]


class Mode(C.Structure):  # contents unused, only the size matters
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


assert C.sizeof(Path) == 72 and C.sizeof(Mode) == 64

g32.CreateDCW.restype = W.HDC
g32.CreateDCW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, C.c_void_p]
g32.DeleteDC.argtypes = [W.HDC]
g32.GetDeviceGammaRamp.argtypes = g32.SetDeviceGammaRamp.argtypes = [W.HDC, C.c_void_p]
u32.GetMonitorInfoW.argtypes = [W.HMONITOR, C.c_void_p]
MONPROC = C.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, C.POINTER(W.RECT), W.LPARAM)
u32.EnumDisplayMonitors.argtypes = [W.HDC, C.c_void_p, MONPROC, W.LPARAM]
dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [W.HMONITOR, W.DWORD, C.c_void_p]
dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [W.HMONITOR, C.POINTER(W.DWORD)]
dxva2.DestroyPhysicalMonitor.argtypes = [W.HANDLE]
dxva2.GetCapabilitiesStringLength.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
dxva2.CapabilitiesRequestAndCapabilitiesReply.argtypes = [W.HANDLE, C.c_char_p, W.DWORD]
dxva2.GetVCPFeatureAndVCPFeatureReply.argtypes = [
    W.HANDLE, W.BYTE, C.c_void_p, C.POINTER(W.DWORD), C.POINTER(W.DWORD)]
dxva2.SetVCPFeature.argtypes = [W.HANDLE, W.BYTE, W.DWORD]
mscms.ColorProfileGetDeviceCapabilities.argtypes = [C.c_int, LUID, W.UINT, C.c_int, C.c_void_p]
mscms.ColorProfileGetDisplayDefault.argtypes = [
    C.c_int, LUID, W.UINT, C.c_int, C.c_int, C.POINTER(C.c_void_p)]
mscms.ColorProfileGetDisplayList.argtypes = [
    C.c_int, LUID, W.UINT, C.POINTER(C.POINTER(W.LPWSTR)), C.POINTER(W.DWORD)]
mscms.ColorProfileGetDisplayUserScope.argtypes = [LUID, W.UINT, C.POINTER(C.c_int)]

VCP = {"brightness": 0x10, "contrast": 0x12, "color_preset": 0x14,
       "red_gain": 0x16, "green_gain": 0x18, "blue_gain": 0x1A}


def hr(code):
    return "ok" if code == 0 else f"0x{code & 0xFFFFFFFF:08X}"


def active_paths():
    n, m = W.UINT(), W.UINT()
    if err := u32.GetDisplayConfigBufferSizes(2, C.byref(n), C.byref(m)):
        raise C.WinError(err)
    paths, modes = (Path * n.value)(), (Mode * m.value)()
    if err := u32.QueryDisplayConfig(2, C.byref(n), paths, C.byref(m), modes, None):
        raise C.WinError(err)
    return list(paths[:n.value])


def device_info(cls, kind, adapter, id_):
    info = cls()
    info.h = Header(kind, C.sizeof(cls), adapter, id_)
    if err := u32.DisplayConfigGetDeviceInfo(C.byref(info)):
        raise C.WinError(err)
    return info


def read_ramp(gdi):
    dc = g32.CreateDCW(gdi, gdi, None, None)
    if not dc:
        raise OSError(f"CreateDC failed for {gdi}")
    try:
        ramp = Ramp()
        if not g32.GetDeviceGammaRamp(dc, ramp):
            raise OSError(f"GetDeviceGammaRamp failed for {gdi}")
        return list(ramp)
    finally:
        g32.DeleteDC(dc)


def monitors():
    """GDI device name -> (HMONITOR, rect)."""
    out = {}

    @MONPROC
    def cb(h, _dc, _rect, _p):
        mi = MonitorInfo()
        mi.size = C.sizeof(mi)
        if u32.GetMonitorInfoW(h, C.byref(mi)):
            r = mi.rect
            out[mi.dev] = (h, [r.left, r.top, r.right, r.bottom])
        return True

    u32.EnumDisplayMonitors(None, None, cb, 0)
    return out


def physical(hmon):
    n = W.DWORD()
    if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, C.byref(n)):
        return []
    arr = (PhysicalMonitor * n.value)()
    return list(arr) if dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, n, arr) else []


def get_vcp(handle, code):
    cur, top = W.DWORD(), W.DWORD()
    if dxva2.GetVCPFeatureAndVCPFeatureReply(handle, code, None, C.byref(cur), C.byref(top)):
        return [cur.value, top.value]
    return None


def profiles(adapter, source):
    scope = C.c_int()
    res = {"user_scope": [hr(mscms.ColorProfileGetDisplayUserScope(adapter, source, C.byref(scope))),
                          scope.value]}
    for label, sc in (("system", SCOPE_SYSTEM), ("user", SCOPE_USER)):
        arr, count = C.POINTER(W.LPWSTR)(), W.DWORD()
        code = mscms.ColorProfileGetDisplayList(sc, adapter, source, C.byref(arr), C.byref(count))
        res[label] = {"status": hr(code), "list": [arr[i] for i in range(count.value)] if code == 0 else []}
        if arr:
            k32.LocalFree(arr)
        for key, sub in (("default_sdr", CPST_SDR), ("default_hdr", CPST_HDR)):
            p = C.c_void_p()
            code = mscms.ColorProfileGetDisplayDefault(sc, adapter, source, 0, sub, C.byref(p))
            res[label][key] = C.wstring_at(p.value) if code == 0 and p.value else hr(code)
            if p.value:
                k32.LocalFree(p)
    return res


def night_light():
    key = (r"Software\Microsoft\Windows\CurrentVersion\CloudStore\Store\DefaultAccount\Current"
           r"\default$windows.data.bluelightreduction.bluelightreductionstate"
           r"\windows.data.bluelightreduction.bluelightreductionstate")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            b = winreg.QueryValueEx(k, "Data")[0]
        return {0x15: "on", 0x13: "off"}.get(b[18], f"unknown 0x{b[18]:02x}")
    except (OSError, IndexError):
        return "unknown"


def describe(path, mons, ddc=True):
    src, tgt = path.source, path.target
    gdi = device_info(SourceName, 1, src.adapter, src.id).gdi
    name = device_info(TargetName, 2, tgt.adapter, tgt.id)
    adv = device_info(AdvColor, 9, tgt.adapter, tgt.id)
    hmon, rect = mons[gdi]
    vcgt, mhc2 = VcgtCaps(C.sizeof(VcgtCaps)), Mhc2Caps(C.sizeof(Mhc2Caps))
    s1 = mscms.ColorProfileGetDeviceCapabilities(SCOPE_USER, src.adapter, src.id, 1, C.byref(vcgt))
    s2 = mscms.ColorProfileGetDeviceCapabilities(SCOPE_USER, src.adapter, src.id, 2, C.byref(mhc2))
    ramp = read_ramp(gdi)
    out = {
        "gdi": gdi, "name": name.name, "device_path": name.path, "connector_tech": tgt.tech,
        "rect": rect, "hz": round(tgt.num / max(tgt.den, 1), 2),
        "advanced_color": {"supported": bool(adv.value & 1), "enabled": bool(adv.value & 2),
                           "raw": adv.value, "bits": adv.bpc},
        "vcgt": {"status": hr(s1), "supported": bool(vcgt.ok)},
        "mhc2": {"status": hr(s2), "supported": bool(mhc2.ok), "lut": mhc2.lut,
                 "matrix": [mhc2.rows, mhc2.cols]},
        "ramp_is_identity": all(abs(ramp[c * 256 + i] - i * 257) <= 257 for c in range(3) for i in range(256)),
        "ramp_sample": [ramp[c * 256 + i] for c in range(3) for i in (0, 64, 128, 255)],
        "profiles": profiles(src.adapter, src.id),
    }
    if ddc:
        out["ddc"] = []
        for pm in physical(hmon):
            n = W.DWORD()
            caps = None
            if dxva2.GetCapabilitiesStringLength(pm.handle, C.byref(n)):
                buf = C.create_string_buffer(n.value + 1)
                if dxva2.CapabilitiesRequestAndCapabilitiesReply(pm.handle, buf, n):
                    caps = buf.value.decode("ascii", "replace")
            out["ddc"].append({"desc": pm.desc, "caps": caps,
                               "vcp": {k: get_vcp(pm.handle, v) for k, v in VCP.items()}})
            dxva2.DestroyPhysicalMonitor(pm.handle)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mons = monitors()
    print(json.dumps({"night_light": night_light(),
                      "displays": [describe(p, mons) for p in active_paths()]},
                     indent=1, ensure_ascii=False))
