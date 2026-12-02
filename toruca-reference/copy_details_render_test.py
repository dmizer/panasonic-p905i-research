"""Copy the one staged Details specimen to the verified P905i microSD card."""

import hashlib
import json
import os
from pathlib import Path
import subprocess


REFERENCE = Path(__file__).resolve().parent
TORUCA = Path("PRIVATE/DOCOMO/TORUCA")
FILENAME = "TORUC001.TRC"
BASELINE_HASH = "812639dbe837880553d221200faef417bd7b9eb4919a70dbeb14a91b7d13655f"
SPECIMEN_HASH = "5ec53f16124d30fa3e13678c9899b186dcc2ebc11b39d1ba9497299e046ac804"


def attribute(device, name):
    try:
        return (device / name).read_text().strip()
    except FileNotFoundError:
        return ""


def identify_handset():
    devices = [device for device in Path("/sys/bus/usb/devices").iterdir()
               if attribute(device, "idVendor") == "04da"]
    for device in devices:
        print(f"USB {device.name} bus {attribute(device, 'busnum')} "
              f"address {attribute(device, 'devnum')} "
              f"04da:{attribute(device, 'idProduct')} {attribute(device, 'product')}")
    cards = [device for device in devices
             if attribute(device, "idProduct") == "2144"
             and any(attribute(interface, "bInterfaceClass") == "08"
                     for interface in device.glob(f"{device.name}:*"))]
    if len(cards) != 1:
        raise SystemExit("Expected one Panasonic 04da:2144 USB mass-storage device")
    return cards[0].resolve(strict=True)


def card_mount(handset):
    listing = subprocess.run(
        ["findmnt", "--json", "--list", "--types", "vfat,exfat", "--output",
         "SOURCE,TARGET,MAJ:MIN,UUID,OPTIONS"], capture_output=True, text=True,
    )
    if listing.returncode not in (0, 1) or listing.stderr:
        raise SystemExit(f"Cannot enumerate card mounts: {listing.stderr.strip()}")
    mounts = json.loads(listing.stdout or "{}").get("filesystems", [])
    matches = []
    for mount in mounts:
        block = Path("/sys/dev/block") / mount["maj:min"]
        if block.exists() and handset in block.resolve().parents:
            matches.append(mount)
    if len(matches) != 1:
        raise SystemExit("Mount the P905i microSD card normally, then run this command again")
    mount, = matches
    if "rw" not in mount["options"].split(","):
        raise SystemExit(f"The P905i card is not mounted read/write: {mount['target']}")
    print(f"Card {mount['source']} UUID {mount['uuid']} mounted at {mount['target']}")
    return mount


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    source = REFERENCE / "details-render-test" / TORUCA / "TRC004" / FILENAME
    data = source.read_bytes()
    if digest(data) != SPECIMEN_HASH:
        raise SystemExit("The staged Details file failed its checksum check")

    mount = card_mount(identify_handset())
    root = Path(mount["target"]) / TORUCA
    baseline = root / "TRC003" / FILENAME
    if not baseline.is_file() or digest(baseline.read_bytes()) != BASELINE_HASH:
        raise SystemExit("This mount does not contain the verified TRC003 working baseline")

    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        filesystem = os.fstat(directory).st_dev
        if f"{os.major(filesystem)}:{os.minor(filesystem)}" != mount["maj:min"]:
            raise SystemExit("The ToruCa directory is on a different filesystem")
        try:
            os.mkdir("TRC004", dir_fd=directory)
        except FileExistsError:
            raise SystemExit(f"Destination folder already exists: {root / 'TRC004'}") from None
        destination = "TRC004/" + FILENAME
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o666, dir_fd=directory)
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        with os.fdopen(os.open(destination, os.O_RDONLY, dir_fd=directory), "rb") as file:
            if digest(file.read()) != SPECIMEN_HASH:
                raise SystemExit("The copied file failed read-back verification")
    finally:
        os.close(directory)
    print(f"{SPECIMEN_HASH}  {root / destination}")


if __name__ == "__main__":
    main()
