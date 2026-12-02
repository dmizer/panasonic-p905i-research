"""Build and validate a local, display-only ToruCa 2.0 Details specimen."""

import argparse
import base64
from email import policy
from email.parser import BytesParser
from pathlib import Path

from make_wrapped_snip_baseline import CRLF, SNIP_PATH, build_baseline


BODY_HEADER = b"X-DOCOMO-BODY;ENCODING=BASE64:"
BOUNDARY = b"p905i-details-render"
MESSAGE = "DETAILS BODY OK - 表示確認"
HTML = (f"<html><body><p>{MESSAGE}</p></body></html>").encode("shift_jis")


def make_card(snip):
    header, fields, tail = snip.split(CRLF * 2)
    if header != b"ToruCa\r\nVersion: 1.0\r\nType: SNIP" or tail:
        raise ValueError("Unexpected inner SNIP framing")
    mime = CRLF.join((
        b"MIME-Version: 1.0",
        b'Content-Type: multipart/related;boundary="' + BOUNDARY + b'"',
        b"",
        b"--" + BOUNDARY,
        b"Content-Type: text/html; charset=Shift_JIS",
        b"Content-Transfer-Encoding: 8bit",
        b"",
        HTML,
        b"--" + BOUNDARY + b"--",
        b"",
    ))
    return (b"ToruCa\r\nVersion: 2.0\r\nType: CARD\r\n\r\n"
            + fields + CRLF * 2 + mime)


def build_details():
    baseline = build_baseline()
    prefix, body_and_tail = baseline.split(BODY_HEADER, 1)
    _, suffix = body_and_tail.split(CRLF * 2, 1)
    snip = SNIP_PATH.read_bytes()
    card = make_card(snip)
    prefix = prefix.replace(b"X-DOCOMO-TYPE:SNIP\r\n", b"X-DOCOMO-TYPE:CARD\r\n")
    prefix = prefix.replace(b"X-DOCOMO-TRCV:1.0\r\n", b"X-DOCOMO-TRCV:2.0\r\n")
    prefix = prefix.replace(b"X-DOCOMO-FILESIZE:151byte\r\n",
                            f"X-DOCOMO-FILESIZE:{len(card)}byte\r\n".encode("ascii"))
    encoded = base64.b64encode(card)
    first_chunk_size = 76 - len(BODY_HEADER)
    chunks = [encoded[:first_chunk_size]]
    for start in range(first_chunk_size, len(encoded), 76):
        chunks.append(encoded[start:start + 76])
    outer = prefix + BODY_HEADER + CRLF.join(chunks) + CRLF * 2 + suffix
    validate(outer, card, snip)
    return outer


def validate(outer, card, snip):
    assert all(b"\n" not in data.replace(CRLF, b"") and
               b"\r" not in data.replace(CRLF, b"") for data in (outer, card))
    prefix, rest = outer.split(BODY_HEADER, 1)
    body, suffix = rest.split(CRLF * 2, 1)
    assert prefix.startswith(b"BEGIN:VNOTE\r\nVERSION:1.1\r\n")
    assert prefix.endswith(f"X-DOCOMO-FILESIZE:{len(card)}byte\r\n".encode("ascii"))
    assert suffix.endswith(b"END:VNOTE\r\n")
    assert max(map(len, outer.split(CRLF))) == 76
    assert b64decode_body(body) == card
    header, fields, mime = card.split(CRLF * 2, 2)
    assert header == b"ToruCa\r\nVersion: 2.0\r\nType: CARD"
    assert fields == snip.split(CRLF * 2)[1]
    assert mime.endswith(b"--" + BOUNDARY + b"--\r\n")
    message = BytesParser(policy=policy.default).parsebytes(mime)
    part, = message.iter_parts()
    assert not message.defects and not part.defects
    assert message["MIME-Version"] == "1.0"
    assert message.get_content_type() == "multipart/related"
    assert part.get_content_type() == "text/html"
    assert part.get_content_charset() == "shift_jis"
    assert part["Content-Transfer-Encoding"] == "8bit"
    assert part.get_payload(decode=True) == HTML
    assert part.get_content() == f"<html><body><p>{MESSAGE}</p></body></html>"


def b64decode_body(body):
    return base64.b64decode(body.replace(CRLF, b""), validate=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New local file")
    args = parser.parse_args()
    record = build_details()
    with args.output.open("xb") as output:
        output.write(record)
    print(f"{args.output} ({len(record)} bytes)")


if __name__ == "__main__":
    main()
