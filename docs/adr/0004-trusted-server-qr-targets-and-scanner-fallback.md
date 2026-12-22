# ADR 0004: Trusted-Origin QR Stickers & Cross-Browser Scanner Fallback

- **Status:** Accepted
- **Related files:** [backend/app/main.py](../../backend/app/main.py), [backend/app/config.py](../../backend/app/config.py), [frontend/src/components/BarcodeScanner.tsx](../../frontend/src/components/BarcodeScanner.tsx), [frontend/src/components/BookSearchView.tsx](../../frontend/src/components/BookSearchView.tsx)

## Context
Libraries and study groups benefit from printable QR stickers linking directly to a book's index, while mobile users need reliable EAN-13/QR scanning across both iOS Safari and Android Chrome.

## Decision
1. **Trusted server-side QR target:** `GET /api/books/{isbn13}/qr.svg` generates SVG QR codes via pure-Python `segno` encoding strictly `{PUBLIC_APP_URL}/?isbn={isbn13}` from server config—ignoring any user-supplied redirect parameter—and enforces ISBN-13 validation (`400`), existence (`404`), and `COMMERCIAL_MODE` (`403`).
2. **Cross-browser lazy scanner + manual fallback:** Use lazy-loaded `@zxing/browser` (`125.97 kB` gzip chunk) instead of relying solely on native `BarcodeDetector` (unsupported on iOS Safari), with explicit camera-track teardown and a prominent manual ISBN-13 input fallback for HTTP/permission/device-missing cases.

## Alternatives Considered
- **Accept `?url=` or `?redirect=` query param in QR endpoint:** Flexible, **but** creates an open-redirect / phishing-sticker vector.
- **Native `BarcodeDetector` API only:** Zero bundle overhead, **but** fails completely on iOS Safari.
- **Generate QR codes via third-party API:** Avoids installing `segno`, **but** introduces external runtime dependency and privacy leakage.

## Consequences
- **Positive:** Zero external calls, zero open-redirect risk, printable shelf QR cards with `@media print` styling, and reliable mobile scanning with zero initial-bundle bloat.
- **Trade-off:** Operators must configure `PUBLIC_APP_URL` to match their deployed HTTPS frontend origin so printed stickers point to the live app.
