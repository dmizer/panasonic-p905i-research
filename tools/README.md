# Public offline analysis utility

`native_adf_layout.py` implements the observed P905i native ADF wrapper
prefix fields for offline inspection and test fixtures. It does not write to
a handset or microSD card, create JavaSys entries, supply trust/binding data,
or establish that a generated package is eligible to run.

Inspect a locally acquired wrapper:

```sh
python3 native_adf_layout.py inspect path/to/adf-slot
```

Construct a disposable wrapper from a locally authored JAM descriptor:

```sh
python3 native_adf_layout.py build app.jam fixture.adf \
  --aptype 1 --adf-url https://example.invalid/app.jam \
  --loc-url https://example.invalid/app.jar
```

The URL values and APTYPE are explicit inputs. The utility writes only the
documented buffers, the embedded-JAM length, and the two values observed in
the factory-derived positive control; unresolved bytes remain zero. This
does not reproduce every installed ADF variant or validate JAM authorization.
The MIT test suite exercises synthetic round-trip and bounds behavior:

```sh
python3 -m unittest -v test_native_adf_layout.py
```
