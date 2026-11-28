#
# SPDX-FileCopyrightText: 2026 lunar-seal
# SPDX-FileCopyrightText: 2026 BreadboardBrothers
# SPDX-License-Identifier: Apache-2.0
#

import common


# Exact bootloader strings. A prefix match would accept a future
# bootloader this build was never tried with.
LTE_BOOTLOADERS = (
    "T865XXU6DXE1",
    "T865XXU6DXJ1",
)
WIFI_BOOTLOADERS = (
    "T860XXS5DWH1",
    "T860XXU5DXJ1",
    "T860ZCS5DWH2",
)

# Target-files locations that have carried ro.product*.device.
PROP_PATHS = (
    "PRODUCT/build.prop",
    "PRODUCT/etc/build.prop",
    "SYSTEM/build.prop",
    "SYSTEM/system/build.prop",
    "VENDOR/build.prop",
    "VENDOR/etc/build.prop",
)
DEVICE_KEYS = (
    "ro.product.product.device",
    "ro.product.device",
    "ro.product.system.device",
    "ro.product.vendor.device",
)


def FullOTA_Assertions(info):
    OTA_Assertions(info)


def IncrementalOTA_Assertions(info):
    OTA_Assertions(info)


def FullOTA_InstallEnd(info):
    OTA_InstallEnd(info)


def IncrementalOTA_InstallEnd(info):
    info.input_zip = info.target_zip
    OTA_InstallEnd(info)


def AddImage(info, basename, dest):
    data = info.input_zip.read("IMAGES/" + basename)
    common.ZipWriteStr(info.output_zip, basename, data)
    info.script.Print("Patching {} image unconditionally...".format(dest.split("/")[-1]))
    info.script.AppendExtra('package_extract_file("%s", "%s");' % (basename, dest))


def OTA_InstallEnd(info):
    # The device tree overlays belong to the kernel: the stock dtbo describes stock's
    # partition layout (vendor and product on their own partitions, verified).
    AddImage(info, "dtbo.img", "/dev/block/bootdevice/by-name/dtbo")


def _zip_candidates(info):
    found = []
    # target_zip is the package being installed. For a full OTA only
    # input_zip is set, and it is that package. For an incremental OTA
    # input_zip can still be the source, so look at target_zip first.
    for attr in ("target_zip", "input_zip"):
        z = getattr(info, attr, None)
        if z is not None and all(z is not existing for existing in found):
            found.append(z)
    return found


def _devices_from_zip(zf):
    devices = set()
    for path in PROP_PATHS:
        try:
            raw = zf.read(path)
        except Exception:
            continue
        text = raw.decode("utf-8", "replace")
        for line in text.splitlines():
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            if key in DEVICE_KEYS:
                val = val.strip()
                if val:
                    devices.add(val)
    return devices


def _device_names(info):
    devices = set()
    info_dict = getattr(info, "info_dict", None) or {}
    for key in DEVICE_KEYS:
        val = info_dict.get(key)
        if isinstance(val, str) and val.strip():
            devices.add(val.strip())
    for zf in _zip_candidates(info):
        devices |= _devices_from_zip(zf)
    return devices


def OTA_Assertions(info):
    devices = _device_names(info)
    has_wifi = "gts6lwifi" in devices
    has_lte = "gts6l" in devices
    if has_wifi and has_lte:
        raise common.ExternalError(
            "releasetools: build props name both gts6l and gts6lwifi"
        )
    if has_wifi:
        allowed = WIFI_BOOTLOADERS
        model = "SM-T860"
    elif has_lte:
        allowed = LTE_BOOTLOADERS
        model = "SM-T865"
    else:
        raise common.ExternalError(
            "releasetools: could not tell gts6l from gts6lwifi "
            "(looked for %s)" % ", ".join(DEVICE_KEYS)
        )
    cond = " || ".join(
        'getprop("ro.bootloader") == "%s"' % b for b in allowed
    )
    # abort() concatenates in edify. No startswith: an unknown newer
    # bootloader must fail closed.
    info.script.AppendExtra(
        'assert(%s || abort("This %s package supports bootloaders %s; '
        'this device has bootloader " + getprop("ro.bootloader") + "."));'
        % (cond, model, " ".join(allowed))
    )
