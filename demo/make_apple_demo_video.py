"""Apple-Grade 60fps Product Film Studio for Sid's Farm ResolveIQ.

Cinematography upgrades over raw screen recordings:
  1. 60 FPS smooth H.264 output (1920x1080, CRF 16, yuv420p, +faststart).
  2. ZERO cropped/sliced webpage edges:
     - Establishing & transition shots display the complete macOS browser window
       centered inside a clean studio stage (all 4 rounded corners + shadow visible).
     - Act I (/customer) isolates the live 2x-Retina Phone Device cleanly beside
       crisp kinetic Apple editorial typography on a Sid's Farm #DFF7FF/#FFFFFF stage.
     - Act II (/agent) & Act III (/ops) use Apple Depth-of-Field Rack Focus:
       surrounding columns soften with a subtle Gaussian blur while the active panel
       lifts cleanly forward with sharp focus and ambient elevation.
  3. True pixel-exact cursor targeting inside every stage + smooth arrive-settle-click
     micro-spring feedback and #FBD880/#78AFBF dual ripples.
  4. Zero tacky bottom-left overlay pills covering UI controls.
"""

import io
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE_URL = "http://127.0.0.1:5173"
ROOT_DIR = Path(__file__).resolve().parent.parent
LEAK_IMG = ROOT_DIR / "data" / "synthetic_v3" / "images" / "leaking_pouch.png"
OUT_VIDEO = ROOT_DIR / "docs" / "ResolveIQ_SidsFarm_Demo.mp4"

FPS = 60
OUT_W, OUT_H = 1920, 1080
VP_W, VP_H = 1440, 810
WIN_SCALE = 0.92
CHROME_H = 38


def ease_in_out_quart(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 8 * t * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 4) / 2


def ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 if t >= 1.0 else 1.0 - pow(2.0, -10.0 * t)


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def natural_cursor(
    c0: tuple[float, float], c1: tuple[float, float], t: float, bend: float = 16.0
) -> tuple[float, float]:
    k = ease_in_out_cubic(t)
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    dist = (dx * dx + dy * dy) ** 0.5
    if dist < 18:
        return (c0[0] + dx * k, c0[1] + dy * k)
    nx, ny = -dy / dist, dx / dist
    arc = bend * 4.0 * k * (1.0 - k)
    return (c0[0] + dx * k + nx * arc, c0[1] + dy * k + ny * arc)


def find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    winget = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    for p in winget.rglob("ffmpeg.exe"):
        return str(p)
    raise RuntimeError("ffmpeg.exe not found")


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


FONT_URL = load_font(13, bold=True)


def draw_pointer(
    img: Image.Image,
    cx: float | None,
    cy: float | None,
    press_scale: float = 1.0,
    ripple: float | None = None,
) -> Image.Image:
    if cx is None or cy is None:
        return img
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    if ripple is not None and 0.0 <= ripple <= 1.0:
        r1 = 10 + 44 * ease_out_expo(ripple)
        a1 = int(235 * (1.0 - ripple))
        d.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline=(251, 216, 128, a1), width=4)
        r2 = 5 + 26 * ease_out_expo(ripple)
        a2 = int(195 * (1.0 - ripple))
        d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=(120, 175, 191, a2), width=3)
        d.ellipse([cx - r2 * 0.55, cy - r2 * 0.55, cx + r2 * 0.55, cy + r2 * 0.55], fill=(251, 216, 128, int(a1 * 0.3)))

    s = press_scale
    raw = [(0, 0), (0, 29), (7.5, 22.5), (13.5, 34), (17.5, 32), (11.5, 20.5), (21, 20.5)]
    pts = [(cx + px * s, cy + py * s) for px, py in raw]
    sh = [(px + 2, py + 4) for px, py in pts]
    d.polygon(sh, fill=(7, 6, 8, 70))
    d.polygon(pts, fill=(7, 6, 8, 255), outline=(255, 255, 255, 255), width=2)
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


# ---------------------------------------------------------------------------
# Full macOS Studio Window (ALL 4 rounded corners always cleanly visible!)
# ---------------------------------------------------------------------------
WIN_W = int(OUT_W * WIN_SCALE)  # 1766
CONTENT_H = int(WIN_W * (VP_H / VP_W))  # 993
WIN_H = CHROME_H + CONTENT_H
if WIN_H > OUT_H - 44:
    CONTENT_H = OUT_H - 44 - CHROME_H
    WIN_W = int(CONTENT_H * (VP_W / VP_H))
    WIN_H = CHROME_H + CONTENT_H
WX0 = (OUT_W - WIN_W) // 2
WY0 = (OUT_H - WIN_H) // 2

_SHELL_CACHE: dict[str, tuple[Image.Image, Image.Image]] = {}


def get_full_window_shell(route_path: str) -> tuple[Image.Image, Image.Image]:
    if route_path in _SHELL_CACHE:
        return _SHELL_CACHE[route_path]
    canvas = Image.new("RGB", (OUT_W, OUT_H), (244, 241, 235))
    ov = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    for sp, a in [(24, 12), (12, 22), (4, 34)]:
        d.rounded_rectangle(
            [WX0 - sp, WY0 - sp + 10, WX0 + WIN_W + sp, WY0 + WIN_H + sp + 10],
            radius=22 + sp // 2,
            fill=(7, 6, 8, a),
        )
    d.rounded_rectangle([WX0, WY0, WX0 + WIN_W, WY0 + WIN_H], radius=18, fill=(255, 255, 255, 255))
    d.rounded_rectangle([WX0, WY0, WX0 + WIN_W, WY0 + CHROME_H + 10], radius=18, fill=(250, 249, 247, 255))
    d.line([WX0, WY0 + CHROME_H, WX0 + WIN_W, WY0 + CHROME_H], fill=(230, 226, 218, 255), width=1)
    for idx, col in enumerate([(238, 107, 96, 255), (245, 190, 79, 255), (97, 197, 84, 255)]):
        cx = WX0 + 20 + idx * 18
        cy = WY0 + CHROME_H // 2
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=col)

    pill_w = 340
    px0 = WX0 + (WIN_W - pill_w) // 2
    d.rounded_rectangle([px0, WY0 + 7, px0 + pill_w, WY0 + CHROME_H - 7], radius=12, fill=(242, 239, 233, 255))
    d.text((px0 + 68, WY0 + 11), f"sidsfarm.resolveiq.demo{route_path}", font=FONT_URL, fill=(74, 64, 75, 255))

    base = Image.alpha_composite(canvas.convert("RGBA"), ov).convert("RGB")
    mask = Image.new("L", (WIN_W, CONTENT_H), 255)
    md = ImageDraw.Draw(mask)
    md.rectangle([0, CONTENT_H - 18, WIN_W, CONTENT_H], fill=0)
    md.pieslice([0, CONTENT_H - 36, 36, CONTENT_H], 90, 180, fill=255)
    md.pieslice([WIN_W - 36, CONTENT_H - 36, WIN_W, CONTENT_H], 0, 90, fill=255)
    md.rectangle([18, CONTENT_H - 18, WIN_W - 18, CONTENT_H], fill=255)
    _SHELL_CACHE[route_path] = (base, mask)
    return _SHELL_CACHE[route_path]


def vp_to_stage(vx: float, vy: float) -> tuple[float, float]:
    sx = WIN_W / VP_W
    sy = CONTENT_H / VP_H
    return (WX0 + vx * sx, WY0 + CHROME_H + vy * sy)


def render_full_stage(
    app_img: Image.Image,
    route_path: str,
    cur_vp: tuple[float, float] | None = None,
    press: float = 1.0,
    ripple: float | None = None,
    focus_rect_vp: tuple[float, float, float, float] | None = None,
    focus_strength: float = 0.0,
    precomputed_blur: Image.Image | None = None,
) -> Image.Image:
    """Render full macOS browser window with optional Apple Depth-of-Field rack focus."""
    base, mask = get_full_window_shell(route_path)
    resized = app_img.resize((WIN_W, CONTENT_H), Image.Resampling.BILINEAR)

    if focus_rect_vp and focus_strength > 0.02:
        # Rack-focus: blend sharp resized into softened/dimmed background, keeping focus_rect sharp + lifted!
        blur_bg = precomputed_blur or ImageEnhance.Brightness(
            resized.filter(ImageFilter.GaussianBlur(7))
        ).enhance(0.92)
        bg_layer = Image.blend(resized, blur_bg, focus_strength)

        rx, ry, rw, rh = focus_rect_vp
        sx, sy = WIN_W / VP_W, CONTENT_H / VP_H
        x0, y0 = max(0, int(rx * sx)), max(0, int(ry * sy))
        x1, y1 = min(WIN_W, int((rx + rw) * sx)), min(CONTENT_H, int((ry + rh) * sy))

        sharp_crop = resized.crop((x0, y0, x1, y1))
        # Subtle elevated shadow around focused panel
        ov_focus = Image.new("RGBA", (WIN_W, CONTENT_H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(ov_focus)
        a_sh = int(42 * focus_strength)
        fd.rounded_rectangle([x0 - 8, y0 - 4, x1 + 8, y1 + 10], radius=22, fill=(7, 6, 8, a_sh))
        bg_layer = Image.alpha_composite(bg_layer.convert("RGBA"), ov_focus).convert("RGB")
        bg_layer.paste(sharp_crop, (x0, y0))
        composed_content = bg_layer
    else:
        composed_content = resized

    out = base.copy()
    out.paste(composed_content, (WX0, WY0 + CHROME_H), mask)

    if cur_vp:
        cx, cy = vp_to_stage(cur_vp[0], cur_vp[1])
        out = draw_pointer(out, cx, cy, press, ripple)
    return out


# ---------------------------------------------------------------------------
# Isolated Apple Phone Hero Stage (Zero cut-off left-column words!)
# ---------------------------------------------------------------------------
def build_phone_stage_bg(page, headline_idx: int) -> Image.Image:
    """Render serene Sid's Farm left-editorial stage for the isolated live Phone device."""
    titles = [
        ("01 · CUSTOMER CARE", "ANY LANGUAGE.<br/>ZERO WORDS LOST.", "Write in Telugu, Hindi, Hinglish, or English. Your exact statement is preserved verbatim."),
        ("01 · CUSTOMER CARE", "PHOTO VERIFIED.<br/>ORDER GROUNDED.", "EXIF metadata is stripped automatically and linked strictly to verified OMS records."),
        ("01 · CUSTOMER CARE", "INSTANT CASE.<br/>HUMAN REVIEW.", "Every claim routes cleanly with transparent status—never autonomous refunds."),
    ]
    tag, hl, sub = titles[headline_idx]
    html = f"""<!doctype html>
<html><head>
<link href="https://fonts.googleapis.com/css2?family=Assistant:wght@400;600;700&family=Oswald:wght@600;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: #FAF9F7; color: #070608; font-family: 'Assistant', sans-serif;
    position: relative;
  }}
  .blob-right {{
    position: absolute; right: 110px; top: 85px; width: 820px; height: 910px;
    border-radius: 52% 48% 46% 54%/44% 52% 48% 56%;
    background: #DFF7FF;
  }}
  .blob-warm {{
    position: absolute; left: -120px; bottom: -140px; width: 520px; height: 480px;
    border-radius: 45% 55% 60% 40%; background: #F5EEE7;
  }}
  .left {{
    position: absolute; left: 130px; top: 270px; width: 760px;
  }}
  .logo {{ position: relative; display: inline-flex; align-items: center; gap: 14px; margin-bottom: 34px; }}
  .pebble {{ position: absolute; left: -10px; top: -7px; width: 40px; height: 32px; border-radius: 48% 52% 60% 40%; background: #FBD880; }}
  .brand {{ position: relative; z-index: 2; font-size: 24px; font-weight: 700; letter-spacing: 0.14em; }}
  .pill {{ display: inline-block; background: #FBD880; color: #332502; padding: 8px 20px; border-radius: 999px; font-size: 13px; font-weight: 700; letter-spacing: 0.12em; margin-bottom: 24px; }}
  h1 {{ font-family: 'Oswald', sans-serif; font-size: 68px; font-weight: 700; line-height: 1.06; letter-spacing: 0.03em; color: #070608; }}
  p {{ margin-top: 24px; font-size: 24px; line-height: 1.48; color: #4A404B; max-width: 660px; }}
</style></head>
<body>
  <div class="blob-warm"></div>
  <div class="blob-right"></div>
  <div class="left">
    <div class="logo"><div class="pebble"></div><span class="brand">SID&rsquo;S FARM · RESOLVEIQ</span></div><br/>
    <div class="pill">{tag}</div>
    <h1>{hl}</h1>
    <p>{sub}</p>
  </div>
</body></html>"""
    page.set_viewport_size({"width": OUT_W, "height": OUT_H})
    page.set_content(html, wait_until="networkidle")
    return Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB").resize(
        (OUT_W, OUT_H), Image.Resampling.LANCZOS
    )


def render_isolated_phone_frame(
    stage_bg: Image.Image,
    phone_img: Image.Image,
    phone_box_vp: dict,
    cur_vp: tuple[float, float] | None = None,
    press: float = 1.0,
    ripple: float | None = None,
) -> Image.Image:
    """Composite the live Phone Device capture cleanly on the right studio stage at crisp 1.24x scale."""
    scale = 1.24
    pw = int(phone_box_vp["width"] * scale)
    ph = int(phone_box_vp["height"] * scale)
    px = 1190
    py = (OUT_H - ph) // 2

    # Soft shadow under phone
    out = stage_bg.copy().convert("RGBA")
    sh = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for sp, a in [(26, 14), (14, 24), (5, 36)]:
        sd.rounded_rectangle([px - sp, py - sp + 12, px + pw + sp, py + ph + sp + 12], radius=54 + sp // 2, fill=(7, 6, 8, a))
    out = Image.alpha_composite(out, sh)

    resized_phone = phone_img.resize((pw, ph), Image.Resampling.BILINEAR).convert("RGBA")
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, ph], radius=46, fill=255)
    out.paste(resized_phone, (px, py), mask)

    final = out.convert("RGB")
    if cur_vp:
        cx = px + (cur_vp[0] - phone_box_vp["x"]) * scale
        cy = py + (cur_vp[1] - phone_box_vp["y"]) * scale
        final = draw_pointer(final, cx, cy, press, ripple)
    return final


# ---------------------------------------------------------------------------
# Kinetic Apple Keynote Title / Closing Cards
# ---------------------------------------------------------------------------
def render_kinetic_card_frames(
    page, tag: str, lines: list[str], sub: str, total_frames: int, write_fn
) -> tuple[Image.Image, Image.Image]:
    spans = " ".join(f'<span class="w" id="w{i}">{w}</span>' for i, w in enumerate(lines))
    html = f"""<!doctype html>
<html><head>
<link href="https://fonts.googleapis.com/css2?family=Assistant:wght@400;600;700&family=Oswald:wght@600;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: #FFFFFF; color: #070608; font-family: 'Assistant', sans-serif;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    position: relative;
  }}
  .blob-l {{ position: absolute; left: -140px; top: -120px; width: 540px; height: 500px; border-radius: 52% 48% 46% 54%; background: #DFF7FF; }}
  .blob-r {{ position: absolute; right: -120px; bottom: -140px; width: 580px; height: 520px; border-radius: 44% 56% 48% 52%; background: #F5EEE7; }}
  .logo {{ position: relative; display: inline-flex; align-items: center; gap: 16px; margin-bottom: 34px; opacity: 0; transform: translateY(18px); }}
  .pebble {{ position: absolute; left: -12px; top: -8px; width: 46px; height: 38px; border-radius: 48% 52% 60% 40%; background: #FBD880; }}
  .brand {{ position: relative; z-index: 2; font-size: 32px; font-weight: 700; letter-spacing: 0.16em; color: #070608; }}
  .prod {{ font-size: 20px; font-weight: 600; color: #4A404B; border-left: 1px solid #D4CFC7; padding-left: 16px; }}
  .pill {{ background: #FBD880; color: #332502; padding: 8px 22px; border-radius: 999px; font-size: 14px; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; margin-bottom: 24px; opacity: 0; transform: translateY(16px); }}
  h1 {{ font-family: 'Oswald', sans-serif; font-size: 78px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; line-height: 1.08; text-align: center; max-width: 1320px; }}
  .w {{ display: inline-block; margin: 0 9px; opacity: 0; transform: translateY(30px); }}
  p {{ margin-top: 26px; font-size: 26px; color: #4A404B; text-align: center; max-width: 980px; line-height: 1.45; opacity: 0; transform: translateY(16px); }}
  .footer {{ position: absolute; bottom: 44px; font-size: 14px; letter-spacing: 0.1em; text-transform: uppercase; color: #6A616B; }}
</style></head>
<body>
  <div class="blob-l"></div><div class="blob-r"></div>
  <div class="logo" id="logo"><div class="pebble"></div><span class="brand">SID&rsquo;S FARM</span><span class="prod">ResolveIQ</span></div>
  <div class="pill" id="pill">{tag}</div>
  <h1>{spans}</h1>
  <p id="sub">{sub}</p>
  <div class="footer">Concept Demo &middot; Synthetic Data &middot; Deterministic Policy &amp; QA</div>
  <script>
    window.setFrameProgress = (p) => {{
      const ease = (x) => {{ x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); }};
      const show = (el, start, span) => {{
        const k = ease((p - start) / span);
        el.style.opacity = k;
        el.style.transform = `translateY(${{(1 - k) * 24}}px)`;
      }};
      show(document.getElementById('logo'), 0.0, 0.22);
      show(document.getElementById('pill'), 0.08, 0.22);
      const ws = document.querySelectorAll('.w');
      ws.forEach((w, idx) => show(w, 0.14 + idx * 0.09, 0.22));
      show(document.getElementById('sub'), 0.42, 0.26);
    }};
  </script>
</body></html>"""
    page.set_viewport_size({"width": OUT_W, "height": OUT_H})
    page.set_content(html, wait_until="networkidle")

    anim_frames = min(65, int(total_frames * 0.50))
    first_img = last_img = None
    for i in range(anim_frames):
        page.evaluate(f"window.setFrameProgress({i / max(1, anim_frames - 1)})")
        im = Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB").resize((OUT_W, OUT_H), Image.Resampling.BILINEAR)
        if first_img is None:
            first_img = im
        last_img = im
        write_fn(im)

    assert last_img is not None and first_img is not None
    hold_frames = total_frames - anim_frames
    last_out = last_img
    for i in range(hold_frames):
        s = 1.0 + 0.025 * (i / max(1, hold_frames - 1))
        cw, ch = int(OUT_W / s), int(OUT_H / s)
        x0, y0 = (OUT_W - cw) // 2, (OUT_H - ch) // 2
        last_out = last_img.crop((x0, y0, x0 + cw, y0 + ch)).resize((OUT_W, OUT_H), Image.Resampling.BILINEAR)
        write_fn(last_out)
    return first_img, last_out


def emit_dissolve(img_a: Image.Image, img_b: Image.Image, frames: int, write_fn) -> None:
    for i in range(frames):
        write_fn(Image.blend(img_a, img_b, ease_in_out_cubic(i / max(1, frames - 1))))


def elem_center(locator) -> tuple[float, float]:
    box = locator.bounding_box()
    if not box:
        return (VP_W / 2, VP_H / 2)
    return (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def main() -> None:
    ffmpeg = find_ffmpeg()
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{OUT_W}x{OUT_H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(OUT_VIDEO),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def write_frame(img: Image.Image) -> None:
        assert proc.stdin is not None
        proc.stdin.write(img.tobytes())

    def snap(page) -> Image.Image:
        return Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB")

    def snap_loc(loc) -> Image.Image:
        return Image.open(io.BytesIO(loc.screenshot(type="png"))).convert("RGB")

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_PATH, headless=True)
        context = browser.new_context(viewport={"width": VP_W, "height": VP_H}, device_scale_factor=1.5)
        card_page = context.new_page()
        app_page = context.new_page()

        # Pre-render the 3 Phone Stage editorial backdrops cleanly
        stage_bg_0 = build_phone_stage_bg(card_page, 0)
        stage_bg_1 = build_phone_stage_bg(card_page, 1)
        stage_bg_2 = build_phone_stage_bg(card_page, 2)

        # ------------------------------------------------------------------
        # SHOT 1 (0:00-0:02.6): Kinetic Opening Card
        # ------------------------------------------------------------------
        _, last_open = render_kinetic_card_frames(
            card_page,
            tag="Sid's Farm Complaint Intelligence",
            lines=["Pure", "dairy", "deserves", "pure", "truth."],
            sub="Multilingual customer care connected to deterministic policy and QA.",
            total_frames=155,
            write_fn=write_frame,
        )

        # Load /customer -> cross-dissolve directly into Isolated Live Phone Stage!
        app_page.goto(f"{BASE_URL}/customer", wait_until="networkidle")
        app_page.wait_for_timeout(1200)
        phone_loc = app_page.locator('div.max-w-\\[390px\\]').first
        phone_box = phone_loc.bounding_box()
        assert phone_box is not None
        phone_img0 = snap_loc(phone_loc)

        attach_btn = app_page.locator('button[aria-label="Attach photo"]')
        pt_attach = elem_center(attach_btn)
        start_cur = (phone_box["x"] + 90, phone_box["y"] + 240)

        f_ph0 = render_isolated_phone_frame(stage_bg_0, phone_img0, phone_box, start_cur)
        emit_dissolve(last_open, f_ph0, 28, write_frame)

        # ------------------------------------------------------------------
        # SHOT 2 (0:03-0:12): Act I — Isolated Live Phone (Zero clipped text!)
        # ------------------------------------------------------------------
        # Glide smoothly to Attach Photo -> settle -> click press + ripple
        for i in range(42):
            cx, cy = natural_cursor(start_cur, pt_attach, i / 41.0, bend=18.0)
            write_frame(render_isolated_phone_frame(stage_bg_0, phone_img0, phone_box, (cx, cy)))
        for s in range(22):
            press = 0.82 if 6 <= s < 12 else 1.0
            rip = (s - 9) / 12.0 if s >= 9 else None
            write_frame(render_isolated_phone_frame(stage_bg_0, phone_img0, phone_box, pt_attach, press, rip))

        # Attach real leak photo -> cross-dissolve editorial copy to "PHOTO VERIFIED"
        app_page.locator('input[type="file"]').set_input_files(str(LEAK_IMG))
        app_page.wait_for_timeout(350)
        phone_img_photo = snap_loc(phone_loc)
        input_box = app_page.locator('input[aria-label="Complaint message"]')
        pt_input = elem_center(input_box)

        f_p_a = render_isolated_phone_frame(stage_bg_0, phone_img0, phone_box, pt_attach)
        f_p_b = render_isolated_phone_frame(stage_bg_1, phone_img_photo, phone_box, pt_attach)
        emit_dissolve(f_p_a, f_p_b, 20, write_frame)

        for i in range(28):
            cx, cy = natural_cursor(pt_attach, pt_input, i / 27.0, bend=-10.0)
            write_frame(render_isolated_phone_frame(stage_bg_1, phone_img_photo, phone_box, (cx, cy)))
        for s in range(16):
            press = 0.84 if 4 <= s < 9 else 1.0
            rip = (s - 7) / 8.0 if s >= 7 else None
            write_frame(render_isolated_phone_frame(stage_bg_1, phone_img_photo, phone_box, pt_input, press, rip))

        # Fluid 60fps typing animation (2 frames per character, 4 on spaces -> natural human cadence)
        complaint = "Milk pouch leak ayindi, order 12345 lo one packet only."
        input_box.click()
        cur_type = (pt_input[0] + 64, pt_input[1] + 20)
        for idx in range(1, len(complaint) + 1):
            input_box.fill(complaint[:idx])
            ph_im = snap_loc(phone_loc)
            reps = 4 if complaint[idx - 1] in (" ", ",") else 2
            fr = render_isolated_phone_frame(stage_bg_1, ph_im, phone_box, cur_type)
            for _ in range(reps):
                write_frame(fr)

        # Glide to Send & click dead-center
        send_btn = app_page.locator('button[aria-label="Send message"]')
        pt_send = elem_center(send_btn)
        ph_typed = snap_loc(phone_loc)
        for i in range(26):
            cx, cy = natural_cursor(cur_type, pt_send, i / 25.0, bend=-10.0)
            write_frame(render_isolated_phone_frame(stage_bg_1, ph_typed, phone_box, (cx, cy)))
        for s in range(20):
            press = 0.82 if 5 <= s < 10 else 1.0
            rip = (s - 8) / 11.0 if s >= 8 else None
            write_frame(render_isolated_phone_frame(stage_bg_1, ph_typed, phone_box, pt_send, press, rip))

        send_btn.click()
        app_page.wait_for_selector("text=CASE-CHAT-", timeout=15000)
        app_page.wait_for_timeout(450)
        ph_sent = snap_loc(phone_loc)
        img_cust_full = snap(app_page)

        f_s_a = render_isolated_phone_frame(stage_bg_1, ph_typed, phone_box, pt_send)
        f_s_b = render_isolated_phone_frame(stage_bg_2, ph_sent, phone_box, pt_send)
        emit_dissolve(f_s_a, f_s_b, 22, write_frame)
        for _ in range(75):
            write_frame(f_s_b)

        # ------------------------------------------------------------------
        # SHOT 3: Smooth Pull-Back to Full macOS Window -> Click Agent Workspace
        # ------------------------------------------------------------------
        agent_nav = app_page.locator('button:has-text("Agent Workspace")')
        pt_agent_nav = elem_center(agent_nav)
        f_cust_wide = render_full_stage(img_cust_full, "/customer", (phone_box["x"] + 160, 420))
        emit_dissolve(f_s_b, f_cust_wide, 26, write_frame)

        for i in range(44):
            cx, cy = natural_cursor((phone_box["x"] + 160, 420), pt_agent_nav, i / 43.0, bend=24.0)
            write_frame(render_full_stage(img_cust_full, "/customer", (cx, cy)))
        for s in range(22):
            press = 0.82 if 6 <= s < 11 else 1.0
            rip = (s - 9) / 12.0 if s >= 9 else None
            write_frame(render_full_stage(img_cust_full, "/customer", pt_agent_nav, press, rip))

        agent_nav.click()
        app_page.wait_for_selector("text=WORK QUEUE", timeout=15000)
        app_page.wait_for_timeout(1200)
        img_ag0 = snap(app_page)
        emit_dissolve(
            render_full_stage(img_cust_full, "/customer", pt_agent_nav),
            render_full_stage(img_ag0, "/agent", pt_agent_nav),
            24,
            write_frame,
        )

        # ------------------------------------------------------------------
        # SHOT 4: Act II — Agent Workspace with Depth-of-Field Rack Focus
        # ------------------------------------------------------------------
        leak_row = app_page.locator('aside button:has-text("Milk pouch leak ayindi")').first
        if leak_row.count() > 0:
            pt_row = elem_center(leak_row)
            for i in range(36):
                cx, cy = natural_cursor(pt_agent_nav, pt_row, i / 35.0, bend=-20.0)
                write_frame(render_full_stage(img_ag0, "/agent", (cx, cy)))
            for s in range(20):
                press = 0.82 if 5 <= s < 10 else 1.0
                rip = (s - 8) / 11.0 if s >= 8 else None
                write_frame(render_full_stage(img_ag0, "/agent", pt_row, press, rip))
            leak_row.click()
            app_page.wait_for_timeout(1000)
        else:
            pt_row = (175, 360)

        img_ag_sel = snap(app_page)
        blur_ag_sel = ImageEnhance.Brightness(
            img_ag_sel.resize((WIN_W, CONTENT_H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(7))
        ).enhance(0.92)

        center_box = app_page.locator("main").first.bounding_box()
        assert center_box is not None
        c_rect = (center_box["x"], center_box["y"], center_box["width"], center_box["height"])
        c_mid = (center_box["x"] + center_box["width"] / 2, 340)

        # Smoothly rack-focus onto Center 4-Class Evidence column!
        for i in range(38):
            t = i / 37.0
            cx, cy = natural_cursor(pt_row, c_mid, t, bend=-16.0)
            write_frame(render_full_stage(img_ag_sel, "/agent", (cx, cy), 1.0, None, c_rect, ease_in_out_cubic(t), blur_ag_sel))

        # Liquid 60fps smooth scroll down 4-Class Evidence (55 frames!)
        for step in range(1, 56):
            k = ease_in_out_cubic(step / 55.0)
            scroll_y = int(285 * k)
            app_page.evaluate(f"() => {{ const m = document.querySelector('main'); if (m) m.scrollTop = {scroll_y}; }}")
            s_img = snap(app_page)
            write_frame(render_full_stage(s_img, "/agent", (c_mid[0], 340 + 110 * k), 1.0, None, c_rect, 1.0))

        img_ag_scr = snap(app_page)
        blur_ag_scr = ImageEnhance.Brightness(
            img_ag_scr.resize((WIN_W, CONTENT_H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(7))
        ).enhance(0.92)

        right_aside = app_page.locator("aside").nth(1).bounding_box()
        assert right_aside is not None
        r_rect = (right_aside["x"], right_aside["y"], right_aside["width"], right_aside["height"])
        approve_btn = app_page.locator('button:has-text("Approve")').first
        pt_approve = elem_center(approve_btn)

        # Rack-focus crossfade from Center Evidence to Right Decision & Policy panel -> click Approve!
        for i in range(44):
            t = i / 43.0
            k = ease_in_out_cubic(t)
            cx, cy = natural_cursor((c_mid[0], 450), pt_approve, t, bend=-14.0)
            # Blend focus rect smoothly by fading out center then fading in right
            if t < 0.4:
                fr = render_full_stage(img_ag_scr, "/agent", (cx, cy), 1.0, None, c_rect, 1.0 - t / 0.4, blur_ag_scr)
            else:
                fr = render_full_stage(img_ag_scr, "/agent", (cx, cy), 1.0, None, r_rect, (t - 0.4) / 0.6, blur_ag_scr)
            write_frame(fr)

        for s in range(22):
            press = 0.82 if 6 <= s < 11 else 1.0
            rip = (s - 9) / 12.0 if s >= 9 else None
            write_frame(render_full_stage(img_ag_scr, "/agent", pt_approve, press, rip, r_rect, 1.0, blur_ag_scr))

        approve_btn.click()
        app_page.wait_for_timeout(850)
        img_ag_done = snap(app_page)

        # Release rack-focus cleanly to show green SIMULATED_SENT toast -> glide up to Ops & QA tab
        ops_nav = app_page.locator('button:has-text("Ops & QA")')
        pt_ops_nav = elem_center(ops_nav)
        for i in range(44):
            t = i / 43.0
            cx, cy = natural_cursor(pt_approve, pt_ops_nav, t, bend=20.0)
            write_frame(render_full_stage(img_ag_done, "/agent", (cx, cy), 1.0, None, r_rect, max(0.0, 1.0 - t * 1.4)))
        for s in range(22):
            press = 0.82 if 6 <= s < 11 else 1.0
            rip = (s - 9) / 12.0 if s >= 9 else None
            write_frame(render_full_stage(img_ag_done, "/agent", pt_ops_nav, press, rip))

        # ------------------------------------------------------------------
        # SHOT 5: Act III — Ops & QA Control Tower
        # ------------------------------------------------------------------
        ops_nav.click()
        app_page.wait_for_selector("text=OPERATIONS & QA CONTROL TOWER", timeout=15000)
        app_page.wait_for_selector('button:has-text("Investigate")', timeout=15000)
        app_page.wait_for_timeout(600)
        img_ops0 = snap(app_page)
        emit_dissolve(
            render_full_stage(img_ag_done, "/agent", pt_ops_nav),
            render_full_stage(img_ops0, "/ops", pt_ops_nav),
            24,
            write_frame,
        )

        # Hold wide view over KPI cards & dual charts while cursor drifts gently
        for i in range(75):
            cx, cy = natural_cursor(pt_ops_nav, (VP_W / 2 - 40, 320), i / 74.0, bend=-16.0)
            write_frame(render_full_stage(img_ops0, "/ops", (cx, cy)))

        # Smooth 55-frame scroll down to Exposure-Normalized Incident Alerts
        for step in range(1, 56):
            k = ease_in_out_cubic(step / 55.0)
            scroll_y = int(340 * k)
            app_page.evaluate(f"() => {{ const sc = document.querySelector('div.overflow-y-auto'); if (sc) sc.scrollTop = {scroll_y}; }}")
            s_img = snap(app_page)
            write_frame(render_full_stage(s_img, "/ops", (VP_W / 2 - 40, 320 + 130 * k)))

        img_ops_tbl = snap(app_page)
        blur_ops_tbl = ImageEnhance.Brightness(
            img_ops_tbl.resize((WIN_W, CONTENT_H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(7))
        ).enhance(0.92)
        inv_btn = app_page.locator('button:has-text("Investigate")').first
        pt_inv = elem_center(inv_btn)
        tbl_rect = (40, pt_inv[1] - 130, VP_W - 80, 260)

        # Rack-focus onto Incident Alerts table row & click Investigate!
        for i in range(40):
            t = i / 39.0
            cx, cy = natural_cursor((VP_W / 2 - 40, 450), pt_inv, t, bend=-12.0)
            write_frame(render_full_stage(img_ops_tbl, "/ops", (cx, cy), 1.0, None, tbl_rect, ease_in_out_cubic(t), blur_ops_tbl))
        for s in range(22):
            press = 0.82 if 6 <= s < 11 else 1.0
            rip = (s - 9) / 12.0 if s >= 9 else None
            write_frame(render_full_stage(img_ops_tbl, "/ops", pt_inv, press, rip, tbl_rect, 1.0, blur_ops_tbl))

        inv_btn.click()
        app_page.wait_for_timeout(850)
        img_inv = snap(app_page)
        emit_dissolve(
            render_full_stage(img_ops_tbl, "/ops", pt_inv),
            render_full_stage(img_inv, "/ops", pt_inv),
            20,
            write_frame,
        )
        for i in range(80):
            cx, cy = natural_cursor(pt_inv, (VP_W / 2, 380), i / 79.0, bend=12.0)
            write_frame(render_full_stage(img_inv, "/ops", (cx, cy)))

        # ------------------------------------------------------------------
        # SHOT 6: Closing Apple Keynote Finale
        # ------------------------------------------------------------------
        f_end_stage = render_full_stage(img_inv, "/ops", (VP_W / 2, 380))
        white = Image.new("RGB", (OUT_W, OUT_H), (255, 255, 255))
        emit_dissolve(f_end_stage, white, 24, write_frame)
        render_kinetic_card_frames(
            card_page,
            tag="Sid's Farm · ResolveIQ",
            lines=["Every", "complaint.", "Preserved.", "Verified.", "Learned", "from."],
            sub="Multilingual Care · Deterministic Policy · Exposure-Normalized QA",
            total_frames=160,
            write_fn=write_frame,
        )

        browser.close()

    assert proc.stdin is not None
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed ({ret}): {stderr}")
    print(f"APPLE 60FPS FILM GENERATED: {OUT_VIDEO} ({OUT_VIDEO.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
