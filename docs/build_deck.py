"""Build ResolveIQ x Sid's Farm 10-Slide Visual Deck (HTML + PDF + PPTX).

Preserves the exact Sid's Farm white-gallery visual identity, illustrations,
palette, and typography while applying targeted precision content refinements.
"""

import base64
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

DOCS_DIR = Path(__file__).resolve().parent
SHOTS_DIR = DOCS_DIR / "screenshots"
ILLUS_DIR = DOCS_DIR / "illustrations"


def _b64_uri(p: Path) -> str:
    mime = "image/jpeg" if p.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def slide_wrap(page_no: int, section_label: str, inner_html: str) -> str:
    return f"""
    <section class="slide">
      <header class="slide-hdr">
        <div class="hdr-left">
          <div class="sf-mark">
            <span class="sf-sun"></span>
            <span class="sf-text">SID&rsquo;S FARM</span>
          </div>
          <span class="sec-pill">{section_label}</span>
        </div>
        <div class="hdr-right">
          <span class="hdr-prod">RESOLVEIQ &middot; PS2</span>
          <span class="pg-num">{page_no:02d}</span>
        </div>
      </header>
      <div class="hdr-rule"></div>
      <div class="slide-main">{inner_html}</div>
    </section>
    """


def build_html() -> Path:
    pouch_img = _b64_uri(ILLUS_DIR / "pouch_hero.jpg")
    bottle_img = _b64_uri(ILLUS_DIR / "bottle.jpg")
    farm_img = _b64_uri(ILLUS_DIR / "farm_to_home.jpg")
    support_img = _b64_uri(ILLUS_DIR / "support_care.jpg")
    map_img = _b64_uri(ILLUS_DIR / "route_map.jpg")
    qa_img = _b64_uri(ILLUS_DIR / "qa_scientist.jpg")
    van_img = _b64_uri(ILLUS_DIR / "delivery_van.jpg")

    cust_shot = _b64_uri(SHOTS_DIR / "customer_desktop.png")
    agent_shot = _b64_uri(SHOTS_DIR / "agent_desktop.png")
    ops_shot = _b64_uri(SHOTS_DIR / "ops_desktop.png")

    s1 = slide_wrap(
        1,
        "CUSTOMER CARE PILOT",
        f"""
        <div class="split-hero">
          <div class="hero-copy">
            <h1 class="h-xl">When one pouch<br>goes missing</h1>
            <p class="lead">
              A customer care pilot for deciding what each family is owed
              and spotting problems across deliveries.
            </p>
          </div>
          <div class="hero-art">
            <img src="{pouch_img}" alt="Dairy milk pouch illustration" class="art-lg" />
          </div>
        </div>
        """,
    )

    s2 = slide_wrap(
        2,
        "01 &middot; PROBLEM",
        f"""
        <h1 class="h-lg">Why support breaks between farm and doorstep</h1>
        <div class="center-art">
          <img src="{farm_img}" alt="Farm to doorstep dairy route" class="art-wide" />
        </div>
        <div class="tri-nums">
          <div class="num-col">
            <div class="kicker-clean">PAIN</div>
            <div class="big-n">5 language forms</div>
            <div class="n-desc">Telugu &middot; Hindi &middot; English &middot; Roman Telugu &middot; Hinglish.</div>
          </div>
          <div class="num-col">
            <div class="kicker-clean">TIME</div>
            <div class="big-n">440 repeat follow-ups</div>
            <div class="n-desc">Observed in 2,200 synthetic test cases (20% repeat rate; not a live company metric).</div>
          </div>
          <div class="num-col">
            <div class="kicker-clean">EXPOSURE</div>
            <div class="big-n">Raw counts</div>
            <div class="n-desc">Unique complaints per 1,000 deliveries reveal patterns hidden by repeat contacts and route volume.</div>
          </div>
        </div>
        <p class="takeaway-line">&ldquo;One customer sees one brand. The agent must connect four systems.&rdquo;</p>
        """,
    )

    s3 = slide_wrap(
        3,
        "02 &middot; SOLUTION",
        f"""
        <div class="split-even">
          <div class="art-col">
            <img src="{support_img}" alt="Customer chatting with support agent" class="art-med" />
          </div>
          <div class="copy-col">
            <h1 class="h-lg">Every complaint grounded in verified facts</h1>
            <div class="stack-stats">
              <div class="stat-line">
                <span class="st-val">25.7% &rarr; 92.9% Category Macro-F1</span>
                <span class="st-lbl">Evaluated on 538 held-out synthetic test cases</span>
              </div>
              <div class="stat-line">
                <span class="st-val">4 evidence layers</span>
                <span class="st-lbl">Kept strictly separate for every case review</span>
              </div>
              <div class="stat-line">
                <span class="st-val">0 automatic refunds</span>
                <span class="st-lbl">Human approval is mandatory before any customer remedy or reply</span>
              </div>
            </div>
            <div class="ev-chain">
              <span>CUSTOMER CLAIM</span> &rarr;
              <span>IMAGE OBSERVATION</span> &rarr;
              <span>ORDER FACT</span> &rarr;
              <strong>HUMAN QA</strong>
            </div>
          </div>
        </div>
        """,
    )

    s4 = slide_wrap(
        4,
        "03 &middot; DIFFERENTIATION",
        """
        <h1 class="h-lg">What changes with ResolveIQ</h1>
        <table class="clean-tbl">
          <thead>
            <tr>
              <th>Area</th>
              <th>Manual / Keyword Rules</th>
              <th>LLM-Only Approach</th>
              <th class="col-hi">ResolveIQ &middot; Sid&rsquo;s Farm</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Mixed languages</td>
              <td>25.7% Macro-F1</td>
              <td>Original wording may be rewritten</td>
              <td class="col-hi">92.9% Macro-F1 &middot; Original wording preserved</td>
            </tr>
            <tr>
              <td>Evidence trust</td>
              <td>Free-text notes</td>
              <td>Claims and facts may become mixed</td>
              <td class="col-hi">Four separated evidence classes</td>
            </tr>
            <tr>
              <td>Policy rules</td>
              <td>Manual SOP lookup</td>
              <td>Responses may not be bound to versioned policy rules</td>
              <td class="col-hi">Versioned deterministic rules</td>
            </tr>
            <tr>
              <td>Incident signals</td>
              <td>Hours-late spreadsheets</td>
              <td>Raw repeat counts can inflate incident signals</td>
              <td class="col-hi">Unique complaints per 1,000</td>
            </tr>
            <tr>
              <td>Safety &amp; remedies</td>
              <td>Ad-hoc escalation</td>
              <td>Safety escalation may be insufficiently constrained</td>
              <td class="col-hi">100% P0 QA route &middot; 0 automatic refunds</td>
            </tr>
          </tbody>
        </table>
        <p class="footnote">Methodological note: ResolveIQ and Keyword Baseline were evaluated on the same 538 held-out synthetic test cases; LLM-Only traits summarize architectural risks.</p>
        """,
    )

    s5 = slide_wrap(
        5,
        "04 &middot; WORKFLOW",
        f"""
        <div class="split-even">
          <div class="copy-col">
            <h1 class="h-lg">Five calm steps from message to actionable resolution.</h1>
            <ol class="step-list">
              <li><span class="dot bg-gold">1</span><div><strong>Customer phone intake</strong></div></li>
              <li><span class="dot bg-blue">2</span><div><strong>Multilingual classifier</strong></div></li>
              <li><span class="dot bg-sand">3</span><div><strong>Verified order and batch linking</strong></div></li>
              <li><span class="dot bg-mint">4</span><div><strong>Deterministic policy engine</strong></div></li>
              <li><span class="dot bg-gold">5</span><div><strong>Human approval and operations radar</strong></div></li>
            </ol>
            <div class="bottom-tags">AGENT DECISION &middot; QA ESCALATION &middot; OPS ALERT</div>
          </div>
          <div class="art-col-stack">
            <img src="{map_img}" alt="Delivery route correlation map" class="art-med" />
            <p class="caption-note">Radar highlights suspected incident patterns per 1,000 deliveries &mdash; never confirmed root causes without human QA verification.</p>
          </div>
        </div>
        """,
    )

    s6 = slide_wrap(
        6,
        "04 &middot; LIVE PRODUCT",
        f"""
        <h1 class="h-lg">Three workspaces sharing one truth</h1>
        <p class="sub-sm">One complaint record. Three operational perspectives.</p>
        <div class="shot-grid">
          <div class="shot-item">
            <img src="{cust_shot}" alt="Customer Care UI" />
            <div class="shot-t">/customer</div>
            <div class="shot-s">Original language &middot; Photo evidence &middot; Case status.</div>
          </div>
          <div class="shot-item">
            <img src="{agent_shot}" alt="Agent Workspace UI" />
            <div class="shot-t">/agent</div>
            <div class="shot-s">Four evidence classes &middot; Policy checks &middot; Human approval.</div>
          </div>
          <div class="shot-item">
            <img src="{ops_shot}" alt="Ops Control Tower UI" />
            <div class="shot-t">/ops</div>
            <div class="shot-s">Exposure rates &middot; Batch/route patterns &middot; QA dispositions.</div>
          </div>
        </div>
        """,
    )

    s7 = slide_wrap(
        7,
        "05 &middot; VALIDATION",
        f"""
        <div class="split-even">
          <div class="copy-col">
            <h1 class="h-lg">Proven on 2,200 synthetic cases</h1>
            <p class="sub-sm">Synthetic benchmark: 538 held-out cases &middot; 10,000 coherent test orders</p>
            <div class="delta-badge">+67.2 PERCENTAGE POINTS MACRO-F1 GAIN</div>
            <div class="bars">
              <div class="b-item">
                <div class="b-top"><span>ResolveIQ Macro-F1 (Synthetic)</span><strong>92.9%</strong></div>
                <div class="b-bg"><div class="b-fg" style="width:92.9%;background:#070608"></div></div>
              </div>
              <div class="b-item">
                <div class="b-top"><span>Keyword Baseline Macro-F1 (Synthetic)</span><strong>25.7%</strong></div>
                <div class="b-bg"><div class="b-fg" style="width:25.7%;background:#9E968D"></div></div>
              </div>
              <div class="b-item">
                <div class="b-top"><span>P0 Adversarial Safety Recall (4/4 adversarial cases)</span><strong>100%</strong></div>
                <div class="b-bg"><div class="b-fg" style="width:100%;background:#1E6B47"></div></div>
              </div>
              <div class="b-item">
                <div class="b-top"><span>Planted Batch/Route Recall (2/2 planted &middot; 0/2 control FP)</span><strong>100%</strong></div>
                <div class="b-bg"><div class="b-fg" style="width:100%;background:#4E8EA2"></div></div>
              </div>
            </div>
            <p class="footnote">15/15 automated security &amp; API contract tests passed (automated test suite, not a complete security audit). Live pilot data required for production claims.</p>
          </div>
          <div class="arch-col">
            <div class="arch-header">
              <img src="{qa_img}" alt="QA Scientist" class="arch-thumb" />
              <div>
                <div class="kicker-clean">SYSTEM ARCHITECTURE</div>
                <div style="font-size:18px;font-weight:800;color:#161616">Modular Monolith &middot; 9 Ports</div>
              </div>
            </div>
            <div class="arch-flow">
              <div class="arch-node bg-blue"><strong>Web Experience</strong><span>React 19 &middot; /customer &middot; /agent &middot; /ops</span></div>
              <div class="arch-arr">&darr;</div>
              <div class="arch-node bg-sand"><strong>API &amp; Security Plane</strong><span>FastAPI &middot; RBAC &middot; 409 Lock &middot; Idempotency</span></div>
              <div class="arch-arr">&darr;</div>
              <div class="arch-node bg-mint"><strong>Core Engines</strong><span>AI Gateway &middot; Context &middot; Policy &middot; Wilson CI Radar</span></div>
              <div class="arch-arr">&darr;</div>
              <div class="arch-node bg-gold-soft"><strong>Persistence &amp; Adapters</strong><span>SQLite WAL &middot; 9 Connector Contracts</span></div>
            </div>
          </div>
        </div>
        """,
    )

    s8 = slide_wrap(
        8,
        "06 &middot; INTEGRATION",
        f"""
        <div class="split-even">
          <div class="copy-col">
            <h1 class="h-lg">Plugs into Sid&rsquo;s Farm without replacing anything</h1>
            <div class="two-clean">
              <div>
                <div class="kicker-clean">CONNECTOR CONTRACTS</div>
                <div class="big-n" style="font-size:27px;line-height:1.18">9 typed integration ports</div>
                <p class="n-desc"><strong>OMS &middot; Batch QA &middot; Delivery &middot; WhatsApp.</strong> Implemented as typed contracts (<code>SyntheticDemoAdapter</code> locally); live authenticated adapters await credentials. Existing source systems remain systems of record.</p>
              </div>
              <div>
                <div class="kicker-clean">PILOT SOFTWARE LICENSING</div>
                <div class="big-n" style="font-size:27px;line-height:1.18">&#8377;0 deterministic-core licence</div>
                <p class="n-desc">Local processing &middot; Optional Gemini Flash API usage &middot; Hosting and integration costs excluded &middot; Refund execution stays disabled.</p>
              </div>
            </div>
            <p class="takeaway-line">&ldquo;Read-only integration. Human-approved decisions. No source-system replacement.&rdquo;</p>
          </div>
          <div class="art-col">
            <img src="{bottle_img}" alt="Milk bottle with botanicals" class="art-med" />
          </div>
        </div>
        """,
    )

    s9 = slide_wrap(
        9,
        "07 &middot; EXECUTION PLAN",
        f"""
        <div class="split-even">
          <div class="copy-col">
            <h1 class="h-lg">Eight weeks from shadow mode to a controlled Hyderabad pilot.</h1>
            <div class="phase-rows">
              <div class="ph"><span class="ph-w">WEEKS 1&ndash;2</span><div>Read-only shadow mode and baseline measurement.</div></div>
              <div class="ph"><span class="ph-w">WEEKS 3&ndash;4</span><div>Agent and QA copilot with human-approved drafts.</div></div>
              <div class="ph"><span class="ph-w">WEEKS 5&ndash;6</span><div>Policy sign-off, alert calibration and agent training.</div></div>
              <div class="ph"><span class="ph-w">WEEKS 7&ndash;8</span><div>Limited pilot, monitoring and rollout review.</div></div>
            </div>
            <div class="gate-strip" style="gap:16px 22px;font-size:13px">
              <div><strong>&ge;85%</strong> Macro-F1</div>
              <div><strong>100%</strong> P0 recall</div>
              <div><strong>&ge;99%</strong> Order-link precision</div>
              <div><strong>0</strong> False critical alerts in defined test set</div>
            </div>
            <p class="footnote">Launch gated by data access, policy approval and operational sign-off.</p>
          </div>
          <div class="art-col">
            <img src="{van_img}" alt="Dairy delivery van moving toward city" class="art-med" />
          </div>
        </div>
        """,
    )

    s10 = slide_wrap(
        10,
        "08 &middot; RESOURCES &amp; SCALE",
        f"""
        <div class="closing-wrap">
          <div class="closing-left">
            <h1 class="h-xl">Built for a controlled pilot. Designed to scale.</h1>
            <div class="quad-clean">
              <div><strong>10,000+ orders</strong><span>Coherent test orders processed; PostgreSQL migration schema ready (load testing required for production)</span></div>
              <div><strong>4 access roles</strong><span>Customer, Support, QA and Operations</span></div>
              <div><strong>409 + Idempotency</strong><span>Prevents stale concurrent edits and duplicate actions on retries</span></div>
              <div><strong>100% audit trail</strong><span>Append-only trail across tested intake-to-QA workflows</span></div>
            </div>
            <p class="footnote" style="margin-top:18px">Pilot monitoring: cases/day &middot; concurrent agents &middot; p95 latency &middot; cost/case &middot; attachment storage.</p>
            <p class="lead" style="margin-top:10px;font-weight:700;color:#161616">Ready for a read-only Hyderabad shadow pilot.</p>
          </div>
          <div class="hero-art">
            <img src="{pouch_img}" alt="Dairy milk pouch" class="art-med" />
          </div>
        </div>
        """,
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Sid's Farm · ResolveIQ Pilot Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
<style>
  @page {{ size: 13.333in 7.5in; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    color: #161616;
    background: #EFECE6;
    -webkit-font-smoothing: antialiased;
  }}
  .slide {{
    width: 1280px; height: 720px; background: #FFFFFF;
    margin: 24px auto; padding: 36px 72px 48px;
    display: flex; flex-direction: column; position: relative; overflow: hidden;
    box-shadow: 0 20px 60px rgba(7,6,8,0.08);
  }}
  @media print {{
    body {{ background: #FFFFFF; }}
    .slide {{ margin: 0; box-shadow: none; page-break-after: always; width: 13.333in; height: 7.5in; }}
  }}

  /* Consistent Understated Running Header */
  .slide-hdr {{ display: flex; justify-content: space-between; align-items: center; padding-bottom: 12px; }}
  .hdr-left {{ display: flex; align-items: center; gap: 16px; }}
  .sf-mark {{ position: relative; display: inline-flex; align-items: center; padding-left: 8px; }}
  .sf-sun {{ position: absolute; left: 0; top: -3px; width: 22px; height: 18px; background: #FBD880; border-radius: 55% 45% 60% 40%; }}
  .sf-text {{ position: relative; z-index: 2; font-size: 16px; font-weight: 700; letter-spacing: 0.14em; color: #161616; }}
  .sec-pill {{ background: #FBD880; color: #161616; font-size: 11px; font-weight: 700; letter-spacing: 0.08em; padding: 4px 11px; border-radius: 999px; }}
  .hdr-right {{ display: flex; align-items: center; gap: 16px; }}
  .hdr-prod {{ font-size: 11px; font-weight: 700; letter-spacing: 0.08em; color: #7C737D; }}
  .pg-num {{ font-size: 12px; font-weight: 700; color: #161616; }}
  .hdr-rule {{ height: 1px; background: #ECEAE4; margin-bottom: 18px; }}

  .slide-main {{ flex: 1; display: flex; flex-direction: column; justify-content: center; }}

  .h-xl {{ font-size: 52px; font-weight: 800; line-height: 1.08; letter-spacing: -0.025em; color: #161616; }}
  .h-lg {{ font-size: 36px; font-weight: 800; line-height: 1.14; letter-spacing: -0.02em; color: #161616; }}
  .lead {{ font-size: 20px; line-height: 1.48; color: #4A404B; margin-top: 20px; max-width: 520px; font-weight: 400; }}
  .sub-sm {{ font-size: 16px; color: #6A616B; margin-top: 6px; }}

  .split-hero {{ display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 48px; align-items: center; }}
  .split-even {{ display: grid; grid-template-columns: 1fr 1fr; gap: 52px; align-items: center; }}
  .hero-art, .art-col {{ display: flex; align-items: center; justify-content: center; }}
  .art-col-stack {{ display: flex; flex-direction: column; align-items: center; gap: 10px; }}
  .art-lg {{ width: 455px; max-height: 465px; object-fit: contain; }}
  .art-med {{ width: 440px; max-height: 410px; object-fit: contain; }}
  .center-art {{ display: flex; justify-content: center; margin: 12px 0 14px; }}
  .art-wide {{ height: 190px; width: auto; object-fit: contain; }}

  .tri-nums {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 36px; border-top: 1px solid #ECEAE4; padding-top: 18px; }}
  .big-n {{ font-size: 32px; font-weight: 800; letter-spacing: -0.02em; color: #161616; }}
  .n-desc {{ font-size: 14px; line-height: 1.42; color: #4A404B; margin-top: 6px; }}
  .takeaway-line {{ margin-top: 20px; font-size: 15.5px; font-weight: 700; color: #161616; }}

  .stack-stats {{ margin-top: 22px; display: flex; flex-direction: column; gap: 16px; }}
  .stat-line {{ border-left: 4px solid #FBD880; padding-left: 16px; }}
  .st-val {{ display: block; font-size: 24px; font-weight: 800; color: #161616; }}
  .st-lbl {{ display: block; font-size: 14px; color: #4A404B; margin-top: 2px; }}
  .ev-chain {{ margin-top: 22px; padding-top: 14px; border-top: 1px solid #ECEAE4; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; color: #4A404B; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .ev-chain strong {{ background: #D8EDE2; color: #0F3D24; padding: 3px 9px; border-radius: 999px; }}

  .clean-tbl {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 14.5px; }}
  .clean-tbl th, .clean-tbl td {{ padding: 13px 16px; text-align: left; border-bottom: 1px solid #ECEAE4; }}
  .clean-tbl th {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; color: #6A616B; font-weight: 700; }}
  .clean-tbl td:first-child {{ font-weight: 700; color: #161616; }}
  .clean-tbl td {{ color: #4A404B; }}
  .clean-tbl .col-hi {{ background: #F2FAF5; font-weight: 700; color: #0F3D24; }}

  .step-list {{ list-style: none; margin-top: 20px; display: flex; flex-direction: column; gap: 14px; }}
  .step-list li {{ display: flex; align-items: center; gap: 14px; font-size: 16px; color: #161616; }}
  .dot {{ width: 30px; height: 30px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; font-weight: 800; font-size: 13px; color: #161616; shrink: 0; }}
  .bg-gold {{ background: #FBD880; }}
  .bg-blue {{ background: #DFF7FF; }}
  .bg-sand {{ background: #F5EEE7; }}
  .bg-mint {{ background: #D8EDE2; }}
  .bg-gold-soft {{ background: #FDF1CC; }}
  .bottom-tags {{ margin-top: 22px; padding-top: 14px; border-top: 1px solid #ECEAE4; font-size: 12px; font-weight: 700; letter-spacing: 0.07em; color: #6A616B; }}
  .caption-note {{ font-size: 12.5px; color: #6A616B; text-align: center; max-width: 420px; line-height: 1.4; }}

  .shot-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 26px; margin-top: 22px; }}
  .shot-item img {{ width: 100%; height: 245px; object-fit: cover; object-position: top; border-radius: 16px; box-shadow: 0 10px 30px rgba(7,6,8,0.08); border: 1px solid #ECEAE4; }}
  .shot-t {{ font-size: 17px; font-weight: 800; margin-top: 12px; color: #161616; }}
  .shot-s {{ font-size: 13.5px; color: #4A404B; margin-top: 3px; }}

  .delta-badge {{ display: inline-block; margin-top: 14px; background: #FBD880; color: #161616; font-size: 12px; font-weight: 800; letter-spacing: 0.06em; padding: 5px 12px; border-radius: 999px; width: fit-content; }}
  .bars {{ margin-top: 16px; display: flex; flex-direction: column; gap: 13px; }}
  .b-top {{ display: flex; justify-content: space-between; font-size: 13.5px; margin-bottom: 5px; color: #161616; }}
  .b-bg {{ height: 9px; background: #F2EFEA; border-radius: 999px; overflow: hidden; }}
  .b-fg {{ height: 100%; border-radius: 999px; }}
  .footnote {{ margin-top: 16px; font-size: 12px; color: #6A616B; line-height: 1.4; }}

  .two-clean {{ display: grid; grid-template-columns: 1fr 1fr; gap: 32px; margin-top: 24px; border-top: 1px solid #ECEAE4; padding-top: 20px; }}
  .kicker-clean {{ font-size: 11px; font-weight: 700; letter-spacing: 0.08em; color: #6A616B; margin-bottom: 5px; }}
  code {{ background: #F5EEE7; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}

  .phase-rows {{ margin-top: 20px; display: flex; flex-direction: column; gap: 13px; }}
  .ph {{ display: flex; gap: 14px; align-items: baseline; font-size: 15px; color: #4A404B; }}
  .ph-w {{ font-weight: 800; color: #161616; min-width: 105px; font-size: 13px; letter-spacing: 0.04em; }}
  .gate-strip {{ margin-top: 22px; display: flex; flex-wrap: wrap; gap: 22px; border-top: 1px solid #ECEAE4; padding-top: 16px; font-size: 13.5px; color: #4A404B; }}
  .gate-strip strong {{ font-size: 18px; color: #161616; margin-right: 4px; }}

  .closing-wrap {{ display: grid; grid-template-columns: 1.18fr 0.82fr; gap: 40px; align-items: center; }}
  .quad-clean {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 22px; }}
  .quad-clean strong {{ display: block; font-size: 22px; font-weight: 800; color: #161616; }}
  .quad-clean span {{ display: block; font-size: 13.5px; color: #4A404B; margin-top: 4px; line-height: 1.38; }}

  .arch-col {{ display: flex; flex-direction: column; gap: 14px; }}
  .arch-header {{ display: flex; align-items: center; gap: 14px; }}
  .arch-thumb {{ width: 64px; height: 64px; object-fit: contain; border-radius: 14px; }}
  .arch-flow {{ display: flex; flex-direction: column; gap: 6px; }}
  .arch-node {{ border-radius: 14px; padding: 11px 15px; display: flex; justify-content: space-between; align-items: center; font-size: 13.5px; }}
  .arch-node span {{ font-size: 12.5px; color: #4A404B; }}
  .arch-arr {{ text-align: center; font-size: 13px; font-weight: 700; color: #9E968D; line-height: 1; }}
</style>
</head>
<body>
{"".join([s1, s2, s3, s4, s5, s6, s7, s8, s9, s10])}
</body>
</html>
"""
    out = DOCS_DIR / "ResolveIQ_Sids_Farm_Pitch_Deck.html"
    out.write_text(html, encoding="utf-8")
    return out


def build_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    INK = RGBColor(22, 22, 22)
    MUTED = RGBColor(74, 64, 75)
    GOLD = RGBColor(251, 216, 128)
    MINT = RGBColor(242, 250, 245)
    LINE = RGBColor(236, 234, 228)

    def add_header(slide, page_no: int, label: str):
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.75), Inches(0.42), Inches(0.28), Inches(0.22))
        dot.fill.solid(); dot.fill.fore_color.rgb = GOLD; dot.line.fill.background()
        lb = slide.shapes.add_textbox(Inches(0.86), Inches(0.38), Inches(1.8), Inches(0.35))
        lp = lb.text_frame.paragraphs[0]; lp.text = "SID'S FARM"
        lp.font.size = Pt(14); lp.font.bold = True; lp.font.color.rgb = INK

        pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(2.55), Inches(0.4), Inches(2.3), Inches(0.28))
        pill.fill.solid(); pill.fill.fore_color.rgb = GOLD; pill.line.fill.background()
        pp = pill.text_frame.paragraphs[0]; pp.text = label
        pp.font.size = Pt(9.5); pp.font.bold = True; pp.font.color.rgb = INK

        rb = slide.shapes.add_textbox(Inches(10.0), Inches(0.38), Inches(2.55), Inches(0.35))
        rp = rb.text_frame.paragraphs[0]; rp.text = f"RESOLVEIQ · PS2    {page_no:02d}"
        rp.font.size = Pt(10); rp.font.bold = True; rp.font.color.rgb = MUTED

        rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(0.82), Inches(11.83), Inches(0.015))
        rule.fill.solid(); rule.fill.fore_color.rgb = LINE; rule.line.fill.background()

    def add_title(slide, title: str, x=0.75, y=1.05, w=11.8):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(0.95))
        tf = tb.text_frame; tf.word_wrap = True
        p = tf.paragraphs[0]; p.text = title
        p.font.size = Pt(32); p.font.bold = True; p.font.color.rgb = INK

    # S1
    s1 = prs.slides.add_slide(blank); add_header(s1, 1, "CUSTOMER CARE PILOT")
    tb1 = s1.shapes.add_textbox(Inches(0.75), Inches(2.1), Inches(5.8), Inches(3.2))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "When one pouch\ngoes missing"; p.font.size = Pt(46); p.font.bold = True; p.font.color.rgb = INK
    p2 = tf1.add_paragraph(); p2.text = "A customer care pilot for deciding what each family is owed and spotting problems across deliveries."; p2.font.size = Pt(19); p2.font.color.rgb = MUTED; p2.space_before = Pt(16)
    s1.shapes.add_picture(str(ILLUS_DIR / "pouch_hero.jpg"), Inches(7.2), Inches(1.25), width=Inches(5.1))

    # S2
    s2 = prs.slides.add_slide(blank); add_header(s2, 2, "01 · PROBLEM")
    add_title(s2, "Why support breaks between farm and doorstep")
    s2.shapes.add_picture(str(ILLUS_DIR / "farm_to_home.jpg"), Inches(3.2), Inches(1.85), height=Inches(2.1))
    for i, (k, n, d) in enumerate([
        ("PAIN", "5 language forms", "Telugu · Hindi · English · Roman Telugu · Hinglish."),
        ("TIME", "440 repeat follow-ups", "Observed in 2,200 synthetic test cases (20% repeat rate; not a live company metric)."),
        ("EXPOSURE", "Raw counts", "Unique complaints per 1,000 deliveries reveal patterns hidden by repeat contacts and route volume."),
    ]):
        b = s2.shapes.add_textbox(Inches(0.75 + i * 4.05), Inches(4.35), Inches(3.75), Inches(2.0))
        tf = b.text_frame; tf.word_wrap = True
        pk = tf.paragraphs[0]; pk.text = k; pk.font.size = Pt(10); pk.font.bold = True; pk.font.color.rgb = MUTED
        pa = tf.add_paragraph(); pa.text = n; pa.font.size = Pt(24); pa.font.bold = True; pa.font.color.rgb = INK; pa.space_before = Pt(4)
        pb = tf.add_paragraph(); pb.text = d; pb.font.size = Pt(13); pb.font.color.rgb = MUTED; pb.space_before = Pt(6)
    tk = s2.shapes.add_textbox(Inches(0.75), Inches(6.6), Inches(11.8), Inches(0.4))
    tk.text_frame.paragraphs[0].text = "\"One customer sees one brand. The agent must connect four systems.\""
    tk.text_frame.paragraphs[0].font.size = Pt(14); tk.text_frame.paragraphs[0].font.bold = True

    # S3
    s3 = prs.slides.add_slide(blank); add_header(s3, 3, "02 · SOLUTION")
    s3.shapes.add_picture(str(ILLUS_DIR / "support_care.jpg"), Inches(0.75), Inches(1.7), width=Inches(5.3))
    add_title(s3, "Every complaint grounded in verified facts", x=6.4, y=1.1, w=6.1)
    b3 = s3.shapes.add_textbox(Inches(6.4), Inches(2.3), Inches(6.1), Inches(4.4))
    tf3 = b3.text_frame; tf3.word_wrap = True
    for idx, (v, l) in enumerate([
        ("25.7% -> 92.9% Category Macro-F1", "Evaluated on 538 held-out synthetic test cases"),
        ("4 evidence layers", "Kept strictly separate for every case review"),
        ("0 automatic refunds", "Human approval mandatory before any remedy or reply"),
        ("CUSTOMER CLAIM -> IMAGE OBSERVATION -> ORDER FACT -> HUMAN QA", "Strict provenance chain"),
    ]):
        p = tf3.paragraphs[0] if idx == 0 else tf3.add_paragraph()
        p.text = v; p.font.size = Pt(18 if idx < 3 else 12); p.font.bold = True; p.font.color.rgb = INK; p.space_before = Pt(14 if idx else 0)
        q = tf3.add_paragraph(); q.text = l; q.font.size = Pt(13); q.font.color.rgb = MUTED

    # S4
    s4 = prs.slides.add_slide(blank); add_header(s4, 4, "03 · DIFFERENTIATION")
    add_title(s4, "What changes with ResolveIQ")
    rows = [
        ("Area", "Manual / Keyword", "LLM-Only Approach", "ResolveIQ · Sid's Farm"),
        ("Mixed languages", "25.7% Macro-F1", "Original wording may be rewritten", "92.9% Macro-F1 · Original preserved"),
        ("Evidence trust", "Free-text notes", "Claims and facts may become mixed", "Four separated evidence classes"),
        ("Policy rules", "Manual SOP lookup", "Not bound to versioned rules", "Versioned deterministic rules"),
        ("Incident signals", "Late spreadsheets", "Raw repeats inflate signals", "Unique complaints per 1,000"),
        ("Safety & remedies", "Ad-hoc escalation", "Insufficiently constrained", "100% P0 QA route · 0 auto-refunds"),
    ]
    tbl = s4.shapes.add_table(len(rows), 4, Inches(0.75), Inches(1.95), Inches(11.83), Inches(4.5)).table
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            c = tbl.cell(ri, ci); c.text = val
            p = c.text_frame.paragraphs[0]; p.font.size = Pt(12.5)
            if ri == 0 or ci == 3: p.font.bold = True
            if ci == 3: c.fill.solid(); c.fill.fore_color.rgb = MINT

    # S5
    s5 = prs.slides.add_slide(blank); add_header(s5, 5, "04 · WORKFLOW")
    add_title(s5, "Five calm steps from message to actionable resolution.", x=0.75, y=1.05, w=11.5)
    b5 = s5.shapes.add_textbox(Inches(0.75), Inches(2.2), Inches(5.8), Inches(4.3))
    tf5 = b5.text_frame; tf5.word_wrap = True
    for idx, line in enumerate([
        "1. Customer phone intake",
        "2. Multilingual classifier",
        "3. Verified order and batch linking",
        "4. Deterministic policy engine",
        "5. Human approval and operations radar",
        "AGENT DECISION · QA ESCALATION · OPS ALERT",
    ]):
        p = tf5.paragraphs[0] if idx == 0 else tf5.add_paragraph()
        p.text = line; p.font.size = Pt(16 if idx < 5 else 12); p.font.bold = (idx == 5); p.font.color.rgb = INK; p.space_before = Pt(15 if idx else 0)
    s5.shapes.add_picture(str(ILLUS_DIR / "route_map.jpg"), Inches(6.9), Inches(1.85), width=Inches(5.6))

    # S6
    s6 = prs.slides.add_slide(blank); add_header(s6, 6, "04 · LIVE PRODUCT")
    add_title(s6, "Three workspaces sharing one truth")
    sub6 = s6.shapes.add_textbox(Inches(0.75), Inches(1.65), Inches(10.0), Inches(0.4))
    sub6.text_frame.paragraphs[0].text = "One complaint record. Three operational perspectives."
    sub6.text_frame.paragraphs[0].font.size = Pt(15); sub6.text_frame.paragraphs[0].font.color.rgb = MUTED
    for lbl, cap, fn, x in [
        ("/customer", "Original language · Photo evidence · Case status.", "customer_desktop.png", 0.75),
        ("/agent", "Four evidence classes · Policy checks · Human approval.", "agent_desktop.png", 4.8),
        ("/ops", "Exposure rates · Batch/route patterns · QA dispositions.", "ops_desktop.png", 8.85),
    ]:
        s6.shapes.add_picture(str(SHOTS_DIR / fn), Inches(x), Inches(2.25), width=Inches(3.7))
        tb = s6.shapes.add_textbox(Inches(x), Inches(4.75), Inches(3.7), Inches(1.1))
        tb.text_frame.word_wrap = True
        p = tb.text_frame.paragraphs[0]; p.text = lbl; p.font.size = Pt(15); p.font.bold = True; p.font.color.rgb = INK
        p2 = tb.text_frame.add_paragraph(); p2.text = cap; p2.font.size = Pt(12); p2.font.color.rgb = MUTED

    # S7
    s7 = prs.slides.add_slide(blank); add_header(s7, 7, "05 · VALIDATION")
    add_title(s7, "Proven on 2,200 synthetic cases")
    b7 = s7.shapes.add_textbox(Inches(0.75), Inches(1.95), Inches(5.8), Inches(4.9))
    tf7 = b7.text_frame; tf7.word_wrap = True
    for idx, line in enumerate([
        "+67.2 PERCENTAGE POINTS MACRO-F1 GAIN",
        "92.9% ResolveIQ vs 25.7% Keyword (538 held-out synthetic cases; 10,000 coherent orders)",
        "100% P0 adversarial safety recall (4/4 adversarial cases)",
        "100% planted batch/route recall (2/2 planted; 0/2 negative-control false alerts)",
        "15/15 automated security & API contract tests passed (not a complete security audit). Live pilot data required for production claims.",
    ]):
        p = tf7.paragraphs[0] if idx == 0 else tf7.add_paragraph()
        p.text = line; p.font.size = Pt(13.5 if idx < 4 else 11.5); p.font.bold = (idx < 4); p.font.color.rgb = INK if idx < 4 else MUTED; p.space_before = Pt(13 if idx else 0)
    b7r = s7.shapes.add_textbox(Inches(7.0), Inches(2.1), Inches(5.5), Inches(4.4))
    tf7r = b7r.text_frame; tf7r.word_wrap = True
    for idx, layer in enumerate([
        "Web Experience: React 19 (/customer, /agent, /ops)",
        "API & Security: FastAPI + RBAC + 409 Lock + Idempotency",
        "Core Engines: AI Gateway · Context · Policy · Wilson CI",
        "Persistence & Ports: SQLite WAL + 9 Connector Contracts",
    ]):
        p = tf7r.paragraphs[0] if idx == 0 else tf7r.add_paragraph()
        p.text = layer; p.font.size = Pt(14); p.font.bold = True; p.font.color.rgb = INK; p.space_before = Pt(16 if idx else 0)

    # S8
    s8 = prs.slides.add_slide(blank); add_header(s8, 8, "06 · INTEGRATION")
    add_title(s8, "Plugs into Sid's Farm without replacing anything")
    b8 = s8.shapes.add_textbox(Inches(0.75), Inches(2.1), Inches(5.9), Inches(4.7))
    tf8 = b8.text_frame; tf8.word_wrap = True
    p = tf8.paragraphs[0]; p.text = "9 typed integration ports (OMS · Batch QA · Delivery · WhatsApp)"; p.font.size = Pt(20); p.font.bold = True; p.font.color.rgb = INK
    p2 = tf8.add_paragraph(); p2.text = "Implemented connector contracts (SyntheticDemoAdapter locally); live authenticated adapters await credentials. Existing source systems stay systems of record."; p2.font.size = Pt(13); p2.font.color.rgb = MUTED; p2.space_before = Pt(6)
    p3 = tf8.add_paragraph(); p3.text = "₹0 deterministic-core licence"; p3.font.size = Pt(20); p3.font.bold = True; p3.font.color.rgb = INK; p3.space_before = Pt(18)
    p4 = tf8.add_paragraph(); p4.text = "Local processing · Optional Gemini Flash API usage · Hosting & integration costs excluded · Refund execution stays disabled."; p4.font.size = Pt(13); p4.font.color.rgb = MUTED; p4.space_before = Pt(6)
    p5 = tf8.add_paragraph(); p5.text = "Read-only integration. Human-approved decisions. No source-system replacement."; p5.font.size = Pt(13); p5.font.bold = True; p5.font.color.rgb = INK; p5.space_before = Pt(14)
    s8.shapes.add_picture(str(ILLUS_DIR / "bottle.jpg"), Inches(7.2), Inches(1.4), width=Inches(5.1))

    # S9
    s9 = prs.slides.add_slide(blank); add_header(s9, 9, "07 · EXECUTION PLAN")
    add_title(s9, "Eight weeks from shadow mode to a controlled Hyderabad pilot.")
    b9 = s9.shapes.add_textbox(Inches(0.75), Inches(2.1), Inches(5.9), Inches(4.7))
    tf9 = b9.text_frame; tf9.word_wrap = True
    for idx, line in enumerate([
        "WEEKS 1–2: Read-only shadow mode and baseline measurement.",
        "WEEKS 3–4: Agent and QA copilot with human-approved drafts.",
        "WEEKS 5–6: Policy sign-off, alert calibration and agent training.",
        "WEEKS 7–8: Limited pilot, monitoring and rollout review.",
        "Thresholds: >=85% Macro-F1 · 100% P0 recall · >=99% order-link precision · 0 false critical alerts (test set).",
        "Launch gated by data access, policy approval and operational sign-off.",
    ]):
        p = tf9.paragraphs[0] if idx == 0 else tf9.add_paragraph()
        p.text = line; p.font.size = Pt(14 if idx < 5 else 11.5); p.font.bold = (idx == 4); p.font.color.rgb = INK if idx < 5 else MUTED; p.space_before = Pt(12 if idx else 0)
    s9.shapes.add_picture(str(ILLUS_DIR / "delivery_van.jpg"), Inches(7.0), Inches(1.75), width=Inches(5.5))

    # S10
    s10 = prs.slides.add_slide(blank); add_header(s10, 10, "08 · RESOURCES & SCALE")
    add_title(s10, "Built for a controlled pilot. Designed to scale.")
    b10 = s10.shapes.add_textbox(Inches(0.75), Inches(2.1), Inches(6.2), Inches(4.8))
    tf10 = b10.text_frame; tf10.word_wrap = True
    for idx, line in enumerate([
        "10,000+ coherent test orders processed · PostgreSQL migration ready (production load testing still required)",
        "4 access roles: Customer, Support, QA and Operations",
        "409 conflict protection + idempotency prevents stale edits & duplicate actions",
        "100% append-only audit trail across tested intake-to-QA workflows",
        "Pilot monitoring: cases/day · concurrent agents · p95 latency · cost/case · attachment storage.",
        "Ready for a read-only Hyderabad shadow pilot.",
    ]):
        p = tf10.paragraphs[0] if idx == 0 else tf10.add_paragraph()
        p.text = line; p.font.size = Pt(14 if idx != 4 else 11.5); p.font.bold = (idx == 5); p.font.color.rgb = INK if idx != 4 else MUTED; p.space_before = Pt(13 if idx else 0)
    s10.shapes.add_picture(str(ILLUS_DIR / "pouch_hero.jpg"), Inches(7.5), Inches(1.5), width=Inches(4.8))

    out = DOCS_DIR / "ResolveIQ_Sids_Farm_Pitch_Deck.pptx"
    prs.save(str(out))
    return out


if __name__ == "__main__":
    h = build_html()
    p = build_pptx()
    print("HTML:", h)
    print("PPTX:", p)
