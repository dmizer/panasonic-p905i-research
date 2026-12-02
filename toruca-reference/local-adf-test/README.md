# P905i TRC007 local ADF URL test

Both **IJAM FILE** and **NORMAL FILE** point to `file:///P905ADF/LOCAL.JAM`. The first passes the URL through `OBJECT data` with `type="application/x-jam"` and `A ijam="#local-adf"`. Its fallback points to `http://toruca-test.invalid/local-fallback.html`. The second uses an ordinary anchor. The test holds the destination constant while varying how it is selected.

## Evidence and path choice

- The P905i manual describes URL entry and HTTP/HTTPS presentation on pp. 156–157, and gives the physical ToruCa microSD filename hierarchy on pp. 300–301. Neither passage gives a file-URL resolver for i-mode, ToruCa Details or JAM. DoJa 5.x §16.1 (Japanese p. 221) calls for an absolute ADF URL in ToruCa Details. The handset download sequence in English §1.4.1 (pp. 16–17) describes ADF retrieval and a subsequent HTTP JAR download. An absolute URL requirement does not specify which schemes a handset accepts. [P905i browser manual](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_09.pdf) · [P905i card layout](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_16.pdf) · [DoJa English guide](https://www.docomo.ne.jp/english/binary/pdf/service/developer/make/content/iappli/technical_data/doja/jguidefordoja5_x_en_080527.pdf) · Preserved Japanese guide (referenced artifact excluded from this release)
- SDK v3.13 §§8.5 and 4.3.2 separate `file:c:/iDKDoJa5.1/apps/CarRace/bin/CarRace.jam` in the PC ADF checker from web-server deployment to the handset. The SDK also uses `file:C:/iDKDoJa5.1/lib/sample.html` in its desktop browser. English DoJa §15.6 explains that the emulator opens the project's JAR on the development PC and ignores the ADF's `PackageURL` for that execution path. Preserved SDK user guide (referenced artifact excluded from this release)
- The preserved desktop viewer's `ToruCaViewerWindow.getAdfUrl` extracts `OBJECT data` at bytecode offsets 118–259. Its hyperlink listener supplies desktop project ADF and JAR paths at offsets 347 and 350, then invokes the emulator at offset 385. The native SDK parser's HTTP(S) scheme check at `0x494e03–0x494e3b` applies to the outer ToruCa card's Details URL. The datalink and driver traces cover the PC viewer, synchronization and USB transport. No preserved handset resolver establishes `file:` or another local ADF scheme. [SDK code trace](../../TORUCA_DETAILS_RESEARCH.md) · [Handoff trace](../../BROWSER_INSTALL_HANDOFF.md)

The choice of `file:///P905ADF/LOCAL.JAM` is **speculative**. It tests an empty-authority absolute file URL with a path matching a short, disposable directory at the physical card root. Whether the handset accepts the scheme, and whether URL root would mean the card root, are separate unknowns. The ToruCa specimen uses the documented `TRC007` layout. The payload directory is outside the ToruCa tree and outside application management directories.

## Specimen and payload

| Card-relative path | Bytes | SHA-256 |
|---|---:|---|
| `PRIVATE/DOCOMO/TORUCA/TRC007/TORUC001.TRC` | 1155 | `be9703ef5d92feafa25f5b113dc58bb623d82678a86ce70b88ccf7404acf94e6` |
| `P905ADF/LOCAL.JAM` | 130 | `2abe4ddb286291c13aa64f7c2bd8b940a99727403616c6768542b07d279f11d8` |
| `P905ADF/HELLO.JAR` | 726 | `f8f7521270d633709dd99c6a0dcfc4046156712ee8b89baa5561500b218ecff0` |

The decoded CARD differs from TRC004 by the two links and their OBJECT declaration. The generator checks the TRC004 hash, CRLF, folded Base64 round trip, declared decoded size, MIME structure, exact Shift-JIS HTML payload and parsed link attributes. The Details body has no scripts, images or automatically loaded external resources.

The JAR is the byte-identical `doja/3/HelloWorld/bin/HelloWorld.jar` from the preserved Mynavi DoJa 5.1 textbook sample archive. Its two classes display “Hello, World!” on a canvas. The companion ADF uses the sample's five required fields, a distinct application name `Local ADF Test` and relative `PackageURL = HELLO.JAR`. Offline checks cover the source archive hash, Shift-JIS-compatible ADF fields, relative URL resolution on the host, declared versus actual JAR length, ZIP CRCs and class headers. The package has not been executed or tested on the handset. [Publisher sample archive](https://book.mynavi.jp/files/user/support/pc/star/doja.zip) · Manifest (referenced artifact excluded from this release) · [Generator](build.py)

## Copy on Ekibox

The command checks the last reported card UUID and verifies its TRC004 baseline. It stops if either proposed directory is occupied and creates the payload first.

```bash
(
  set -euC
  card=<local mountpoint>/[redacted media identifier]
  ref=<project-root>/toruca-reference
  src="$ref/local-adf-test"
  tree=PRIVATE/DOCOMO/TORUCA
  trc="$tree/TRC007/TORUC001.TRC"

  if [ "$(findmnt -n -M "$card" -o UUID)" != [redacted media identifier] ]; then
    echo "Expected card [redacted media identifier] is not mounted at $card" >&2
    exit 1
  fi
  (cd "$src" && sha256sum -c SHA256SUMS)
  cmp -- "$ref/details-render-test/$tree/TRC004/TORUC001.TRC" "$card/$tree/TRC004/TORUC001.TRC"
  for dir in P905ADF "$tree/TRC007"; do
    if [ -e "$card/$dir" ] || [ -L "$card/$dir" ]; then
      echo "Destination already exists: $card/$dir" >&2
      exit 1
    fi
  done
  mkdir -- "$card/P905ADF"
  for file in P905ADF/LOCAL.JAM P905ADF/HELLO.JAR; do
    cat -- "$src/$file" > "$card/$file"
  done
  mkdir -- "$card/$tree/TRC007"
  cat -- "$src/$trc" > "$card/$trc"
  (cd "$card" && sha256sum -c "$src/SHA256SUMS")
)
```

## Handset test

1. Eject the card volume on Ekibox and return to handset viewing. Open `おサイフケータイ → トルカ → microSD → TRC007`, then open the single `data1` item.
2. Select **NORMAL FILE** first, then **IJAM FILE**. For each, record whether it is selectable, the exact prompt title and text, and the visible URL including clipping. If a connection prompt shows the expected `file:` URL, press **YES** once and record the next screen or error verbatim. If the prompt shows the HTTP fallback or any unexpected destination, select **NO**.
3. If a download or installation confirmation appears, stop there and report the screen, including any displayed app name and size. Do not accept it or launch the app.

| Observation | What it establishes |
|---|---|
| `file:` in the prompt | The selected route carried the local URL through confirmation. |
| `local-fallback.html` in the IJAM prompt | The ordinary HTTP fallback was selected. |
| Explicit unsupported-scheme error | Scheme rejection on the tested route. A generic invalid-URL message can also reflect path syntax or normalization. |
| File-not-found style error | A possible lookup failure. The files are in the tested physical location, and the handset's URL namespace and path mapping remain unknown. |
| `FOMAカード(UIM)を挿入してください` | The observed route reaches a UIM check. It leaves local scheme and path support unresolved. |
| Confirmation naming `Local ADF Test` | Evidence that descriptor data reached the handset download flow. JAR retrieval and installation would require separate evidence. |

A generic connection or data error leaves the scheme, path, access and handler questions open.

## Handset result

- **NORMAL FILE** was unselectable. The earlier TRC006 ordinary HTTP anchor opened a connection prompt. The TRC007 ordinary `file:` observation ends at link selection.
- **IJAM FILE** produced a “FOMA card (UIM) error,” as reported by the operator. The preceding prompt and displayed URL, if any, were not reported. The observed IJAM action reached a UIM gate. It remains unclear whether that action retained the `file:` target or selected the HTTP fallback, and whether the handset evaluated the local scheme or path before the error. ADF or JAR retrieval and Java Application Manager invocation remain unverified.
