"""Create an inert, view-only ToruCa 2.0 Details candidate in a local directory."""

import argparse
import base64
from email import policy
from email.parser import BytesParser
from pathlib import Path

CRLF = b"\r\n"
BOUNDARY = "p905i-toruca-view-test"


def make_card():
    snip = [
        b"URL: http://toruca-test.invalid/details.trc",
        b"Data1: " + base64.b64encode(b"P905i ToruCa View Test"),
        b"Data2: " + base64.b64encode(b"Details only"),
        b"Data3: " + base64.b64encode(b"Test"),
        b"Cat: 005D",
        b"IP-ID: P905i-view-20261121",
        b"Dist: 3",
    ]
    body = [
        "MIME-Version: 1.0",
        f'Content-Type: multipart/related; boundary="{BOUNDARY}"',
        "",
        f"--{BOUNDARY}",
        "Content-Type: text/html; charset=Shift_JIS",
        "Content-Transfer-Encoding: 8bit",
        "",
        "<html><head><title>P905i ToruCa</title></head><body>",
        "<p>DETAILS BODY OK - 表示確認</p>",
        '<object declare id="p905iview" '
        'data="http://toruca-test.invalid/p905iview.jam" '
        'type="application/x-jam"></object>',
        '<p><a ijam="#p905iview" href="http://toruca-test.invalid/fallback.html">'
        'TEST LINK - DO NOT SELECT</a></p>',
        "</body></html>",
        f"--{BOUNDARY}--",
        "",
    ]
    header = [b"ToruCa", b"Version: 2.0", b"Type: CARD", b""]
    return CRLF.join(header + snip + [b"", CRLF.join(s.encode("shift_jis") for s in body)])


def validate(card):
    header, snip, body = card.split(CRLF * 2, 2)
    assert header == b"ToruCa\r\nVersion: 2.0\r\nType: CARD"
    assert len(header) + len(snip) + 8 < 1024
    fields = dict(line.split(b": ", 1) for line in snip.split(CRLF))
    assert base64.b64decode(fields[b"Data1"], validate=True) == b"P905i ToruCa View Test"
    assert fields[b"Dist"] == b"3"
    assert b"\n" not in card.replace(CRLF, b"")
    message = BytesParser(policy=policy.default).parsebytes(body)
    part, = message.iter_parts()
    assert not message.defects and not part.defects
    assert part.get_content_type() == "text/html"
    html = part.get_payload(decode=True).decode("shift_jis")
    assert "DETAILS BODY OK - 表示確認" in html
    assert 'ijam="#p905iview"' in html and 'id="p905iview"' in html
    assert 'data="http://toruca-test.invalid/p905iview.jam"' in html


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="Local output file, outside the test card")
    args = cli.parse_args()
    card = make_card()
    validate(card)
    with args.output.open("xb") as output:
        output.write(card)
    print(f"{args.output} ({len(card)} bytes)")


if __name__ == "__main__":
    main()
