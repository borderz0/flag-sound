import argparse
import os
import sys

from . import flags, video


_last = [-1]


def bar(p):
    pct = int(p * 100)
    if pct == _last[0]:
        return
    _last[0] = pct
    n = pct * 30 // 100
    sys.stdout.write(f'\r  [{"#" * n}{"." * (30 - n)}] {pct:3d}%')
    sys.stdout.flush()


def main(argv=None):
    ap = argparse.ArgumentParser(prog='flagsound', description='Turn flags into sound: a dot traces each flag, '
                                 'and the height of the dot becomes the pitch.')
    ap.add_argument('flags', nargs='*', help='flags by 2-letter code or name, e.g. fr japan "south korea" gb-sct')
    ap.add_argument('-o', '--out', help='output .mp4 (default: flagsound_<flags>.mp4)')
    ap.add_argument('-m', '--mode', choices=['trace', 'guess'], default='trace',
                    help='trace: the flag is drawn while it plays. guess: the flag stays hidden, then a 3-2-1 reveal')
    ap.add_argument('-t', '--title', help='text at the top of the video')
    ap.add_argument('-w', '--watermark', default='', help='small text near the bottom, e.g. your handle')
    ap.add_argument('-d', '--draw', type=float, default=4.6, help='seconds spent tracing each flag (default 4.6)')
    ap.add_argument('--hold', type=float, default=0.9, help='seconds the finished flag stays on screen (trace mode)')
    ap.add_argument('--font', help='path to a .ttf font (default: built-in font)')
    ap.add_argument('--image', action='append', default=[], metavar='CODE=FILE',
                    help='use your own image for a flag, e.g. --image xx=myflag.png (any code works)')
    ap.add_argument('--list', action='store_true', help='list every flag code and name, then exit')
    a = ap.parse_args(argv)
    if a.list:
        for c, n in sorted(flags.NAMES.items()):
            print(f'{c:8s} {n}')
        return 0
    images = {}
    for spec in a.image:
        code, _, path = spec.partition('=')
        if not path or not os.path.exists(path):
            ap.error(f'--image {spec}: file not found')
        images[code.lower()] = path
        flags.NAMES.setdefault(code.lower(), os.path.splitext(os.path.basename(path))[0])
    if not a.flags and not images:
        ap.error('name at least one flag, e.g.: flagsound france japan brazil')
    try:
        codes = [flags.resolve(s) if s.lower() not in images else s.lower() for s in a.flags]
    except ValueError as e:
        ap.error(str(e))
    codes += [c for c in images if c not in codes]
    out = a.out or f'flagsound_{"_".join(codes)}.mp4'
    print(f'Rendering {", ".join(flags.display_name(c) for c in codes)} ({a.mode} mode)')
    video.render(codes, out, a.mode, a.title, a.watermark, a.draw, a.hold, a.font, bar, images)
    print(f'\nSaved {os.path.abspath(out)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
