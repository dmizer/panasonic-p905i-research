"""USB interoperability regressions using only the independent virtual device."""

import errno
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from usb.core import USBError

from usb_transport import (Disconnected, EndpointStalled, ShortTransfer, TransferTimeout,
                           TransportError, USBTransport, describe, discover)
from virtual_usb import VirtualUSB


class TransportTest(unittest.TestCase):
    def setUp(self):
        self.virtual = VirtualUSB()
        self.device, = discover(vendor_id=0x1234, product_id=0x5678, backend=self.virtual)

    def open_transport(self, interfaces=None, **kwargs):
        link = USBTransport(self.device, configuration=3,
                            interfaces={0: 1, 1: 0} if interfaces is None else interfaces, **kwargs)
        self.addCleanup(link.close)
        return link

    def test_enumeration_and_descriptor_discovery_are_passive(self):
        self.assertEqual(discover(vendor_id=1, backend=self.virtual), ())
        self.assertEqual((self.device.bus, self.device.address), (2, 5))
        config, = describe(self.device)
        self.assertEqual(config.value, 3)
        self.assertEqual([(i.number, i.alternate) for i in config.interfaces], [(0, 0), (0, 1), (1, 0)])
        self.assertEqual([i.endpoints[0].kind for i in config.interfaces], ["bulk", "interrupt", "bulk"])
        self.assertEqual(self.virtual.events, [])

    def test_original_ipl_topology_from_preserved_descriptors(self):
        path = Path(__file__).resolve().parents[1] / "firmware-analysis/derived/stock-usb/descriptors.json"
        entry = next(row for row in json.loads(path.read_text()) if row["id"] == "ipl-observed")
        virtual = VirtualUSB(bytes.fromhex(entry["device_hex"]), bytes.fromhex(entry["configuration_hex"]))
        device, = discover(vendor_id=0x0a3c, product_id=0x000d, backend=virtual)
        config, = describe(device)
        self.assertEqual(len(config.interfaces), 7)
        with USBTransport(device, configuration=1, interfaces={0: 0, 1: 0, 2: 1}) as link:
            endpoints = {ep.address: ep.kind for ep in link.endpoints}
            self.assertEqual(endpoints, {0x81: "interrupt", 0x82: "bulk", 3: "bulk",
                                         0x84: "isochronous", 5: "isochronous"})
            with self.assertRaises(ValueError):
                link.read(0x84, 1)
        self.assertFalse(virtual.opened)

    def test_control_round_trip_and_standard_get_configuration(self):
        link = self.open_transport(timeout_ms=81)
        payload = b"\0synthetic\xff"
        self.assertEqual(link.control_out(0x40, 0x71, 0x1234, data=memoryview(payload)), len(payload))
        self.assertEqual(link.control_in(0xC0, 0x72, length=40, timeout_ms=27), payload)
        self.assertEqual(link.control_in(0x80, 8, length=1), b"\x03")
        self.assertIn(("control", 0x40, 0x71, 0x1234, 0, 81), self.virtual.events)
        self.assertIn(("control", 0xC0, 0x72, 0, 0, 27), self.virtual.events)
        self.assertEqual(link.control_out(0x40, 0x71), 0)

    def test_bulk_and_interrupt_round_trip_with_reused_endpoint_addresses(self):
        with self.open_transport() as link:
            self.assertEqual(link.write(0x03, bytearray(b"bulk\0")), 5)
            self.assertEqual(link.read(0x82, 32), b"bulk\0")
            self.assertEqual(link.write(0x01, b"interrupt"), 9)
            self.assertEqual(link.read(0x81, 16), b"interrupt")
        self.assertIn(("alternate", 0, 1), self.virtual.events)
        self.assertIn(("read", 3, 0x81, 1000), self.virtual.events)
        self.assertIn(("read", 2, 0x82, 1000), self.virtual.events)
        self.assertEqual(self.virtual.events[-3:], [("release", 1), ("release", 0), ("close",)])
        self.assertFalse(self.virtual.opened)

    def test_bulk_buffer_uses_one_deadline(self):
        link = self.open_transport()
        self.virtual.inbox[0x82].extend((b"first", b"second"))
        with patch("usb_transport.monotonic", side_effect=[1.0, 1.005, 1.025]):
            self.assertEqual(link.read_exact(0x82, 11, timeout_ms=50), b"firstsecond")
        timeouts = [event[3] for event in self.virtual.events if event[0] == "read"]
        self.assertTrue(44 <= timeouts[0] <= 46 and 24 <= timeouts[1] <= 26, timeouts)

    def test_read_exact_timeout_preserves_partial_payload(self):
        link = self.open_transport()
        self.virtual.inbox[0x82].append(b"partial")
        with self.assertRaises(TransferTimeout) as captured:
            link.read_exact(0x82, 16, timeout_ms=25)
        self.assertEqual(captured.exception.partial, b"partial")
        self.assertFalse(link.disconnected)

    def test_read_exact_expired_deadline_makes_no_second_transfer(self):
        link = self.open_transport()
        self.virtual.inbox[0x82].extend((b"a", b"b"))
        with patch("usb_transport.monotonic", side_effect=[1.0, 1.005, 1.060]):
            with self.assertRaises(TransferTimeout) as captured:
                link.read_exact(0x82, 2, timeout_ms=50)
        self.assertEqual(captured.exception.partial, b"a")
        self.assertEqual(list(self.virtual.inbox[0x82]), [b"b"])

    def test_zero_length_packet_and_short_writes(self):
        link = self.open_transport()
        self.virtual.inbox[0x82].extend((b"one", b"", b"later"))
        with self.assertRaises(ShortTransfer) as captured:
            link.read_exact(0x82, 6)
        self.assertEqual((captured.exception.transferred, captured.exception.partial), (3, b"one"))
        self.assertEqual(link.read(0x82, 32), b"later")
        self.virtual.short_out = 2
        with self.assertRaises(ShortTransfer) as bulk:
            link.write(3, b"four")
        self.assertEqual((bulk.exception.expected, bulk.exception.transferred), (4, 2))
        with self.assertRaises(ShortTransfer):
            link.control_out(0x40, 0x71, data=b"four")
        self.assertEqual(sum(event[0] == "write" for event in self.virtual.events), 1)

    def test_timeout_stall_and_other_backend_errors_are_distinct(self):
        link = self.open_transport()
        with self.assertRaises(TransferTimeout):
            link.read(0x81, 16)
        with self.assertRaises(EndpointStalled):
            link.control_in(0xc0, 0x99, length=1)
        self.virtual.inbox[0x82].append(b"too big")
        with self.assertRaises(TransportError) as captured:
            link.read(0x82, 1)
        self.assertIs(type(captured.exception), TransportError)
        self.assertIsInstance(captured.exception.__cause__, USBError)
        self.virtual.inbox[0x82].append(USBError("timed out", -7, errno.ETIMEDOUT))
        with self.assertRaises(TransferTimeout):
            link.read(0x82, 4)

    def test_disconnect_is_latched_and_close_remains_idempotent(self):
        link = self.open_transport()
        self.virtual.present = False
        with self.assertRaises(Disconnected):
            link.read(0x82, 16)
        self.assertTrue(link.disconnected)
        self.virtual.present = True
        before = len(self.virtual.events)
        with self.assertRaises(Disconnected):
            link.write(3, b"payload")
        self.assertEqual(len(self.virtual.events), before)
        link.close()
        link.close()
        self.assertFalse(self.virtual.opened)

    def test_descriptor_error_propagates_and_close_after_removal_releases_handle(self):
        with patch.object(self.virtual, "get_interface_descriptor",
                          side_effect=USBError("removed", -4, errno.ENODEV)):
            with self.assertRaises(Disconnected):
                self.open_transport()
        self.assertEqual(self.virtual.events, [])
        link = self.open_transport()
        self.virtual.present = False
        link.close()
        self.assertTrue(link.disconnected)
        self.assertFalse(self.virtual.opened)

    def test_open_rolls_back_claims_and_skips_active_configuration_set(self):
        self.virtual.active = 3
        self.virtual.fail_claim = 1
        with self.assertRaises(TransportError) as captured:
            self.open_transport()
        self.assertEqual(captured.exception.operation, "claim interface 1")
        self.assertEqual(self.virtual.events[-2:], [("release", 0), ("close",)])
        self.assertNotIn(("configure", 3), self.virtual.events)
        self.assertFalse(self.virtual.opened)

    def test_invalid_operations_fail_locally_and_closed_handle_is_detected(self):
        with self.assertRaises(ValueError):
            self.open_transport({0: 4})
        self.assertEqual(self.virtual.events, [])
        link = self.open_transport({0: 0})
        before = len(self.virtual.events)
        for action in (lambda: link.read(0x01, 32), lambda: link.write(3, b"x"),
                       lambda: link.read(0x81, 32, timeout_ms=0),
                       lambda: link.control_in(0x40, 0x72, length=1),
                       lambda: link.control_out(0x41, 0x71, index=1),
                       lambda: link.control_out(0, 9, value=3)):
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(len(self.virtual.events), before)
        link.close()
        with self.assertRaises(TransportError):
            link.read(0x81, 16)


if __name__ == "__main__":
    unittest.main()
