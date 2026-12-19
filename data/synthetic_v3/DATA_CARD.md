# ResolveIQ v3 Synthetic Corpus — Data Card

- **Generator Version:** `3.0.0` (seed `20261219`)
- **Synthetic Status:** 100% synthetic domain-specific dairy complaint & operations corpus. Contains **zero** real Sid's Farm customers, orders, batches, staff, or packaging photos.
- **Scale:** 2,200 unique underlying cases, 2,640 interactions (including 440 repeat contacts), 10,000 orders/order-items/dispatches/deliveries, 650 customers, 80 batches, 24 routes, 30 riders, 419 attachment manifest rows, and 5 local synthetic PNG assets.
- **Languages:** English (`en`), Telugu (`te`), Hindi (`hi`), Roman Telugu (`te-Latn`), Hinglish (`hi-Latn`).
- **Planted Signals & Controls:**
  - `BAT-V3-PLANTED-001` (18 unique cases / 280 exposures) -> `INVESTIGATE`
  - `RTE-V3-PLANTED-001` (16 unique cases / 280 exposures) -> `INVESTIGATE`
  - `BAT-V3-NEGCTRL-001` (1 unique case / 400 exposures) -> `DO_NOT_ESCALATE`
  - `RTE-V3-NEGCTRL-001` (1 unique case / 400 exposures) -> `DO_NOT_ESCALATE`
- **Limitations:** Synthetic benchmark accuracy measures algorithm behavior on generated patterns; it does not prove superiority over Sid's Farm's live operations.
