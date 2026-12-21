#!/usr/bin/env python3
"""MHTri furnishings - which furnishing each Decor Center genre gives next in Monster Hunter Tri, whether it
is new or a duplicate, and the exact points of the current offers.

Command-line twin of the app: same calculation (furnishings_core.view), same live reading of Dolphin's RAM,
same save search. Works on Windows, Linux and macOS, with Dolphin (Flatpak, installed or portable), for the
European (RMHP08) and North American (RMHE08) versions. Only Python 3 is needed.

  python furnishings_portable.py            next furnishing per genre, research status, Decor Center offers
  python furnishings_portable.py --watch    stays open and updates live while you play
  python furnishings_portable.py --find     lists the saves found and the live status

Source: if Dolphin is running the game, its RAM is read live (macOS: run it with sudo); otherwise the latest
save. --save FILE or --dolphin FOLDER choose the save, --no-live ignores the running game.

How it works: when a genre reaches 100 points you get the furnishing already chosen for it. The next one is
drawn when you close the "item received" window: make a Dolphin save state (Shift+F1) before closing it, and
reload it (F1) if this tool shows DUPLICATE.
"""
import argparse, json, os, sys, time

import furnishings_core as fc
import dolphin_mem as dm
import dolphin_save as ds

DATA = None          # the portable file fills this in; from source it is read from ../data/furnishings.json
WHAT_RULE = ('When a genre reaches 100 points you get the furnishing shown. It is already decided and does '
             'not change until you collect it.')
WHAT_DUP = '%s: the next one is a duplicate. Collect it anyway, once: only then the game picks another.'
WHAT_OK = 'Every next furnishing is new: nothing to do, keep researching.'
WHAT_LIVE = ('To steer the following one: when the "item received" window appears, make a Dolphin save state '
             '(Shift+F1) and close the window: the new next one shows up here right away. If it says '
             'DUPLICATE, load the state (F1) and close the window a moment earlier or later. When it says NEW, '
             'save in game.')
WHAT_SAVE = ('To steer the following one: when the "item received" window appears, make a Dolphin save state '
             '(Shift+F1). Close the window, save in game and run this again. If it says DUPLICATE, load the '
             'state (F1) and close the window a moment earlier or later.')


def data():
    global DATA
    if DATA is None:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, '..', 'data', 'furnishings.json'), encoding='utf-8') as f:
            DATA = json.load(f)
    return DATA


# ---------------------------------------------------------------- terminal

class Ink:
    """ANSI colours when writing to a terminal (Windows 10+ too), plain text otherwise."""
    def __init__(self):
        self.on = sys.stdout.isatty() and not os.environ.get('NO_COLOR')
        if self.on and os.name == 'nt':
            os.system('')                    # turns on ANSI sequences in the Windows console

    def __call__(self, text, code):
        return '\033[%sm%s\033[0m' % (code, text) if self.on else text


INK = Ink()
GOLD, SEA, DIM, BOLD, RED, GREEN = '1;33', '36', '2', '1', '31', '32'


def wrap(text, width=96, indent=''):
    out, line = [], indent
    for w in text.split():
        if len(line) + len(w) + 1 > width and line.strip():
            out.append(line.rstrip())
            line = indent
        line += w + ' '
    out.append(line.rstrip())
    return '\n'.join(out)


def clear():
    if sys.stdout.isatty():
        os.system('cls') if os.name == 'nt' else print('\033[2J\033[H', end='')


# ---------------------------------------------------------------- where the state comes from

class Source:
    """Live RAM if Dolphin is running the game, otherwise a save file."""

    def __init__(self, a):
        self.a, self.mem, self.path, self.mac_denied = a, None, None, False

    def attach(self):
        if self.a.no_live or self.a.save or self.a.dolphin:
            return None
        try:
            self.mem = dm.attach()
        except PermissionError:
            self.mem, self.mac_denied = None, True
        except Exception:
            self.mem = None
        return self.mem

    def pick_save(self):
        a = self.a
        if a.save:
            return a.save
        saves = ds.find_saves_in(a.dolphin) if a.dolphin else ds.find_saves()
        return saves[0]['path'] if saves else None

    def read(self):
        """(state, description) or (None, reason)"""
        if self.mem and not self.mem.alive():
            self.mem.close()
            self.mem = None
        if self.mem is None:
            self.attach()
        if self.mem:
            st = fc.from_live(self.mem)
            label = 'Live from Dolphin (%s)' % self.mem.game.decode()
            if st is None:
                return None, label + ': load your character.'
            st['source'], st['region'] = label, self.mem.region
            return st, label
        self.path = self.pick_save()
        if not self.path:
            where = [self.a.dolphin] if self.a.dolphin else ds.dolphin_user_dirs()
            return None, ('No Monster Hunter Tri save found. Looked in:\n  ' + '\n  '.join(where) +
                          '\nUse --dolphin FOLDER or --save FILE.')
        try:
            info = ds.read_file(self.path)
        except (OSError, ValueError) as e:
            return None, 'Cannot read %s (%s).' % (self.path, e)
        slots = [s for s, _ in info['chars']]
        slot = self.a.slot if self.a.slot in slots else info['current']
        st = fc.from_block(ds.slot_block(info['data'], slot))
        st['source'] = 'Save file %s (read at %s)' % (self.path, time.strftime('%H:%M:%S'))
        st['region'] = ds.region_of(self.path)
        st['checksum_ok'] = info['checksum_ok']
        return st, st['source']

    def notes(self, st):
        n = []
        if not self.mem and not (self.a.no_live or self.a.save or self.a.dolphin):
            n.append('macOS does not allow reading Dolphin\'s memory: for live reading run this with sudo. '
                     'Showing the last save.' if self.mac_denied else
                     'Dolphin is not running Monster Hunter Tri: showing the last save. '
                     'With --watch it switches to live reading as soon as you start the game.')
        if st.get('checksum_ok') is False:
            n.append('Warning: the save checksum is not valid.')
        if st.get('region') == 'us':
            n.append('North American version: memory addresses derived from the European ones, not verified.')
        if st.get('region') == 'jp':
            n.append('Japanese version: not supported, the data may be wrong.')
        return n


# ---------------------------------------------------------------- output

def show(st, a, src, prev_reward=None):
    v = fc.view(st, data(), 'en')
    who = ('  ·  ' + st['name']) if st.get('name') else ''
    print(INK('● ' + st['source'], GREEN if src.mem else DIM) + who)
    for n in src.notes(st):
        print(INK(wrap(n), RED if 'Warning' in n else DIM))
    print()
    r = v['research']
    if r:
        print(INK('Research in progress: %s. %d online quests to go.' % (r[1], r[2]) if r[0] == 'running' else
                  'Research finished: visit the Decor Center to collect the points.', SEA))
        print()

    aw = v['award']
    print(INK('Furnishings award: you have %d of 24, it takes %d%s.' % (
        aw['have'], aw['need'], ': award reached' if aw['done'] else ' (any source counts)'), DIM))
    print()
    print(INK('%-13s %-15s %-16s  %s' % ('GENRE', 'DECOR CENTER', 'POINTS', 'NEXT FURNISHING'), DIM))
    for g, e in enumerate(v['genres']):
        pts = '%d / 100' % e['points'] + (' (+%d)' % e['pending'] if e['pending'] else '')
        tag = INK('COMPLETE', DIM) if e['complete'] else INK('DUPLICATE', RED) if e['dup'] else \
            INK('ALREADY HAVE IT', SEA) if e['next_elsewhere'] else INK('NEW', GREEN)
        owned = '%d of 6' % e['owned'] + (' +%d else' % e['elsewhere'] if e['elsewhere'] else '')
        changed = INK('  just changed', GOLD) if prev_reward and prev_reward[g] != st['reward'][g] else ''
        print('%s %-15s %-16s  %s  %s%s' % (INK('%-13s' % e['genre'], BOLD), owned, pts,
                                            INK(e['next'], BOLD), tag, changed))
        if e['complete']:
            print(INK('%47s%s' % ('', 'You already own all 6 furnishings of this genre.'), DIM))
        elif e['reaches']:
            print(INK('%47s%s' % ('', 'collecting reaches 100: you get %s.' % e['next']), DIM))
        if e['next_elsewhere']:
            print(INK('%47s%s' % ('', 'Obtained another way (e.g. trader): it already counts for the award.'), DIM))

    print()
    print(INK('Decor Center offers', BOLD))
    if v['offers'] is None:
        print(INK('  The new offers show up once the current research is finished.', DIM))
    else:
        print(INK(wrap('Same order as in the game. The number is the guaranteed percentage the goods add '
                       '(100% = furnishing); the game only shows a range.', indent='  '), DIM))
        for g, goods in enumerate(v['offers']):
            print('  ' + INK(v['genres'][g]['genre'], BOLD))
            for n, o in enumerate(goods, 1):
                mats = ' + '.join('%s x%d' % (name, q) for name, q in o['items'])
                bonus = INK('  +%d%% to %s' % (o['bonus'], o['bonus_to']), DIM) if o['bonus'] else ''
                print('    %s  %d. %s%s' % (INK('%+4d%%' % o['pts'], GREEN if o['pts'] >= 30 else DIM), n, mats,
                                            bonus))

    print()
    print(INK('What to do', BOLD))
    tips = [WHAT_RULE, WHAT_DUP % ', '.join(v['duplicates']) if v['duplicates'] else WHAT_OK,
            WHAT_LIVE if src.mem else WHAT_SAVE]
    for w in tips:
        print(wrap(w, indent='  • ').replace('\n  • ', '\n    '))


def find(a):
    dirs = [a.dolphin] if a.dolphin else ds.dolphin_user_dirs()
    print('Dolphin folders checked:')
    for d in dirs:
        print('  %s %s' % ('[yes]' if os.path.isdir(d) else '[no] ', d))
    saves = ds.find_saves_in(a.dolphin) if a.dolphin else ds.find_saves()
    print('Saves found (the first one is used):' if saves else 'No save found.')
    for e in saves:
        print('  %s  %s  %s' % (ds.fmt_time(e['mtime']), e['region'], e['path']))
    try:
        mem = dm.attach()
    except PermissionError:
        mem = None
        print('Live reading: not allowed (macOS: run with sudo).')
    else:
        print('Live reading: %s' % ('Dolphin is running %s' % mem.game.decode() if mem else
                                    'Dolphin is not running Monster Hunter Tri'))


def watch(a, src):
    last = prev = None
    while True:
        st, msg = src.read()
        key = (repr({k: v for k, v in st.items() if k != 'source'}), st['source'].split(' (read at')[0]) \
            if st else msg
        if key != last:
            last = key
            clear()
            if not st:
                print(msg)
            else:
                show(st, a, src, prev)
                prev = st['reward']
                print(INK('\n' + ('Updates live while you play.' if src.mem else
                                  'Updates every time you save in game.') + '  Ctrl+C to quit.', DIM), flush=True)
        time.sleep(0.25 if src.mem else 1)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors='replace')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--watch', action='store_true', help='stay open and update live while you play')
    ap.add_argument('--find', action='store_true', help='list the saves found and the live status')
    ap.add_argument('--save', help='save file to use (data00..data05)')
    ap.add_argument('--dolphin', help='folder to search for saves (Dolphin user folder, Wii folder...)')
    ap.add_argument('--slot', type=int, choices=(0, 1, 2), help='character in the save file')
    ap.add_argument('--no-live', action='store_true', help='ignore the running game, use the save')
    a = ap.parse_args(argv)

    if a.find:
        return find(a)
    src = Source(a)
    if a.watch:
        try:
            watch(a, src)
        except KeyboardInterrupt:
            pass
        return
    st, msg = src.read()
    if not st:
        sys.exit(msg)
    show(st, a, src)


if __name__ == '__main__':
    main()
