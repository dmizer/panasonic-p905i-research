# P905i TRC006 link destination control

The [specimen](PRIVATE/DOCOMO/TORUCA/TRC006/TORUC001.TRC) is 1,209 bytes. Its SHA-256 is `31e86a16f8bbffa9b15fbbeb88f71b9351804953df26b086be080e33296afca1`. The decoded CARD is 725 bytes. The wrapper, ToruCa fields, MIME structure, and original visible text match the working `TRC004` construction. The decoded CARD differs only by two anchors and one `OBJECT` declaration added to the Shift-JIS HTML. The vNote length and folded Base64 were recalculated. Offline validation decoded the result, verified CRLF and MIME framing, and inspected the tags and attributes. The only URL references added to the HTML are the three test targets. Manifest (referenced artifact excluded from this release) · [TRC005 construction and prior result](../ijam-link-test/README.md)

## Copy on Ekibox

The command checks the named card mount and verifies that `TRC004` on it matches the rendering baseline. It creates `TRC006` exclusively and stops if that directory or the destination file already exists. The final `cmp` checks the copied bytes.

```bash
card=<local mountpoint>/[redacted media identifier]
ref=<project-root>/toruca-reference
tree=PRIVATE/DOCOMO/TORUCA
src="$ref/ijam-control-test/$tree/TRC006/TORUC001.TRC"
dest="$card/$tree/TRC006"
mountpoint -- "$card" &&
  cmp -- "$ref/details-render-test/$tree/TRC004/TORUC001.TRC" "$card/$tree/TRC004/TORUC001.TRC" &&
  mkdir -- "$dest" &&
  (set -o noclobber; cat -- "$src" > "$dest/TORUC001.TRC") &&
  cmp -- "$src" "$dest/TORUC001.TRC" &&
  sha256sum -- "$dest/TORUC001.TRC"
```

## Handset observation

1. Eject the volume after copying. Open `おサイフケータイ → トルカ → microSD → TRC006`, then open the single `data1` item.
2. Highlight **IJAM TEST** and press the center key. Photograph or transcribe the visible URL in `接続しますか？`, including any truncation, then select **NO**.
3. Repeat for **NORMAL LINK** and select **NO**. If a link is unselectable or produces a different screen, record what appears.

| Link | Visible URL suffix or path prefix | Interpretation |
|---|---|---|
| IJAM TEST | `adf-target.jam` | Supports selection of `OBJECT data` via `ijam`. |
| IJAM TEST | `fallback-target.html` | Supports ordinary `href` fallback navigation. |
| NORMAL LINK | `normal-target.html` | Ordinary-navigation comparison. |

The three paths begin differently to remain distinguishable if the confirmation truncates the URL. The prompts can establish destination selection. Java Application Manager invocation and package retrieval remain untested.

## Handset result

On 2026-11-22 both links in `TRC006` opened an `ｉモード` confirmation with `接続しますか？` and `YES` / `NO` buttons. The URL field clipped the end of both addresses.

| Link | Visible URL prefix, with line wrap removed | Configured target identified by that prefix | Photo |
|---|---|---|---|
| IJAM TEST | `http://toruca-test.invalid/adf-target.` | `OBJECT data` at `http://toruca-test.invalid/adf-target.jam` | <photo timestamp omitted>.jpg (referenced artifact excluded from this release) |
| NORMAL LINK | `http://toruca-test.invalid/normal-targ` | Anchor `href` at `http://toruca-test.invalid/normal-target.html` | <photo timestamp omitted>.jpg (referenced artifact excluded from this release) |

The IJAM prompt selected the configured ADF destination. Its distinct fallback `href` points to `/fallback-target.html`, which did not appear. The ordinary anchor produced the same dialog with its own destination. The photos capture confirmation states only. They leave DNS resolution, ADF or JAR retrieval, and Java Application Manager invocation unverified. Specimen and photo checksums (referenced artifact excluded from this release)
