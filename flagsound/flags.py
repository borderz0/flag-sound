import json
import os
import urllib.request

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get('FLAGSOUND_CACHE', os.path.join(os.path.expanduser('~'), '.cache', 'flagsound'))
URL = 'https://flagcdn.com/w1280/{}.png'

with open(os.path.join(HERE, 'codes.json'), encoding='utf-8') as f:
    NAMES = json.load(f)


def _norm(s):
    return ''.join(ch for ch in s.lower() if ch.isalnum())


ALIASES = {'usa': 'us', 'america': 'us', 'uk': 'gb', 'britain': 'gb', 'greatbritain': 'gb', 'england': 'gb-eng',
           'scotland': 'gb-sct', 'wales': 'gb-wls', 'northernireland': 'gb-nir', 'southkorea': 'kr',
           'northkorea': 'kp', 'russia': 'ru', 'drc': 'cd', 'czechia': 'cz', 'ivorycoast': 'ci'}
_BY_NAME = {_norm(n): c for c, n in NAMES.items()}


def resolve(s):
    k = s.strip().lower()
    if k in NAMES:
        return k
    n = _norm(s)
    if n in ALIASES:
        return ALIASES[n]
    if n in _BY_NAME:
        return _BY_NAME[n]
    hits = [c for nm, c in _BY_NAME.items() if nm.startswith(n)]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(f'unknown flag "{s}". Try a 2-letter code like "fr", or run: flagsound --list')


def display_name(code):
    return NAMES.get(code, code).upper()


def fetch(code):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'{code}.png')
    if not os.path.exists(p):
        req = urllib.request.Request(URL.format(code), headers={'User-Agent': 'flagsound'})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(p, 'wb') as f:
            f.write(data)
    return p


def load(code, box_w, box_h, path=None):
    raw = cv2.imread(path or fetch(code), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise ValueError(f'could not read the image for "{code}"')
    if raw.ndim == 2:
        raw = cv2.cvtColor(raw, cv2.COLOR_GRAY2BGRA)
    if raw.shape[2] == 3:
        raw = cv2.cvtColor(raw, cv2.COLOR_BGR2BGRA)
    im = cv2.cvtColor(raw, cv2.COLOR_BGRA2RGBA)
    s = min(box_w / im.shape[1], box_h / im.shape[0])
    im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_AREA)
    alpha = im[:, :, 3] > 128
    return (im[:, :, :3] * alpha[..., None]).astype(np.uint8), alpha
