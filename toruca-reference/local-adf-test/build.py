"""Reproduce the TRC007 file-URL control and its two card payload files."""

import base64
import sys
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin
from zipfile import ZipFile

REFERENCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REFERENCE))
from make_wrapped_ijam_test import BASELINE, BASELINE_HASH
from make_wrapped_details import BODY_HEADER, CRLF, HTML, b64decode_body

LOCAL = "file:///P905ADF/LOCAL.JAM"
FALLBACK = "http://toruca-test.invalid/local-fallback.html"
JAR_NAME = "HELLO.JAR"
ARCHIVE = Path("<locally held DoJa reference; not redistributed>/samples/Mynavi_DoJa51_book_samples.zip")
ARCHIVE_HASH = "fbb93bad52c83abf105712713082618ca83d5ad3fd052ac6efcd9e52c9f859e4"
SAMPLE = "doja/3/HelloWorld/bin/"
CARD_PATH = Path("PRIVATE/DOCOMO/TORUCA/TRC007/TORUC001.TRC")


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def build_card():
    baseline = BASELINE.read_bytes()
    if sha256(baseline).hexdigest() != BASELINE_HASH:
        raise ValueError("TRC004 baseline hash mismatch")
    prefix, rest = baseline.split(BODY_HEADER, 1)
    encoded, suffix = rest.split(CRLF * 2, 1)
    original = b64decode_body(encoded)
    links = CRLF.join(line.encode("ascii") for line in (
        "",
        f'<OBJECT declare id="local-adf" data="{LOCAL}" type="application/x-jam"></OBJECT>',
        f'<p><A ijam="#local-adf" href="{FALLBACK}">IJAM FILE</A></p>',
        f'<p><A href="{LOCAL}">NORMAL FILE</A></p>',
        "",
    ))
    assert original.count(HTML) == 1
    inner_html = HTML.replace(b"</body>", links + b"</body>", 1)
    card = original.replace(HTML, inner_html, 1)
    old_size = f"X-DOCOMO-FILESIZE:{len(original)}byte".encode("ascii") + CRLF
    assert prefix.endswith(old_size)
    new_size = f"X-DOCOMO-FILESIZE:{len(card)}byte".encode("ascii") + CRLF
    encoded = base64.b64encode(card)
    first_width = 76 - len(BODY_HEADER)
    lines = [encoded[:first_width]]
    lines.extend(encoded[i:i + 76] for i in range(first_width, len(encoded), 76))
    outer = prefix.removesuffix(old_size) + new_size + BODY_HEADER + CRLF.join(lines) + CRLF * 2 + suffix

    for wire in (card, outer):
        assert wire.count(b"\r") == wire.count(b"\n") == wire.count(CRLF)
    assert max(map(len, outer.split(CRLF))) == 76
    assert b64decode_body(outer.split(BODY_HEADER, 1)[1].split(CRLF * 2, 1)[0]) == card
    assert card.replace(links, b"", 1) == original
    mime = BytesParser(policy=policy.default).parsebytes(card.split(CRLF * 2, 2)[2])
    html_part, = mime.iter_parts()
    assert not mime.defects and not html_part.defects
    assert mime.get_content_type() == "multipart/related"
    assert html_part.get_content_type() == "text/html"
    assert html_part.get_content_charset() == "shift_jis"
    assert html_part["Content-Transfer-Encoding"] == "8bit"
    assert html_part.get_payload(decode=True) == inner_html
    parsed = LinkParser()
    parsed.feed(inner_html.decode("shift_jis"))
    assert [tag for tag, attrs in parsed.tags] == ["html", "body", "p", "object", "p", "a", "p", "a"]
    assert [attrs for tag, attrs in parsed.tags if tag in {"object", "a"}] == [
        {"declare": None, "id": "local-adf", "data": LOCAL, "type": "application/x-jam"},
        {"ijam": "#local-adf", "href": FALLBACK},
        {"href": LOCAL},
    ]
    return outer


def build_payload():
    sample_bytes = ARCHIVE.read_bytes()
    if sha256(sample_bytes).hexdigest() != ARCHIVE_HASH:
        raise ValueError("Preserved book sample archive hash mismatch")
    with ZipFile(BytesIO(sample_bytes)) as archive:
        jar = archive.read(SAMPLE + "HelloWorld.jar")
        jam = archive.read(SAMPLE + "HelloWorld.jam").replace(
            b"AppName = HelloWorld", b"AppName = Local ADF Test", 1
        ).replace(b"PackageURL = HelloWorld.jar", b"PackageURL = " + JAR_NAME.encode("ascii"), 1)
    lines = jam.decode("shift_jis").splitlines()
    keys = dict(line.split(" = ", 1) for line in lines)
    assert len(lines) == len(keys) == jam.count(CRLF)
    assert set(keys) == {"LastModified", "AppClass", "AppName", "PackageURL", "AppSize"}
    assert keys["AppName"] == "Local ADF Test" and len(keys["AppName"].encode("shift_jis")) <= 16
    assert int(keys["AppSize"]) == len(jar) == 726
    assert urljoin(LOCAL, keys["PackageURL"]) == f"file:///P905ADF/{JAR_NAME}"
    with ZipFile(BytesIO(jar)) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {f'{keys["AppClass"]}.class', "HelloCanvas.class"}
        assert all(archive.read(name).startswith(bytes.fromhex("cafebabe0000002e"))
                   for name in archive.namelist())
    return jam, jar


def main():
    destination = Path(sys.argv[1])
    card = build_card()
    jam, jar = build_payload()
    for path, data in ((CARD_PATH, card), (Path("P905ADF/LOCAL.JAM"), jam),
                       (Path("P905ADF") / JAR_NAME, jar)):
        path = destination / path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(data)


if __name__ == "__main__":
    main()
