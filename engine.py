# Checkers engine for make.fun tiny-checkers-01-run-20261201 (MIT, see LICENSE).
# 32-square bitboards, negamax + PVS + transposition table + capture
# quiescence, iterative deepening to a fixed node budget (deterministic:
# no clock, no unseeded randomness). Packed with `makefun compress`.
import json, os, sys, urllib.request

U = os.environ.get("MAKEFUN_ENV_URL") or sys.exit("MAKEFUN_ENV_URL is not set")
RK = [i // 4 for i in range(32)]
FL = [2 * (i % 4) + (i // 4) % 2 for i in range(32)]
NM = [chr(97 + FL[i]) + str(RK[i] + 1) for i in range(32)]


def _sq(r, f):
    return r * 4 + f // 2 if 0 <= r < 8 and 0 <= f < 8 and (r + f) % 2 == 0 else -1


STP = [[] for _ in range(32)]  # (to, dr) step destinations
JMP = [[] for _ in range(32)]  # (mid, land, dr) jump options
for _i in range(32):
    _r, _f = RK[_i], FL[_i]
    for _dr, _df in ((1, -1), (1, 1), (-1, -1), (-1, 1)):
        _m = _sq(_r + _dr, _f + _df)
        _l = _sq(_r + 2 * _dr, _f + 2 * _df)
        if _m >= 0:
            STP[_i].append((_m, _dr))
        if _m >= 0 and _l >= 0:
            JMP[_i].append((_m, _l, _dr))

# Piece-square tables (black perspective; white mirrors with 31-i).
_ADV = (0, 3, 7, 12, 18, 25, 33, 42)
_CTR = (0, 2, 4, 5, 5, 4, 2, 0)
PM = tuple(_ADV[RK[i]] + _CTR[FL[i]] + (4 if RK[i] == 0 else 0) for i in range(32))
PK = tuple(int(16 - 2 * (abs(RK[i] - 3.5) + abs(FL[i] - 3.5))) for i in range(32))
MATE = 100000


def parse(pos):
    """Position string -> (bm, bk, wm, wk, side_to_move, plies_since_capture)."""
    s, side, nc = pos.split()
    bm = bk = wm = wk = 0
    for i, ch in enumerate(s):
        if ch == "b":
            bm |= 1 << i
        elif ch == "B":
            bk |= 1 << i
        elif ch == "w":
            wm |= 1 << i
        elif ch == "W":
            wk |= 1 << i
    return bm, bk, wm, wk, 0 if side == "b" else 1, int(nc)


def _jc(cur, caps, occ, king, frm, path, out, en, fwd, last):
    """Recursive multi-jump DFS from cur; appends (frm, to, caps, path)."""
    moved = False
    for mid, land, dr in JMP[cur]:
        if (king or dr == fwd) and (en >> mid) & 1 and not (occ >> land) & 1:
            moved = True
            if not king and land in last:
                out.append((frm, land, caps | (1 << mid),
                            path + (land,) if path is not None else ()))
            else:
                _jc(land, caps | (1 << mid), occ & ~(1 << mid), king,
                    frm, path + (land,) if path is not None else None,
                    out, en & ~(1 << mid), fwd, last)
    if not moved and caps:
        out.append((frm, cur, caps, path if path is not None else ()))


def gen(bm, bk, wm, wk, t, paths=False):
    """All legal moves for side t as (frm, to, caps, path); captures compulsory."""
    if t == 0:
        om, ok, em, ek, fwd, last = bm, bk, wm, wk, 1, (28, 29, 30, 31)
    else:
        om, ok, em, ek, fwd, last = wm, wk, bm, bk, -1, (0, 1, 2, 3)
    en = em | ek
    occ = bm | bk | wm | wk
    out = []
    p = om | ok
    while p:
        l = p & -p
        i = l.bit_length() - 1
        p ^= l
        _jc(i, 0, occ & ~l, (ok >> i) & 1, i, (i,) if paths else None,
            out, en, fwd, last)
    if out:
        return out
    p = om | ok
    while p:
        l = p & -p
        i = l.bit_length() - 1
        p ^= l
        k = (ok >> i) & 1
        for to, dr in STP[i]:
            if (k or dr == fwd) and not (occ >> to) & 1:
                out.append((i, to, 0, (i, to) if paths else ()))
    return out


def do(bm, bk, wm, wk, t, m):
    """Apply move m for side t; returns new (bm, bk, wm, wk)."""
    f, o, c = m[0], m[1], m[2]
    if t == 0:
        om, ok, em, ek = bm, bk, wm, wk
    else:
        om, ok, em, ek = wm, wk, bm, bk
    k = (ok >> f) & 1
    om &= ~(1 << f)
    ok &= ~(1 << f)
    if k or (o >= 28 if t == 0 else o < 4):
        ok |= 1 << o
    else:
        om |= 1 << o
    em &= ~c
    ek &= ~c
    return (om, ok, em, ek) if t == 0 else (em, ek, om, ok)


def ev(bm, bk, wm, wk):
    """Static score, black perspective: material + piece-square tables."""
    s = 0
    b = bm
    while b:
        l = b & -b
        i = l.bit_length() - 1
        b ^= l
        s += 100 + PM[i]
    b = bk
    while b:
        l = b & -b
        i = l.bit_length() - 1
        b ^= l
        s += 300 + PK[i]
    b = wm
    while b:
        l = b & -b
        i = l.bit_length() - 1
        b ^= l
        s -= 100 + PM[31 - i]
    b = wk
    while b:
        l = b & -b
        i = l.bit_length() - 1
        b ^= l
        s -= 300 + PK[31 - i]
    if (bm | bk | wm | wk).bit_count() <= 6:
        # Endgame mop-up: the side a man up drives its kings at the enemy.
        mat = 100 * (bm.bit_count() - wm.bit_count()) + \
            300 * (bk.bit_count() - wk.bit_count())
        if mat >= 100 or mat <= -100:
            kb = bk if mat > 0 else wk
            ep = (wm | wk) if mat > 0 else (bm | bk)
            while kb:
                l = kb & -kb
                i = l.bit_length() - 1
                kb ^= l
                dm = 14
                e = ep
                while e:
                    n = e & -e
                    j = n.bit_length() - 1
                    e ^= n
                    dd = abs(RK[i] - RK[j]) + abs(FL[i] - FL[j])
                    if dd < dm:
                        dm = dd
                s += (14 - dm) * 4 * (1 if mat > 0 else -1)
    return s


N = [0]          # nodes searched for the current move
BUD = 40000      # fixed node budget per move (deterministic)
TT = {}          # (packed position) -> (depth, value, flag, best move)
KILL = {}        # remaining depth -> [killer move, killer move]


class _Abort(Exception):
    pass


def _order(ms, tt, kl=None):
    def k(m):
        if tt is not None and m == tt:
            return (0, 0)
        if kl and m in kl:
            return (1, 0)
        return (2, -m[2].bit_count())
    ms.sort(key=k)
    return ms


def sr(bm, bk, wm, wk, t, d, a, b, ply, nc):
    """Negamax with alpha-beta + TT; value from side t's perspective."""
    N[0] += 1
    if N[0] > BUD:
        raise _Abort
    if nc >= 40 or ply >= 400:
        return 0
    key = bm | (bk << 32) | (wm << 64) | (wk << 96) | (t << 128) | (nc << 129)
    e = TT.get(key)
    ttm = None
    if e and e[0] >= d:
        if e[2] == 0:
            return e[1]
        if e[2] == 1 and e[1] > a:
            a = e[1]
        elif e[2] == 2 and e[1] < b:
            b = e[1]
        if a >= b:
            return e[1]
        ttm = e[3]
    ms = gen(bm, bk, wm, wk, t)
    if not ms:
        return -MATE + ply
    if d <= 0:
        return qs(bm, bk, wm, wk, t, a, b, ply, nc, 0)
    ao = a
    kl = KILL.get(d)
    _order(ms, ttm, kl)
    best = -MATE
    bm_m = ms[0]
    for j, m in enumerate(ms):
        nb = do(bm, bk, wm, wk, t, m)
        if j == 0:
            v = -sr(*nb, 1 - t, d - 1, -b, -a,
                    ply + 1, 0 if m[2] else nc + 1)
        else:
            v = -sr(*nb, 1 - t, d - 1, -a - 1, -a,
                    ply + 1, 0 if m[2] else nc + 1)
            if a < v < b:
                v = -sr(*nb, 1 - t, d - 1, -b, -a,
                        ply + 1, 0 if m[2] else nc + 1)
        if v > best:
            best, bm_m = v, m
        if v > a:
            a = v
        if a >= b:
            if not m[2]:
                kl = KILL.setdefault(d, [None, None])
                if m != kl[0]:
                    kl[1] = kl[0]
                    kl[0] = m
            break
    fl = 2 if best <= ao else (1 if best >= b else 0)
    TT[key] = (d, best, fl, bm_m)
    if len(TT) > 300000:
        TT.clear()
    return best


def qs(bm, bk, wm, wk, t, a, b, ply, nc, qd):
    """Capture-only quiescence; value from side t's perspective."""
    N[0] += 1
    if N[0] > BUD:
        raise _Abort
    if nc >= 40 or ply >= 400:
        return 0
    st = ev(bm, bk, wm, wk) * (1 if t == 0 else -1)
    if st >= b:
        return b
    if st > a:
        a = st
    if qd > 40:
        return a
    ms = gen(bm, bk, wm, wk, t)
    if not ms:
        return -MATE + ply
    if not ms[0][2]:
        return a
    _order(ms, None)
    for m in ms:
        if not m[2]:
            break
        v = -qs(*do(bm, bk, wm, wk, t, m), 1 - t, -b, -a,
                ply + 1, 0, qd + 1)
        if v > a:
            a = v
        if a >= b:
            break
    return a


def best(bm, bk, wm, wk, t, nc, ply):
    """Iterative deepening to the fixed node budget; last completed depth wins."""
    ms = gen(bm, bk, wm, wk, t, paths=True)
    if len(ms) == 1:
        return ms[0]
    pick = ms[0]
    N[0] = 0
    d = 1
    while N[0] < BUD and d <= 16:
        try:
            _order(ms, None)
            cur = ms[0]
            a = -MATE
            for m in ms:
                v = -sr(*do(bm, bk, wm, wk, t, m), 1 - t, d - 1,
                        -MATE, -a, ply + 1, 0 if m[2] else nc + 1)
                if v > a:
                    a, cur = v, m
        except _Abort:
            break
        pick = cur
        d += 1
    return pick


def post(p, body):
    req = urllib.request.Request(
        U + p, data=json.dumps(body).encode(),
        headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=9) as r:
            return json.load(r)
    except Exception as e:
        sys.exit(f"{p}: {e}")


while True:
    g = post("/game", {})
    if g["status"] == "done":
        break
    while g["status"] == "your_move":
        bm, bk, wm, wk, t, nc = parse(g["position"])
        m = best(bm, bk, wm, wk, t, nc, g.get("plies", 0))
        s = "".join(NM[i] for i in m[3])
        if s not in g["legal_moves"]:
            s = g["legal_moves"][0]
        g = post("/move", {"game": g["game"], "move": s})
    print(f"game {g['game']}: {g['outcome']} by {g['reason']}", file=sys.stderr)
print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, {g.get('losses')} lost",
      file=sys.stderr)
