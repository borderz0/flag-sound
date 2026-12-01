import os
import shutil
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import audio, flags, trace

W, H, FPS = 1080, 1920, 30
BOX = (150, 430, 930, 940)
GX0, GX1, GY0, GY1 = 130, 950, 1150, 1520
DOT = (250, 215, 70)
CD, REVEAL, OUTRO = 1.5, 1.3, 2.2


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which('ffmpeg')
        if not exe:
            raise RuntimeError('ffmpeg not found. Run: pip install imageio-ffmpeg')
        return exe


def font(size, path=None):
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


class Writer:
    def __init__(self, path, wav):
        self.p = subprocess.Popen([
            ffmpeg_exe(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
            '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', path], stdin=subprocess.PIPE)

    def add(self, arr):
        self.p.stdin.write(np.ascontiguousarray(arr).tobytes())

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        if self.p.returncode:
            raise RuntimeError('ffmpeg failed while writing the video')


def disp_color(c):
    return c if sum(c) > 120 else (110, 110, 110)


def thumb(img, lit, tw):
    t = cv2.resize(img, (tw, max(int(tw * img.shape[0] / img.shape[1]), 1)), interpolation=cv2.INTER_AREA)
    if not lit:
        g = cv2.cvtColor(t, cv2.COLOR_RGB2GRAY)
        t = np.stack([g] * 3, 2) * 0.28
    return Image.fromarray(t.astype(np.uint8))


class Graph:
    def __init__(self, regs, h):
        self.regs, self.h = regs, h
        self.x, self.y, self.c = [], [], []

    def draw(self, fr, u):
        for s in range(len(self.x), max(int(u * 900), 2)):
            uu = s / 899
            ii, pp, _ = trace.pos_at(self.regs, uu)
            self.x.append(GX0 + 4 + uu * (GX1 - GX0 - 8))
            self.y.append(GY0 + 8 + pp[1] / self.h * (GY1 - GY0 - 16))
            self.c.append(ii)
        gx, gy, gc = np.array(self.x), np.array(self.y), np.array(self.c)
        for ri in np.unique(gc):
            idx = np.where(gc == ri)[0]
            a, b = max(idx[0] - 1, 0), idx[-1] + 1
            pts = np.round(np.stack([gx[a:b], gy[a:b]], 1) * 16).astype(np.int32)
            cv2.polylines(fr, [pts], False, disp_color(self.regs[ri]['color']), 5, cv2.LINE_AA, 4)
        cv2.circle(fr, (int(gx[-1] * 16), int(gy[-1] * 16)), 144, DOT, -1, cv2.LINE_AA, 4)


def heights(regs, h):
    return np.array([1 - trace.pos_at(regs, u)[1][1] / h for u in np.linspace(0, 1, 2000)])


def fit_text(d, s, size, maxw, fpath):
    while d.textlength(s, font=font(size, fpath)) > maxw and size > 24:
        size -= 2
    return font(size, fpath)


def render(codes, out, mode='trace', title=None, watermark='', draw=4.6, hold=0.9, font_path=None,
           progress=None, images=None):
    images = images or {}
    names = [flags.display_name(c) for c in codes]
    data = []
    for c in codes:
        img, alpha = flags.load(c, BOX[2] - BOX[0], BOX[3] - BOX[1], images.get(c))
        regs = trace.regions(img, alpha)
        data.append((img, alpha, regs))
    guess = mode == 'guess'
    seg = draw + (CD + REVEAL if guess else hold)
    tracks = []
    for img, alpha, regs in data:
        a = np.concatenate([audio.flag_tone(heights(regs, img.shape[0]), draw), np.zeros(int((seg - draw) * audio.SR))])
        if guess:
            for k in range(3):
                s0 = int((draw + k * CD / 3) * audio.SR)
                b = audio.beep(660, 0.18)
                a[s0:s0 + len(b)] += b
            s0 = int((draw + CD) * audio.SR)
            b = audio.beep(1320, 0.5, 0.4) + np.r_[np.zeros(int(0.06 * audio.SR)), audio.beep(1760, 0.44, 0.3)][:int(0.5 * audio.SR)]
            a[s0:s0 + len(b)] += b
        tracks.append(a)
    if guess:
        tracks.append(np.zeros(int(OUTRO * audio.SR)))
    tmp = tempfile.mkdtemp(prefix='flagsound_')
    wav = os.path.join(tmp, 'audio.wav')
    audio.write_wav(wav, np.concatenate(tracks))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    w = Writer(out, wav)
    n = len(data)
    sp = min(148, 900 / max(n, 1))
    tw = int(min(78, sp - 12))
    title = title or ('GUESS THE FLAG' if guess else 'IF FLAGS HAD A SOUND')
    total = n * int(round(seg * FPS)) + (int(round(OUTRO * FPS)) if guess else 0)
    done = 0

    def base(fi, revealed, axes=True):
        bg = Image.new('RGB', (W, H), (0, 0, 0))
        d = ImageDraw.Draw(bg)
        d.text((W / 2, 250), title, font=fit_text(d, title, 70, 980, font_path), fill=(255, 255, 255), anchor='mm')
        if guess:
            d.text((W / 2, 310), 'BY ITS SOUND', font=font(44, font_path), fill=(255, 214, 0), anchor='mm')
        ty = 380 if guess else 355
        for j, (im2, _, _) in enumerate(data):
            cx = W / 2 + (j - (n - 1) / 2) * sp
            if guess and not (j < fi or (j == fi and revealed)):
                d.rectangle((cx - tw / 2, ty - tw / 3, cx + tw / 2, ty + tw / 3), fill=(22, 22, 26), outline=(90, 90, 90))
                d.text((cx, ty), '?', font=font(int(tw / 2.4), font_path), fill=(150, 150, 150), anchor='mm')
            else:
                th = thumb(im2, j <= fi, tw)
                bg.paste(th, (int(cx - th.width / 2), int(ty - th.height / 2)))
        if axes:
            d.line((GX0, GY0, GX0, GY1), fill=(70, 70, 70), width=2)
            d.line((GX0, (GY0 + GY1) / 2, GX1, (GY0 + GY1) / 2), fill=(38, 38, 38), width=2)
        if watermark:
            d.text((W / 2, 1650), watermark, font=font(40, font_path), fill=(230, 230, 230), anchor='mm')
        return bg, d

    def name_on(d, s, fill=(255, 255, 255)):
        d.text((W / 2, 1040), s, font=fit_text(d, s, 74, 860, font_path), fill=fill, anchor='mm')

    def qbox(d, x0, y0, x1, y1, s, size, fill):
        d.rectangle((x0, y0, x1, y1), fill=(22, 22, 26), outline=(90, 90, 90), width=2)
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), s, font=font(size, font_path), fill=fill, anchor='mm')

    for fi, ((img, alpha, regs), name) in enumerate(zip(data, names)):
        h, wd = img.shape[:2]
        ox = BOX[0] + (BOX[2] - BOX[0] - wd) // 2
        oy = BOX[1] + (BOX[3] - BOX[1] - h) // 2
        g = Graph(regs, h)
        if guess:
            b, d = base(fi, False)
            qbox(d, ox, oy, ox + wd, oy + h, '?', 300, (70, 70, 80))
            name_on(d, f'FLAG {fi + 1} OF {n}', (150, 150, 150))
            hidden = np.array(b)
            cds = []
            for k in range(3):
                b, d = base(fi, False)
                qbox(d, ox, oy, ox + wd, oy + h, str(3 - k), 320, (255, 214, 0))
                name_on(d, 'ANSWER IN...', (255, 214, 0))
                cds.append(np.array(b))
            b, d = base(fi, True)
            name_on(d, name)
            rv = np.array(b)
            rv[oy:oy + h, ox:ox + wd][alpha] = img[alpha]
        else:
            b, d = base(fi, True)
            d.rectangle((ox - 2, oy - 2, ox + wd + 1, oy + h + 1), outline=(90, 90, 90), width=2)
            name_on(d, name)
            plain = np.array(b)
            rev = trace.Reveal(regs, (h, wd))
        for f in range(int(round(seg * FPS))):
            t = f / FPS
            u = min(t / draw, 1.0)
            if guess:
                fr = (hidden if t < draw else cds[min(int((t - draw) / (CD / 3)), 2)] if t < draw + CD else rv).copy()
            else:
                fr = plain.copy()
                m, p = rev.mask(u)
                if u >= 1 and t > draw + 0.12:
                    m = alpha
                fr[oy:oy + h, ox:ox + wd][m] = img[m]
                if u < 1:
                    cv2.circle(fr, (int((ox + p[0]) * 16), int((oy + p[1]) * 16)), 144, DOT, -1, cv2.LINE_AA, 4)
            g.draw(fr, u)
            w.add(fr)
            done += 1
            if progress:
                progress(done / total)
    if guess:
        b, d = base(n, True, False)
        d.text((W / 2, 760), 'HOW MANY', font=font(110, font_path), fill=(255, 255, 255), anchor='mm')
        d.text((W / 2, 890), 'DID YOU GET?', font=font(110, font_path), fill=(255, 255, 255), anchor='mm')
        d.text((W / 2, 1070), f'__ / {n}', font=font(120, font_path), fill=(255, 214, 0), anchor='mm')
        end = np.array(b)
        for _ in range(int(round(OUTRO * FPS))):
            w.add(end)
            done += 1
            if progress:
                progress(done / total)
    w.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return out
