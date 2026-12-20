"""Build Sid's Farm x ResolveIQ 10-Slide Business Transformation Deck (HTML + PDF + PPTX).

Strict editorial design principles:
- One slide = one business argument = one visual story = one takeaway.
- Zero tables, zero feature grids, zero dense paragraphs, zero generic AI clipart.
- Strict color psychology:
    Warm White  (#FAF9F7 / #FFFFFF) : calm gallery canvas
    Butter Yellow (#FBD880)         : attention, warmth & customer promise
    Soft Green  (#D8EDE2 / #0F3D24) : ONLY verified outcomes, quality & resolution
    Lavender    (#EAE6F8 / #2E2459) : customer care & human interaction
    Peach       (#FBE3D3 / #6E2C12) : product & operational journey
    Charcoal    (#070608 / #1D1B1F) : authority & analytical clarity
    Red         (#FCE4DF / #C93B2B) : strictly genuine high-risk QA exceptions
"""

from __future__ import annotations

import base64
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

DOCS_DIR = Path(__file__).resolve().parent
SHOTS_DIR = DOCS_DIR / "screenshots"
ILLUS_DIR = DOCS_DIR / "illustrations"

POUCH_PATH = ILLUS_DIR / "sidsfarm_pouch_cutout.png"
CUST_SHOT = SHOTS_DIR / "walkthrough_customer.png"
AGENT_SHOT = SHOTS_DIR / "walkthrough_agent.png"
OPS_SHOT = SHOTS_DIR / "walkthrough_ops.png"


def _b64_uri(p: Path) -> str:
    mime = "image/jpeg" if p.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def slide_wrap(page_no: int, section_label: str, inner_html: str, *, warm_tone: bool = False) -> str:
    bg_cls = "slide slide-warm" if warm_tone else "slide"
    return f"""
    <section class="{bg_cls}" data-slide="{page_no}">
      <header class="slide-hdr">
        <div class="hdr-left">
          <div class="sf-mark" aria-label="Sid's Farm">
            <span class="sf-sun"></span>
            <span class="sf-text">SID&rsquo;S FARM</span>
          </div>
          <span class="sec-sep">&middot;</span>
          <span class="sec-name">{section_label}</span>
        </div>
        <div class="hdr-right">
          <span class="pg-num">{page_no:02d}</span>
        </div>
      </header>
      <div class="slide-main">{inner_html}</div>
    </section>
    """


def build_html() -> Path:
    pouch_img = _b64_uri(POUCH_PATH)
    cust_img = _b64_uri(CUST_SHOT)
    agent_img = _b64_uri(AGENT_SHOT)
    ops_img = _b64_uri(OPS_SHOT)

    # ------------------------------------------------------------------
    # SLIDE 1 — Cover
    # ------------------------------------------------------------------
    s1 = slide_wrap(
        1,
        "Opening",
        f"""
        <div class="s1-grid">
          <div class="s1-copy">
            <h1 class="h-hero">When one pouch<br>goes missing.</h1>
            <p class="s1-sub">ResolveIQ &mdash; Customer Resolution &amp; Operational Intelligence.</p>
          </div>
          <div class="s1-visual">
            <div class="yellow-halo" aria-hidden="true"></div>
            <img src="{pouch_img}" alt="Sid's Farm A2 Buffalo Milk 500 mL pouch" class="pouch-hero" />
          </div>
        </div>
        """,
        warm_tone=True,
    )

    # ------------------------------------------------------------------
    # SLIDE 2 — Problem statement
    # ------------------------------------------------------------------
    s2 = slide_wrap(
        2,
        "Problem",
        """
        <h1 class="h-slide">One complaint crosses the entire operation.</h1>

        <div class="s2-journey" role="group" aria-label="Dairy operations journey">
          <div class="j-pill pill-peach">Farm</div>
          <span class="flow-arr">&rarr;</span>
          <div class="j-pill pill-peach">Processing</div>
          <span class="flow-arr">&rarr;</span>
          <div class="j-pill pill-peach">Batch</div>
          <span class="flow-arr">&rarr;</span>
          <div class="j-pill pill-peach">Delivery</div>
          <span class="flow-arr">&rarr;</span>
          <div class="j-pill pill-peach">Doorstep</div>
        </div>

        <div class="s2-split">
          <div class="s2-scale-card">
            <div class="scale-kicker">OPERATING SCALE</div>
            <div class="scale-num">30,000</div>
            <div class="scale-desc">daily ordering customers in Hyderabad</div>
            <div class="scale-cite">Reported by Sid&rsquo;s Farm management, October 2026 &middot; www.impactonnet.com</div>
          </div>

          <div class="s2-branch">
            <div class="branch-source pill-lavender">One doorstep complaint arrives</div>
            <div class="branch-lines" aria-hidden="true">
              <span></span><span></span><span></span><span></span>
            </div>
            <div class="q-row">
              <div class="q-node">Which order?</div>
              <div class="q-node">Which batch?</div>
              <div class="q-node">Which delivery?</div>
              <div class="q-node">Which policy?</div>
            </div>
          </div>
        </div>

        <p class="takeaway-bar">Every complaint is a customer issue. Some are also operational signals.</p>
        """,
        warm_tone=True,
    )

    # ------------------------------------------------------------------
    # SLIDE 3 — Solution
    # ------------------------------------------------------------------
    s3 = slide_wrap(
        3,
        "Solution",
        """
        <h1 class="h-slide">Resolve the family. Protect the next family.</h1>

        <div class="s3-hub">
          <div class="s3-origin pill-lavender">
            <span class="origin-tag">CUSTOMER SIGNAL</span>
            <strong>One complaint enters customer care</strong>
          </div>

          <div class="s3-forks">
            <div class="fork-card fork-family">
              <div class="fork-hdr">
                <span class="fork-dot dot-lavender"></span>
                <div>
                  <div class="fork-eyebrow">FOR THIS HOME</div>
                  <h2>Resolve the family.</h2>
                </div>
              </div>
              <div class="fork-steps">
                <span class="st-chip ch-lavender">Understand</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-peach">Verify</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-charcoal">Recommend</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-green">Approve</span>
              </div>
            </div>

            <div class="fork-card fork-next">
              <div class="fork-hdr">
                <span class="fork-dot dot-peach"></span>
                <div>
                  <div class="fork-eyebrow">FOR THE OPERATION</div>
                  <h2>Protect the next family.</h2>
                </div>
              </div>
              <div class="fork-steps">
                <span class="st-chip ch-yellow">Detect</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-peach">Investigate</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-charcoal">Correct</span>
                <span class="st-arr">&rarr;</span>
                <span class="st-chip ch-green">Verify</span>
              </div>
            </div>
          </div>
        </div>

        <p class="takeaway-bar">Two coordinated outcomes from a single intake &mdash; immediate family care and upstream prevention.</p>
        """,
        warm_tone=True,
    )

    # ------------------------------------------------------------------
    # SLIDE 4 — USP & Operational Memory
    # ------------------------------------------------------------------
    s4 = slide_wrap(
        4,
        "USP",
        """
        <div class="moat-pill">DAIRY-SPECIFIC OPERATIONAL MEMORY</div>
        <h1 class="h-slide" style="max-width:1080px;">A ticketing system remembers the complaint.<br>ResolveIQ remembers what the business learned.</h1>

        <div class="chain-canvas">
          <div class="chain-row">
            <div class="c-node c-lav">Customer</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-lav">Complaint</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-peach">Order</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-peach">Product</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-peach">Batch</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-peach">QA</div>
          </div>
          <div class="chain-turn" aria-hidden="true">&#x2193;&nbsp; links across routes &amp; deliveries into verified operational memory</div>
          <div class="chain-row">
            <div class="c-node c-peach">Route</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-peach">Delivery</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-green">Verified investigation</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-green">Root cause</div><span class="c-arr">&rarr;</span>
            <div class="c-node c-green">Corrective action</div>
          </div>
          <div class="memory-return">
            <span class="ret-badge">&circlearrowleft; Feeds forward automatically into future complaint triage &amp; QA alerts</span>
          </div>
        </div>

        <p class="takeaway-bar">Every verified incident strengthens the next investigation.</p>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 5 — Product process & Live Demo Walkthrough
    # ------------------------------------------------------------------
    s5 = slide_wrap(
        5,
        "Demo",
        f"""
        <h1 class="h-slide">From a customer&rsquo;s words to an accountable decision.</h1>

        <div class="s5-stages">
          <div class="s5-st st-lav">
            <span class="st-idx">01</span>
            <strong>UNDERSTAND</strong>
            <span>Telugu / Hindi / English text &amp; photo</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s5-st st-peach">
            <span class="st-idx">02</span>
            <strong>VERIFY</strong>
            <span>Order, product, batch &amp; delivery</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s5-st st-char">
            <span class="st-idx">03</span>
            <strong>DECIDE</strong>
            <span>Applicable policy &amp; evidence</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s5-st st-green">
            <span class="st-idx">04</span>
            <strong>APPROVE</strong>
            <span>Agent or QA takes responsibility</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s5-st st-green">
            <span class="st-idx">05</span>
            <strong>LEARN</strong>
            <span>Recurring signal investigated</span>
          </div>
        </div>

        <div class="walkthrough-bar">
          <span class="wk-badge">LIVE PRODUCT WALKTHROUGH</span>
          <span class="wk-story">Customer reports sour milk in Telugu-English + photo &rarr; linked to batch <strong>BAT-PLANTED-001</strong> &rarr; escalated to QA &rarr; related batch cases surfaced.</span>
        </div>

        <div class="s5-screens">
          <div class="scr-frame">
            <div class="scr-hdr"><span class="scr-tag tag-lav">1 &middot; /customer</span><span>Telugu-English + photo intake</span></div>
            <img src="{cust_img}" alt="Customer workspace Telugu-English sour milk with uploaded photo" />
          </div>
          <span class="scr-ar">&rarr;</span>
          <div class="scr-frame">
            <div class="scr-hdr"><span class="scr-tag tag-red">2 &middot; /agent</span><span>Staff conclusion + QA draft</span></div>
            <img src="{agent_img}" alt="Agent workspace showing staff pattern conclusion and QA escalation" />
          </div>
          <span class="scr-ar">&rarr;</span>
          <div class="scr-frame">
            <div class="scr-hdr"><span class="scr-tag tag-green">3 &middot; /ops</span><span>Cluster alert &amp; batch exposure</span></div>
            <img src="{ops_img}" alt="Operations Control Tower showing incident signals and autonomy stats" />
          </div>
        </div>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 6 — Statistics & Engineering Proof
    # ------------------------------------------------------------------
    s6 = slide_wrap(
        6,
        "Proof",
        """
        <div class="bench-tag">SYNTHETIC HELD-OUT BENCHMARK &middot; 538 TEST INITIAL CASES</div>
        <h1 class="h-slide">The improvement is measurable. The decisions remain controlled.</h1>

        <div class="s6-hero">
          <div class="s6-bar-card">
            <div class="bar-card-hdr">
              <span>CATEGORY MACRO-F1 IMPROVEMENT</span>
              <strong>+67.2 percentage points (&approx;3.61&times; baseline)</strong>
            </div>
            <div class="macro-row">
              <span class="m-lbl">Keyword baseline</span>
              <div class="m-track"><div class="m-fill m-base" style="width:25.7%"></div></div>
              <span class="m-val">25.7%</span>
            </div>
            <div class="macro-row">
              <span class="m-lbl"><strong>ResolveIQ pipeline</strong></span>
              <div class="m-track"><div class="m-fill m-ver" style="width:92.9%"></div></div>
              <span class="m-val m-val-green">92.9%</span>
            </div>
          </div>

          <div class="s6-metrics-side">
            <div class="m-card m-card-char">
              <div class="m-big">92.2%</div>
              <div class="m-sub">Reported overall accuracy (538 test cases)</div>
            </div>
            <div class="m-card m-card-risk">
              <div class="m-big m-big-red">100%</div>
              <div class="m-sub">Critical QA routing in tested safety cases</div>
            </div>
          </div>
        </div>

        <div class="arch-strip">
          <div class="ab ab-lav">AI Gateway</div><span class="ab-ar">&rarr;</span>
          <div class="ab ab-peach">Context Resolver</div><span class="ab-ar">&rarr;</span>
          <div class="ab ab-char">Policy Engine</div><span class="ab-ar">&rarr;</span>
          <div class="ab ab-green">Human Approval</div><span class="ab-ar">&rarr;</span>
          <div class="ab ab-green">Operational Intelligence</div>
        </div>

        <p class="method-note">
          Evaluated on the 538-case held-out synthetic split inside the 2,200-case corpus (separate from the 400-interaction seed dataset; never merged). All 2/2 planted batch/route clusters recalled with 0 false escalations on negative controls. These are synthetic benchmark figures, not live Sid&rsquo;s Farm production metrics.
        </p>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 7 — Integration & Cost
    # ------------------------------------------------------------------
    s7 = slide_wrap(
        7,
        "Integration",
        """
        <h1 class="h-slide">Add intelligence. Don&rsquo;t replace the systems that already work.</h1>

        <div class="s7-converge">
          <div class="streams-left">
            <div class="stream-box pill-peach">Orders &amp; subscriptions</div>
            <div class="stream-box pill-peach">Delivery &amp; proof of delivery</div>
            <div class="stream-box pill-peach">Batch QA &amp; policy records</div>
          </div>
          <div class="conv-arrows" aria-hidden="true">&rarr;</div>
          <div class="iq-core">
            <strong>ResolveIQ</strong>
            <span>Evidence &amp; Policy Layer</span>
          </div>
          <div class="conv-arrows" aria-hidden="true">&rarr;</div>
          <div class="streams-right">
            <div class="out-box">Approved updates &amp; operational intelligence returned to Care, QA &amp; Ops teams</div>
          </div>
        </div>

        <div class="s7-steps">
          <div class="s7-st">
            <span class="st-num">01</span>
            <strong>CSV / secure export</strong>
            <span>Pilot start without engineering delay</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s7-st">
            <span class="st-num">02</span>
            <strong>Read-only APIs &amp; webhooks</strong>
            <span>Live context with zero write risk</span>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="s7-st s7-st-green">
            <span class="st-num">03</span>
            <strong>Approved write-back</strong>
            <span>Only after integration &amp; security approval</span>
          </div>
        </div>

        <div class="cost-band">
          <div class="cost-eq">C<sub>monthly</sub> &nbsp;=&nbsp; C<sub>hosting</sub> &nbsp;+&nbsp; C<sub>AI</sub> &nbsp;+&nbsp; C<sub>storage</sub> &nbsp;+&nbsp; C<sub>monitoring</sub></div>
          <div class="cost-note">Integration &amp; setup priced separately as one-time effort. No requirement to replace the existing helpdesk.</div>
        </div>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 8 — Execution Pipeline & Monitoring
    # ------------------------------------------------------------------
    s8 = slide_wrap(
        8,
        "Execution",
        """
        <h1 class="h-slide">Eight weeks. Four gates. Evidence before scale.</h1>

        <div class="timeline-4">
          <div class="gate-card g-yellow">
            <div class="g-wk">WEEKS 1&ndash;2 &middot; SHADOW</div>
            <div class="g-body">Historical baseline, live observation &amp; zero automated decisions.</div>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="gate-card g-lav">
            <div class="g-wk">WEEKS 3&ndash;4 &middot; ASSIST</div>
            <div class="g-body">Agents &amp; QA use contextual briefs and human-approved drafts.</div>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="gate-card g-peach">
            <div class="g-wk">WEEKS 5&ndash;6 &middot; DETECT</div>
            <div class="g-body">Introduce calibrated batch and route alerts (~5-min technical alert trigger).</div>
          </div>
          <span class="st-ar">&rarr;</span>
          <div class="gate-card g-green">
            <div class="g-wk">WEEKS 7&ndash;8 &middot; PROVE</div>
            <div class="g-body">Compare baseline vs assisted workflows &amp; make scale decision.</div>
          </div>
        </div>

        <div class="targets-header">PROPOSED PILOT MONITORING TARGETS (NOT MEASURED RESULTS)</div>
        <div class="hero-3nums">
          <div class="h3-item">
            <div class="h3-val">20&ndash;25%</div>
            <div class="h3-lbl">Active handling time reduction</div>
            <div class="h3-sub">Supported by 40&ndash;50% fewer clicks, 50&ndash;60% faster lookup &amp; 60&ndash;75% faster escalation prep</div>
          </div>
          <div class="h3-item">
            <div class="h3-val">&ge; 95%</div>
            <div class="h3-lbl">Complete-claim first response inside SLA</div>
            <div class="h3-sub">Measured strictly against applicable policy SLA windows</div>
          </div>
          <div class="h3-item h3-green">
            <div class="h3-val">&ge; 99%</div>
            <div class="h3-lbl">Automatic order / batch linkage precision</div>
            <div class="h3-sub">Abstains to human verification whenever context is ambiguous</div>
          </div>
        </div>

        <p class="method-note">Note: Generating an alert within ~5 minutes of crossing an incident threshold is a technical target &mdash; it is not a promise that QA lab investigation concludes in 5 minutes.</p>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 9 — Resources & Scalability
    # ------------------------------------------------------------------
    s9 = slide_wrap(
        9,
        "Resources",
        """
        <h1 class="h-slide">A small team. A controlled start. A measurable outcome.</h1>

        <div class="s9-split">
          <div class="res-panel res-sids">
            <div class="res-title">FROM SID&rsquo;S FARM</div>
            <div class="res-rows">
              <div class="res-item">
                <div class="res-num">400&ndash;500</div>
                <div class="res-lbl">Historical anonymised complaints</div>
              </div>
              <div class="res-item">
                <div class="res-num">3&ndash;5</div>
                <div class="res-lbl">Support agent participants</div>
              </div>
              <div class="res-item">
                <div class="res-num">3</div>
                <div class="res-lbl">CX, QA and IT / data owners</div>
              </div>
            </div>
          </div>

          <div class="res-panel res-team">
            <div class="res-title">FROM OUR TEAM</div>
            <div class="res-rows">
              <div class="res-item">
                <div class="res-num">8 weeks</div>
                <div class="res-lbl">Controlled pilot evaluation</div>
              </div>
              <div class="res-item">
                <div class="res-num">55&ndash;65h</div>
                <div class="res-lbl">Estimated coordination effort (planning assumption)</div>
              </div>
              <div class="res-item">
                <div class="res-num">1 city</div>
                <div class="res-lbl">Initial Hyderabad pilot scope</div>
              </div>
            </div>
          </div>
        </div>

        <p class="takeaway-bar">Read-only first. Human-approved always. No system replacement.</p>
        """,
    )

    # ------------------------------------------------------------------
    # SLIDE 10 — Closing / The Ask
    # ------------------------------------------------------------------
    s10 = slide_wrap(
        10,
        "Closing",
        f"""
        <div class="s10-grid">
          <div class="s10-copy">
            <h1 class="h-slide" style="font-size:38px;line-height:1.12;">Every complaint deserves a resolution.<br>Every recurring problem deserves an answer.</h1>

            <div class="s10-pillars">
              <div class="pil pil-lav">Resolve the customer.</div>
              <div class="pil pil-peach">Find the cause.</div>
              <div class="pil pil-green">Verify the improvement.</div>
            </div>

            <div class="ask-box">
              <div class="ask-label">THE PILOT ASK</div>
              <div class="ask-text">Give us eight weeks, a small pilot team and anonymised operational data. We&rsquo;ll bring the working system and the evidence.</div>
            </div>
          </div>

          <div class="s10-visual">
            <div class="yellow-halo-sm" aria-hidden="true"></div>
            <img src="{pouch_img}" alt="Sid's Farm A2 Milk pouch" class="pouch-close" />
          </div>
        </div>
        """,
        warm_tone=True,
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Sid's Farm &middot; Customer Resolution &amp; Operational Intelligence</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
<style>
  @page {{ size: 13.333in 7.5in; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  :root {{
    --warm-white: #FAF9F7;
    --pure-white: #FFFFFF;
    --yellow: #FBD880;
    --green-bg: #D8EDE2;
    --green-ink: #0F3D24;
    --lav-bg: #EAE6F8;
    --lav-ink: #2E2459;
    --peach-bg: #FBE3D3;
    --peach-ink: #6E2C12;
    --charcoal: #070608;
    --muted: #5A535C;
    --line: #E7E3DC;
    --red-bg: #FCE4DF;
    --red-ink: #C93B2B;
  }}
  body {{
    font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: #EAE7E0;
    color: var(--charcoal);
    -webkit-font-smoothing: antialiased;
  }}
  .slide {{
    width: 1280px;
    height: 720px;
    background: var(--warm-white);
    margin: 24px auto;
    padding: 36px 68px 40px;
    display: flex;
    flex-direction: column;
    position: relative;
    overflow: hidden;
    box-shadow: 0 22px 60px rgba(7,6,8,0.09);
  }}
  .slide-warm {{
    background: linear-gradient(155deg, #FAF9F7 0%, #FFFFFF 60%, #FAF7F1 100%);
  }}
  @media print {{
    body {{ background: var(--warm-white); }}
    .slide {{
      margin: 0;
      box-shadow: none;
      page-break-after: always;
      width: 13.333in;
      height: 7.5in;
    }}
    .deck-nav {{ display: none !important; }}
  }}
  body.present-mode {{
    background: #0D0C0F;
    overflow: hidden;
    height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  body.present-mode .slide {{
    display: none;
    margin: 0;
  }}
  body.present-mode .slide.is-active {{
    display: flex;
  }}

  /* Interactive viewer toolbar (screen only) */
  .deck-nav {{
    position: fixed;
    right: 22px;
    bottom: 20px;
    z-index: 100;
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(7, 6, 8, 0.9);
    color: #FFFFFF;
    padding: 8px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: 0 12px 30px rgba(0,0,0,0.22);
    backdrop-filter: blur(8px);
  }}
  .deck-nav button {{
    background: rgba(255,255,255,0.14);
    color: #FFFFFF;
    border: none;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
  }}
  .deck-nav button:hover {{ background: var(--yellow); color: var(--charcoal); }}

  /* Quiet Brand Header */
  .slide-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--line);
  }}
  .hdr-left {{ display: flex; align-items: center; gap: 10px; }}
  .sf-mark {{ position: relative; display: inline-flex; align-items: center; padding-left: 9px; }}
  .sf-sun {{
    position: absolute; left: 0; top: -2px; width: 20px; height: 16px;
    background: var(--yellow); border-radius: 56% 44% 58% 42%;
  }}
  .sf-text {{
    position: relative; z-index: 2; font-size: 13.5px; font-weight: 800;
    letter-spacing: 0.14em; color: var(--charcoal);
  }}
  .sec-sep {{ color: #B8B1A8; font-weight: 700; }}
  .sec-name {{ font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }}
  .pg-num {{ font-size: 13px; font-weight: 800; color: var(--charcoal); font-variant-numeric: tabular-nums; }}

  .slide-main {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding-top: 14px;
  }}

  .h-hero {{
    font-size: 60px; font-weight: 800; line-height: 1.04;
    letter-spacing: -0.03em; color: var(--charcoal);
  }}
  .h-slide {{
    font-size: 36px; font-weight: 800; line-height: 1.13;
    letter-spacing: -0.025em; color: var(--charcoal);
  }}

  /* Slide 1 */
  .s1-grid {{ display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 36px; align-items: center; height: 100%; }}
  .s1-sub {{ font-size: 20px; font-weight: 500; color: var(--muted); margin-top: 22px; line-height: 1.42; max-width: 500px; }}
  .s1-visual {{ position: relative; display: flex; align-items: center; justify-content: center; height: 520px; }}
  .yellow-halo {{
    position: absolute; width: 410px; height: 410px;
    background: var(--yellow); border-radius: 53% 47% 48% 52% / 49% 53% 47% 51%;
    opacity: 0.65;
  }}
  .pouch-hero {{ position: relative; z-index: 2; width: 395px; height: auto; object-fit: contain; }}

  /* Color pills */
  .pill-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .pill-lavender {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .pill-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .pill-yellow {{ background: var(--yellow); color: var(--charcoal); }}
  .pill-charcoal {{ background: var(--charcoal); color: #FFFFFF; }}

  /* Slide 2 */
  .s2-journey {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    margin-top: 26px; padding: 18px 24px; background: var(--pure-white);
    border-radius: 20px; border: 1px solid var(--line);
  }}
  .j-pill {{ flex: 1; text-align: center; font-size: 16px; font-weight: 800; padding: 14px 10px; border-radius: 14px; }}
  .flow-arr {{ font-size: 20px; font-weight: 800; color: var(--charcoal); }}
  .s2-split {{ display: grid; grid-template-columns: 0.92fr 1.08fr; gap: 28px; margin-top: 26px; align-items: stretch; }}
  .s2-scale-card {{
    background: var(--pure-white); border: 1px solid var(--line); border-radius: 22px;
    padding: 26px 28px; display: flex; flex-direction: column; justify-content: center;
  }}
  .scale-kicker {{ font-size: 11px; font-weight: 800; letter-spacing: 0.1em; color: var(--muted); }}
  .scale-num {{ font-size: 64px; font-weight: 800; letter-spacing: -0.03em; color: var(--charcoal); line-height: 1.05; margin-top: 6px; }}
  .scale-desc {{ font-size: 18px; font-weight: 700; color: var(--charcoal); margin-top: 4px; }}
  .scale-cite {{ font-size: 11.5px; color: var(--muted); margin-top: 12px; }}
  .s2-branch {{
    background: var(--pure-white); border: 1px solid var(--line); border-radius: 22px;
    padding: 26px; display: flex; flex-direction: column; justify-content: center; align-items: center;
  }}
  .branch-source {{ font-size: 15px; font-weight: 800; padding: 12px 24px; border-radius: 999px; }}
  .branch-lines {{
    display: grid; grid-template-columns: repeat(4, 1fr); width: 76%; height: 24px; margin-top: 12px;
    border-top: 2px solid #C8C1B8;
  }}
  .branch-lines span {{ border-left: 2px solid #C8C1B8; height: 100%; margin: 0 auto; width: 0; }}
  .q-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; width: 100%; margin-top: 6px; }}
  .q-node {{
    background: var(--charcoal); color: #FFFFFF; font-size: 14px; font-weight: 700;
    padding: 15px 10px; border-radius: 14px; text-align: center;
  }}
  .takeaway-bar {{
    margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--line);
    font-size: 17px; font-weight: 800; color: var(--charcoal);
  }}

  /* Slide 3 */
  .s3-hub {{ margin-top: 26px; display: flex; flex-direction: column; gap: 22px; }}
  .s3-origin {{
    align-self: center; display: inline-flex; align-items: center; gap: 14px;
    padding: 13px 26px; border-radius: 999px; font-size: 16px;
  }}
  .origin-tag {{ font-size: 10.5px; font-weight: 800; letter-spacing: 0.08em; opacity: 0.78; }}
  .s3-forks {{ display: grid; grid-template-columns: 1fr 1fr; gap: 26px; }}
  .fork-card {{
    background: var(--pure-white); border: 1px solid var(--line); border-radius: 24px;
    padding: 28px; display: flex; flex-direction: column; justify-content: space-between; gap: 26px;
  }}
  .fork-hdr {{ display: flex; align-items: center; gap: 14px; }}
  .fork-dot {{ width: 18px; height: 18px; border-radius: 50%; flex-shrink: 0; }}
  .dot-lavender {{ background: var(--lav-ink); }}
  .dot-peach {{ background: var(--peach-ink); }}
  .fork-eyebrow {{ font-size: 11px; font-weight: 800; letter-spacing: 0.08em; color: var(--muted); }}
  .fork-hdr h2 {{ font-size: 26px; font-weight: 800; margin-top: 2px; color: var(--charcoal); }}
  .fork-steps {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: nowrap; }}
  .st-chip {{ font-size: 13.5px; font-weight: 800; padding: 11px 13px; border-radius: 12px; white-space: nowrap; }}
  .ch-lavender {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .ch-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .ch-yellow {{ background: var(--yellow); color: var(--charcoal); }}
  .ch-charcoal {{ background: var(--charcoal); color: #FFFFFF; }}
  .ch-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .st-arr {{ font-weight: 800; color: var(--charcoal); font-size: 15px; }}

  /* Slide 4 */
  .moat-pill {{
    display: inline-block; width: fit-content; background: var(--charcoal); color: var(--yellow);
    font-size: 11px; font-weight: 800; letter-spacing: 0.1em; padding: 6px 14px;
    border-radius: 999px; margin-bottom: 12px;
  }}
  .chain-canvas {{
    margin-top: 26px; background: var(--pure-white); border: 1px solid var(--line);
    border-radius: 24px; padding: 28px 30px; display: flex; flex-direction: column; gap: 16px;
  }}
  .chain-row {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .c-node {{
    flex: 1; text-align: center; padding: 16px 8px; border-radius: 14px;
    font-size: 15px; font-weight: 800; white-space: nowrap;
  }}
  .c-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .c-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .c-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .c-arr {{ font-size: 16px; font-weight: 800; color: var(--charcoal); }}
  .chain-turn {{ text-align: right; font-size: 12px; font-weight: 700; color: var(--muted); padding-right: 12px; }}
  .memory-return {{ text-align: center; padding-top: 8px; border-top: 1px dashed var(--line); }}
  .ret-badge {{
    display: inline-block; background: var(--green-bg); color: var(--green-ink);
    font-size: 13px; font-weight: 800; padding: 7px 18px; border-radius: 999px;
  }}

  /* Slide 5 */
  .s5-stages {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 16px; }}
  .s5-st {{
    flex: 1; border-radius: 16px; padding: 12px 13px; display: flex; flex-direction: column; gap: 3px;
  }}
  .s5-st .st-idx {{ font-size: 10px; font-weight: 800; opacity: 0.7; }}
  .s5-st strong {{ font-size: 13.5px; font-weight: 800; letter-spacing: 0.04em; }}
  .s5-st span:last-child {{ font-size: 11.5px; line-height: 1.3; opacity: 0.92; }}
  .st-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .st-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .st-char {{ background: var(--charcoal); color: #FFFFFF; }}
  .st-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .st-ar {{ font-size: 16px; font-weight: 800; color: var(--charcoal); }}

  .walkthrough-bar {{
    margin-top: 14px; background: var(--pure-white); border: 1px solid var(--line);
    border-radius: 14px; padding: 9px 14px; display: flex; align-items: center; gap: 12px; font-size: 12.5px;
  }}
  .wk-badge {{ background: var(--yellow); color: var(--charcoal); font-size: 10.5px; font-weight: 800; padding: 4px 10px; border-radius: 999px; white-space: nowrap; }}
  .wk-story {{ color: var(--charcoal); }}

  .s5-screens {{ display: flex; align-items: center; gap: 10px; margin-top: 14px; flex: 1; }}
  .scr-frame {{
    flex: 1; background: var(--pure-white); border: 1px solid var(--line); border-radius: 16px;
    padding: 9px; display: flex; flex-direction: column; gap: 8px;
  }}
  .scr-hdr {{ display: flex; align-items: center; justify-content: space-between; font-size: 11px; font-weight: 700; color: var(--muted); padding: 0 4px; }}
  .scr-tag {{ padding: 3px 9px; border-radius: 999px; font-weight: 800; font-size: 11px; }}
  .tag-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .tag-red {{ background: var(--red-bg); color: var(--red-ink); }}
  .tag-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .scr-frame img {{ width: 100%; height: 215px; object-fit: contain; background: #FAF9F7; border-radius: 10px; border: 1px solid var(--line); }}
  .scr-ar {{ font-size: 18px; font-weight: 800; color: var(--charcoal); }}

  /* Slide 6 */
  .bench-tag {{ font-size: 11px; font-weight: 800; letter-spacing: 0.1em; color: var(--muted); margin-bottom: 8px; }}
  .s6-hero {{ display: grid; grid-template-columns: 1.45fr 0.75fr; gap: 20px; margin-top: 20px; }}
  .s6-bar-card {{
    background: var(--pure-white); border: 1px solid var(--line); border-radius: 22px;
    padding: 24px 28px; display: flex; flex-direction: column; justify-content: center; gap: 18px;
  }}
  .bar-card-hdr {{ display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--muted); font-weight: 700; }}
  .bar-card-hdr strong {{ background: var(--green-bg); color: var(--green-ink); padding: 4px 12px; border-radius: 999px; font-size: 12px; }}
  .macro-row {{ display: grid; grid-template-columns: 145px 1fr 78px; align-items: center; gap: 14px; font-size: 15px; }}
  .m-track {{ height: 28px; background: #EFECE6; border-radius: 999px; overflow: hidden; }}
  .m-fill {{ height: 100%; border-radius: 999px; }}
  .m-base {{ background: #9B958E; }}
  .m-ver {{ background: #196B42; }}
  .m-val {{ font-size: 20px; font-weight: 800; text-align: right; font-variant-numeric: tabular-nums; }}
  .m-val-green {{ color: var(--green-ink); }}
  .s6-metrics-side {{ display: flex; flex-direction: column; gap: 14px; }}
  .m-card {{ flex: 1; border-radius: 20px; padding: 18px 22px; display: flex; flex-direction: column; justify-content: center; }}
  .m-card-char {{ background: var(--pure-white); border: 1px solid var(--line); }}
  .m-card-risk {{ background: var(--red-bg); }}
  .m-big {{ font-size: 36px; font-weight: 800; color: var(--charcoal); line-height: 1.05; }}
  .m-big-red {{ color: var(--red-ink); }}
  .m-sub {{ font-size: 13px; font-weight: 600; color: var(--muted); margin-top: 4px; }}
  .m-card-risk .m-sub {{ color: var(--red-ink); }}
  .arch-strip {{
    margin-top: 20px; background: var(--pure-white); border: 1px solid var(--line);
    border-radius: 18px; padding: 16px 20px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }}
  .ab {{ flex: 1; text-align: center; font-size: 13px; font-weight: 800; padding: 11px 8px; border-radius: 12px; }}
  .ab-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .ab-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .ab-char {{ background: var(--charcoal); color: #FFFFFF; }}
  .ab-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .ab-ar {{ font-weight: 800; color: var(--charcoal); }}
  .method-note {{ margin-top: 14px; font-size: 11.5px; color: var(--muted); line-height: 1.42; }}

  /* Slide 7 */
  .s7-converge {{
    margin-top: 22px; background: var(--pure-white); border: 1px solid var(--line);
    border-radius: 22px; padding: 22px 26px; display: grid; grid-template-columns: 1.1fr auto 0.85fr auto 1.05fr;
    align-items: center; gap: 16px;
  }}
  .streams-left {{ display: flex; flex-direction: column; gap: 10px; }}
  .stream-box {{ padding: 11px 16px; border-radius: 12px; font-size: 14px; font-weight: 800; }}
  .conv-arrows {{ font-size: 24px; font-weight: 800; color: var(--charcoal); }}
  .iq-core {{
    background: var(--charcoal); color: #FFFFFF; border-radius: 18px; padding: 28px 18px;
    text-align: center; display: flex; flex-direction: column; gap: 4px;
  }}
  .iq-core strong {{ font-size: 20px; color: var(--yellow); }}
  .iq-core span {{ font-size: 12px; color: #D4CFC7; }}
  .out-box {{
    background: var(--green-bg); color: var(--green-ink); border-radius: 16px;
    padding: 22px 18px; font-size: 15px; font-weight: 800; line-height: 1.38;
  }}
  .s7-steps {{ display: flex; align-items: center; gap: 12px; margin-top: 18px; }}
  .s7-st {{
    flex: 1; background: var(--pure-white); border: 1px solid var(--line); border-radius: 16px;
    padding: 15px 18px; display: flex; flex-direction: column; gap: 3px;
  }}
  .s7-st-green {{ background: var(--green-bg); border-color: transparent; color: var(--green-ink); }}
  .s7-st .st-num {{ font-size: 11px; font-weight: 800; opacity: 0.7; }}
  .s7-st strong {{ font-size: 15px; }}
  .s7-st span:last-child {{ font-size: 12.5px; opacity: 0.85; }}
  .cost-band {{
    margin-top: 18px; background: var(--charcoal); color: #FFFFFF; border-radius: 18px;
    padding: 16px 24px; display: flex; align-items: center; justify-content: space-between; gap: 20px;
  }}
  .cost-eq {{ font-size: 19px; font-weight: 800; color: var(--yellow); white-space: nowrap; }}
  .cost-eq sub {{ font-size: 12px; font-weight: 700; }}
  .cost-note {{ font-size: 13px; color: #E7E3DC; text-align: right; }}

  /* Slide 8 */
  .timeline-4 {{ display: flex; align-items: stretch; gap: 10px; margin-top: 22px; }}
  .timeline-4 .st-ar {{ align-self: center; }}
  .gate-card {{ flex: 1; border-radius: 20px; padding: 20px 18px; display: flex; flex-direction: column; gap: 8px; }}
  .g-yellow {{ background: var(--yellow); color: var(--charcoal); }}
  .g-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .g-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .g-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .g-wk {{ font-size: 11.5px; font-weight: 800; letter-spacing: 0.06em; }}
  .g-body {{ font-size: 14px; font-weight: 600; line-height: 1.38; }}
  .targets-header {{ margin-top: 24px; font-size: 11px; font-weight: 800; letter-spacing: 0.1em; color: var(--muted); }}
  .hero-3nums {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 10px; }}
  .h3-item {{ background: var(--pure-white); border: 1px solid var(--line); border-radius: 20px; padding: 20px 22px; }}
  .h3-green {{ background: var(--green-bg); border-color: transparent; color: var(--green-ink); }}
  .h3-val {{ font-size: 40px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.05; }}
  .h3-lbl {{ font-size: 14.5px; font-weight: 800; margin-top: 6px; }}
  .h3-sub {{ font-size: 12px; opacity: 0.8; margin-top: 4px; line-height: 1.35; }}

  /* Slide 9 */
  .s9-split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin-top: 26px; }}
  .res-panel {{ border-radius: 24px; padding: 28px 30px; }}
  .res-sids {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .res-team {{ background: var(--green-bg); color: var(--green-ink); }}
  .res-title {{ font-size: 12px; font-weight: 800; letter-spacing: 0.1em; margin-bottom: 18px; }}
  .res-rows {{ display: flex; flex-direction: column; gap: 18px; }}
  .res-item {{ background: rgba(255,255,255,0.86); border-radius: 16px; padding: 14px 20px; display: flex; align-items: baseline; gap: 18px; color: var(--charcoal); }}
  .res-num {{ font-size: 28px; font-weight: 800; min-width: 125px; }}
  .res-lbl {{ font-size: 15px; font-weight: 600; color: var(--muted); }}

  /* Slide 10 */
  .s10-grid {{ display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 36px; align-items: center; height: 100%; }}
  .s10-pillars {{ display: flex; gap: 10px; margin-top: 26px; }}
  .pil {{ flex: 1; padding: 15px 10px; border-radius: 16px; font-size: 14.5px; font-weight: 800; text-align: center; white-space: nowrap; }}
  .pil-lav {{ background: var(--lav-bg); color: var(--lav-ink); }}
  .pil-peach {{ background: var(--peach-bg); color: var(--peach-ink); }}
  .pil-green {{ background: var(--green-bg); color: var(--green-ink); }}
  .ask-box {{
    margin-top: 26px; background: var(--charcoal); color: #FFFFFF; border-radius: 22px; padding: 22px 26px;
  }}
  .ask-label {{ font-size: 11px; font-weight: 800; letter-spacing: 0.1em; color: var(--yellow); }}
  .ask-text {{ font-size: 18.5px; font-weight: 600; line-height: 1.42; margin-top: 6px; }}
  .s10-visual {{ position: relative; display: flex; align-items: center; justify-content: center; height: 480px; }}
  .yellow-halo-sm {{
    position: absolute; width: 340px; height: 340px;
    background: var(--yellow); border-radius: 50%; opacity: 0.6;
  }}
  .pouch-close {{ position: relative; z-index: 2; width: 325px; height: auto; object-fit: contain; }}
</style>
</head>
<body>
<div class="deck-nav" role="toolbar" aria-label="Presentation controls">
  <button type="button" id="btnPrev" title="Previous Slide (Left Arrow)">&larr;</button>
  <span id="slidePos">Scroll &middot; 10 Slides</span>
  <button type="button" id="btnNext" title="Next Slide (Right Arrow)">&rarr;</button>
  <button type="button" id="btnMode">Present</button>
</div>
{"".join([s1, s2, s3, s4, s5, s6, s7, s8, s9, s10])}
<script>
  const slides = Array.from(document.querySelectorAll('.slide'));
  const posEl = document.getElementById('slidePos');
  const btnMode = document.getElementById('btnMode');
  let cur = 0;
  let presenting = false;
  function sync() {{
    slides.forEach((s, i) => s.classList.toggle('is-active', i === cur));
    posEl.textContent = presenting ? `${{cur + 1}} / ${{slides.length}}` : 'Scroll · 10 Slides';
    btnMode.textContent = presenting ? 'All Slides' : 'Present';
  }}
  btnMode.addEventListener('click', () => {{
    presenting = !presenting;
    document.body.classList.toggle('present-mode', presenting);
    sync();
  }});
  document.getElementById('btnPrev').addEventListener('click', () => {{
    cur = Math.max(0, cur - 1);
    if (!presenting) slides[cur].scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    sync();
  }});
  document.getElementById('btnNext').addEventListener('click', () => {{
    cur = Math.min(slides.length - 1, cur + 1);
    if (!presenting) slides[cur].scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    sync();
  }});
  document.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowRight' || e.key === ' ') {{
      if (presenting || e.key === 'ArrowRight') {{ e.preventDefault(); cur = Math.min(slides.length - 1, cur + 1); sync(); }}
    }} else if (e.key === 'ArrowLeft') {{
      e.preventDefault(); cur = Math.max(0, cur - 1); sync();
    }} else if (e.key === 'Escape' && presenting) {{
      presenting = false; document.body.classList.remove('present-mode'); sync();
    }}
  }});
</script>
</body>
</html>
"""
    out = DOCS_DIR / "ResolveIQ_Sids_Farm_Pitch_Deck.html"
    out.write_text(html, encoding="utf-8")
    return out


# ==============================================================================
# NATIVE EDITABLE 16:9 PPTX BUILDER (PowerPoint / Google Slides / Canva Import)
# ==============================================================================

def build_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    WARM_WHITE = RGBColor(250, 249, 247)
    PURE_WHITE = RGBColor(255, 255, 255)
    CHARCOAL = RGBColor(7, 6, 8)
    MUTED = RGBColor(90, 83, 92)
    LINE = RGBColor(231, 227, 220)
    YELLOW = RGBColor(251, 216, 128)
    GREEN_BG = RGBColor(216, 237, 226)
    GREEN_INK = RGBColor(15, 61, 36)
    LAV_BG = RGBColor(234, 230, 248)
    LAV_INK = RGBColor(46, 36, 89)
    PEACH_BG = RGBColor(251, 227, 211)
    PEACH_INK = RGBColor(110, 44, 18)
    RED_BG = RGBColor(252, 228, 223)
    RED_INK = RGBColor(201, 59, 43)

    def paint_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = WARM_WHITE
        bg.line.fill.background()

    def add_hdr(slide, page_no: int, section: str):
        paint_bg(slide)
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.72), Inches(0.36), Inches(0.24), Inches(0.20))
        dot.fill.solid(); dot.fill.fore_color.rgb = YELLOW; dot.line.fill.background()

        lb = slide.shapes.add_textbox(Inches(0.84), Inches(0.31), Inches(2.6), Inches(0.32))
        lp = lb.text_frame.paragraphs[0]
        lp.text = f"SID'S FARM   ·   {section.upper()}"
        lp.font.size = Pt(11); lp.font.bold = True; lp.font.color.rgb = CHARCOAL

        rb = slide.shapes.add_textbox(Inches(11.6), Inches(0.31), Inches(1.0), Inches(0.32))
        rp = rb.text_frame.paragraphs[0]; rp.alignment = PP_ALIGN.RIGHT
        rp.text = f"{page_no:02d}"
        rp.font.size = Pt(12); rp.font.bold = True; rp.font.color.rgb = CHARCOAL

        rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.72), Inches(0.74), Inches(11.89), Inches(0.014))
        rule.fill.solid(); rule.fill.fore_color.rgb = LINE; rule.line.fill.background()

    def add_heading(slide, text: str, x=0.72, y=0.95, w=11.9, size=31):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(0.95))
        tf = tb.text_frame; tf.word_wrap = True
        p = tf.paragraphs[0]; p.text = text
        p.font.size = Pt(size); p.font.bold = True; p.font.color.rgb = CHARCOAL

    def add_pill(slide, x, y, w, h, text: str, bg_rgb: RGBColor, fg_rgb: RGBColor, size=13, bold=True, align=PP_ALIGN.CENTER, border=False):
        sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.adjustments[0] = 0.18
        sh.fill.solid(); sh.fill.fore_color.rgb = bg_rgb
        if border:
            sh.line.color.rgb = LINE; sh.line.width = Pt(1)
        else:
            sh.line.fill.background()
        tf = sh.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = Inches(0.12); tf.margin_right = Inches(0.12)
        p = tf.paragraphs[0]; p.alignment = align
        p.text = text; p.font.size = Pt(size); p.font.bold = bold; p.font.color.rgb = fg_rgb
        return sh

    def add_takeaway(slide, text: str, y=6.62):
        rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.72), Inches(y - 0.1), Inches(11.89), Inches(0.012))
        rule.fill.solid(); rule.fill.fore_color.rgb = LINE; rule.line.fill.background()
        tb = slide.shapes.add_textbox(Inches(0.72), Inches(y), Inches(11.9), Inches(0.45))
        p = tb.text_frame.paragraphs[0]
        p.text = text; p.font.size = Pt(15); p.font.bold = True; p.font.color.rgb = CHARCOAL

    # ---- SLIDE 1: Cover ----
    s1 = prs.slides.add_slide(blank); add_hdr(s1, 1, "Opening")
    halo = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(7.75), Inches(1.55), Inches(4.5), Inches(4.5))
    halo.fill.solid(); halo.fill.fore_color.rgb = YELLOW; halo.line.fill.background()
    s1.shapes.add_picture(str(POUCH_PATH), Inches(7.85), Inches(1.18), width=Inches(4.3))
    tb1 = s1.shapes.add_textbox(Inches(0.72), Inches(2.2), Inches(6.2), Inches(3.2))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "When one pouch\ngoes missing."; p.font.size = Pt(50); p.font.bold = True; p.font.color.rgb = CHARCOAL
    p2 = tf1.add_paragraph(); p2.text = "ResolveIQ — Customer Resolution & Operational Intelligence."; p2.font.size = Pt(18); p2.font.color.rgb = MUTED; p2.space_before = Pt(18)

    # ---- SLIDE 2: Problem ----
    s2 = prs.slides.add_slide(blank); add_hdr(s2, 2, "Problem")
    add_heading(s2, "One complaint crosses the entire operation.")
    journey = ["Farm", "Processing", "Batch", "Delivery", "Doorstep"]
    for i, st in enumerate(journey):
        add_pill(s2, 0.72 + i * 2.46, 1.88, 2.02, 0.72, st, PEACH_BG, PEACH_INK, size=14)
        if i < 4:
            ar = s2.shapes.add_textbox(Inches(2.74 + i * 2.46), Inches(1.98), Inches(0.44), Inches(0.5))
            ap = ar.text_frame.paragraphs[0]; ap.alignment = PP_ALIGN.CENTER; ap.text = "→"; ap.font.size = Pt(18); ap.font.bold = True; ap.font.color.rgb = CHARCOAL

    sc_card = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.72), Inches(2.95), Inches(5.15), Inches(3.3))
    sc_card.adjustments[0] = 0.08; sc_card.fill.solid(); sc_card.fill.fore_color.rgb = PURE_WHITE
    sc_card.line.color.rgb = LINE; sc_card.line.width = Pt(1)
    tf2 = sc_card.text_frame; tf2.word_wrap = True; tf2.margin_left = Inches(0.32); tf2.margin_top = Inches(0.32)
    pk = tf2.paragraphs[0]; pk.text = "OPERATING SCALE"; pk.font.size = Pt(10); pk.font.bold = True; pk.font.color.rgb = MUTED
    pn = tf2.add_paragraph(); pn.text = "30,000"; pn.font.size = Pt(52); pn.font.bold = True; pn.font.color.rgb = CHARCOAL; pn.space_before = Pt(4)
    pd = tf2.add_paragraph(); pd.text = "daily ordering customers in Hyderabad"; pd.font.size = Pt(16); pd.font.bold = True; pd.font.color.rgb = CHARCOAL
    pc = tf2.add_paragraph(); pc.text = "Sid's Farm management, October 2026 · www.impactonnet.com"; pc.font.size = Pt(10.5); pc.font.color.rgb = MUTED; pc.space_before = Pt(12)

    br_card = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.15), Inches(2.95), Inches(6.46), Inches(3.3))
    br_card.adjustments[0] = 0.08; br_card.fill.solid(); br_card.fill.fore_color.rgb = PURE_WHITE
    br_card.line.color.rgb = LINE; br_card.line.width = Pt(1)
    add_pill(s2, 7.68, 3.32, 3.4, 0.56, "One doorstep complaint arrives", LAV_BG, LAV_INK, size=13)
    for idx, q in enumerate(["Which order?", "Which batch?", "Which delivery?", "Which policy?"]):
        add_pill(s2, 6.40 + idx * 1.52, 4.75, 1.40, 0.85, q, CHARCOAL, PURE_WHITE, size=11.5)
    add_takeaway(s2, "Every complaint is a customer issue. Some are also operational signals.")

    # ---- SLIDE 3: Solution ----
    s3 = prs.slides.add_slide(blank); add_hdr(s3, 3, "Solution")
    add_heading(s3, "Resolve the family. Protect the next family.")
    add_pill(s3, 4.35, 1.85, 4.63, 0.62, "One customer complaint enters customer care", LAV_BG, LAV_INK, size=13)

    for col_x, title, ey, steps in [
        (0.72, "Resolve the family.", "FOR THIS HOME", [("Understand", LAV_BG, LAV_INK), ("Verify", PEACH_BG, PEACH_INK), ("Recommend", CHARCOAL, PURE_WHITE), ("Approve", GREEN_BG, GREEN_INK)]),
        (6.82, "Protect the next family.", "FOR THE OPERATION", [("Detect", YELLOW, CHARCOAL), ("Investigate", PEACH_BG, PEACH_INK), ("Correct", CHARCOAL, PURE_WHITE), ("Verify", GREEN_BG, GREEN_INK)]),
    ]:
        box = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(col_x), Inches(2.8), Inches(5.78), Inches(3.45))
        box.adjustments[0] = 0.08; box.fill.solid(); box.fill.fore_color.rgb = PURE_WHITE; box.line.color.rgb = LINE
        tb = s3.shapes.add_textbox(Inches(col_x + 0.3), Inches(3.05), Inches(5.1), Inches(1.1))
        p0 = tb.text_frame.paragraphs[0]; p0.text = ey; p0.font.size = Pt(10); p0.font.bold = True; p0.font.color.rgb = MUTED
        p1 = tb.text_frame.add_paragraph(); p1.text = title; p1.font.size = Pt(24); p1.font.bold = True; p1.font.color.rgb = CHARCOAL; p1.space_before = Pt(4)
        for si, (stxt, sbg, sfg) in enumerate(steps):
            add_pill(s3, col_x + 0.28 + si * 1.33, 4.65, 1.24, 0.66, stxt, sbg, sfg, size=11)
    add_takeaway(s3, "Two coordinated outcomes from a single intake — immediate family care and upstream prevention.")

    # ---- SLIDE 4: USP ----
    s4 = prs.slides.add_slide(blank); add_hdr(s4, 4, "USP")
    add_pill(s4, 0.72, 0.96, 3.6, 0.36, "DAIRY-SPECIFIC OPERATIONAL MEMORY", CHARCOAL, YELLOW, size=10)
    add_heading(s4, "A ticketing system remembers the complaint.\nResolveIQ remembers what the business learned.", y=1.42, size=29)

    box4 = s4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.72), Inches(2.65), Inches(11.89), Inches(3.6))
    box4.adjustments[0] = 0.06; box4.fill.solid(); box4.fill.fore_color.rgb = PURE_WHITE; box4.line.color.rgb = LINE
    row1 = [("Customer", LAV_BG, LAV_INK), ("Complaint", LAV_BG, LAV_INK), ("Order", PEACH_BG, PEACH_INK), ("Product", PEACH_BG, PEACH_INK), ("Batch", PEACH_BG, PEACH_INK), ("QA", PEACH_BG, PEACH_INK)]
    for i, (lbl, bgc, fgc) in enumerate(row1):
        add_pill(s4, 1.0 + i * 1.92, 3.02, 1.70, 0.78, lbl, bgc, fgc, size=13)
    row2 = [("Route", PEACH_BG, PEACH_INK), ("Delivery", PEACH_BG, PEACH_INK), ("Verified investigation", GREEN_BG, GREEN_INK), ("Root cause", GREEN_BG, GREEN_INK), ("Corrective action", GREEN_BG, GREEN_INK)]
    for i, (lbl, bgc, fgc) in enumerate(row2):
        add_pill(s4, 1.0 + i * 2.31, 4.35, 2.08, 0.78, lbl, bgc, fgc, size=12)
    add_pill(s4, 2.4, 5.45, 8.5, 0.48, "↺  Feeds forward automatically into future complaint triage & QA alerts", GREEN_BG, GREEN_INK, size=11.5)
    add_takeaway(s4, "Every verified incident strengthens the next investigation.")

    # ---- SLIDE 5: Demo ----
    s5 = prs.slides.add_slide(blank); add_hdr(s5, 5, "Demo")
    add_heading(s5, "From a customer's words to an accountable decision.", size=30)
    stages5 = [
        ("01 UNDERSTAND\nTelugu/Hindi/English + photo", LAV_BG, LAV_INK),
        ("02 VERIFY\nOrder, product, batch & delivery", PEACH_BG, PEACH_INK),
        ("03 DECIDE\nApplicable policy & evidence", CHARCOAL, PURE_WHITE),
        ("04 APPROVE\nAgent or QA responsibility", GREEN_BG, GREEN_INK),
        ("05 LEARN\nRecurring signal investigated", GREEN_BG, GREEN_INK),
    ]
    for i, (txt, bgc, fgc) in enumerate(stages5):
        add_pill(s5, 0.72 + i * 2.4, 1.85, 2.24, 0.92, txt, bgc, fgc, size=10.5, align=PP_ALIGN.LEFT)

    add_pill(s5, 0.72, 2.95, 11.89, 0.42, "LIVE WALKTHROUGH: Sour milk in Telugu-English + photo -> linked to BAT-PLANTED-001 -> routed to QA -> batch cluster surfaced", PURE_WHITE, CHARCOAL, size=11, align=PP_ALIGN.LEFT, border=True)

    for idx, (tag, fn, bgc, fgc) in enumerate([
        ("1 · /customer — Intake & photo", CUST_SHOT, LAV_BG, LAV_INK),
        ("2 · /agent — Staff conclusion & QA draft", AGENT_SHOT, RED_BG, RED_INK),
        ("3 · /ops — Cluster alert surfaced", OPS_SHOT, GREEN_BG, GREEN_INK),
    ]):
        x = 0.72 + idx * 4.05
        add_pill(s5, x, 3.55, 3.8, 0.36, tag, bgc, fgc, size=10.5, align=PP_ALIGN.LEFT)
        s5.shapes.add_picture(str(fn), Inches(x), Inches(4.0), width=Inches(3.8))

    # ---- SLIDE 6: Proof ----
    s6 = prs.slides.add_slide(blank); add_hdr(s6, 6, "Proof")
    add_heading(s6, "The improvement is measurable. The decisions remain controlled.", size=29)
    add_pill(s6, 0.72, 1.85, 7.6, 2.65, "", PURE_WHITE, CHARCOAL, border=True)
    tb6 = s6.shapes.add_textbox(Inches(1.0), Inches(2.0), Inches(7.1), Inches(0.45))
    tp6 = tb6.text_frame.paragraphs[0]; tp6.text = "SYNTHETIC HELD-OUT BENCHMARK (538 TEST CASES) · +67.2 PTS MACRO-F1 (~3.61× BASELINE)"
    tp6.font.size = Pt(10); tp6.font.bold = True; tp6.font.color.rgb = MUTED

    # Keyword bar 25.7%
    add_pill(s6, 1.0, 2.65, 1.65, 0.55, "Keyword  25.7%", RGBColor(155, 149, 142), PURE_WHITE, size=11)
    # ResolveIQ bar 92.9%
    add_pill(s6, 1.0, 3.45, 6.2, 0.65, "ResolveIQ Pipeline   92.9% Category Macro-F1", RGBColor(25, 107, 66), PURE_WHITE, size=13)

    add_pill(s6, 8.6, 1.85, 4.0, 1.22, "92.2%\nReported overall accuracy (538 cases)", PURE_WHITE, CHARCOAL, size=14, align=PP_ALIGN.LEFT, border=True)
    add_pill(s6, 8.6, 3.25, 4.0, 1.25, "100%\nCritical QA routing in tested safety cases", RED_BG, RED_INK, size=14, align=PP_ALIGN.LEFT)

    arch5 = [("AI Gateway", LAV_BG, LAV_INK), ("Context Resolver", PEACH_BG, PEACH_INK), ("Policy Engine", CHARCOAL, PURE_WHITE), ("Human Approval", GREEN_BG, GREEN_INK), ("Operational Intelligence", GREEN_BG, GREEN_INK)]
    for i, (txt, bgc, fgc) in enumerate(arch5):
        add_pill(s6, 0.72 + i * 2.41, 4.88, 2.25, 0.72, txt, bgc, fgc, size=11.5)

    tb6n = s6.shapes.add_textbox(Inches(0.72), Inches(5.9), Inches(11.9), Inches(0.85))
    tf6n = tb6n.text_frame; tf6n.word_wrap = True
    p6n = tf6n.paragraphs[0]
    p6n.text = "Evaluated on the 538-case held-out split inside the 2,200-case synthetic corpus (separate from the 400-interaction seed dataset; never merged). 2/2 planted incidents recalled; 0 negative-control false alerts. Synthetic results only — not live Sid's Farm production numbers."
    p6n.font.size = Pt(11); p6n.font.color.rgb = MUTED

    # ---- SLIDE 7: Integration & Cost ----
    s7 = prs.slides.add_slide(blank); add_hdr(s7, 7, "Integration")
    add_heading(s7, "Add intelligence. Don't replace the systems that already work.")
    for i, st in enumerate(["Orders & subscriptions", "Delivery & proof of delivery", "Batch QA & policy records"]):
        add_pill(s7, 0.72, 1.92 + i * 0.75, 3.55, 0.58, st, PEACH_BG, PEACH_INK, size=12)
    add_pill(s7, 4.75, 2.15, 3.1, 1.65, "ResolveIQ\nEvidence & Policy Layer", CHARCOAL, YELLOW, size=14)
    add_pill(s7, 8.35, 2.15, 4.26, 1.65, "Approved updates & operational\nintelligence returned to teams", GREEN_BG, GREEN_INK, size=13)

    for i, (st, bgc, fgc) in enumerate([
        ("01 · CSV / secure export (Pilot start)", PURE_WHITE, CHARCOAL),
        ("02 · Read-only APIs & webhooks", PURE_WHITE, CHARCOAL),
        ("03 · Approved write-back (After security sign-off)", GREEN_BG, GREEN_INK),
    ]):
        add_pill(s7, 0.72 + i * 4.05, 4.35, 3.78, 0.92, st, bgc, fgc, size=12, border=(bgc == PURE_WHITE))

    add_pill(s7, 0.72, 5.65, 11.89, 0.92, "C_monthly = C_hosting + C_AI + C_storage + C_monitoring   |   Integration & setup priced separately as one-time effort. Helpdesk stays intact.", CHARCOAL, YELLOW, size=13.5, align=PP_ALIGN.LEFT)

    # ---- SLIDE 8: Execution ----
    s8 = prs.slides.add_slide(blank); add_hdr(s8, 8, "Execution")
    add_heading(s8, "Eight weeks. Four gates. Evidence before scale.")
    gates = [
        ("WEEKS 1–2 · SHADOW\nBaseline, live observation & zero auto-decisions.", YELLOW, CHARCOAL),
        ("WEEKS 3–4 · ASSIST\nAgents & QA use context + approved reply drafts.", LAV_BG, LAV_INK),
        ("WEEKS 5–6 · DETECT\nCalibrated batch & route alerts (~5-min technical trigger).", PEACH_BG, PEACH_INK),
        ("WEEKS 7–8 · PROVE\nCompare baseline vs assisted & make scale decision.", GREEN_BG, GREEN_INK),
    ]
    for i, (txt, bgc, fgc) in enumerate(gates):
        add_pill(s8, 0.72 + i * 3.03, 1.92, 2.8, 1.62, txt, bgc, fgc, size=12, align=PP_ALIGN.LEFT)

    th = s8.shapes.add_textbox(Inches(0.72), Inches(3.82), Inches(11.0), Inches(0.35))
    thp = th.text_frame.paragraphs[0]; thp.text = "PROPOSED PILOT MONITORING TARGETS (NOT MEASURED RESULTS)"; thp.font.size = Pt(10.5); thp.font.bold = True; thp.font.color.rgb = MUTED

    for i, (val, bgc, fgc) in enumerate([
        ("20–25%\nActive handling time reduction\n(40–50% fewer clicks · 50–75% faster prep)", PURE_WHITE, CHARCOAL),
        ("≥ 95%\nComplete-claim first response\nwithin applicable policy SLA", PURE_WHITE, CHARCOAL),
        ("≥ 99%\nAutomatic order / batch\nlinkage precision target", GREEN_BG, GREEN_INK),
    ]):
        add_pill(s8, 0.72 + i * 4.05, 4.22, 3.78, 1.95, val, bgc, fgc, size=14, align=PP_ALIGN.LEFT, border=(bgc == PURE_WHITE))

    fn8 = s8.shapes.add_textbox(Inches(0.72), Inches(6.42), Inches(11.9), Inches(0.5))
    fn8p = fn8.text_frame.paragraphs[0]; fn8p.text = "Alert generation within ~5 minutes of crossing a threshold is a technical target — not a promise that QA lab investigation finishes in 5 minutes."; fn8p.font.size = Pt(11); fn8p.font.color.rgb = MUTED

    # ---- SLIDE 9: Resources ----
    s9 = prs.slides.add_slide(blank); add_hdr(s9, 9, "Resources")
    add_heading(s9, "A small team. A controlled start. A measurable outcome.")
    for col_x, hdr_txt, bgc, items in [
        (0.72, "FROM SID'S FARM", PEACH_BG, [("400–500", "Historical anonymised complaints"), ("3–5", "Support agent participants"), ("3", "CX, QA and IT / data owners")]),
        (6.82, "FROM OUR TEAM", GREEN_BG, [("8 weeks", "Controlled pilot evaluation"), ("55–65h", "Estimated coordination effort (assumption)"), ("1 city", "Initial Hyderabad pilot scope")]),
    ]:
        panel = s9.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(col_x), Inches(1.92), Inches(5.78), Inches(4.3))
        panel.adjustments[0] = 0.06; panel.fill.solid(); panel.fill.fore_color.rgb = bgc; panel.line.fill.background()
        ht = s9.shapes.add_textbox(Inches(col_x + 0.3), Inches(2.12), Inches(4.5), Inches(0.35))
        htp = ht.text_frame.paragraphs[0]; htp.text = hdr_txt; htp.font.size = Pt(11); htp.font.bold = True; htp.font.color.rgb = CHARCOAL
        for idx, (num, desc) in enumerate(items):
            add_pill(s9, col_x + 0.3, 2.6 + idx * 1.15, 5.18, 0.92, f"{num}   —   {desc}", PURE_WHITE, CHARCOAL, size=14, align=PP_ALIGN.LEFT)
    add_takeaway(s9, "Read-only first. Human-approved always. No system replacement.")

    # ---- SLIDE 10: Closing ----
    s10 = prs.slides.add_slide(blank); add_hdr(s10, 10, "Closing")
    add_heading(s10, "Every complaint deserves a resolution.\nEvery recurring problem deserves an answer.", y=1.1, w=7.4, size=33)
    halo10 = s10.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.6), Inches(1.65), Inches(3.8), Inches(3.8))
    halo10.fill.solid(); halo10.fill.fore_color.rgb = YELLOW; halo10.line.fill.background()
    s10.shapes.add_picture(str(POUCH_PATH), Inches(8.75), Inches(1.4), width=Inches(3.45))

    for i, (txt, bgc, fgc) in enumerate([
        ("Resolve the customer.", LAV_BG, LAV_INK),
        ("Find the cause.", PEACH_BG, PEACH_INK),
        ("Verify the improvement.", GREEN_BG, GREEN_INK),
    ]):
        add_pill(s10, 0.72 + i * 2.52, 2.9, 2.36, 0.88, txt, bgc, fgc, size=13)

    add_pill(
        s10,
        0.72,
        4.25,
        7.35,
        1.75,
        "THE PILOT ASK\nGive us eight weeks, a small pilot team and anonymised operational data. We'll bring the working system and the evidence.",
        CHARCOAL,
        PURE_WHITE,
        size=15,
        align=PP_ALIGN.LEFT,
    )

    out = DOCS_DIR / "ResolveIQ_Sids_Farm_Pitch_Deck.pptx"
    prs.save(str(out))
    return out


if __name__ == "__main__":
    h = build_html()
    p = build_pptx()
    print("HTML:", h)
    print("PPTX:", p)
