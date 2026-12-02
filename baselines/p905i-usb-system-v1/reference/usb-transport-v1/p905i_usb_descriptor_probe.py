#!/usr/bin/env python3
"""Compare current P905i USB descriptors with the local stock reference."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from usb_transport import (TransportError, describe, discover, read_usb_descriptors,
                           read_usb_device_status)


ARCHIVE = Path(__file__).resolve().parent / "firmware-analysis/derived/stock-usb/descriptors.json"
SYSFS = Path("/sys/bus/usb/devices")


def compare(raw_device, raw_configuration, references):
    matches = []
    for row in references:
        device = raw_device == bytes.fromhex(row["device_hex"])
        config = raw_configuration == bytes.fromhex(row["configuration_hex"])
        matches.append({"reference": row["id"], "device_equal": device, "configuration_equal": config})
    return matches


def cached_descriptors(device):
    """Read the current enumeration snapshot for the same bus and address."""
    for node in SYSFS.iterdir():
        try:
            identity = tuple(int((node / name).read_text(), base) for name, base in (
                ("busnum", 10), ("devnum", 10), ("idVendor", 16), ("idProduct", 16)))
        except (FileNotFoundError, NotADirectoryError):
            continue
        if identity != (device.bus, device.address, device.vendor_id, device.product_id):
            continue
        raw = (node / "descriptors").read_bytes()
        if (node / "devnum").read_text().strip() != str(device.address):
            raise ValueError("USB address changed while reading the cached snapshot")
        if len(raw) >= 27 and raw[:2] == b"\x12\x01" and raw[18:20] == b"\x09\x02":
            size = int.from_bytes(raw[20:22], "little")
            if 9 <= size and size + 18 == len(raw) and raw[17] == 1:
                return raw[:18], raw[18:]
        raise ValueError("cached descriptors do not contain one complete configuration")
    raise ValueError("no cached USB descriptor snapshot for that bus and address")


def topology(configurations):
    return [
        {"configuration": config.value, "interfaces": [
            {"number": intf.number, "alternate": intf.alternate,
             "class": " ".join(f"{value:02x}" for value in intf.class_code),
             "endpoints": [{"address": ep.address, "type": ep.kind,
                            "max_packet": ep.max_packet_size, "interval": ep.interval}
                           for ep in intf.endpoints]}
            for intf in config.interfaces]}
        for config in configurations
    ]


def expected_topology(reference):
    interfaces = []
    for interface in reference["interfaces"]:
        endpoints = [{**ep, "max_packet": ep["max_packet"] & 0x7ff}
                     for ep in interface["endpoints"]]
        interfaces.append({"number": interface["number"], "alternate": interface["alternate"],
                           "class": interface["class_triplet"], "endpoints": endpoints})
    return [{"configuration": reference["configuration"], "interfaces": interfaces}]


def inspect_device(device, references, *, standard_status=False):
    result = {"vid_pid": f"{device.vendor_id:04x}:{device.product_id:04x}",
              "bus": device.bus, "address": device.address, "mode":
              {"0a3c:000d": "IPL", "04da:2143": "communication",
               "04da:2144": "microSD", "04da:2145": "MTP"}[
                   f"{device.vendor_id:04x}:{device.product_id:04x}"]}
    try:
        result["topology"] = topology(describe(device))
    except OSError as error:
        result["topology_error"] = str(error)

    try:
        raw_device, raw_configuration = read_usb_descriptors(device)
        result["descriptor_source"] = "standard GET_DESCRIPTOR"
    except TransportError as error:
        result["get_descriptor_error"] = str(error)
        try:
            raw_device, raw_configuration = cached_descriptors(device)
            result["descriptor_source"] = "sysfs enumeration cache"
        except (OSError, ValueError) as cache_error:
            result["cache_error"] = str(cache_error)
            return result

    result["device_bytes"] = len(raw_device)
    result["configuration_bytes"] = len(raw_configuration)
    result["sha256"] = hashlib.sha256(raw_device + raw_configuration).hexdigest()
    result["comparisons"] = compare(raw_device, raw_configuration, references)
    matching_rows = [row for row, diff in zip(references, result["comparisons"])
                     if diff["device_equal"] and diff["configuration_equal"]]
    result["descriptor_match"] = [row["id"] for row in matching_rows]
    result["topology_match"] = [row["id"] for row in references
                                if result.get("topology") == expected_topology(row)]
    matches = set(result["descriptor_match"]) & set(result["topology_match"])
    if standard_status and matches and result["descriptor_source"] == "standard GET_DESCRIPTOR":
        try:
            result["standard_status"] = read_usb_device_status(device)
        except TransportError as error:
            result["standard_status_error"] = str(error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", metavar="BUS:ADDRESS", help="select an already enumerated device")
    parser.add_argument("--standard-status", action="store_true",
                        help="after a direct reference match, read device configuration and status")
    args = parser.parse_args()
    references = json.loads(ARCHIVE.read_text())
    identities = {(row["vid"], row["pid"]) for row in references}
    try:
        devices = [dev for dev in discover() if (dev.vendor_id, dev.product_id) in identities]
    except TransportError as error:
        print(str(error), file=sys.stderr)
        return 2
    if args.device:
        try:
            bus, address = map(int, args.device.split(":"))
        except ValueError:
            parser.error("--device must be BUS:ADDRESS with decimal numbers")
        devices = [dev for dev in devices if (dev.bus, dev.address) == (bus, address)]
    if not devices:
        print("No matching P905i USB identity visible to the transport backend.", file=sys.stderr)
        return 2
    if len(devices) != 1:
        parser.error("multiple candidates; select one with --device BUS:ADDRESS")
    device = devices[0]
    result = inspect_device(device, [row for row in references
                                     if (row["vid"], row["pid"]) ==
                                        (device.vendor_id, device.product_id)],
                            standard_status=args.standard_status)
    print(json.dumps(result, indent=2))
    both_match = set(result.get("descriptor_match", ())) & set(result.get("topology_match", ()))
    return 0 if both_match and result.get("descriptor_source") == "standard GET_DESCRIPTOR" else 1


if __name__ == "__main__":
    raise SystemExit(main())
