# Thermal receipt layout research (2026-05-01)

How other POS / print stacks get “nice” thermal receipts, and what that means for Satisfecho.

## Short answer

Yes. Modern 58/80 mm thermal printers can look much better than plain monospace ASCII.

They are still **monochrome, fixed-dot** devices (commonly **384** or **576** dots wide). “Nice” means logos, QR/barcodes, larger titles, and aligned columns - not color HTML or A4 CSS.

## Two industry approaches

| Approach | How it works | Who uses / ships it | Pros | Cons |
|----------|--------------|---------------------|------|------|
| **A. Structured ESC/POS** | Send text + style commands (bold, size, align, columns) plus native barcode/QR; optional NV logo in printer flash | Epson ePOS SDK; CatzPrint command JSON; many kitchen tickets | Fast; small payload; sharp text | Layout is command-driven; no free CSS |
| **B. Raster / image receipt** | Render layout (HTML/canvas/PDF) → 1-bit bitmap (threshold or dither) → `GS v 0` / `GS ( L` graphics | Clover custom receipts (Base64 PNG); ReceiptPrinterEncoder; Thermalink; Printzen HTML→canvas; many modern “pretty” tickets | Preview ≈ print; fonts/logo/tables match design | Heavier bytes; slower; small text can blur if dithered poorly |

Sources (checked 2026-05-01):

- Clover: print Base64 PNG; max ~576 px wide; black/white; no alpha - [Print a receipt](https://docs.clover.com/dev/docs/printing-a-receipt), [custom receipts](https://docs.clover.com/dev/docs/creating-custom-receipts)
- Epson ePOS: `addImage`, `addLogo` (NV), `addBarcode`, `addSymbol` (QR) - ePOS SDK manuals
- ESC/POS raster: `GS v 0` (`1D 76 30`) - [Thermalink GS v 0](https://mianazeemdaula.github.io/thermalink/reference/escpos/gs-v-0-raster-image/)
- Libraries: [ReceiptPrinterEncoder](https://github.com/at-point-of-sale/ReceiptPrinterEncoder), [adcondev/poster](https://github.com/adcondev/poster), [CatzPrint commands](https://catzprint.com/docs/commands)
- HTML→1-bit pipeline: [Printzen guide](https://printzen.app/guides/rendering-html-css-to-1bit-dithered-thermal-printer-canvas/), [escpos-web-print](https://github.com/hamzaabamboo/escpos-web-print)

## What “nice” usually includes

1. **Store logo** - NV logo in printer, or raster each job
2. **Typography via size/bold/align** - not web fonts (unless you rasterize)
3. **Column layout** for qty / name / price
4. **QR / barcode** for order URL, VeriFactu code, loyalty
5. **Optional full-ticket bitmap** when the design must match the on-screen preview

## Satisfecho today vs gap

| | Today (print agent) | Common “nice” POS |
|---|---------------------|-------------------|
| Engine | ESC/POS text (+ bold/size) | Text **and/or** raster |
| Logo | Not on agent path | NV or `GS v 0` image |
| QR / barcode | Not yet on agent path | Native ESC/POS or drawn in bitmap |
| Preview parity | HTML preview ≠ agent | Raster path can match preview |

See also `docs/0070-hardware-printing.md` (*Browser preview vs agent print*).

## Recommended next steps (product)

1. **Near term:** keep structured ESC/POS; add logo (`GS v 0` or NV), QR for VeriFactu / order link, better column widths from paper size (58 vs 80 mm).
2. **Parity option:** optional “print as image” - render the same receipt HTML to 576/384-dot PNG on the agent (or backend), dither, send raster. Closest match to browser preview (Clover-style).
3. **Model hint:** keep best-effort `GS I` probe; use paper width / graphics mode from Settings when probe is empty.

## Limits that do not go away

- No color on standard kitchen/receipt thermals
- Dot grid only (203 dpi class is common)
- Some cheap clones break advanced `GS ( L`; `GS v 0` is the wide-compat image command
- Tall bitmaps may need banding (small printer buffers)
