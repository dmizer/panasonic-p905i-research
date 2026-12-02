"""In-process USB device used only by the host transport regression suite."""

from array import array
from collections import defaultdict, deque
import errno
import struct
from types import SimpleNamespace

from usb.backend import IBackend
from usb.core import USBError, USBTimeoutError


DEVICE = bytes.fromhex("12 01 00 02 00 00 00 40 34 12 78 56 01 00 00 00 00 01")
INTERFACES = bytes.fromhex("""
09 04 00 00 02 ff 00 00 00
07 05 01 02 40 00 00
07 05 81 02 40 00 00
09 04 00 01 02 ff 00 00 00
07 05 01 03 10 00 04
07 05 81 03 10 00 04
09 04 01 00 02 ff 00 00 00
07 05 03 02 40 00 00
07 05 82 02 40 00 00
""")
CONFIGURATION = struct.pack("<BBHBBBBB", 9, 2, 9 + len(INTERFACES), 2, 3, 0, 0x80, 25) + INTERFACES
DEVICE_FIELDS = (
    "bLength bDescriptorType bcdUSB bDeviceClass bDeviceSubClass bDeviceProtocol "
    "bMaxPacketSize0 idVendor idProduct bcdDevice iManufacturer iProduct iSerialNumber bNumConfigurations"
)
CONFIG_FIELDS = (
    "bLength bDescriptorType wTotalLength bNumInterfaces bConfigurationValue "
    "iConfiguration bmAttributes bMaxPower"
)
INTERFACE_FIELDS = (
    "bLength bDescriptorType bInterfaceNumber bAlternateSetting bNumEndpoints "
    "bInterfaceClass bInterfaceSubClass bInterfaceProtocol iInterface"
)
ENDPOINT_FIELDS = "bLength bDescriptorType bEndpointAddress bmAttributes wMaxPacketSize bInterval"


def fields(names, fmt, data, **extras):
    return SimpleNamespace(**dict(zip(names.split(), struct.unpack(fmt, data))), **extras)


class VirtualUSB(IBackend):
    def __init__(self, device=DEVICE, configuration=CONFIGURATION, *, active=0):
        self.device = fields(DEVICE_FIELDS, "<BBHBBBBHHHBBBB", device, address=5, bus=2,
                             port_number=1, port_numbers=(1,), speed=2)
        self.config = fields(CONFIG_FIELDS, "<BBHBBBBB", configuration[:9], extra_descriptors=b"")
        self.interfaces = {}
        offset = 9
        current = None
        while offset < len(configuration):
            length, dtype = configuration[offset:offset + 2]
            assert length >= 2 and offset + length <= len(configuration)
            record = configuration[offset:offset + length]
            if dtype == 4:
                current = fields(INTERFACE_FIELDS, "<9B", record, extra_descriptors=b"", endpoints=[])
                self.interfaces.setdefault(current.bInterfaceNumber, []).append(current)
            elif dtype == 5:
                ep = fields(ENDPOINT_FIELDS, "<BBBBHB", record, bRefresh=0,
                            bSynchAddress=0, extra_descriptors=b"")
                current.endpoints.append(ep)
            offset += length
        self.interfaces_by_index = tuple(self.interfaces.values())
        self.active = active
        self.present = True
        self.alts = {}
        self.claims = set()
        self.opened = set()
        self.events = []
        self.inbox = defaultdict(deque)
        self.echo = {0x01: 0x81, 0x03: 0x82}
        self.control_data = b""
        self.short_out = None
        self.fail_claim = None

    def enumerate_devices(self):
        return (self,) if self.present else ()

    def get_device_descriptor(self, device):
        return self.device

    def get_configuration_descriptor(self, device, index):
        assert index == 0
        return self.config

    def get_interface_descriptor(self, device, interface, alternate, configuration):
        assert configuration == 0
        return self.interfaces_by_index[interface][alternate]

    def get_endpoint_descriptor(self, device, ep, interface, alternate, configuration):
        return self.get_interface_descriptor(device, interface, alternate, configuration).endpoints[ep]

    def _check(self, handle):
        if not self.present:
            raise USBError("removed", -4, errno.ENODEV)
        if handle is not None:
            assert handle in self.opened

    def open_device(self, device):
        self._check(None)
        handle = object()
        self.opened.add(handle)
        self.events.append(("open",))
        return handle

    def close_device(self, handle):
        self.opened.remove(handle)
        self.claims.clear()
        self.events.append(("close",))

    def get_configuration(self, handle):
        self._check(handle)
        return self.active

    def set_configuration(self, handle, config):
        self._check(handle)
        assert config == self.config.bConfigurationValue
        self.active = config
        self.alts.clear()
        self.events.append(("configure", config))

    def claim_interface(self, handle, number):
        self._check(handle)
        assert self.active and number in self.interfaces
        if number == self.fail_claim:
            raise USBError("busy", -6, errno.EBUSY)
        self.claims.add(number)
        self.events.append(("claim", number))

    def release_interface(self, handle, number):
        self._check(handle)
        self.claims.remove(number)
        self.events.append(("release", number))

    def set_interface_altsetting(self, handle, number, alternate):
        self._check(handle)
        assert number in self.claims
        assert any(alt.bAlternateSetting == alternate for alt in self.interfaces[number])
        self.alts[number] = alternate
        self.events.append(("alternate", number, alternate))

    def _endpoint(self, handle, address, interface, kind):
        self._check(handle)
        assert interface in self.claims
        alternate = self.alts.get(interface, 0)
        selected = next(setting for setting in self.interfaces[interface]
                        if setting.bAlternateSetting == alternate)
        ep = next(ep for ep in selected.endpoints if ep.bEndpointAddress == address)
        assert ep.bmAttributes & 3 == kind

    @staticmethod
    def _copy(target, data):
        if len(data) > len(target):
            raise USBError("overflow", -8, errno.EOVERFLOW)
        target[:len(data)] = array("B", data)
        return len(data)

    def _read(self, kind, handle, address, interface, buffer, timeout):
        self._endpoint(handle, address, interface, kind)
        assert address & 0x80
        self.events.append(("read", kind, address, timeout))
        queue = self.inbox[address]
        if not queue:
            raise USBTimeoutError("no queued virtual data", -7, errno.ETIMEDOUT)
        reply = queue.popleft()
        if isinstance(reply, USBError):
            raise reply
        return self._copy(buffer, reply)

    def _write(self, kind, handle, address, interface, buffer, timeout):
        self._endpoint(handle, address, interface, kind)
        assert not address & 0x80
        self.events.append(("write", kind, address, timeout, bytes(buffer)))
        if self.short_out is not None:
            return self.short_out
        self.inbox[self.echo[address]].append(bytes(buffer))
        return len(buffer)

    def bulk_read(self, *args):
        return self._read(2, *args)

    def bulk_write(self, *args):
        return self._write(2, *args)

    def intr_read(self, *args):
        return self._read(3, *args)

    def intr_write(self, *args):
        return self._write(3, *args)

    def ctrl_transfer(self, handle, request_type, request, value, index, buffer, timeout):
        self._check(handle)
        self.events.append(("control", request_type, request, value, index, timeout))
        if (request_type, request) == (0x80, 8):
            return self._copy(buffer, bytes([self.active]))
        if request == 0x71 and request_type == 0x40:
            if self.short_out is not None:
                return self.short_out
            self.control_data = bytes(buffer)
            return len(buffer)
        if request == 0x72 and request_type == 0xc0:
            return self._copy(buffer, self.control_data[:len(buffer)])
        raise USBError("unsupported synthetic request", -9, errno.EPIPE)
