# Pre-cuenta print disclaimer (Documento no valido como factura)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/475
- **475**

## Problem / goal
When printing a pre-cuenta / guest bill (non-fiscal path), show a clear disclaimer that the document is not a valid invoice (Spanish: "Documento no valido como factura"), with i18n equivalents. Keep fiscal Factura / VeriFactu print distinct. Prefer a Settings toggle if markets must hide it (default on for Country ISO `ES`, or always on for pre-cuenta).

## High-level instructions for coder
- Locate pre-cuenta / guest-bill browser print and ESC/POS receipt templates; add disclaimer only on the non-fiscal path.
- Add i18n keys (`en` source + all locale files); Spanish uses the legal phrasing from the issue.
- Do not mix this copy with fiscal verification text (VeriFactu / Factura).
- Prefer a Settings toggle if behaviour can vary by market; default sensible for ES.
- Note behaviour under printing / orders docs (`docs/0070-hardware-printing.md`; keep Factura docs separate: `docs/0017`, `docs/0018`).
- Add a light smoke or unit check that the print template includes the disclaimer string.
- Work on **`development`**.
