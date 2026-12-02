# P905i TRC008 IJAM control without an HTTP fallback

The [1,081-byte specimen](PRIVATE/DOCOMO/TORUCA/TRC008/TORUC001.TRC) is derived byte-for-byte from TRC007 by deleting only ` href="http://toruca-test.invalid/local-fallback.html"` from the decoded CARD. The IJAM anchor is now `<A ijam="#local-adf">IJAM FILE</A>`. Its OBJECT still targets `file:///P905ADF/LOCAL.JAM`. The ordinary anchor, MIME framing, and vNote fields are preserved, with the required update to the declared body length and folded Base64. The ADF and JAR are the existing `P905ADF` files. [Generator](build.py) · Checksum (referenced artifact excluded from this release) · [TRC007 baseline and result](../local-adf-test/README.md#handset-result)

The DoJa guide §16.1 calls for pairing `href` with `ijam`. If the link becomes unselectable, removing the attribute affected selectability in this specimen. That would leave the cause of TRC007's UIM error unresolved. If the same UIM error recurs, the explicit HTTP fallback is unnecessary to produce it. Local URL resolution, file access and installer invocation would still be unverified. [DoJa 5.x guide, p. 219](https://www.docomo.ne.jp/english/binary/pdf/service/developer/make/content/iappli/technical_data/doja/jguidefordoja5_x_en_080527.pdf)

## Handset test

Copy only the new `PRIVATE/DOCOMO/TORUCA/TRC008/TORUC001.TRC` to the same card. Open `おサイフケータイ → トルカ → microSD → TRC008 → data1` and select **IJAM FILE** if available. Record selectability, the exact prompt or error, and any displayed URL. Confirm a connection only if it shows the expected `file:` target. Stop at any download or installation confirmation.

## Handset result

The operator reported that both **IJAM FILE** and **NORMAL FILE** were unselectable. In TRC007, **IJAM FILE** was actionable and produced a UIM error, while **NORMAL FILE** was already unselectable. Removing the HTTP `href` removed selectability for this IJAM specimen. The test stopped at link selection, leaving TRC007's selected destination and the cause of its UIM error unresolved. Local file access and installer invocation remain unverified.
