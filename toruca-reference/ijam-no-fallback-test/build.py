"""Remove only the IJAM anchor's HTTP fallback from the TRC007 CARD."""

import base64
import sys
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "local-adf-test/PRIVATE/DOCOMO/TORUCA/TRC007/TORUC001.TRC"
SOURCE_HASH = "be9703ef5d92feafa25f5b113dc58bb623d82678a86ce70b88ccf7404acf94e6"
CRLF = b"\r\n"
BODY_HEADER = b"X-DOCOMO-BODY;ENCODING=BASE64:"
FALLBACK = b' href="http://toruca-test.invalid/local-fallback.html"'
ANCHOR = b'<A ijam="#local-adf"'


def unpack(record):
    prefix, rest = record.split(BODY_HEADER, 1)
    encoded, suffix = rest.split(CRLF * 2, 1)
    return prefix, base64.b64decode(encoded.replace(CRLF, b""), validate=True), suffix


def size_field(card):
    return f"X-DOCOMO-FILESIZE:{len(card)}byte".encode("ascii") + CRLF


def build(source):
    if sha256(source).hexdigest() != SOURCE_HASH:
        raise ValueError("TRC007 checksum mismatch")
    prefix, original, suffix = unpack(source)
    assert original.count(ANCHOR + FALLBACK + b">") == 1
    assert original.count(FALLBACK) == 1
    card = original.replace(ANCHOR + FALLBACK + b">", ANCHOR + b">", 1)
    assert card.replace(ANCHOR + b">", ANCHOR + FALLBACK + b">", 1) == original
    assert prefix.endswith(size_field(original))
    new_prefix = prefix.removesuffix(size_field(original)) + size_field(card)
    encoded = base64.b64encode(card)
    width = 76 - len(BODY_HEADER)
    lines = [encoded[:width]]
    lines.extend(encoded[i:i + 76] for i in range(width, len(encoded), 76))
    record = new_prefix + BODY_HEADER + CRLF.join(lines) + CRLF * 2 + suffix
    assert unpack(record) == (new_prefix, card, suffix)
    assert max(map(len, record.split(CRLF))) == 76
    assert all(wire.count(b"\r") == wire.count(b"\n") == wire.count(CRLF)
               for wire in (card, record))
    mime = BytesParser(policy=policy.default).parsebytes(card.split(CRLF * 2, 2)[2])
    part, = mime.iter_parts()
    assert not mime.defects and not part.defects
    assert part.get_content_charset() == "shift_jis"
    assert '<A ijam="#local-adf">IJAM FILE</A>' in part.get_content()
    return record


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as output:
        output.write(build(SOURCE.read_bytes()))
