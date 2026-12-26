"""Render 15.0s 9:16 vertical native X reel for 1 Prompt Art (1080x1920, 30fps, H.264 + AAC -14 LUFS)."""

import math
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
DURATION = 15.0
TOTAL_FRAMES = int(FPS * DURATION)
SR = 48000

ART_DIR = r"C:\Users\benny\.gemini\antigravity\brain\ba9659fb-4567-4387-921e-64369b3686f4"
IMG1 = os.path.join(ART_DIR, "starry_lighthouse_coastal_1798244580202.jpg")
IMG2 = os.path.join(ART_DIR, "aurora_lighthouse_boat_1798244576215.jpg")
IMG3 = os.path.join(ART_DIR, "zeichenroboter_lighthouse_painting_1798244575011.jpg")

REPO_ROOT = r"C:\Users\benny\.gemini\antigravity\scratch\one-prompt-art-post"
TMP_DIR = os.path.join(REPO_ROOT, "build_tmp")
OUT_DIR = os.path.join(REPO_ROOT, "output")
OUT_MP4 = os.path.join(OUT_DIR, "1promptart_reel.mp4")

FONT_SERIF_BOLD = r"C:\Windows\Fonts\georgiab.ttf"
FONT_SERIF_ITALIC = r"C:\Windows\Fonts\georgiai.ttf"
FONT_SANS_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_SANS_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_MONO_BOLD = r"C:\Windows\Fonts\consolab.ttf"

GOLD = (244, 197, 102)
EMERALD = (45, 212, 168)
CREAM = (248, 250, 252)
SLATE_LIGHT = (203, 213, 225)
NAVY_DARK = (9, 14, 28)

VO_SLOTS = [
    ("trim_vo1.wav", 0.22),
    ("trim_vo2.wav", 3.45),
    ("trim_vo3.wav", 7.35),
    ("trim_vo4.wav", 11.78),
]


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def cover_resize(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    iw, ih = img.size
    scale = max(target_w / iw, target_h / ih)
    nw, nh = int(round(iw * scale)), int(round(ih * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - target_w) // 2
    top = (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def ken_burns(img: Image.Image, zoom: float, pan_x: float, pan_y: float) -> np.ndarray:
    cw = int(round(W / zoom))
    ch = int(round(H / zoom))
    max_x = max(0, img.width - cw)
    max_y = max(0, img.height - ch)
    x0 = int(round(max_x * max(0.0, min(1.0, pan_x))))
    y0 = int(round(max_y * max(0.0, min(1.0, pan_y))))
    cropped = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)
    return np.asarray(cropped, dtype=np.float32)


def make_scrim_overlay() -> Image.Image:
    """Subtle top and bottom gradients so captions stay effortlessly readable on mobile X."""
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    ys = np.arange(H, dtype=np.float32)
    top_alpha = np.clip((580.0 - ys) / 580.0, 0.0, 1.0) ** 1.35 * 195.0
    bot_alpha = np.clip((ys - (H - 620.0)) / 620.0, 0.0, 1.0) ** 1.35 * 205.0
    alpha = np.maximum(top_alpha, bot_alpha).astype(np.uint8)
    arr[:, :, 0] = NAVY_DARK[0]
    arr[:, :, 1] = NAVY_DARK[1]
    arr[:, :, 2] = NAVY_DARK[2]
    arr[:, :, 3] = alpha[:, None]
    return Image.fromarray(arr, mode="RGBA")


def build_brush_mask(progress: float, yy: np.ndarray, xx: np.ndarray, wave: np.ndarray) -> np.ndarray:
    """Feathered diagonal brush-wipe mask moving smoothly across canvas."""
    diag = (xx * 0.72 + yy * 0.28) + wave
    edge = -0.18 + 1.36 * ease_in_out_cubic(progress)
    feather = 0.095
    return np.clip((edge - diag) / feather + 0.5, 0.0, 1.0)


def draw_centered_text(draw: ImageDraw.ImageDraw, y: float, text: str, font, fill, shadow_alpha=170):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (W - tw) / 2
    draw.text((x + 3, y + 4), text, font=font, fill=(4, 8, 18, shadow_alpha))
    draw.text((x, y), text, font=font, fill=fill)


def draw_pill(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str, font, bg, border, fg, pad_x=30, pad_y=14):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x0 = cx - tw / 2 - pad_x
    y0 = cy - th / 2 - pad_y
    x1 = cx + tw / 2 + pad_x
    y1 = cy + th / 2 + pad_y
    draw.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) / 2, fill=bg, outline=border, width=2)
    draw.text((cx - tw / 2, cy - th / 2 - bbox[1]), text, font=font, fill=fg)


def alpha_scale(rgba: tuple, mult: float) -> tuple:
    return (rgba[0], rgba[1], rgba[2], int(max(0, min(255, round(rgba[3] * mult)))))


def read_wav_stereo(path: str) -> np.ndarray:
    with wave.open(path, "rb") as wf:
        assert wf.getframerate() == SR
        ch = wf.getnchannels()
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if ch == 1:
            data = np.column_stack([data, data])
        else:
            data = data.reshape(-1, ch)[:, :2]
    return data


def write_wav_stereo(path: str, data: np.ndarray):
    clipped = np.clip(data, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def generate_audio_mix() -> str:
    n = int(SR * DURATION)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(42)

    # Warm ambient pad chords: Am9 -> Fmaj7 -> Cmaj9 -> G6
    chords = [
        (0.0, 3.6, [220.0, 261.63, 329.63, 392.0, 493.88]),
        (3.4, 7.6, [174.61, 220.0, 261.63, 329.63, 392.0]),
        (7.3, 11.7, [130.81, 196.0, 246.94, 293.66, 329.63]),
        (11.5, 15.0, [196.0, 246.94, 293.66, 329.63, 440.0]),
    ]
    music = np.zeros((n, 2), dtype=np.float64)
    for t0, t1, freqs in chords:
        env = np.clip((t - t0) / 0.65, 0.0, 1.0) * np.clip((t1 - t) / 0.85, 0.0, 1.0)
        for idx, f in enumerate(freqs):
            detune = 0.002 * (idx - 2)
            tone = 0.55 * np.sin(2 * math.pi * f * (1 + detune) * t) + 0.18 * np.sin(2 * math.pi * f * 2 * t)
            pan = 0.3 + 0.4 * (idx / max(1, len(freqs) - 1))
            music[:, 0] += env * tone * (1 - pan) * 0.065
            music[:, 1] += env * tone * pan * 0.065

    # Soft shimmer chimes & brush sweeps at beat transitions
    for hit_t, base_f in [(0.18, 523.25), (3.18, 659.25), (7.12, 783.99), (11.62, 587.33)]:
        dt = t - hit_t
        mask = (dt >= 0) & (dt < 1.8)
        d = dt[mask]
        chime = (
            np.sin(2 * math.pi * base_f * d) * np.exp(-d * 3.2) * 0.11
            + np.sin(2 * math.pi * base_f * 1.5 * d) * np.exp(-d * 4.2) * 0.055
            + np.sin(2 * math.pi * base_f * 2.0 * d) * np.exp(-d * 5.0) * 0.035
        )
        music[mask, 0] += chime * 0.9
        music[mask, 1] += chime * 1.1

        # Gentle painterly brush whoosh (band-passed noise swell)
        sm = (dt >= -0.15) & (dt < 0.55)
        if np.any(sm):
            sd = dt[sm] + 0.15
            wenv = np.sin(math.pi * sd / 0.70) ** 2 * 0.045
            raw_n = rng.standard_normal(sd.shape[0])
            smooth = np.convolve(raw_n, np.ones(22) / 22.0, mode="same")
            music[sm, 0] += smooth * wenv * 0.95
            music[sm, 1] += smooth * wenv * 1.05

    # Overlay trimmed neural voice-over tracks and compute ducking envelope
    vo = np.zeros((n, 2), dtype=np.float64)
    for fname, start_s in VO_SLOTS:
        path = os.path.join(TMP_DIR, fname)
        clip = read_wav_stereo(path)
        s0 = int(start_s * SR)
        s1 = min(n, s0 + clip.shape[0])
        if s1 > s0:
            vo[s0:s1] += clip[: s1 - s0] * 1.12

    vo_amp = np.sqrt(np.mean(vo ** 2, axis=1))
    win = int(SR * 0.08)
    vo_smooth = np.convolve(vo_amp, np.ones(win) / win, mode="same")
    duck = 1.0 - np.clip(vo_smooth * 7.5, 0.0, 0.62)
    mixed = music * duck[:, None] + vo

    # Soft master fade-in/out so loop feels smooth
    fade_in = np.clip(t / 0.20, 0.0, 1.0)
    fade_out = np.clip((DURATION - t) / 0.35, 0.0, 1.0)
    mixed *= (fade_in * fade_out)[:, None]

    raw_wav = os.path.join(TMP_DIR, "mix_raw.wav")
    write_wav_stereo(raw_wav, mixed)
    return raw_wav


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)

    print("1) Building audio mix...")
    mix_wav = generate_audio_mix()

    print("2) Preparing base painterly artworks...")
    base1 = cover_resize(Image.open(IMG1).convert("RGB"), int(W * 1.14), int(H * 1.14))
    base2 = cover_resize(Image.open(IMG2).convert("RGB"), int(W * 1.14), int(H * 1.14))
    base3 = cover_resize(Image.open(IMG3).convert("RGB"), int(W * 1.14), int(H * 1.14))

    scrim = make_scrim_overlay()
    f_pill = load_font(FONT_MONO_BOLD, 28)
    f_hero = load_font(FONT_SERIF_BOLD, 88)
    f_hero_it = load_font(FONT_SERIF_ITALIC, 62)
    f_sub = load_font(FONT_SANS_BOLD, 38)
    f_card_num = load_font(FONT_MONO_BOLD, 30)
    f_card_txt = load_font(FONT_SERIF_BOLD, 36)
    f_small = load_font(FONT_SANS_REG, 30)
    f_cta = load_font(FONT_SERIF_BOLD, 76)
    f_url = load_font(FONT_MONO_BOLD, 48)
    f_tag = load_font(FONT_SANS_BOLD, 36)

    # Precompute normalized coordinates for painterly brush-wipe mask
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yy /= H
    xx /= W
    wave_field = 0.045 * np.sin(yy * 16.0) + 0.025 * np.cos(xx * 11.0 + yy * 7.0)

    # Golden dust motes (deterministic seed)
    rng = np.random.default_rng(7)
    n_motes = 38
    m_x = rng.uniform(0.06, 0.94, n_motes) * W
    m_y0 = rng.uniform(0.05, 0.98, n_motes) * H
    m_speed = rng.uniform(18.0, 48.0, n_motes)
    m_r = rng.uniform(2.5, 6.2, n_motes)
    m_phase = rng.uniform(0, 2 * math.pi, n_motes)

    print(f"3) Rendering {TOTAL_FRAMES} frames -> {OUT_MP4} ...")
    ffmpeg_log_path = os.path.join(TMP_DIR, "ffmpeg.log")
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", mix_wav,
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest",
        OUT_MP4,
    ]
    ffmpeg_log = open(ffmpeg_log_path, "wb")
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_log)
    assert proc.stdin is not None

    kf_targets = {45: "kf_beat1.png", 156: "kf_beat2.png", 285: "kf_beat3.png", 402: "kf_beat4.png"}

    for idx in range(TOTAL_FRAMES):
        t = idx / FPS

        # --- Base visual stage + Ken Burns ---
        if t < 3.05:
            p = t / 3.05
            frame_np = ken_burns(base1, 1.03 + 0.08 * p, 0.50, 0.52 - 0.06 * p)
            if t < 0.45:
                # Warm golden canvas sweep reveal at frame 0
                reveal = ease_out_cubic(t / 0.45)
                gold_bg = np.array([28, 30, 42], dtype=np.float32)
                frame_np = gold_bg * (1.0 - reveal) + frame_np * reveal
        elif t < 3.95:
            p1 = min(1.0, t / 3.95)
            p2 = (t - 3.05) / 0.90
            a = ken_burns(base1, 1.11 + 0.02 * p2, 0.50, 0.46)
            b = ken_burns(base2, 1.04 + 0.04 * p2, 0.46 + 0.04 * p2, 0.52)
            mask = build_brush_mask(p2, yy, xx, wave_field)
            # Glowing gold/teal brush frontier edge
            edge_glow = np.exp(-((mask - 0.5) / 0.11) ** 2)
            frame_np = a * (1.0 - mask[:, :, None]) + b * mask[:, :, None]
            glow_col = np.array([80.0, 225.0, 190.0], dtype=np.float32)
            frame_np += edge_glow[:, :, None] * glow_col * 0.42
        elif t < 6.95:
            p = (t - 3.95) / 3.00
            frame_np = ken_burns(base2, 1.08 + 0.05 * p, 0.50 - 0.05 * p, 0.52 - 0.06 * p)
        elif t < 7.80:
            p = (t - 6.95) / 0.85
            a = ken_burns(base2, 1.13, 0.45, 0.46)
            b = ken_burns(base3, 1.02 + 0.03 * p, 0.52, 0.50)
            m = ease_in_out_cubic(p)
            frame_np = a * (1.0 - m) + b * m
        elif t < 11.55:
            p = (t - 7.80) / 3.75
            frame_np = ken_burns(base3, 1.05 + 0.08 * p, 0.52 + 0.04 * p, 0.48 - 0.04 * p)
        else:
            p = (t - 11.55) / 3.45
            # Deep calm gallery backdrop over evolving aurora canvas, fading toward frame 0 on last 0.45s
            b = ken_burns(base2, 1.06 + 0.04 * p, 0.50, 0.48)
            r = ken_burns(base3, 1.13, 0.56, 0.44)
            blend_in = ease_out_cubic(min(1.0, p / 0.22))
            frame_np = r * (1.0 - blend_in) + b * blend_in
            if t > 14.55:
                lp = ease_in_out_cubic((t - 14.55) / 0.45)
                s0 = ken_burns(base1, 1.03, 0.50, 0.52)
                frame_np = frame_np * (1.0 - lp * 0.65) + s0 * (lp * 0.65)

        img = Image.fromarray(np.clip(frame_np, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
        img = Image.alpha_composite(img, scrim)

        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        # Ambient golden dust particles
        for i in range(n_motes):
            mx = m_x[i] + 18.0 * math.sin(t * 0.9 + m_phase[i])
            my = (m_y0[i] - m_speed[i] * t) % H
            twinkle = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.5 + m_phase[i]))
            col = GOLD if i % 3 != 0 else EMERALD
            rr = m_r[i]
            d.ellipse([mx - rr, my - rr, mx + rr, my + rr], fill=alpha_scale((*col, 150), twinkle))

        # --- BEAT 1: Hook (0.0 - 3.35s) ---
        if t < 3.40:
            a_in = ease_out_cubic(min(1.0, t / 0.45))
            a_out = 1.0 if t < 2.90 else max(0.0, (3.40 - t) / 0.50)
            a = a_in * a_out
            draw_pill(
                d, W / 2, 138, "1 PROMPT ART  ·  50 COUNTRIES",
                f_pill, alpha_scale((12, 22, 42, 215), a), alpha_scale((*EMERALD, 220), a), alpha_scale((*EMERALD, 255), a)
            )
            slide = int((1.0 - a_in) * 32)
            draw_centered_text(d, 204 + slide, "1 painting.", f_hero, alpha_scale((*CREAM, 255), a))
            draw_centered_text(d, 300 + slide, "1 year.", f_hero, alpha_scale((*GOLD, 255), a))
            draw_centered_text(d, 404 + slide, "Painted by everyone.", f_hero_it, alpha_scale((*CREAM, 245), a))

            draw_pill(
                d, W / 2, H - 255, "Every prompt shapes the whole canvas",
                f_small, alpha_scale((10, 18, 34, 200), a), alpha_scale((*GOLD, 165), a), alpha_scale((*CREAM, 245), a), pad_x=32, pad_y=16
            )

        # --- BEAT 2: Prompt Evolution (3.25 - 7.30s) ---
        if 3.25 <= t < 7.35:
            a_in = ease_out_cubic(min(1.0, (t - 3.25) / 0.40))
            a_out = 1.0 if t < 6.85 else max(0.0, (7.35 - t) / 0.50)
            a = a_in * a_out
            draw_pill(
                d, W / 2, 185, "1 PROMPT / DAY  ·  MAX 280 CHARS",
                f_pill, alpha_scale((12, 22, 42, 215), a), alpha_scale((*GOLD, 210), a), alpha_scale((*GOLD, 255), a)
            )
            draw_centered_text(d, 260, "AI blends every layer.", f_hero_it, alpha_scale((*CREAM, 255), a))
            draw_centered_text(d, 342, "Nothing gets erased.", f_sub, alpha_scale((*EMERALD, 255), a))

            cards = [
                (3.45, "01", '"Floating stone lighthouse"', GOLD),
                (4.35, "02", '"Teal aurora across the sky"', EMERALD),
                (5.25, "03", '"Small wooden lantern boat"', CREAM),
            ]
            base_y = 1365
            for c_idx, (c_t, num, label, accent) in enumerate(cards):
                if t >= c_t:
                    cp = ease_out_cubic(min(1.0, (t - c_t) / 0.42))
                    cy = base_y + c_idx * 120 + int((1.0 - cp) * 40)
                    ca = cp * a
                    d.rounded_rectangle(
                        [96, cy, W - 96, cy + 98], radius=22,
                        fill=alpha_scale((10, 18, 36, 222), ca),
                        outline=alpha_scale((*accent, 215), ca), width=3,
                    )
                    d.text((138, cy + 31), num, font=f_card_num, fill=alpha_scale((*accent, 255), ca))
                    d.text((210, cy + 25), label, font=f_card_txt, fill=alpha_scale((*CREAM, 255), ca))

        # --- BEAT 3: Drawing Robot Twist (7.20 - 11.70s) ---
        if 7.20 <= t < 11.75:
            a_in = ease_out_cubic(min(1.0, (t - 7.20) / 0.42))
            a_out = 1.0 if t < 11.20 else max(0.0, (11.75 - t) / 0.55)
            a = a_in * a_out
            draw_pill(
                d, W / 2, 138, "CLOSING  ·  DECEMBER 11, 2027",
                f_pill, alpha_scale((16, 20, 32, 230), a), alpha_scale((*GOLD, 235), a), alpha_scale((*GOLD, 255), a)
            )
            slide = int((1.0 - a_in) * 28)
            draw_centered_text(d, 202 + slide, "A drawing robot", f_hero, alpha_scale((*CREAM, 255), a))
            draw_centered_text(d, 304 + slide, "paints the final canvas", f_hero_it, alpha_scale((*EMERALD, 255), a))
            draw_centered_text(d, 388 + slide, "stroke by stroke.", f_sub, alpha_scale((*GOLD, 255), a))

            # Timeline strip of permanent moments
            strip_y = 1490
            d.rounded_rectangle(
                [76, strip_y, W - 76, strip_y + 150], radius=26,
                fill=alpha_scale((10, 16, 30, 228), a),
                outline=alpha_scale((*EMERALD, 200), a), width=2,
            )
            draw_centered_text(d, strip_y + 20, "Every stage stays saved as its own moment", f_small, alpha_scale((*SLATE_LIGHT, 250), a))
            nodes = [("Stage 1", 210, SLATE_LIGHT), ("Stage 2", 425, EMERALD), ("Stage 3", 640, EMERALD), ("ROBOT", 865, GOLD)]
            d.line([(210, strip_y + 92), (865, strip_y + 92)], fill=alpha_scale((*EMERALD, 160), a), width=4)
            for label, nx, ncol in nodes:
                rad = 15 if label == "ROBOT" else 11
                d.ellipse([nx - rad, strip_y + 92 - rad, nx + rad, strip_y + 92 + rad], fill=alpha_scale((*ncol, 255), a))
                tb = d.textbbox((0, 0), label, font=f_card_num)
                d.text((nx - (tb[2] - tb[0]) / 2, strip_y + 112), label, font=f_card_num, fill=alpha_scale((*ncol, 255), a))

        # --- BEAT 4: Reply-Engineered CTA & Loop (11.55 - 15.00s) ---
        if t >= 11.55:
            a_in = ease_out_cubic(min(1.0, (t - 11.55) / 0.42))
            fade_box = Image.new("RGBA", (W, H), alpha_scale((9, 14, 28, 130), a_in))
            overlay = Image.alpha_composite(overlay, fade_box)
            d = ImageDraw.Draw(overlay)

            draw_pill(
                d, W / 2, 470, "ONE SHARED MASTERPIECE",
                f_pill, alpha_scale((12, 22, 42, 220), a_in), alpha_scale((*EMERALD, 220), a_in), alpha_scale((*EMERALD, 255), a_in)
            )
            draw_centered_text(d, 580, "What would", f_cta, alpha_scale((*CREAM, 255), a_in))
            draw_centered_text(d, 672, "YOU add today?", f_cta, alpha_scale((*GOLD, 255), a_in))

            # Reply challenge prompt card (engineered for replies -> 100 + 100*(likes+replies) cap!)
            by = 840
            d.rounded_rectangle(
                [92, by, W - 92, by + 185], radius=30,
                fill=alpha_scale((12, 22, 44, 232), a_in),
                outline=alpha_scale((*EMERALD, 235), a_in), width=3,
            )
            draw_centered_text(d, by + 34, "Drop your 280-char prompt", f_tag, alpha_scale((*CREAM, 255), a_in))
            draw_centered_text(d, by + 95, "in the replies below", f_hero_it, alpha_scale((*EMERALD, 255), a_in))

            # Site + Hashtag CTA
            draw_centered_text(d, 1145, "1prompt.art", f_url, alpha_scale((*GOLD, 255), a_in))
            draw_centered_text(d, 1222, "#1PromptArt", f_tag, alpha_scale((*CREAM, 240), a_in))

            draw_pill(
                d, W / 2, 1345, "Daily UTC windows  ·  50-Country Challenge",
                f_small, alpha_scale((10, 18, 34, 200), a_in), alpha_scale((*GOLD, 165), a_in), alpha_scale((*SLATE_LIGHT, 255), a_in), pad_x=30, pad_y=14
            )

        # Bottom subtle playback progress bar (4px)
        bar_w = int(W * (t / DURATION))
        d.rectangle([0, H - 10, W, H], fill=(255, 255, 255, 40))
        d.rectangle([0, H - 10, bar_w, H], fill=(*EMERALD, 235))

        comp = Image.alpha_composite(img, overlay).convert("RGB")
        if idx in kf_targets:
            comp.save(os.path.join(TMP_DIR, kf_targets[idx]))
        proc.stdin.write(comp.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    ffmpeg_log.close()
    if ret != 0:
        with open(ffmpeg_log_path, "r", encoding="utf-8", errors="replace") as lf:
            stderr_out = lf.read()
        raise RuntimeError(f"ffmpeg failed (exit {ret}):\n{stderr_out[-1200:]}")
    print(f"DONE: {OUT_MP4} ({os.path.getsize(OUT_MP4)} bytes)")


if __name__ == "__main__":
    main()
