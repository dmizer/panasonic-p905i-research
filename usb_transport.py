"""Synchronous USB transport over PyUSB. All payloads belong to the caller."""

from array import array
from dataclasses import dataclass, field
import errno
import math
from time import monotonic

import usb.backend.libusb1
import usb.core
import usb.util


class TransportError(OSError):
    def __init__(self, operation, detail, *, partial=b""):
        super().__init__(f"{operation}: {detail}")
        self.operation = operation
        self.detail = detail
        self.partial = partial


class TransferTimeout(TransportError):
    pass


class Disconnected(TransportError):
    pass


class EndpointStalled(TransportError):
    pass


class ShortTransfer(TransportError):
    def __init__(self, operation, expected, transferred, *, partial=b""):
        super().__init__(operation, f"transferred {transferred} of {expected} bytes", partial=partial)
        self.expected = expected
        self.transferred = transferred


@dataclass(frozen=True)
class Endpoint:
    address: int
    kind: str
    max_packet_size: int
    interval: int

    @property
    def incoming(self):
        return bool(self.address & 0x80)


@dataclass(frozen=True)
class Interface:
    number: int
    alternate: int
    class_code: tuple[int, int, int]
    endpoints: tuple[Endpoint, ...]


@dataclass(frozen=True)
class Configuration:
    value: int
    interfaces: tuple[Interface, ...]


@dataclass(frozen=True)
class Device:
    vendor_id: int
    product_id: int
    bus: int | None
    address: int | None
    _descriptor: usb.core.Device = field(repr=False, compare=False)
    _backend: object = field(repr=False, compare=False)
    _token: object = field(repr=False, compare=False)


def discover(*, vendor_id=None, product_id=None, backend=None):
    """List enumerated devices using libusb, or an explicitly supplied PyUSB backend."""
    if vendor_id is not None:
        _uint(vendor_id, 0xffff, "vendor_id")
    if product_id is not None:
        _uint(product_id, 0xffff, "product_id")
    if backend is None:
        backend = usb.backend.libusb1.get_backend()
    if backend is None:
        raise TransportError("enumerate USB", "libusb backend unavailable")
    devices = []
    try:
        for token in backend.enumerate_devices():
            descriptor = usb.core.Device(token, backend)
            if vendor_id is not None and descriptor.idVendor != vendor_id:
                continue
            if product_id is not None and descriptor.idProduct != product_id:
                continue
            devices.append(Device(descriptor.idVendor, descriptor.idProduct,
                                  descriptor.bus, descriptor.address, descriptor, backend, token))
    except usb.core.USBError as error:
        raise TransportError("enumerate USB", str(error)) from error
    return tuple(devices)


def _interfaces(configuration):
    # PyUSB's default configuration iterator can hide USBError as end-of-list.
    for index in range(configuration.bNumInterfaces):
        alternate = 0
        while True:
            try:
                interface = configuration[index, alternate]
            except IndexError:
                break
            yield interface
            alternate += 1


def describe(device):
    """Read all descriptor configurations, alternate settings and endpoints."""
    kinds = ("control", "isochronous", "bulk", "interrupt")
    return tuple(
        Configuration(config.bConfigurationValue, tuple(
            Interface(
                interface.bInterfaceNumber, interface.bAlternateSetting,
                (interface.bInterfaceClass, interface.bInterfaceSubClass, interface.bInterfaceProtocol),
                tuple(Endpoint(ep.bEndpointAddress, kinds[ep.bmAttributes & 3],
                               ep.wMaxPacketSize & 0x7ff, ep.bInterval) for ep in interface),
            )
            for interface in _interfaces(config)
        ))
        for config in device._descriptor
    )


def _uint(value, maximum, name):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [0, {maximum}]")
    return value


def _timeout(value):
    if not _uint(value, 0x7fffffff, "timeout_ms"):
        raise ValueError("timeout_ms must be positive")
    return value


def read_usb_descriptors(device, *, timeout_ms=1000):
    """Read device and configuration zero with only standard GET_DESCRIPTOR.

    This bounded diagnostic expects one configuration, as in all P905i
    reference modes. It never enters the configured USBTransport path.
    """
    timeout = _timeout(timeout_ms)
    backend = device._backend
    try:
        handle = backend.open_device(device._token)
        try:
            def read(kind, length):
                buffer = usb.util.create_buffer(length)
                count = backend.ctrl_transfer(handle, 0x80, 6, kind << 8, 0, buffer, timeout)
                if count != length:
                    raise ShortTransfer("GET_DESCRIPTOR", length, count, partial=bytes(buffer[:count]))
                return bytes(buffer)

            raw_device = read(1, 18)
            identity = (int.from_bytes(raw_device[8:10], "little"),
                        int.from_bytes(raw_device[10:12], "little"))
            if (raw_device[:2] != b"\x12\x01" or raw_device[17] != 1 or
                    identity != (device.vendor_id, device.product_id)):
                raise TransportError("GET_DESCRIPTOR", "unexpected device identity or configuration count")
            header = read(2, 9)
            length = int.from_bytes(header[2:4], "little")
            if header[:2] != b"\x09\x02" or not 9 <= length <= 4096:
                raise TransportError("GET_DESCRIPTOR", "invalid or oversized configuration header")
            configuration = read(2, length)
            if configuration[:9] != header:
                raise TransportError("GET_DESCRIPTOR", "configuration header changed between reads")
            return raw_device, configuration
        finally:
            backend.close_device(handle)
    except (usb.core.USBError, NotImplementedError) as error:
        raise TransportError("GET_DESCRIPTOR", str(error)) from error


def read_usb_device_status(device, *, timeout_ms=1000):
    """Read the current configuration and device status using device-recipient IN requests."""
    timeout = _timeout(timeout_ms)
    backend = device._backend
    results = {}
    try:
        handle = backend.open_device(device._token)
        try:
            for name, request, length in (("GET_CONFIGURATION", 8, 1), ("GET_STATUS", 0, 2)):
                try:
                    buffer = usb.util.create_buffer(length)
                    count = backend.ctrl_transfer(handle, 0x80, request, 0, 0, buffer, timeout)
                    if count != length:
                        raise ShortTransfer(name, length, count, partial=bytes(buffer[:count]))
                    results[name] = {"hex": bytes(buffer).hex(" "), "value": int.from_bytes(buffer, "little")}
                except (usb.core.USBError, ShortTransfer) as error:
                    results[name] = {"error": str(error)}
                    if getattr(error, "backend_error_code", None) == -4 or error.errno == errno.ENODEV:
                        break
        finally:
            backend.close_device(handle)
    except (usb.core.USBError, NotImplementedError) as error:
        raise TransportError("read device status", str(error)) from error
    return results


class USBTransport:
    """Own a PyUSB handle and explicitly selected interfaces until closed."""

    def __init__(self, device, *, configuration, interfaces, timeout_ms=1000,
                 require_active_configuration=False):
        self._backend = device._backend
        self._timeout_ms = _timeout(timeout_ms)
        self._handle = None
        self._claimed = []
        self._disconnected = False
        selected = dict(interfaces)
        if not selected:
            raise ValueError("select at least one interface and alternate setting")
        for number, alternate in selected.items():
            _uint(number, 0xff, "interface number")
            _uint(alternate, 0xff, "alternate setting")

        _uint(configuration, 0xff, "configuration")
        configs = self._call("read USB descriptors", describe, device)
        config = next((cfg for cfg in configs if cfg.value == configuration), None)
        if config is None:
            raise ValueError(f"configuration {configuration} is absent")
        wanted = tuple(intf for intf in config.interfaces
                       if selected.get(intf.number) == intf.alternate)
        if len(wanted) != len(selected):
            raise ValueError("selected interface or alternate setting is absent")
        self._endpoints = {ep.address: (intf.number, ep) for intf in wanted for ep in intf.endpoints}
        if len(self._endpoints) != sum(len(intf.endpoints) for intf in wanted):
            raise ValueError("duplicate endpoint addresses across selected interfaces")
        self.interfaces = wanted
        self.endpoints = tuple(ep for _, ep in self._endpoints.values())
        self._interface_numbers = frozenset(selected)

        try:
            backend = self._backend
            handle = self._call("open USB device", backend.open_device, device._token)
            self._handle = handle
            active = self._call("get configuration", backend.get_configuration, handle)
            if active != configuration:
                if require_active_configuration:
                    raise TransportError("open USB device", f"expected active configuration {configuration}, found {active}")
                self._call("set configuration", backend.set_configuration, handle, configuration)
            for intf in wanted:
                self._call(f"claim interface {intf.number}", backend.claim_interface,
                           handle, intf.number)
                self._claimed.append(intf.number)
                alternate_count = sum(other.number == intf.number for other in config.interfaces)
                if alternate_count > 1 or intf.alternate != 0:
                    self._call(f"set interface {intf.number} alternate {intf.alternate}",
                               backend.set_interface_altsetting, handle, intf.number, intf.alternate)
        except Exception:
            try:
                self.close()
            except TransportError:
                pass
            raise

    @property
    def disconnected(self):
        """True once a backend operation has reported removal."""
        return self._disconnected

    def __enter__(self):
        self._require_open("enter")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.close()
        except TransportError:
            if exc_type is None:
                raise

    def close(self):
        handle, self._handle = self._handle, None
        if handle is None:
            return
        failure = None
        for number in reversed(self._claimed):
            try:
                self._call(f"release interface {number}", self._backend.release_interface, handle, number)
            except Disconnected:
                pass
            except TransportError as error:
                failure = failure or error
        self._claimed.clear()
        try:
            self._call("close USB device", self._backend.close_device, handle)
        except Disconnected:
            pass
        except TransportError as error:
            failure = failure or error
        if failure is not None:
            raise failure

    def _require_open(self, operation):
        if self._disconnected:
            raise Disconnected(operation, "device disconnected")
        if self._handle is None:
            raise TransportError(operation, "transport closed")

    def _call(self, operation, function, *args, **kwargs):
        try:
            return function(*args, **kwargs)
        except usb.core.USBError as error:
            code = error.backend_error_code
            number = error.errno
            error_type = TransportError
            if code == -4 or number in (errno.ENODEV, errno.ENXIO):
                self._disconnected = True
                error_type = Disconnected
            elif isinstance(error, usb.core.USBTimeoutError) or code == -7 or number == errno.ETIMEDOUT:
                error_type = TransferTimeout
            elif code == -9 or number == errno.EPIPE:
                error_type = EndpointStalled
            raise error_type(operation, str(error)) from error
        except NotImplementedError as error:
            raise TransportError(operation, "backend does not implement this operation") from error

    def _transfer_timeout(self, timeout_ms):
        return _timeout(self._timeout_ms if timeout_ms is None else timeout_ms)

    def _transfer_endpoint(self, address, incoming):
        _uint(address, 0xff, "endpoint address")
        if address not in self._endpoints:
            raise ValueError(f"endpoint {address:#04x} is outside the selected interfaces")
        interface, ep = self._endpoints[address]
        if ep.incoming != incoming or ep.kind not in ("bulk", "interrupt"):
            raise ValueError(f"endpoint {address:#04x} has an unsupported direction or type")
        return interface, ep

    def _control(self, incoming, request_type, request, value, index, data, timeout_ms):
        _uint(request_type, 0xff, "request_type")
        _uint(request, 0xff, "request")
        _uint(value, 0xffff, "value")
        _uint(index, 0xffff, "index")
        operation = f"control {'IN' if incoming else 'OUT'} request={request:#04x}"
        self._require_open(operation)
        if bool(request_type & 0x80) != incoming:
            raise ValueError("control request direction disagrees with method")
        if request_type & 0x1f == 1 and (index & 0xff) not in self._interface_numbers:
            raise ValueError("control request addresses an unselected interface")
        if request_type & 0x60 == 0 and not incoming and request in (9, 11):
            raise ValueError("select configuration and alternate settings when opening the transport")
        count = self._call(operation, self._backend.ctrl_transfer, self._handle,
                           request_type, request, value, index, data,
                           self._transfer_timeout(timeout_ms))
        if incoming:
            return self._received(operation, data, count)
        if count != len(data):
            raise ShortTransfer(operation, len(data), count)
        return count

    @staticmethod
    def _received(operation, buffer, count):
        if not 0 <= count <= len(buffer):
            raise TransportError(operation, f"backend returned invalid byte count {count}")
        return bytes(buffer[:count])

    def control_in(self, request_type, request, value=0, index=0, *, length, timeout_ms=None):
        length = _uint(length, 0xffff, "control length")
        return self._control(True, request_type, request, value, index,
                             usb.util.create_buffer(length), timeout_ms)

    def control_out(self, request_type, request, value=0, index=0, data=b"", *, timeout_ms=None):
        payload = array("B", bytes(memoryview(data)))
        _uint(len(payload), 0xffff, "control length")
        return self._control(False, request_type, request, value, index, payload, timeout_ms)

    def read(self, address, size, *, timeout_ms=None):
        interface, endpoint = self._transfer_endpoint(address, True)
        operation = f"{endpoint.kind} read {address:#04x}"
        self._require_open(operation)
        _uint(size, 0x7fffffff, "read size")
        buffer = usb.util.create_buffer(size)
        backend = self._backend
        function = backend.bulk_read if endpoint.kind == "bulk" else backend.intr_read
        count = self._call(operation, function, self._handle, address, interface, buffer,
                           self._transfer_timeout(timeout_ms))
        return self._received(operation, buffer, count)

    def write(self, address, data, *, timeout_ms=None):
        interface, endpoint = self._transfer_endpoint(address, False)
        operation = f"{endpoint.kind} write {address:#04x}"
        self._require_open(operation)
        payload = array("B", bytes(memoryview(data)))
        backend = self._backend
        function = backend.bulk_write if endpoint.kind == "bulk" else backend.intr_write
        count = self._call(operation, function, self._handle, address, interface, payload,
                           self._transfer_timeout(timeout_ms))
        if count != len(payload):
            raise ShortTransfer(operation, len(payload), count)
        return count

    def read_exact(self, address, size, *, timeout_ms=None):
        """Collect a caller-defined bulk length under one monotonic timeout."""
        _, endpoint = self._transfer_endpoint(address, True)
        operation = f"read exactly {size} bytes from {address:#04x}"
        self._require_open(operation)
        if endpoint.kind != "bulk":
            raise ValueError("read_exact requires a bulk IN endpoint")
        _uint(size, 0x7fffffff, "read size")
        deadline = monotonic() + self._transfer_timeout(timeout_ms) / 1000
        buffer = bytearray()
        while len(buffer) < size:
            remaining_ms = math.ceil((deadline - monotonic()) * 1000)
            if remaining_ms <= 0:
                raise TransferTimeout(operation, "deadline expired", partial=bytes(buffer))
            try:
                chunk = self.read(address, size - len(buffer), timeout_ms=remaining_ms)
            except TransportError as error:
                error.partial = bytes(buffer)
                raise
            if not chunk:
                raise ShortTransfer(operation, size, len(buffer), partial=bytes(buffer))
            buffer.extend(chunk)
        return bytes(buffer)
