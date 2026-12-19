# ResolveIQ Design System

## 1. Aesthetic Direction
- **Restrained Enterprise Clarity:** Calm cool-neutral canvas (`#F5F6F8`), crisp white content surfaces (`#FFFFFF`), deep charcoal primary text (`#0F172A`), subdued slate secondary text (`#475569`).
- **Accent:** Single calm high-contrast teal/emerald-slate primary (`#0F766E`), with semantic status colors reserved strictly for meaning:
  - Urgent / P0 / Fail: `#BE123C` (Rose 700) on `#FFF1F2`
  - Warning / P1 / Pending: `#B45309` (Amber 700) on `#FFFBEB`
  - Verified / Pass / Resolved: `#047857` (Emerald 700) on `#ECFDF5`
  - Info / Source Fact: `#0369A1` (Sky 700) on `#F0F9FF`
- **No Clutter:** Hairline `1px` borders (`#E2E8F0`), `10–14px` surface radius, zero decorative gradients, zero glowing AI motifs, zero emoji navigation icons.

## 2. Spacing & Typography
- **Grid:** 8-point spacing scale (`4, 8, 12, 16, 24, 32px`).
- **Typography:** System/Inter sans-serif stack (`-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif`) with `tabular-nums` for all KPIs, rates, confidence intervals, and case IDs.
- **Accessibility:** WCAG 2.2 AA contrast, visible keyboard focus rings (`focus-visible:ring-2 focus-visible:ring-teal-700`), `44px` minimum touch targets on mobile primary controls.

## 3. Primary Routes
- `/customer`: Editorial landing + interactive Phone Device Frame (collapses to full-screen mobile chat below `768px`).
- `/agent`: High-density 3-zone workspace (Work Queue · Conversation & 4-Class Evidence · Decision & Policy Panel).
- `/ops`: Operations & QA Control Tower with 3 internal tabs (`Operations`, `QA Review`, `Incident Investigation`).
