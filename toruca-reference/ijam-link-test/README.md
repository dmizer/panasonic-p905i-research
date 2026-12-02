# P905i ToruCa `ijam` link test

## Handset result

On 2026-11-22, selecting **TEST IJAM LINK** in `TRC005` brought up an `ｉモード` dialog asking `接続しますか？` (“Connect?”), with `YES` and `NO`. The URL field shows `http://toruca-test.invalid/p905i-ijam-` before the display cuts it off. That prefix uniquely matches `OBJECT data` in the specimen. The other two URLs use `/fallback.html` and `/toruca_detail.trc`. The evidence confirms that selection resolved `ijam` to the ADF destination and reached i-mode connection confirmation. The operator canceled the first attempt. Connection confirmation photo (referenced artifact excluded from this release)

On the follow-up attempt, selecting `YES` produced `FOMAカード(UIM)異常` (“FOMA card (UIM) error”) with the message `FOMAカード(UIM)を挿入してください` (“Please insert a FOMA card (UIM)”) and an `OK` button. The UIM check is the observed blocker after confirmation in this handset's current state. The test did not establish which UIM would satisfy the check, whether network traffic occurred, whether the ADF was retrieved, or whether the Java Application Manager was invoked. UIM error photo (referenced artifact excluded from this release)

## Specimen

The [test specimen](PRIVATE/DOCOMO/TORUCA/TRC005/TORUC001.TRC) is 1,101 bytes. Its SHA-256 is `969c0d05ec24d7fa9d4b7082d8e6fd4ac454e3fe5bacfe8105e344d8b752d3c4`. The decoded CARD is 648 bytes. The [generator](../make_wrapped_ijam_test.py) checks the 801-byte Details baseline against its hash and generator, inserts only the link markup into the decoded HTML, and recalculates the vNote size and folded Base64. Offline checks verified byte equality outside that insertion, the matching link ID, one Shift-JIS MIME part, both URL strings, and the absence of scripts and images. Manifest (referenced artifact excluded from this release) · [Working Details baseline](../details-render-test/README.md#handset-result)

The `OBJECT` uses `declare`, `id="p905i-ijam"`, `type="application/x-jam"`, and the absolute ADF URL `http://toruca-test.invalid/p905i-ijam-test.jam`. The visible anchor **TEST IJAM LINK** uses `ijam="#p905i-ijam"` and the required companion `href` with the distinct URL `http://toruca-test.invalid/fallback.html`. Both URLs use the reserved `.invalid` domain. No ADF or JAR is supplied. DoJa 5.x Japanese functional guide, §16.1, pp. 220–221 (referenced artifact excluded from this release)

## Copy on Ekibox

Use the current card, and set `card` below to its actual mounted path. The commands verify the existing `TRC004` baseline and create only the new `TRC005/TORUC001.TRC`. If `TRC005` already exists, leave it untouched and use another unused `TRCnnn` folder in the `dest` assignment.

```bash
card='<local mountpoint>/REPLACE_WITH_CURRENT_CARD_MOUNT'
ref='<project-root>/toruca-reference'
toruca='PRIVATE/DOCOMO/TORUCA'
src="$ref/ijam-link-test/$toruca/TRC005/TORUC001.TRC"
dest="$card/$toruca/TRC005"
mountpoint -q -- "$card" &&
  cmp -- "$ref/details-render-test/$toruca/TRC004/TORUC001.TRC" "$card/$toruca/TRC004/TORUC001.TRC" &&
  mkdir -- "$dest" &&
  (set -o noclobber; cat -- "$src" > "$dest/TORUC001.TRC") &&
  cmp -- "$src" "$dest/TORUC001.TRC" &&
  sha256sum -- "$dest/TORUC001.TRC"
```

## Handset observation

1. Eject the volume on Ekibox after a successful copy. Enter `おサイフケータイ → トルカ → microSD → TRC005` (or the folder chosen above), then open the single `data1` item.
2. Check for **DETAILS BODY OK - 表示確認** and **TEST IJAM LINK**. Record whether the link text can receive focus. If selectable, highlight it and press the center select key once.
3. Record the first screen or error exactly, including the Japanese wording, heading, buttons, and any visible URL. A photo of that screen is sufficient. Stop at the first prompt or result. If asked to connect or download, record it and cancel.

| Observation | Interpretation |
|---|---|
| Link text appears or receives focus | Shows rendering or ordinary anchor recognition. |
| An iAppli-specific dialog or error explicitly identifies an iAppli download | Evidence of installer dispatch. |
| The visible destination is `fallback.html` | Evidence of ordinary link handling on that attempt. |
| The visible destination is `p905i-ijam-test.jam` | Evidence that the ADF URL was selected. Actual retrieval would require a trace or a response identifying that request. |
| Generic connection prompt or error without a URL or application context | The handler and ADF retrieval remain unresolved. |
