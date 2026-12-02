"""Build a ToruCa Details link test from the P905i-confirmed Details file."""

import argparse
import base64
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path

from make_wrapped_details import BODY_HEADER, CRLF, HTML, b64decode_body, build_details


REFERENCE = Path(__file__).resolve().parent
BASELINE = REFERENCE / "details-render-test/PRIVATE/DOCOMO/TORUCA/TRC004/TORUC001.TRC"
BASELINE_HASH = "5ec53f16124d30fa3e13678c9899b186dcc2ebc11b39d1ba9497299e046ac804"
ADF = b"http://toruca-test.invalid/p905i-ijam-test.jam"
FALLBACK = b"http://toruca-test.invalid/fallback.html"
LINK = (b'<OBJECT declare id="p905i-ijam" data="' + ADF
        + b'" type="application/x-jam"></OBJECT>\r\n'
        + b'<p><A ijam="#p905i-ijam" href="' + FALLBACK
        + b'">TEST IJAM LINK</A></p>\r\n')


def build_ijam_test():
    baseline = BASELINE.read_bytes()
    if sha256(baseline).hexdigest() != BASELINE_HASH or baseline != build_details():
        raise ValueError("The preserved Details baseline failed verification")

    prefix, rest = baseline.split(BODY_HEADER, 1)
    encoded, suffix = rest.split(CRLF * 2, 1)
    source_card = b64decode_body(encoded)
    card = source_card.replace(HTML, HTML.replace(b"</body>", CRLF + LINK + b"</body>"), 1)
    if card == source_card or card.replace(CRLF + LINK, b"", 1) != source_card:
        raise ValueError("The link must be the only change to the decoded baseline")

    old_size = f"X-DOCOMO-FILESIZE:{len(source_card)}byte\r\n".encode("ascii")
    if not prefix.endswith(old_size):
        raise ValueError("Details size property does not match the baseline body")
    new_size = f"X-DOCOMO-FILESIZE:{len(card)}byte\r\n".encode("ascii")
    prefix = prefix.removesuffix(old_size) + new_size
    encoded = base64.b64encode(card)
    first_chunk = 76 - len(BODY_HEADER)
    chunks = [encoded[:first_chunk]]
    for offset in range(first_chunk, len(encoded), 76):
        chunks.append(encoded[offset:offset + 76])
    outer = prefix + BODY_HEADER + CRLF.join(chunks) + CRLF * 2 + suffix

    assert all(data.count(b"\r") == data.count(b"\n") == data.count(CRLF)
               for data in (outer, card))
    assert max(map(len, outer.split(CRLF))) == 76
    serialized_body = outer.split(BODY_HEADER, 1)[1].split(CRLF * 2, 1)[0]
    assert b64decode_body(serialized_body) == card
    mime = BytesParser(policy=policy.default).parsebytes(card.split(CRLF * 2, 2)[2])
    part, = mime.iter_parts()
    assert not mime.defects and not part.defects
    assert mime.get_content_type() == "multipart/related"
    assert part.get_content_type() == "text/html"
    assert part.get_content_charset() == "shift_jis"
    assert part["Content-Transfer-Encoding"] == "8bit"
    assert part.get_payload(decode=True) == HTML.replace(b"</body>", CRLF + LINK + b"</body>")
    return outer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New local file")
    args = parser.parse_args()
    record = build_ijam_test()
    with args.output.open("xb") as output:
        output.write(record)
    print(f"{sha256(record).hexdigest()}  {args.output} ({len(record)} bytes)")


if __name__ == "__main__":
    main()
