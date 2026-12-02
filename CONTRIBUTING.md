# Contributing

Thanks for helping improve the P905i research record. Keep every contribution reproducible, scoped, and explicit about what the evidence proves.

## Evidence and reporting

- Label results as **binary observation**, **static analysis**, **host emulation**, **synthetic fixture**, **owner-supplied physical observation**, or **hypothesis**. Do not merge these categories.
- State the input artifact, source offsets/runtime addresses where applicable, commands/tool versions, output, checksums, confidence, and unresolved assumptions.
- Preserve negative findings, fail-stop behavior, authorization requirements, and incomplete data. Do not claim that a parser accepts a package as proof that the handset can install it.
- Cite the exact research report or public primary reference that supports a new claim. Keep historical reports append-only in spirit; correct factual errors with a dated note rather than silently rewriting the evidence history.

## Code and tests

- Prefer small, independently authored changes and reproducible fixtures. Keep the strict `p905i` reference machine separate from experimental/synthetic machines.
- Add regression coverage for changes and document hardware semantics separately from fixture behavior.
- Do not introduce guessed register values to push stock firmware past a failure. Preserve fail-stop diagnostics for unsupported accesses.
- Do not run tests against a handset, real flash, private firmware image, or privileged USB interface unless the test is explicitly documented, authorized, and non-destructive. Never implement authorization bypass or disable integrity checks.
- For local QEMU tests, use a clean QEMU 10.0.13 source tree and disposable build/guest state as described in README.md.

## Data and licensing

Do **not** submit original firmware captures, extracted proprietary binaries, user/card contents, credentials, personal images, packet captures, SDK archives, installer payloads, or access-control bypass material. The intended publication exclusions are enumerated in `licensing/EXCLUSIONS.md`.

Retain upstream copyright and SPDX notices. Do not copy third-party code unless its license permits inclusion and the required notice/source obligations can be met. New QEMU machine/device code uses GPL-2.0-only; standalone authored tools/tests use MIT; research text and authored/generated demonstration material use CC-BY-4.0. Flag any uncertain provenance or licensing for review rather than assuming it is covered by one of these licenses.

Before opening a pull request, run the applicable regression suite, check the publication manifest and SHA list, and scan the diff for private paths or data. Include a concise summary, exact verification commands, and known limits.
