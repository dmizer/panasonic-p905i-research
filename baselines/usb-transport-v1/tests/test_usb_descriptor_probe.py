import errno
import json
import unittest
from unittest.mock import patch

from usb.core import USBError
from p905i_usb_descriptor_probe import ARCHIVE, inspect_device
from usb_transport import discover
from virtual_usb import VirtualUSB


class DescriptorDevice(VirtualUSB):
    def __init__(self, row):
        self.raw_device = bytes.fromhex(row["device_hex"])
        self.raw_config = bytes.fromhex(row["configuration_hex"])
        super().__init__(self.raw_device, self.raw_config)
        self.setup = []
        self.denied = False

    def ctrl_transfer(self, handle, request_type, request, value, index, buffer, timeout):
        self._check(handle)
        assert (request_type, request, index, timeout) == (0x80, 6, 0, 1000)
        self.setup.append((value, len(buffer)))
        if self.denied:
            raise USBError("access denied", -3, errno.EACCES)
        assert value in (0x100, 0x200)
        raw = self.raw_device if value == 0x100 else self.raw_config
        return self._copy(buffer, raw[:len(buffer)])


class DescriptorProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(ARCHIVE.read_text())

    def test_all_archived_descriptor_sets_and_exact_read_only_operations(self):
        for row in self.rows:
            with self.subTest(row=row["id"]):
                backend = DescriptorDevice(row)
                device, = discover(backend=backend)
                result = inspect_device(device, [row])
                self.assertEqual(result["descriptor_source"], "standard GET_DESCRIPTOR")
                self.assertEqual(result["descriptor_match"], [row["id"]])
                self.assertEqual(result["topology_match"], [row["id"]])
                self.assertEqual(result["sha256"], row["sha256"])
                self.assertEqual(backend.setup, [(0x100, 18), (0x200, 9),
                                                 (0x200, row["configuration_bytes"])])
                self.assertEqual(backend.events, [("open",), ("close",)])

    def test_inaccessible_control_is_distinguished_from_cached_match(self):
        row = self.rows[0]
        backend = DescriptorDevice(row)
        backend.denied = True
        device, = discover(backend=backend)
        with patch("p905i_usb_descriptor_probe.cached_descriptors",
                   return_value=(backend.raw_device, backend.raw_config)):
            result = inspect_device(device, [row])
        self.assertEqual(result["descriptor_source"], "sysfs enumeration cache")
        self.assertEqual(result["descriptor_match"], [row["id"]])
        self.assertIn("access denied", result["get_descriptor_error"])
        self.assertEqual(backend.setup, [(0x100, 18)])
        self.assertEqual(backend.events, [("open",), ("close",)])

    def test_status_only_after_direct_exact_reference_match(self):
        row = self.rows[0]

        class StatusDevice(DescriptorDevice):
            def ctrl_transfer(self, handle, request_type, request, value, index, buffer, timeout):
                if request == 6:
                    return super().ctrl_transfer(handle, request_type, request, value, index,
                                                 buffer, timeout)
                self._check(handle)
                assert (request_type, value, index, timeout) == (0x80, 0, 0, 1000)
                self.setup.append((request, len(buffer)))
                return self._copy(buffer, {8: b"\x01", 0: b"\x03\x00"}[request])

        backend = StatusDevice(row)
        device, = discover(backend=backend)
        result = inspect_device(device, [row], standard_status=True)
        self.assertEqual(backend.setup[-2:], [(8, 1), (0, 2)])
        self.assertEqual(result["standard_status"], {
            "GET_CONFIGURATION": {"hex": "01", "value": 1},
            "GET_STATUS": {"hex": "03 00", "value": 3},
        })
        self.assertEqual(backend.events, [("open",), ("close",), ("open",), ("close",)])

    def test_different_configuration_reported_without_retry(self):
        row = self.rows[0]
        backend = DescriptorDevice(row)
        device, = discover(backend=backend)
        backend.raw_config = backend.raw_config[:8] + b"\x01" + backend.raw_config[9:]
        result = inspect_device(device, [row], standard_status=True)
        self.assertNotIn("standard_status", result)
        self.assertEqual(result["descriptor_match"], [])
        self.assertEqual(result["topology_match"], [row["id"]])
        self.assertEqual(result["comparisons"], [{"reference": row["id"],
                         "device_equal": True, "configuration_equal": False}])
        self.assertEqual(len(backend.setup), 3)
