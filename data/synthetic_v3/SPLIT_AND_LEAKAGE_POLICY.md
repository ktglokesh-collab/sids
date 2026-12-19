# Generation Method & Split/Leakage Policy

## Generation Method
Run `python data/generator/generate_corpus.py` (fixed seed `20261219`, Pillow 13.0.0 for deterministic synthetic PNGs).

## Split & Leakage Policy
1. **Case & Customer Grouping:** All interactions for a `case_id` and all cases for a `customer_id` are assigned to the same split (`train`, `dev`, or `test`).
2. **Planted Incident Isolation:** All cases involving `BAT-V3-PLANTED-001`, `RTE-V3-PLANTED-001`, and `BAT-V3-NEGCTRL-001` (and all other cases of those customers) are isolated in `test`.
3. **Inference Boundary:** Ground-truth files under `evaluation/` are never passed to `ai_gateway.analyze_complaint` or live inference endpoints.
4. **Validation:** `python data/generator/validate_corpus_v3.py` enforces uniqueness, FKs, volume >= 2,000 cases, and zero cross-split leakage.
