"""Screen-Studio / Apple-Keynote Live Product Film for Sid's Farm ResolveIQ.

Design principles:
  - Camera pans the floating macOS browser window across a clean #F5F2EC studio
    backdrop so the active region (Phone, 4-Class Evidence, Policy Panel, Ops Table)
    stays centered in the 1920x1080 frame with zero awkward text slicing.
  - Every cursor target uses exact post-layout DOM bounding_box() coordinates.
  - Natural wrist motion: gentle curve -> brief settle beat -> press-down -> dual ripple.
  - Smooth 32-frame eased DOM scrolling & realistic typing cadence.
"""

import io
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE_URL = "http://127.0.0.1:5173"
ROOT_DIR = Path(__file__).resolve().parent.parent
LEAK_IMG = ROOT_DIR / "data" / "synthetic_v3" / "images" / "leaking_pouch.png"
OUT_VIDEO = ROOT_DIR / "docs" / "ResolveIQ_SidsFarm_Demo.mp4"

FPS = 30
OUT_W, OUT_H = 1920, 1080
VP_W, VP_H = 1440, 810


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - pow(1 - t, 3)


def natural_cursor_pos(
    c0: tuple[float, float], c1: tuple[float, float], t: float, bend: float = 18.0
) -> tuple[float, float]:
    """Smooth human-like pointer arc with gentle S-curve wrist easing."""
    k = ease_in_out(t)
    dx = c1[0] - c0[0]
    dy = c1[1] - c0[1]
    dist = (dx * dx + dy * dy) ** 0.5
    if dist < 20:
        return (c0[0] + dx * k, c0[1] + dy * k)
    # Subtle perpendicular offset peaking at mid-travel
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


FONT_PILL_TITLE = load_font(17, bold=True)
FONT_PILL_SUB = load_font(15, bold=False)
FONT_URL = load_font(13, bold=True)

_CHROME_CACHE: dict[tuple[str, int, int], tuple[Image.Image, Image.Image, int]] = {}


def get_window_shell(route_path: str, win_w: int, content_h: int) -> tuple[Image.Image, Image.Image, int]:
    """Build cached RGBA macOS window shell + content rounded mask for a given size & URL."""
    key = (route_path, win_w, content_h)
    if key in _CHROME_CACHE:
        return _CHROME_CACHE[key]

    chrome_h = 38
    pad = 28
    shell_w = win_w + pad * 2
    shell_h = chrome_h + content_h + pad * 2
    shell = Image.new("RGBA", (shell_w, shell_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(shell)

    wx0, wy0 = pad, pad
    for sp, alpha in [(22, 14), (12, 24), (4, 36)]:
        d.rounded_rectangle(
            [wx0 - sp, wy0 - sp + 10, wx0 + win_w + sp, wy0 + chrome_h + content_h + sp + 10],
            radius=22 + sp // 2,
            fill=(7, 6, 8, alpha),
        )
    d.rounded_rectangle(
        [wx0, wy0, wx0 + win_w, wy0 + chrome_h + content_h],
        radius=18,
        fill=(255, 255, 255, 255),
    )
    d.rounded_rectangle(
        [wx0, wy0, wx0 + win_w, wy0 + chrome_h + 12],
        radius=18,
        fill=(250, 249, 247, 255),
    )
    d.line([wx0, wy0 + chrome_h, wx0 + win_w, wy0 + chrome_h], fill=(230, 226, 218, 255), width=1)
    for idx, col in enumerate([(238, 107, 96, 255), (245, 190, 79, 255), (97, 197, 84, 255)]):
        cx = wx0 + 20 + idx * 18
        cy = wy0 + chrome_h // 2
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=col)

    pill_w = min(350, win_w - 180)
    px0 = wx0 + (win_w - pill_w) // 2
    d.rounded_rectangle(
        [px0, wy0 + 7, px0 + pill_w, wy0 + chrome_h - 7],
        radius=12,
        fill=(242, 239, 233, 255),
    )
    d.text((px0 + 68, wy0 + 11), f"sidsfarm.resolveiq.demo{route_path}", font=FONT_URL, fill=(74, 64, 75, 255))

    mask = Image.new("L", (win_w, content_h), 255)
    md = ImageDraw.Draw(mask)
    md.rectangle([0, content_h - 18, win_w, content_h], fill=0)
    md.pieslice([0, content_h - 36, 36, content_h], 90, 180, fill=255)
    md.pieslice([win_w - 36, content_h - 36, win_w, content_h], 0, 90, fill=255)
    md.rectangle([18, content_h - 18, win_w - 18, content_h], fill=255)

    _CHROME_CACHE[key] = (shell, mask, pad)
    return _CHROME_CACHE[key]


_BG_CANVAS = Image.new("RGB", (OUT_W, OUT_H), (244, 241, 235))


def compose_centered_frame(
    app_img: Image.Image,
    route_path: str,
    zoom_scale: float,
    focus_x: float,
    focus_y: float,
    cur_x: float | None = None,
    cur_y: float | None = None,
    press_scale: float = 1.0,
    ripple: float | None = None,
    pill_text: tuple[str, str] | None = None,
    pill_alpha: float = 0.0,
) -> Image.Image:
    """Place floating macOS browser window so (focus_x, focus_y) stays centered on the 1080p stage."""
    win_w = int(VP_W * zoom_scale)
    content_h = int(VP_H * zoom_scale)
    chrome_h = 38

    shell, mask, pad = get_window_shell(route_path, win_w, content_h)
    resized_app = app_img.resize((win_w, content_h), Image.Resampling.BILINEAR)

    # Paste app screenshot into a copy of the window shell
    win_rgba = shell.copy()
    app_rgba = resized_app.convert("RGBA")
    app_rgba.putalpha(mask)
    win_rgba.alpha_composite(app_rgba, (pad, pad + chrome_h))

    # Position window so (focus_x, focus_y) lands dead-center at (OUT_W/2, OUT_H/2)
    # Softly keep the window nicely framed when overview scale <= 1.25
    target_wx = int(OUT_W / 2 - focus_x * zoom_scale)
    target_wy = int(OUT_H / 2 - (focus_y * zoom_scale + chrome_h / 2))

    # Clamp gently so we don't expose huge empty off-center margins
    min_wx = min(48, OUT_W - win_w - 48)
    max_wx = max(48, (OUT_W - win_w) // 2 + 280)
    if win_w <= OUT_W - 80:
        wx = (OUT_W - win_w) // 2
    else:
        wx = max(OUT_W - win_w - 42, min(42, target_wx))

    if chrome_h + content_h <= OUT_H - 60:
        wy = (OUT_H - (chrome_h + content_h)) // 2
    else:
        wy = max(OUT_H - (chrome_h + content_h) - 28, min(28, target_wy))

    canvas = _BG_CANVAS.copy().convert("RGBA")
    canvas.alpha_composite(win_rgba, (wx - pad, wy - pad))

    # Overlay floating chapter pill & cursor
    ov = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    if pill_text and pill_alpha > 0.02:
        tag, subtitle = pill_text
        a = int(238 * max(0.0, min(1.0, pill_alpha)))
        a_sub = int(218 * max(0.0, min(1.0, pill_alpha)))
        px, py = 46, OUT_H - 90
        pw, ph = 550, 56
        draw.rounded_rectangle(
            [px, py, px + pw, py + ph],
            radius=28,
            fill=(7, 6, 8, a),
            outline=(251, 216, 128, int(195 * pill_alpha)),
            width=2,
        )
        draw.ellipse([px + 18, py + 21, px + 32, py + 35], fill=(251, 216, 128, a))
        draw.text((px + 44, py + 9), tag, font=FONT_PILL_TITLE, fill=(251, 216, 128, a))
        draw.text((px + 44, py + 31), subtitle, font=FONT_PILL_SUB, fill=(255, 255, 255, a_sub))

    if cur_x is not None and cur_y is not None:
        ocx = wx + cur_x * zoom_scale
        ocy = wy + chrome_h + cur_y * zoom_scale

        if ripple is not None and 0.0 <= ripple <= 1.0:
            r1 = 9 + 40 * ease_out_cubic(ripple)
            a1 = int(235 * (1.0 - ripple))
            draw.ellipse([ocx - r1, ocy - r1, ocx + r1, ocy + r1], outline=(251, 216, 128, a1), width=4)
            r2 = 5 + 24 * ease_out_cubic(ripple)
            a2 = int(195 * (1.0 - ripple))
            draw.ellipse([ocx - r2, ocy - r2, ocx + r2, ocy + r2], outline=(120, 175, 191, a2), width=3)
            draw.ellipse([ocx - r2 * 0.55, ocy - r2 * 0.55, ocx + r2 * 0.55, ocy + r2 * 0.55], fill=(251, 216, 128, int(a1 * 0.3)))

        s = press_scale
        raw_pts = [(0, 0), (0, 28), (7, 22), (13, 33), (17, 31), (11, 20), (20, 20)]
        pts = [(ocx + px * s, ocy + py * s) for px, py in raw_pts]
        shadow = [(px + 2, py + 4) for px, py in pts]
        draw.polygon(shadow, fill=(7, 6, 8, 70))
        draw.polygon(pts, fill=(7, 6, 8, 255), outline=(255, 255, 255, 255), width=2)

    return Image.alpha_composite(canvas, ov).convert("RGB")


def render_kinetic_card_frames(
    page, tag: str, lines: list[str], sub: str, total_frames: int, write_fn
) -> Image.Image:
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
  h1 {{ font-family: 'Oswald', sans-serif; font-size: 76px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; line-height: 1.08; text-align: center; max-width: 1320px; }}
  .w {{ display: inline-block; margin: 0 8px; opacity: 0; transform: translateY(28px); }}
  p {{ margin-top: 24px; font-size: 26px; color: #4A404B; text-align: center; max-width: 980px; line-height: 1.45; opacity: 0; transform: translateY(16px); }}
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

    last_img = None
    animate_frames = min(36, int(total_frames * 0.52))
    for i in range(animate_frames):
        prog = i / max(1, animate_frames - 1)
        page.evaluate(f"window.setFrameProgress({prog})")
        last_img = Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB").resize(
            (OUT_W, OUT_H), Image.Resampling.LANCZOS
        )
        write_fn(last_img)

    assert last_img is not None
    hold_frames = total_frames - animate_frames
    last_out = last_img
    for i in range(hold_frames):
        s = 1.0 + 0.025 * (i / max(1, hold_frames - 1))
        cw, ch = int(OUT_W / s), int(OUT_H / s)
        x0, y0 = (OUT_W - cw) // 2, (OUT_H - ch) // 2
        last_out = last_img.crop((x0, y0, x0 + cw, y0 + ch)).resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
        write_fn(last_out)
    return last_out


def emit_dissolve(img_a: Image.Image, img_b: Image.Image, frames: int, write_fn) -> None:
    for i in range(frames):
        alpha = ease_in_out(i / max(1, frames - 1))
        write_fn(Image.blend(img_a, img_b, alpha))


def emit_glide_and_click(
    src_img: Image.Image,
    route_path: str,
    move_frames: int,
    z0: float,
    z1: float,
    f0: tuple[float, float],
    f1: tuple[float, float],
    c0: tuple[float, float],
    c1: tuple[float, float],
    do_click: bool,
    write_fn,
    pill_text: tuple[str, str] | None = None,
    pill_mode: str = "none",
    bend: float = 16.0,
) -> Image.Image:
    """Glide cursor naturally along subtle curve -> brief settle -> click press + dual ripple."""
    last = None
    for i in range(move_frames):
        t = i / max(1, move_frames - 1)
        k = ease_in_out(t)
        z = z0 + (z1 - z0) * k
        fx = f0[0] + (f1[0] - f0[0]) * k
        fy = f0[1] + (f1[1] - f0[1]) * k
        cx, cy = natural_cursor_pos(c0, c1, t, bend=bend)

        pa = 0.0
        if pill_text:
            if pill_mode == "in":
                pa = ease_in_out(min(1.0, i / max(1, move_frames * 0.55)))
            elif pill_mode == "out":
                pa = 1.0 - ease_in_out(t)
            elif pill_mode == "hold":
                pa = 1.0

        last = compose_centered_frame(src_img, route_path, z, fx, fy, cx, cy, 1.0, None, pill_text, pa)
        write_fn(last)

    if do_click:
        # 4-frame human settle before click, 4-frame press-down, 8-frame ripple release
        pa_click = 1.0 if pill_mode in ("in", "hold") else 0.0
        for step in range(14):
            press = 0.82 if 4 <= step < 8 else 1.0
            rip = (step - 6) / 7.0 if step >= 6 else None
            last = compose_centered_frame(
                src_img, route_path, z1, f1[0], f1[1], c1[0], c1[1], press, rip, pill_text, pa_click
            )
            write_fn(last)
    assert last is not None
    return last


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

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_PATH, headless=True)
        context = browser.new_context(viewport={"width": VP_W, "height": VP_H}, device_scale_factor=1.5)
        card_page = context.new_page()
        app_page = context.new_page()

        # 1. KINETIC OPENING CARD -> Dissolve into floating overview of /customer
        last_open = render_kinetic_card_frames(
            card_page,
            tag="Sid's Farm Complaint Intelligence",
            lines=["Every", "complaint.", "Preserved.", "Verified.", "Learned", "from."],
            sub="Multilingual intake, deterministic policy, and exposure-normalized QA.",
            total_frames=80,
            write_fn=write_frame,
        )

        app_page.goto(f"{BASE_URL}/customer", wait_until="networkidle")
        app_page.wait_for_timeout(1200)
        img_c0 = snap(app_page)
        pill1 = ("01 · CUSTOMER CARE", "Telugu, Hindi, Hinglish — original wording preserved")
        f_c0 = compose_centered_frame(img_c0, "/customer", 1.18, VP_W / 2, VP_H / 2, 420, 320, 1.0, None, pill1, 0.0)
        emit_dissolve(last_open, f_c0, 18, write_frame)

        # Compute exact Phone center + Attach button coordinates
        phone_box = app_page.locator('div.max-w-\\[390px\\]').first
        phone_c = elem_center(phone_box)
        attach_btn = app_page.locator('button[aria-label="Attach photo"]')
        pt_attach = elem_center(attach_btn)

        # Smoothly zoom & center onto the Phone frame while gliding cursor dead-center onto Attach Photo
        emit_glide_and_click(
            img_c0, "/customer", 30, 1.18, 1.48,
            (VP_W / 2, VP_H / 2), (phone_c[0], phone_c[1] + 40),
            (420, 320), pt_attach, True, write_frame, pill1, "in", bend=20.0
        )

        # Attach real leak photo -> measure exact post-layout input & send coordinates!
        app_page.locator('input[type="file"]').set_input_files(str(LEAK_IMG))
        app_page.wait_for_timeout(350)
        img_c_photo = snap(app_page)
        input_box = app_page.locator('input[aria-label="Complaint message"]')
        pt_input = elem_center(input_box)

        emit_glide_and_click(
            img_c_photo, "/customer", 18, 1.48, 1.50,
            (phone_c[0], phone_c[1] + 40), (phone_c[0], phone_c[1] + 65),
            pt_attach, pt_input, True, write_frame, pill1, "hold", bend=-10.0
        )

        # Natural character-by-character typing with pointer resting calmly just below input
        complaint = "Milk pouch leak ayindi, order 12345 lo one packet only."
        input_box.click()
        cur_type = (pt_input[0] + 60, pt_input[1] + 18)
        for idx in range(1, len(complaint) + 1):
            input_box.fill(complaint[:idx])
            f_img = snap(app_page)
            reps = 2 if complaint[idx - 1] in (" ", ",") else 1
            for _ in range(reps):
                write_frame(
                    compose_centered_frame(
                        f_img, "/customer", 1.50, phone_c[0], phone_c[1] + 65,
                        cur_type[0], cur_type[1], 1.0, None, pill1, 1.0
                    )
                )

        # Measure exact Send button center AFTER typing -> glide & click dead-center!
        send_btn = app_page.locator('button[aria-label="Send message"]')
        pt_send = elem_center(send_btn)
        img_c_typed = snap(app_page)
        emit_glide_and_click(
            img_c_typed, "/customer", 16, 1.50, 1.50,
            (phone_c[0], phone_c[1] + 65), (phone_c[0], phone_c[1] + 65),
            cur_type, pt_send, True, write_frame, pill1, "out", bend=-8.0
        )

        send_btn.click()
        app_page.wait_for_selector("text=CASE-CHAT-", timeout=15000)
        app_page.wait_for_timeout(500)
        img_c_sent = snap(app_page)

        # Hold reply centered on the Phone -> smoothly zoom out to full stage & glide straight onto Agent Workspace tab!
        agent_nav = app_page.locator('button:has-text("Agent Workspace")')
        pt_agent_nav = elem_center(agent_nav)
        emit_glide_and_click(
            img_c_sent, "/customer", 28, 1.50, 1.44,
            (phone_c[0], phone_c[1] + 65), (phone_c[0], phone_c[1]),
            pt_send, (phone_c[0] + 40, phone_c[1] + 20), False, write_frame, bend=12.0
        )
        f_pre_agent = emit_glide_and_click(
            img_c_sent, "/customer", 28, 1.44, 1.18,
            (phone_c[0], phone_c[1]), (VP_W / 2, VP_H / 2),
            (phone_c[0] + 40, phone_c[1] + 20), pt_agent_nav, True, write_frame, bend=22.0
        )

        # Switch to /agent -> dissolve cleanly
        agent_nav.click()
        app_page.wait_for_selector("text=WORK QUEUE", timeout=15000)
        app_page.wait_for_timeout(1200)
        img_ag0 = snap(app_page)
        f_ag_enter = compose_centered_frame(img_ag0, "/agent", 1.18, VP_W / 2, VP_H / 2, pt_agent_nav[0], pt_agent_nav[1])
        emit_dissolve(f_pre_agent, f_ag_enter, 14, write_frame)

        pill2 = ("02 · AGENT WORKSPACE", "4-class separated evidence & deterministic policy")
        leak_row = app_page.locator('aside button:has-text("Milk pouch leak ayindi")').first
        if leak_row.count() > 0:
            pt_row = elem_center(leak_row)
            emit_glide_and_click(
                img_ag0, "/agent", 24, 1.18, 1.24,
                (VP_W / 2, VP_H / 2), (480, 380),
                pt_agent_nav, pt_row, True, write_frame, pill2, "in", bend=-18.0
            )
            leak_row.click()
            app_page.wait_for_timeout(1000)
        img_ag_sel = snap(app_page)

        # Center on 4-Class Evidence center column and track cursor gently down during smooth scroll
        center_pane = app_page.locator("main").first
        center_c = elem_center(center_pane)
        emit_glide_and_click(
            img_ag_sel, "/agent", 22, 1.24, 1.32,
            (480, 380), (center_c[0], 390),
            (220, 360), (center_c[0], 360), False, write_frame, pill2, "hold", bend=-14.0
        )

        for step in range(1, 33):
            k = ease_in_out(step / 32.0)
            scroll_y = int(285 * k)
            app_page.evaluate(f"() => {{ const m = document.querySelector('main'); if (m) m.scrollTop = {scroll_y}; }}")
            s_img = snap(app_page)
            write_frame(
                compose_centered_frame(
                    s_img, "/agent", 1.32, center_c[0], 390 + 75 * k,
                    center_c[0], 360 + 95 * k, 1.0, None, pill2, 1.0
                )
            )

        img_ag_scr = snap(app_page)
        approve_btn = app_page.locator('button:has-text("Approve")').first
        pt_approve = elem_center(approve_btn)

        # Glide smoothly to Approve button (keeping Decision panel centered!) and click dead-center
        emit_glide_and_click(
            img_ag_scr, "/agent", 26, 1.32, 1.36,
            (center_c[0], 465), (pt_approve[0] + 40, pt_approve[1] - 90),
            (center_c[0], 455), pt_approve, True, write_frame, pill2, "out", bend=-16.0
        )
        approve_btn.click()
        app_page.wait_for_timeout(850)
        img_ag_done = snap(app_page)

        # Hold APPROVED confirmation -> zoom out to full stage & glide smoothly onto Ops & QA tab!
        ops_nav = app_page.locator('button:has-text("Ops & QA")')
        pt_ops_nav = elem_center(ops_nav)
        f_pre_ops = emit_glide_and_click(
            img_ag_done, "/agent", 30, 1.36, 1.18,
            (pt_approve[0] + 40, pt_approve[1] - 90), (VP_W / 2, VP_H / 2),
            pt_approve, pt_ops_nav, True, write_frame, bend=20.0
        )

        # Switch to /ops & wait for real incident rows before dissolving
        ops_nav.click()
        app_page.wait_for_selector("text=OPERATIONS & QA CONTROL TOWER", timeout=15000)
        app_page.wait_for_selector('button:has-text("Investigate")', timeout=15000)
        app_page.wait_for_timeout(500)
        img_ops0 = snap(app_page)
        f_ops_enter = compose_centered_frame(img_ops0, "/ops", 1.18, VP_W / 2, VP_H / 2, pt_ops_nav[0], pt_ops_nav[1])
        emit_dissolve(f_pre_ops, f_ops_enter, 14, write_frame)

        pill3 = ("03 · OPS & QA CONTROL TOWER", "Exposure-normalized rates & 95% Wilson confidence intervals")
        emit_glide_and_click(
            img_ops0, "/ops", 28, 1.18, 1.24,
            (VP_W / 2, VP_H / 2), (VP_W / 2, 340),
            pt_ops_nav, (VP_W / 2 - 40, 320), False, write_frame, pill3, "in", bend=-16.0
        )

        # Smooth 32-frame scroll down to Incident Alerts table (centered on table)
        for step in range(1, 33):
            k = ease_in_out(step / 32.0)
            scroll_y = int(340 * k)
            app_page.evaluate(f"() => {{ const sc = document.querySelector('div.overflow-y-auto'); if (sc) sc.scrollTop = {scroll_y}; }}")
            s_img = snap(app_page)
            write_frame(
                compose_centered_frame(
                    s_img, "/ops", 1.24, VP_W / 2, 340 + 135 * k,
                    VP_W / 2 - 40, 320 + 125 * k, 1.0, None, pill3, 1.0
                )
            )

        img_ops_tbl = snap(app_page)
        inv_btn = app_page.locator('button:has-text("Investigate")').first
        pt_inv = elem_center(inv_btn)

        # Smoothly focus around Investigate row + click dead-center!
        emit_glide_and_click(
            img_ops_tbl, "/ops", 24, 1.24, 1.32,
            (VP_W / 2, 475), (pt_inv[0] - 260, pt_inv[1]),
            (VP_W / 2 - 40, 445), pt_inv, True, write_frame, pill3, "out", bend=-12.0
        )
        inv_btn.click()
        app_page.wait_for_timeout(850)
        img_inv = snap(app_page)
        f_ops_end = emit_glide_and_click(
            img_inv, "/ops", 38, 1.32, 1.18,
            (pt_inv[0] - 260, pt_inv[1]), (VP_W / 2, VP_H / 2),
            pt_inv, (VP_W / 2, 380), False, write_frame, bend=16.0
        )

        # Cross-dissolve smoothly into Kinetic Closing Card!
        white_bg = Image.new("RGB", (OUT_W, OUT_H), (255, 255, 255))
        emit_dissolve(f_ops_end, white_bg, 14, write_frame)
        render_kinetic_card_frames(
            card_page,
            tag="Sid's Farm · ResolveIQ",
            lines=["Trusted", "resolution.", "Operational", "learning."],
            sub="Multilingual Intake · Deterministic Policy · Exposure-Normalized QA",
            total_frames=80,
            write_fn=write_frame,
        )

        browser.close()

    assert proc.stdin is not None
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed ({ret}): {stderr}")
    print(f"CENTERED STUDIO VIDEO GENERATED: {OUT_VIDEO} ({OUT_VIDEO.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
