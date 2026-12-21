"""Furnishings in MH Tri: the calculation shared by the app and the command line (no GUI, no printing).

Character block (Q_UserData) in the save and in Dolphin's RAM:
  +0x5270 NoteTimer, 0x18 bytes: slot, gain, bonus slot, bonus gain, seed04 (u16), voyage (s8), pad,
          reward[4] (index 0-5 of the furnishing each genre gives at 100 points, already decided),
          points[4], seed10[4] (u16, one per genre: the Decor Center offers)
  +0x4AD8 items ever obtained, u32[30]: bit (id & 31) of word id / 32, set by any source (Decor Center,
          trader, ...). The furnishings are items 513-536 (513 + genre * 6 + index).
  +0x5288 furnishings collected at the Decor Center, u32: bit = genre * 6 + index. Only the Decor Center
          sets it, and its reward list shows only these.
The furnishings award counts the items ever obtained: AWARD_NEED of the 24, from any source.
The next furnishing is drawn (ran_suu(1) % 6) on the frame you close the "item received" window:
that is where it can be steered, with a Dolphin save state.
"""
import struct

T = 0x5270
OWNED = 0x5288
SEEN = 0x4AD8
FURN0 = 513                                  # item id of the first furnishing
AWARD_NEED = 20                              # lb_award_check_all case 21: 20 of items 513-536 obtained
# lobby_world_block: pointer to the loaded character's Q_UserData, in MEM2.
# PAL verified in game; NTSC-U derived from the known .sdata shift (PAL = NTSC + 0x24C0), not verified.
LWB = {'eu': 0x80796D40, 'us': 0x80796D40 - 0x24C0}
NSLOT = 4                                    # genres unlocked (all four once the Decor Center is complete)


def char_name(block):
    b = block[3:19].split(b'\0')[0]
    if not b or any(c < 0x20 or 0x7F <= c < 0xA0 for c in b):
        return None
    return b.decode('latin-1')


def seen_mask(block):
    """24-bit mask (bit genre * 6 + index) of the furnishings ever obtained, from any source"""
    words = struct.unpack('>30I', block[SEEN:SEEN + 120])
    return sum(1 << k for k in range(24) if (words[(FURN0 + k) // 32] >> ((FURN0 + k) & 31)) & 1)


def parse(block):
    t = block[T:T + 0x18]
    vy = t[6] - 256 if t[6] > 127 else t[6]
    return {'slot': t[0], 'gain': t[1], 'bslot': t[2], 'bgain': t[3], 'voyage': vy,
            'seed04': struct.unpack('>H', t[4:6])[0], 'seed10': list(struct.unpack('>4H', t[16:24])),
            'reward': list(t[8:12]), 'points': list(t[12:16]),
            'owned': struct.unpack('>I', block[OWNED:OWNED + 4])[0], 'seen': seen_mask(block),
            'name': char_name(block)}


def from_block(block):
    """state from the character block of a save"""
    return parse(block)


def next_mem2(mem):
    """Windows/macOS: if the region picked as MEM2 gives no sensible data, try the next candidate."""
    c = getattr(mem, 'mem2_candidates', None)
    if c and len(c) > 1 and hasattr(mem, 'base'):
        i = c.index(mem.base[2]) if mem.base[2] in c else -1
        mem.base[2] = c[(i + 1) % len(c)]


def from_live(mem):
    """state from Dolphin's RAM (dolphin_mem.Mem), None while no character is loaded"""
    if mem.region not in LWB:
        return None
    p = mem.u32(LWB[mem.region])
    if not 0x90000000 <= p < 0x94000000 - 0x6000:
        return None                          # title screen: no character loaded yet
    s = parse(mem.read(p, OWNED + 8))
    if not s['name'] or any(r > 5 for r in s['reward']) or not -1 <= s['voyage'] <= 5:
        next_mem2(mem)
        return None
    return s


def lcg(v):
    """ran_suu: s = max(s,1)*176 % 65363"""
    return ((v or 1) * 176) % 65363


def visit_bonus(D, seed04, nslot=NSLOT):
    """bonus of the Decor Center visit: (kind, genre)"""
    s = lcg(seed04)
    roll, acc, kind = s % 100, 0, 0
    for w, k in D['bonus_kind'][nslot != 1]:
        acc += w
        if roll < acc:
            kind = k
            break
    s = lcg(s)
    return kind, s % nslot


def offers(D, seed, slot, nslot, bkind, bslot):
    """the 6 goods genre `slot` offers, in the Decor Center order, with the points they will give.

    The points are decided here, when the list is created (verified in game): the game only shows
    a range on screen, this is the exact value."""
    goods = D['goods']
    order = list(range(len(goods)))
    out = []
    for i in range(6):
        seed = lcg(seed)
        kind = [0, 1, 4, 5][seed % 4] if nslot == 1 else seed % 6
        seed = lcg(seed)
        left = len(goods) - i
        g = order.pop(seed % left if left > 0 else 0)
        dice = D['dice'][kind]
        pts, bonus, bto = goods[g]['pts'], 0, None
        seed = lcg(seed)
        roll, acc, k = seed % 100, 0, 0
        while dice[2 * k]:
            acc += dice[2 * k]
            if roll < acc:
                d = dice[2 * k + 1]
                if kind in (2, 3):
                    if d <= 0:
                        pts += d
                    elif nslot > 1:
                        bonus += d
                        seed = lcg(seed)
                        bto = (slot + seed % (nslot - 1) + 1) % nslot
                else:
                    pts += d
                break
            k += 1
        if (bkind == 1 and bslot == slot) or (bkind == 2 and kind <= 1) or \
                (bkind == 3 and kind in (2, 3)) or (bkind == 4 and kind in (4, 5)):
            pts += 5
        out.append({'items': goods[g]['items'], 'pts': pts, 'bonus': bonus, 'bto': bto})
    return out


def view(s, D, lang='en'):
    """Everything the app and the command line show, from a state: one source for both.

    {'research': None | ('running', genre, quests_left) | ('done',),
     'genres': [{'genre', 'owned', 'elsewhere', 'points', 'pending', 'next', 'dup', 'next_elsewhere',
                 'complete', 'reaches'}],
     'duplicates': [genre names whose next furnishing is a duplicate],
     'award': {'have', 'need', 'done'}: furnishings ever obtained (any source) for the award,
     'offers': None while research runs, else [[{'items': [(name, qty)], 'pts', 'bonus', 'bonus_to'}] * 6] * 4}"""
    gname = lambda g: D['genres'][g][lang]
    pending = [0] * NSLOT
    if s['gain'] and 0 <= s['slot'] < NSLOT:
        pending[s['slot']] += s['gain']
    if s['bgain'] and 0 <= s['bslot'] < NSLOT:
        pending[s['bslot']] += s['bgain']
    if s['voyage'] > 0 and s['gain'] and s['slot'] < NSLOT:
        research = ('running', gname(s['slot']), s['voyage'])
    elif s['voyage'] <= 0 and s['gain']:
        research = ('done',)
    else:
        research = None

    genres, dups = [], []
    for g in range(NSLOT):
        j = s['reward'][g] if s['reward'][g] < 6 else 0
        mask = (s['owned'] >> (g * 6)) & 0x3F
        other = (s['seen'] >> (g * 6)) & 0x3F & ~mask      # obtained another way, not at the Decor Center
        owned = bin(mask).count('1')
        complete = owned == 6
        dup = bool((mask >> j) & 1) and not complete
        pts = s['points'][g]
        genres.append({'genre': gname(g), 'owned': owned, 'elsewhere': bin(other).count('1'), 'points': pts,
                       'pending': pending[g], 'next': D['furn'][g][j][lang], 'next_index': j, 'dup': dup,
                       'next_elsewhere': bool((other >> j) & 1) and not complete, 'complete': complete,
                       'reaches': bool(pending[g]) and pts + pending[g] >= 100 and not complete})
        if dup:
            dups.append(gname(g))

    offer_list = None
    if s['voyage'] <= 0:
        item = lambda i: D['items'].get(str(i), {}).get(lang, '#%d' % i)
        bk, bs = visit_bonus(D, s['seed04'])
        offer_list = []
        for g in range(NSLOT):
            offer_list.append([{'items': [(item(i), q) for i, q in o['items']], 'pts': o['pts'],
                                'bonus': o['bonus'], 'bonus_to': gname(o['bto']) if o['bonus'] else None}
                               for o in offers(D, s['seed10'][g], g, NSLOT, bk, bs)])
    have = bin((s['seen'] | s['owned']) & 0xFFFFFF).count('1')
    award = {'have': have, 'need': AWARD_NEED, 'done': have >= AWARD_NEED}
    return {'research': research, 'genres': genres, 'duplicates': dups, 'award': award, 'offers': offer_list}
