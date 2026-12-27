"""Phase 0: temporarily change colour on every display, then restore and compare.

  python phase0_test.py            visible test: gamma ramp, MHC2, DDC/CI, one display at a time
  python phase0_test.py --mhc2     find which call activates MHC2; click a display when it turns grey
  python phase0_test.py --crash    apply everything, then die without cleaning up
  python phase0_test.py --restore  restore from the backup file

Esc stops the visible test and restores. Report: phase0_report_<mode>.json
"""
import ctypes as C
import ctypes.wintypes as W
import json
import os
import struct
import subprocess
import sys
import time
import tkinter as tk
import traceback
import winreg
from pathlib import Path as File

import phase0_probe as P

HERE = File(__file__).parent
BACKUP = HERE / "phase0_backup.json"
PROFILE = "SceenColor_phase0_test2.icm"
ICM_KEY = r"Software\Microsoft\Windows NT\CurrentVersion\ICM\ProfileAssociations\Display"
CLASS_MONITOR = 0x6D6E7472  # 'mntr'
DDC_CODES = {**P.VCP, "picture_mode": 0x15}

mscms = P.mscms
mscms.InstallColorProfileW.argtypes = [W.LPCWSTR, W.LPCWSTR]
mscms.UninstallColorProfileW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.BOOL]
mscms.ColorProfileAddDisplayAssociation.argtypes = [
    C.c_int, W.LPCWSTR, P.LUID, W.UINT, W.BOOL, W.BOOL]
mscms.ColorProfileRemoveDisplayAssociation.argtypes = [
    C.c_int, W.LPCWSTR, P.LUID, W.UINT, W.BOOL]
mscms.ColorProfileSetDisplayDefaultAssociation.argtypes = [
    C.c_int, W.LPCWSTR, C.c_int, C.c_int, P.LUID, W.UINT]
mscms.WcsAssociateColorProfileWithDevice.argtypes = [C.c_int, W.LPCWSTR, W.LPCWSTR]
mscms.WcsSetDefaultColorProfile.argtypes = [C.c_int, W.LPCWSTR, C.c_int, C.c_int, W.DWORD, W.LPCWSTR]
mscms.WcsSetUsePerUserProfiles.argtypes = [W.LPCWSTR, W.DWORD, W.BOOL]
mscms.WcsGetUsePerUserProfiles.argtypes = [W.LPCWSTR, W.DWORD, C.POINTER(W.BOOL)]


class DisplayDevice(C.Structure):
    _fields_ = [("cb", W.DWORD), ("name", W.WCHAR * 32), ("string", W.WCHAR * 128),
                ("flags", W.DWORD), ("id", W.WCHAR * 128), ("key", W.WCHAR * 128)]


def device_key(gdi):
    dd = DisplayDevice()
    dd.cb = C.sizeof(dd)
    if not P.u32.EnumDisplayDevicesW(gdi, 0, C.byref(dd), 0):
        raise OSError(f"no monitor device for {gdi}")
    return dd.key


def displays():
    mons, out = P.monitors(), []
    for p in P.active_paths():
        s = p.source
        gdi = P.device_info(P.SourceName, 1, s.adapter, s.id).gdi
        t = P.device_info(P.TargetName, 2, p.target.adapter, p.target.id)
        out.append({"gdi": gdi, "path": t.path, "label": t.name or t.path.split("#")[1],
                    "adapter": s.adapter, "source": s.id, "hmon": mons[gdi][0],
                    "rect": mons[gdi][1], "key": device_key(gdi)})
    return out


# --- gamma ramp ---------------------------------------------------------------

def write_ramp(gdi, values):
    dc = P.g32.CreateDCW(gdi, gdi, None, None)
    try:
        return bool(P.g32.SetDeviceGammaRamp(dc, P.Ramp(*values)))
    finally:
        P.g32.DeleteDC(dc)


# --- DDC/CI -------------------------------------------------------------------

def ddc(d, action):
    pms = P.physical(d["hmon"])
    try:
        return action(pms[0].handle) if pms else None
    finally:
        for pm in pms:
            P.dxva2.DestroyPhysicalMonitor(pm.handle)


def read_vcp(handle, code):
    for _ in range(3):
        if (v := P.get_vcp(handle, code)) is not None:
            return v[0]
        time.sleep(0.1)
    return None


def ddc_state(d):
    return ddc(d, lambda h: {k: read_vcp(h, c) for k, c in DDC_CODES.items()})


def ddc_set(d, name, value):
    ok = ddc(d, lambda h: bool(P.dxva2.SetVCPFeature(h, DDC_CODES[name], value)))
    time.sleep(0.3)  # monitors need time between a write and the next command
    return ok


# --- MHC2 profile -------------------------------------------------------------

def s15(*xs):
    return b"".join(struct.pack(">i", round(x * 65536)) for x in xs)


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


RGB2XYZ = [[.4123908, .3575843, .1804808], [.2126390, .7151687, .0721923], [.0193308, .1191948, .9505322]]
XYZ2RGB = [[3.2409699, -1.5373832, -.4986108], [-.9692436, 1.8759675, .0415551], [.0556301, -.2039770, 1.0569715]]


def mhc2_profile(saturation, lut_size=1024):
    w = RGB2XYZ[1]
    sat = [[(1 - saturation) * w[j] + (saturation if i == j else 0) for j in range(3)] for i in range(3)]
    m = mul(mul(RGB2XYZ, sat), XYZ2RGB)

    def text(s):
        b = s.encode("utf-16-be")
        return b"mluc" + struct.pack(">IIIHHII", 0, 1, 12, 0x656E, 0x5553, len(b), 28) + b

    def xyz(*v):
        return b"XYZ \0\0\0\0" + s15(*v)

    trc = b"para\0\0\0\0" + struct.pack(">HH", 3, 0) + s15(2.4, 1 / 1.055, .055 / 1.055, 1 / 12.92, .04045)
    matrix = s15(*[v for row in m for v in (*row, 0)])
    lut = b"sf32\0\0\0\0" + s15(*[i / (lut_size - 1) for i in range(lut_size)])
    off = [36 + len(matrix) + i * len(lut) for i in range(3)]
    mhc2 = (b"MHC2\0\0\0\0" + struct.pack(">I", lut_size) + s15(0, 200)
            + struct.pack(">4I", 36, *off) + matrix + lut * 3)
    tags = {b"desc": text("SceenColor phase 0 test"), b"cprt": text("Public domain"),
            b"wtpt": xyz(.9642, 1, .8249), b"rXYZ": xyz(.43607, .22249, .01392),
            b"gXYZ": xyz(.38515, .71687, .09708), b"bXYZ": xyz(.14307, .06061, .71410),
            b"rTRC": trc, b"gTRC": trc, b"bTRC": trc,
            b"chad": b"sf32\0\0\0\0" + s15(1.04788, .02292, -.05022, .02959, .99048, -.01707,
                                          -.00925, .01508, .75168),
            b"lumi": xyz(0, 200, 0), b"MHC2": mhc2}
    table, body, pos = struct.pack(">I", len(tags)), b"", 128 + 4 + 12 * len(tags)
    for sig, data in tags.items():
        table += sig + struct.pack(">II", pos + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    head = (struct.pack(">I4sI", pos + len(body), b"\0" * 4, 0x04400000) + b"mntrRGB XYZ "
            + struct.pack(">6H", 2026, 12, 28, 0, 0, 0) + b"acspMSFT" + b"\0" * 24
            + s15(.9642, 1, .8249)).ljust(128, b"\0")
    assert abs(sum(m[1]) - sum(w[j] * sum(XYZ2RGB[j]) for j in range(3))) < 1e-3  # luminance kept
    return head + table + body


def per_user(d):
    v = W.BOOL()
    return bool(v.value) if mscms.WcsGetUsePerUserProfiles(d["key"], CLASS_MONITOR, C.byref(v)) else None


def add_profile(d):
    # Without this Windows keeps using the system-wide list and ignores the user association.
    if not mscms.WcsSetUsePerUserProfiles(d["key"], CLASS_MONITOR, True):
        return "per-user profiles refused"
    return P.hr(mscms.ColorProfileAddDisplayAssociation(
        P.SCOPE_USER, PROFILE, d["adapter"], d["source"], True, False))


def remove_profile(d, was_per_user):
    res = P.hr(mscms.ColorProfileRemoveDisplayAssociation(
        P.SCOPE_USER, PROFILE, d["adapter"], d["source"], False))
    mscms.WcsSetUsePerUserProfiles(d["key"], CLASS_MONITOR, bool(was_per_user))
    return res


def install_profile():
    f = HERE / PROFILE
    f.write_bytes(mhc2_profile(saturation=0))
    ok = bool(mscms.InstallColorProfileW(None, str(f)))
    f.unlink()
    return ok


# --- state --------------------------------------------------------------------

def registry():
    out = {}

    def walk(path):
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            return
        with k:
            n_keys, n_vals, _ = winreg.QueryInfoKey(k)
            out[path[len(ICM_KEY):]] = {n: repr(v) for n, v, _ in (winreg.EnumValue(k, i) for i in range(n_vals))}
            subs = [winreg.EnumKey(k, i) for i in range(n_keys)]
        for s in subs:
            walk(path + "\\" + s)

    walk(ICM_KEY)
    return out


def drop_new_keys(before):
    """Remove the empty per-monitor keys Windows created for the test; anything with a profile stays."""
    for sub, values in sorted(registry().items(), reverse=True):
        if sub not in before and values.get("ICMProfile", "[]") == "[]":
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ICM_KEY + sub)
            except OSError:
                pass  # still has subkeys, so it is in use


def snapshot(ds):
    return {d["path"]: {"label": d["label"], "ramp": P.read_ramp(d["gdi"]), "ddc": ddc_state(d),
                        "per_user": per_user(d), "profiles": P.profiles(d["adapter"], d["source"])}
            for d in ds}


def restore(ds, saved):
    log = {}
    for d in ds:
        s = saved[d["path"]]
        r = log[d["label"]] = {"profile": remove_profile(d, s["per_user"])}
        now = ddc_state(d) or {}
        for name in ("picture_mode", "color_preset", "red_gain", "green_gain", "blue_gain",
                     "contrast", "brightness"):
            want = (s["ddc"] or {}).get(name)
            if want is not None and now.get(name) != want:
                r[name] = ddc_set(d, name, want)
    log["uninstall"] = bool(mscms.UninstallColorProfileW(None, PROFILE, True))
    time.sleep(1)  # Windows reloads calibration when associations change; write ramps last
    for d in ds:
        log[d["label"]]["ramp"] = write_ramp(d["gdi"], saved[d["path"]]["ramp"])
    return log


def differences(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in {**a, **b} for x in differences(a.get(k), b.get(k), f"{prefix}/{k}")]
    if a == b:
        return []
    return [f"{prefix}: ramp differs" if prefix.endswith("/ramp") else f"{prefix}: {a!r} -> {b!r}"]


# --- on-screen patches --------------------------------------------------------

class Stopped(Exception):
    pass


class Stage:
    COLORS = ["#ff0000", "#00c000", "#0040ff", "#ffe000", "#ff00c0", "#00d0d0", "#e0a080", "#ffffff"]

    def __init__(self, ds):
        self.root = tk.Tk()
        self.root.withdraw()
        self.stop, self.texts, self.step, self.clicks = False, {}, None, []
        for d in ds:
            l, t, r, b = d["rect"]
            w = tk.Toplevel(self.root, bg="black")
            w.overrideredirect(True)
            w.attributes("-topmost", True)
            w.geometry(f"1100x640+{(l + r - 1100) // 2}+{(t + b - 640) // 2}")
            w.bind("<Escape>", self.on_stop)
            text = tk.Label(w, bg="black", fg="white", font=("Segoe UI", 20), height=4, wraplength=1050)
            text.pack(fill="x")
            for colors in (self.COLORS, [f"#{v:02x}{v:02x}{v:02x}" for v in range(0, 256, 32)]):
                row = tk.Frame(w, bg="black")
                row.pack(fill="both", expand=True)
                for c in colors:
                    tk.Frame(row, bg=c, width=130, height=200).pack(side="left", fill="both", expand=True)
            self.texts[d["path"]] = text
            w.bind("<Button-1>", lambda _e, d=d: self.clicks.append(
                [self.step, d["label"], round(time.monotonic() - self.since, 1)]))
            w.focus_force()

    def on_stop(self, _event):
        self.stop = True

    def show(self, seconds, active, message, other="Màn này đứng yên. Hãy nhìn màn còn lại."):
        for path, text in self.texts.items():
            text["text"] = message if active in (None, path) else other
        self.since = time.monotonic()
        end = self.since + seconds
        while time.monotonic() < end:
            self.root.update()
            if self.stop:
                raise Stopped
            time.sleep(0.03)


# --- modes --------------------------------------------------------------------

def warm(base):  # blue 60 %, green 85 %: clearly orange, still readable
    return [min(65535, round(v * k)) for c, k in enumerate((1, .85, .6)) for v in base[c * 256:c * 256 + 256]]


def visible_test(ds, saved, report):
    stage = Stage(ds)
    report["install"] = install_profile()
    stage.show(6, None, "Sắp thử đổi màu tạm thời, dưới 1 phút.\nNhấn Esc để dừng và khôi phục.")
    for d in ds:
        me, s = d["path"], saved[d["path"]]
        others = [o for o in ds if o is not d]
        r = report[d["label"]] = {}

        want = warm(s["ramp"])
        ok = write_ramp(d["gdi"], want)
        got = P.read_ramp(d["gdi"])
        r["ramp"] = {"api": ok, "max_readback_error": max(abs(a - b) for a, b in zip(want, got)),
                     "others_untouched": all(P.read_ramp(o["gdi"]) == saved[o["path"]]["ramp"] for o in others)}
        stage.show(5, me, "THỬ 1: bảng gamma\nMàn này phải ngả CAM")
        write_ramp(d["gdi"], s["ramp"])
        r["ramp"]["restored_exactly"] = P.read_ramp(d["gdi"]) == s["ramp"]
        stage.show(3, me, "Đã trả về màu gốc")

        r["mhc2"] = {"add": add_profile(d)}
        stage.show(6, me, "THỬ 2: MHC2\nMàn này phải thành ĐEN TRẮNG")
        r["mhc2"]["active"] = P.profiles(d["adapter"], d["source"])
        r["mhc2"]["remove"] = remove_profile(d, s["per_user"])
        stage.show(4, me, "Đã trả về màu gốc")

        r["ddc"] = {}
        for name, value, message in (
                ("brightness", 30, "THỬ 3: độ sáng trong màn hình\nMàn này phải TỐI đi"),
                ("contrast", 40, "THỬ 4: tương phản trong màn hình\nMàn này phải đổi nhẹ"),
                ("red_gain", 20, "THỬ 5: kênh đỏ trong màn hình\nMàn này phải ngả XANH")):
            before = (s["ddc"] or {}).get(name)
            if before is None:
                r["ddc"][name] = "not supported"
                continue
            ok = ddc_set(d, name, value)
            stage.show(4, me, message)
            r["ddc"][name] = {"api": ok, "wrote": value, "state_after_write": ddc_state(d)}
            ddc_set(d, name, before)
            if ddc_state(d)["color_preset"] != s["ddc"]["color_preset"]:
                ddc_set(d, "color_preset", s["ddc"]["color_preset"])
        stage.show(3, me, "Đã trả về màu gốc")


def activation_test(ds, saved, report):
    """Cumulative ways to activate an MHC2 profile; the user clicks a display once it turns grey."""
    def default(d):
        return P.hr(mscms.ColorProfileSetDisplayDefaultAssociation(
            P.SCOPE_USER, PROFILE, 0, P.CPST_SDR, d["adapter"], d["source"]))

    def loader(_d):
        q = subprocess.run(["schtasks", "/run", "/tn", r"\Microsoft\Windows\WindowsColorSystem\Calibration Loader"],
                           capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return (q.stdout + q.stderr).strip()

    def legacy(d):
        return [bool(mscms.WcsAssociateColorProfileWithDevice(P.SCOPE_USER, PROFILE, d["key"])),
                bool(mscms.WcsSetDefaultColorProfile(P.SCOPE_USER, d["key"], 0, 4, 0, PROFILE))]

    stage = Stage(ds)
    report["install"] = install_profile()
    ask = "Bấm chuột vào bảng của màn nào vừa thành ĐEN TRẮNG"
    stage.show(6, None, "Thử lại MHC2 trên cả 2 màn, khoảng 40 giây.\n" + ask + "\nEsc để dừng.")
    try:
        for step, action in (("A", add_profile), ("B", default), ("C", loader), ("D", legacy)):
            stage.step = step
            report[step] = {d["label"]: action(d) for d in ds}
            stage.show(7, None, f"BƯỚC {step}\n{ask}")
        stage.step = "restored"
        for d in ds:
            remove_profile(d, saved[d["path"]]["per_user"])
        stage.show(5, None, "Đã gỡ profile, màu phải bình thường.\nBấm chuột nếu màn VẪN đen trắng")
    finally:
        report["clicks"] = stage.clicks


def main():
    mode = sys.argv[1].lstrip("-") if len(sys.argv) > 1 else "visible"
    if mode not in ("visible", "mhc2", "crash", "restore"):
        sys.exit(__doc__)
    ds, report = displays(), {"mode": mode}
    if mode == "restore":
        saved = json.loads(BACKUP.read_text("utf-8"))
    else:
        if BACKUP.exists():
            sys.exit(f"{BACKUP} exists: a run did not finish. Use --restore first.")
        saved = {"displays": snapshot(ds), "registry": registry()}
        BACKUP.write_text(json.dumps(saved), "utf-8")
    try:
        if mode == "visible":
            visible_test(ds, saved["displays"], report)
        elif mode == "mhc2":
            activation_test(ds, saved["displays"], report)
        elif mode == "crash":
            install_profile()
            for d in ds:
                add_profile(d)
                ddc_set(d, "brightness", 60)
            time.sleep(2)
            for d in ds:
                write_ramp(d["gdi"], warm(saved["displays"][d["path"]]["ramp"]))
            print("changed, now dying", differences(saved["displays"], snapshot(ds)), flush=True)
            os._exit(1)
    except Stopped:
        report["stopped"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        report["restore"] = restore(ds, saved["displays"])
        time.sleep(1)
        report["differences_after_restore"] = differences(saved["displays"], snapshot(ds))
        drop_new_keys(saved["registry"])
        report["registry_differences"] = differences(saved["registry"], registry())
        if not report["differences_after_restore"]:
            BACKUP.unlink()
        out = HERE / f"phase0_report_{mode}.json"
        out.write_text(json.dumps(report, indent=1, ensure_ascii=False), "utf-8")
        print("done:", out, "| differences:", report["differences_after_restore"] or "none")


if __name__ == "__main__":
    main()
