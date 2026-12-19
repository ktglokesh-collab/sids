# ResolveIQ Architecture Pack v1.0

This folder contains the system context, process data-flow diagrams and editable architecture source for Sid's Farm PS2.

## Editable master
- `ResolveIQ_Architecture.drawio` — five diagrams.net pages:
  1. System context
  2. Logical component architecture
  3. DFD Level 1 process and store view
  4. Role and permission boundaries
  5. Autonomy and workflow controls
- `ResolveIQ_Architecture.mmd` — Mermaid source for system context, DFD 1A, DFD 1B, role permissions and autonomy.

## DFD views
- `dfd_level0_context.svg/.png` — DFD Level 0 system context.
- `dfd_level1a_case.svg/.png` — DFD Level 1A individual complaint resolution.
- `dfd_level1b_incident.svg/.png` — DFD Level 1B cross-case incident intelligence and CAPA.
- `dfd_level2_case.svg/.png` — DFD Level 2 case decision path, including risk/uncertainty branch and manual fallback.
- `dfd_level1_process.dot/.svg/.png` — expanded combined Level 1 process graph; the two split Level 1 views are preferred for presentations because they are easier to read.
- `make_dfd1_split.py` — script to regenerate the two split Level 1 SVG/PNG diagrams.

## Architecture principles
- Existing business systems remain systems of record.
- Competition integration uses CSV fixtures and mocked connectors; no live Sid's Farm integration is claimed.
- Pilot uses approved read-only APIs, scheduled sync or webhooks before any controlled write-back.
- Customer, support-agent, operations/QA and platform-admin permissions are distinct. QA is a privileged operations sub-role; platform administration is not business approval.
- L2 recommendation is the MVP autonomy ceiling. Consequential financial, quality, food-safety, recall and personnel decisions remain human-authorised.
- All decision records require source provenance, policy version, uncertainty and human action.

## Use
Open `ResolveIQ_Architecture.drawio` in diagrams.net (app.diagrams.net) to edit the master architecture. SVG files can be opened in vector tools or a text editor. DOT files can be rendered with Graphviz. Mermaid source can be pasted into a Mermaid-compatible renderer.

All figures are conceptual architecture proposals, not a map of Sid's Farm's verified internal implementation. Confirm the actual CRM/helpdesk, OMS, delivery, QA/QMS, policy repository, APIs, security and ownership during discovery.
