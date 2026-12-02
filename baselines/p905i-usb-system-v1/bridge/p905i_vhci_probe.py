#!/usr/bin/env python3
"""Verify the P905i USB/IP lab device using Linux and baseline v1's default libusb."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "baselines/usb-transport-v1"))

from usb_transport import USBTransport, describe, discover, read_usb_descriptors


SYS_USB = Path("/sys/bus/usb/devices")


def virtual_device(busid):
    if not re.fullmatch(r"[0-9]+-[0-9]+(?:\.[0-9]+)*", busid):
        raise ValueError("expected a USB sysfs device name such as 3-1")
    node = (SYS_USB / busid).resolve(strict=True)
    # Stop before libusb or lsusb if this is not the virtual root controller.
    parts = node.parts
    if (len(parts) != 7 or parts[:4] != ("/", "sys", "devices", "platform")
            or not re.fullmatch(r"vhci_hcd\.\d+", parts[4])
            or not re.fullmatch(r"usb\d+", parts[5]) or parts[6] != busid):
        raise ValueError("refusing a USB device outside a Linux VHCI root controller")
    identity = tuple(int((node / name).read_text(), 16) for name in ("idVendor", "idProduct"))
    if identity != (0x0a3c, 0x000d):
        raise ValueError(f"{busid} is not the P905i bridge identity")
    bus, address = (int((node / name).read_text()) for name in ("busnum", "devnum"))
    return node, bus, address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("busid", help="local sysfs bus ID shown by usbip port")
    parser.add_argument("--node", action="store_true", help="print only the validated usbfs path")
    parser.add_argument("--absent", action="store_true", help="verify the virtual device was removed")
    args = parser.parse_args()
    if args.absent:
        if not re.fullmatch(r"[0-9]+-[0-9]+(?:\.[0-9]+)*", args.busid):
            raise ValueError("invalid USB sysfs device name")
        if (SYS_USB / args.busid).exists():
            raise RuntimeError(f"{args.busid} is still present in sysfs")
        print(f"{args.busid} is absent from USB sysfs")
        return
    node, bus, address = virtual_device(args.busid)
    if args.node:
        print(f"/dev/bus/usb/{bus:03d}/{address:03d}")
        return

    subprocess.run(["lsusb", "-s", f"{bus}:{address}", "-d", "0a3c:000d"], check=True)
    interface = node / f"{args.busid}:1.4"
    if (interface / "driver").is_symlink():
        raise RuntimeError("virtual interface 4 is kernel-owned; leaving its driver attached")
    matches = [device for device in discover(vendor_id=0x0a3c, product_id=0x000d)
               if (device.bus, device.address) == (bus, address)]
    if len(matches) != 1 or virtual_device(args.busid) != (node, bus, address):
        raise RuntimeError("the selected VHCI device is missing or changed during discovery")
    device = matches[0]
    reference = next(row for row in json.loads(
        (ROOT / "derived/stock-usb/descriptors.json").read_text()) if row["id"] == "ipl-observed")
    config, = describe(device)
    if len(config.interfaces) != 7:
        raise RuntimeError("unexpected libusb interface/alternate inventory")
    dev_bytes, config_bytes = read_usb_descriptors(device)
    if (dev_bytes != bytes.fromhex(reference["device_hex"]) or
            config_bytes != bytes.fromhex(reference["configuration_hex"])):
        raise RuntimeError("direct descriptors differ from the IPL reference")
    digest = sha256(dev_bytes + config_bytes).hexdigest()
    print(f"Direct libusb descriptor match, {len(dev_bytes)}+{len(config_bytes)} bytes, SHA-256 {digest}")

    with USBTransport(device, configuration=1, interfaces={4: 0},
                      require_active_configuration=True) as link:
        for payload in (bytes.fromhex("00 11 22 33 44 55 66 ff"), bytes(range(64))):
            count = link.write(0x08, payload)
            result = link.read(0x87, 64)
            if count != len(payload) or result != bytes(value ^ 0x5a for value in payload):
                raise RuntimeError("synthetic virtual USB round trip failed")
            print(f"Bulk 0x08 OUT {count} bytes, 0x87 IN {len(result)} bytes")
    print("Released libusb interface 4 and closed its handle")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
