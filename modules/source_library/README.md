# Source library (`source_library`)

The documents rows are read from: patents, papers, reports, with number, link, legal status, licence and fingerprint, and what each is used for. The files themselves live in the file store, never in the repository (src-lib-1)

**Kind:** polari-app · **agent tier:** member · **requires:** nothing

## Objects

`SourceDocument`, `SourceDocumentUse`

## Layout (the Standardized Polari App — see modules/README.md for what each entry means)

- **objects** — `objects/document/SourceDocument.py`, `objects/document/SourceDocumentUse.py`, `objects/document/_shared.py`
- **basis** — `source_library_basis.py`
- **seed** — `source_library_seed.py`
- **custom** — `custom/library_checks.py`
- **selftests** — `source_library_selftest.py`

`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.

## Selftest

```
pol modules selftest source_library        # in the running backend
PYTHONPATH=.:modules python3 -m source_library.source_library_selftest   # on the host, from polari-framework/
```

Conformance: `pol modules conform source_library`

<!-- generated from polari-app.json by `pol modules manifests readme`; edit freely — the generator never overwrites a README without this marker -->
