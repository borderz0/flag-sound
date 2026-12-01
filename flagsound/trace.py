import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt


def regions(img, alpha):
    h, w = img.shape[:2]
    q = (img // 24).reshape(-1, 3)
    keys, inv, cnt = np.unique(q, axis=0, return_inverse=True, return_counts=True)
    major = [i for i in np.argsort(-cnt) if cnt[i] > 0.004 * h * w][:7]
    cents = np.array([img.reshape(-1, 3)[inv.ravel() == i].mean(0) for i in major])
    d = ((img.reshape(-1, 1, 3).astype(float) - cents[None]) ** 2).sum(2)
    lab = d.argmin(1).reshape(h, w)
    lab[~alpha] = -1
    out = []
    for ci, c in enumerate(cents):
        m = (lab == ci).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, cc, st, _ = cv2.connectedComponentsWithStats(m, 8)
        for k in range(1, n):
            if st[k, 4] < 0.0025 * h * w:
                continue
            rm = (cc == k).astype(np.uint8)
            cs, _ = cv2.findContours(rm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            ct = max(cs, key=len)[:, 0, :].astype(float)
            out.append(dict(mask=rm, color=tuple(int(v) for v in c), area=st[k, 4], contour=ct,
                            top=st[k, 1], left=st[k, 0]))
    out.sort(key=lambda r: (-round(r['area'] / (h * w) * 6), r['top'], r['left']))
    for r in out:
        r['subs'] = [(order_path(r['contour']), r['mask'])]
    out += detail_regions(img, alpha, out)
    grow_into_gaps(out, alpha)
    for r in out:
        r['path'] = np.vstack([p for p, _ in r['subs']])
        r['cuts'] = np.cumsum([len(p) for p, _ in r['subs']])
    timeline(out)
    return out


def detail_regions(img, alpha, big):
    h, w = alpha.shape
    claimed = np.zeros((h, w), np.uint8)
    for r in big:
        claimed |= r['mask']
    resid = (alpha & ~cv2.dilate(claimed, np.ones((3, 3), np.uint8)).astype(bool)).astype(np.uint8)
    n, cc, st, _ = cv2.connectedComponentsWithStats(resid, 8)
    groups = {}
    for k in range(1, n):
        if st[k, 4] < 12:
            continue
        cm = (cc == k).astype(np.uint8)
        col = img[cm.astype(bool)].mean(0)
        cs, _ = cv2.findContours(cm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        groups.setdefault(tuple((col // 48).astype(int)), []).append(
            dict(mask=cm, color=col, area=st[k, 4], contour=max(cs, key=len)[:, 0, :].astype(float),
                 c=(st[k, 0] + st[k, 2] / 2, st[k, 1] + st[k, 3] / 2)))
    details = []
    for comps in groups.values():
        comps.sort(key=lambda c: (c['c'][1], c['c'][0]))
        order = [comps.pop(0)]
        while comps:
            lx, ly = order[-1]['c']
            j = min(range(len(comps)), key=lambda i: (comps[i]['c'][0] - lx) ** 2 + (comps[i]['c'][1] - ly) ** 2)
            order.append(comps.pop(j))
        area = sum(c['area'] for c in order)
        col = sum(c['color'] * c['area'] for c in order) / area
        details.append(dict(color=tuple(int(v) for v in col), area=area,
                            subs=[(order_path(c['contour']), c['mask']) for c in order]))
    details.sort(key=lambda r: -r['area'])
    return details


def grow_into_gaps(regs, alpha):
    h, w = alpha.shape
    lab = np.full((h, w), -1, np.int32)
    ids = []
    for i, r in enumerate(regs):
        for j, (_, sm) in enumerate(r['subs']):
            lab[sm.astype(bool) & (lab < 0)] = len(ids)
            ids.append((i, j))
    _, (iy, ix) = distance_transform_edt(lab < 0, return_indices=True)
    near = np.where(alpha, lab[iy, ix], -1)
    for n, (i, j) in enumerate(ids):
        p, _ = regs[i]['subs'][j]
        regs[i]['subs'][j] = (p, (near == n).astype(np.uint8))
    for r in regs:
        r['mask'] = np.zeros((h, w), np.uint8)
        for _, sm in r['subs']:
            r['mask'] |= sm


def order_path(ct):
    i0 = np.lexsort((ct[:, 0], ct[:, 1]))[0]
    p = np.roll(ct, -i0, axis=0)
    a = p[0]
    m = len(p) - 1
    while m > len(p) * 0.5:
        seg = p[m:]
        v = p[m] - a
        L = np.hypot(*v) + 1e-9
        if (np.abs(v[0] * (seg[:, 1] - a[1]) - v[1] * (seg[:, 0] - a[0])) / L).max() > 2.5:
            break
        m -= 1
    p = p[:m + 2]
    p = np.vstack([p, p[:1]]) if len(p) < 3 else p
    dl = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    s = np.linspace(0, dl[-1], max(int(dl[-1] / 1.5), 20))
    return np.stack([np.interp(s, dl, p[:, 0]), np.interp(s, dl, p[:, 1])], 1)


def timeline(regs):
    wts = np.array([len(r['path']) ** 0.6 for r in regs])
    wts = wts / wts.sum()
    t0 = np.r_[0, np.cumsum(wts)[:-1]]
    for r, a, b in zip(regs, t0, wts):
        r['t0'], r['dur'] = a, b


def pos_at(regs, u):
    for i, r in enumerate(regs):
        if u < r['t0'] + r['dur'] or i == len(regs) - 1:
            f = min(max((u - r['t0']) / r['dur'], 0), 1)
            return i, r['path'][int(f * (len(r['path']) - 1))], f


class Reveal:
    def __init__(self, regs, shape):
        self.regs = regs
        self.h, self.w = shape
        self.done = np.zeros(shape, np.uint8)
        self.sub = np.zeros(shape, np.uint8)
        self.last_i = 0
        self.last_j = 0

    def mask(self, u):
        i, p, frac = pos_at(self.regs, u)
        if i != self.last_i:
            for r in self.regs[self.last_i:i]:
                self.done |= r['mask']
            self.last_i = i
            self.sub = np.zeros((self.h, self.w), np.uint8)
            self.last_j = 0
        r = self.regs[i]
        k = max(int(frac * (len(r['path']) - 1)), 1)
        j = min(int(np.searchsorted(r['cuts'], k, 'right')), len(r['subs']) - 1)
        for jj in range(self.last_j, j):
            self.sub |= r['subs'][jj][1]
        self.last_j = max(self.last_j, j)
        s0 = int(r['cuts'][j - 1]) if j > 0 else 0
        fan = np.zeros((self.h, self.w), np.uint8)
        if k - s0 >= 2:
            cv2.fillPoly(fan, [np.round(r['path'][s0:k + 1]).astype(np.int32)], 1)
            fan = cv2.dilate(fan, np.ones((7, 7), np.uint8))
        m = self.done | self.sub | (fan & r['subs'][j][1])
        if u >= 1:
            m = self.done | r['mask']
        return m.astype(bool), p
