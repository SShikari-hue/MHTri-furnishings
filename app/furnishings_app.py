#!/usr/bin/env python3
"""MHTri furnishings: for each genre, which furnishing you get at the next collection and whether it is
new or a duplicate, plus the exact points of the Decor Center offers. The calculation is in
furnishings_core.py, shared with the command-line version.
"""
import json, os, tkinter as tk
from tkinter import ttk

import furnishings_core as fc
import ui_kit

TEXT = {
    'it': {
        'genre': 'Genere', 'next': 'Prossimo arredo', 'new': 'NUOVO', 'dup': 'DOPPIONE', 'done': 'COMPLETO',
        'elsewhere': ' · +%d altrove', 'got': 'GIÀ OTTENUTO',
        'got_sub': 'Ce l\'hai già, preso in altro modo (es. al mercantile): conta già per l\'award. '
                   'Ritirarlo qui lo aggiunge solo alla lista del Decor Center.',
        'award': 'Award degli arredi: ne hai %d su 24, ne servono %d (vale qualsiasi provenienza).',
        'award_done': 'Award degli arredi: ne hai %d su 24, ne servono %d: award raggiunto.',
        'owned': '%d di 6 dal Decor Center', 'points': '%d / 100 punti', 'incoming': '+%d in arrivo',
        'changed': 'appena cambiato', 'all_owned': 'Hai già tutti e 6 gli arredi di questo genere.',
        'research': 'Ricerca in corso: %s. Mancano %d missioni online.',
        'research_done': 'Ricerca finita: passa dal Decor Center per ritirare i punti.',
        'reach': 'al ritiro arrivi a 100: ricevi %s.',
        'what': 'Cosa fare',
        'h_rule': 'Quando un genere arriva a 100 punti ricevi l\'arredo indicato a destra. '
                  'È già deciso e non cambia finché non lo ritiri.',
        'h_dup': '%s: il prossimo è un doppione. Ritiralo comunque, una volta: solo così il gioco ne sceglie un altro.',
        'h_manip': 'Per scegliere il successivo: quando compare la finestra dell\'arredo ricevuto, fai uno stato '
                   'salvato in Dolphin (Maiusc+F1). Chiudi la finestra, salva in gioco e guarda qui. '
                   'Se esce DOPPIONE, ricarica lo stato (F1) e chiudi la finestra un attimo prima o dopo.',
        'h_ok': 'Tutti i prossimi arredi sono nuovi: non serve fare niente, continua le ricerche.',
        'h_manip_live': 'Per scegliere il successivo: quando compare la finestra dell\'arredo ricevuto, fai uno stato '
                        'salvato in Dolphin (Maiusc+F1) e chiudi la finestra: qui vedi subito il nuovo prossimo. '
                        'Se esce DOPPIONE, ricarica lo stato (F1) e chiudi la finestra un attimo prima o dopo. '
                        'Quando esce NUOVO, salva in gioco.',
        'auto_live': 'Si aggiorna dal vivo mentre giochi.',
        'offers': 'Offerte al Decor Center',
        'offers_note': 'Nello stesso ordine del gioco. Il numero è la percentuale sicura che la merce aggiunge '
                       '(100% = arredo); il gioco a schermo mostra solo un intervallo.',
        'offers_wait': 'Le nuove offerte si vedono quando la ricerca in corso è finita.',
        'give': '+%d%%', 'bonus_to': '+%d%% a %s',
    },
    'en': {
        'genre': 'Genre', 'next': 'Next furnishing', 'new': 'NEW', 'dup': 'DUPLICATE', 'done': 'COMPLETE',
        'elsewhere': ' · +%d elsewhere', 'got': 'ALREADY HAVE IT',
        'got_sub': 'You already have it, obtained another way (e.g. from the trader): it already counts for '
                   'the award. Collecting it here only adds it to the Decor Center list.',
        'award': 'Furnishings award: you have %d of 24, it takes %d (any source counts).',
        'award_done': 'Furnishings award: you have %d of 24, it takes %d: award reached.',
        'owned': '%d of 6 from the Decor Center', 'points': '%d / 100 points', 'incoming': '+%d incoming',
        'changed': 'just changed', 'all_owned': 'You already own all 6 furnishings of this genre.',
        'research': 'Research in progress: %s. %d online quests to go.',
        'research_done': 'Research finished: visit the Decor Center to collect the points.',
        'reach': 'collecting reaches 100: you get %s.',
        'what': 'What to do',
        'h_rule': 'When a genre reaches 100 points you get the furnishing shown on the right. '
                  'It is already decided and does not change until you collect it.',
        'h_dup': '%s: the next one is a duplicate. Collect it anyway, once: only then the game picks another.',
        'h_manip': 'To steer the following one: when the "item received" window appears, make a Dolphin save '
                   'state (Shift+F1). Close the window, save in game and look here. '
                   'If it says DUPLICATE, load the state (F1) and close the window a moment earlier or later.',
        'h_ok': 'Every next furnishing is new: nothing to do, keep researching.',
        'h_manip_live': 'To steer the following one: when the "item received" window appears, make a Dolphin save '
                        'state (Shift+F1) and close the window: the new next one shows up here right away. '
                        'If it says DUPLICATE, load the state (F1) and close the window a moment earlier or later. '
                        'When it says NEW, save in game.',
        'auto_live': 'Updates live while you play.',
        'offers': 'Decor Center offers',
        'offers_note': 'Same order as in the game. The number is the guaranteed percentage the goods add '
                       '(100% = furnishing); the game only shows a range.',
        'offers_wait': 'The new offers show up once the current research is finished.',
        'give': '+%d%%', 'bonus_to': '+%d%% to %s',
    },
}


def load_data():
    for p in (ui_kit.resource('furnishings.json'),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'furnishings.json')):
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return json.load(f)
    raise SystemExit('furnishings.json not found')


class FurnishingsApp(ui_kit.SaveApp):
    KEY = 'furnishings'
    TITLE = {'it': 'Arredi di Tri', 'en': 'Tri Furnishings'}
    TEXT = TEXT

    def __init__(self):
        # earlier versions stored the settings in arredi.json: move them to furnishings.json
        old, new = (os.path.join(ui_kit.config_dir(), n + '.json') for n in ('arredi', self.KEY))
        if os.path.exists(old) and not os.path.exists(new):
            try:
                os.replace(old, new)
            except OSError:
                pass
        self.D = load_data()
        super().__init__()

    def from_save(self, block, ctx):
        return fc.from_block(block)

    def from_live(self, mem):
        return fc.from_live(mem)

    def render(self, parent, s, ctx):
        C = self.C
        live = ctx['mode'] == 'live'
        parent = self.scroll_area(parent)
        v = fc.view(s, self.D, self.lang)
        prev = self.state.get('reward')
        self.state['reward'] = s['reward']

        r = v['research']
        status = self.t('research', r[1], r[2]) if r and r[0] == 'running' else \
            self.t('research_done') if r else None
        if status:
            ttk.Label(parent, text=status, font=self.F['bold'], foreground=C['sea']).pack(anchor='w', pady=(0, 8))
        aw = v['award']
        ttk.Label(parent, text=self.t('award_done' if aw['done'] else 'award', aw['have'], aw['need']),
                  style='Muted.TLabel').pack(anchor='w', pady=(0, 8))

        card = self.card(parent, pad=0)
        card.pack(fill='x')
        card.columnconfigure(0, weight=2, uniform='c')
        card.columnconfigure(1, weight=3, uniform='c')
        head = {'style': 'CardMuted.TLabel', 'padding': (16, 10, 16, 6)}
        ttk.Label(card, text=self.t('genre').upper(), **head).grid(row=0, column=0, sticky='w')
        ttk.Label(card, text=self.t('next').upper(), **head).grid(row=0, column=1, sticky='w')

        for g, e in enumerate(v['genres']):
            tk.Frame(card, bg=C['line'], height=1).grid(row=1 + 2 * g, column=0, columnspan=2, sticky='we')

            left = ttk.Frame(card, style='Card.TFrame', borderwidth=0, padding=(16, 10, 12, 10))
            left.grid(row=2 + 2 * g, column=0, sticky='nsew')
            name = ttk.Frame(left, style='Card.TFrame', borderwidth=0)
            name.pack(anchor='w', fill='x')
            ttk.Label(name, text=e['genre'], style='H2.TLabel').pack(side='left')
            owned = self.t('owned', e['owned']) + (self.t('elsewhere', e['elsewhere']) if e['elsewhere'] else '')
            ttk.Label(left, text=owned, style='CardMuted.TLabel').pack(anchor='w')
            bar = ttk.Progressbar(left, maximum=100, value=min(100, e['points']), length=180,
                                  style='Bar.Horizontal.TProgressbar')
            bar.pack(anchor='w', pady=(6, 2), fill='x')
            row = ttk.Frame(left, style='Card.TFrame', borderwidth=0)
            row.pack(anchor='w', fill='x')
            ttk.Label(row, text=self.t('points', e['points']), style='CardMuted.TLabel').pack(side='left')
            if e['pending']:
                self.badge(row, self.t('incoming', e['pending']), 'sea').pack(side='left', padx=6)

            right = ttk.Frame(card, style='Card.TFrame', borderwidth=0, padding=(12, 10, 16, 10))
            right.grid(row=2 + 2 * g, column=1, sticky='nsew')
            top = ttk.Frame(right, style='Card.TFrame', borderwidth=0)
            top.pack(anchor='w', fill='x')
            ttk.Label(top, text=e['next'], style='Big.TLabel').pack(side='left')
            if e['complete']:
                self.badge(top, self.t('done'), 'muted').pack(side='left', padx=10)
            else:
                tag, col = ('dup', 'bad') if e['dup'] else ('got', 'sea') if e['next_elsewhere'] else ('new', 'ok')
                self.badge(top, self.t(tag), col).pack(side='left', padx=10)
            if prev and prev[g] != s['reward'][g]:
                self.badge(top, self.t('changed'), 'accent').pack(side='left')
            subs = [self.t('all_owned') if e['complete'] else self.t('reach', e['next']) if e['reaches'] else None,
                    self.t('got_sub') if e['next_elsewhere'] else None]
            for sub in filter(None, subs):
                ttk.Label(right, text=sub, style='CardMuted.TLabel', wraplength=360).pack(anchor='w', pady=(4, 0))

        self.render_offers(parent, v)

        what = self.card(parent)
        what.pack(fill='x', pady=(14, 0))
        ttk.Label(what, text=self.t('what'), style='H2.TLabel').pack(anchor='w', pady=(0, 6))
        tips = [self.t('h_rule'),
                self.t('h_dup', ', '.join(v['duplicates'])) if v['duplicates'] else self.t('h_ok'),
                self.t('h_manip_live' if live else 'h_manip')]
        for tip in tips:
            ttk.Label(what, text='•  ' + tip, style='Card.TLabel', wraplength=660, justify='left').pack(
                anchor='w', pady=2, fill='x')
        ttk.Label(parent, text=self.t('auto_live' if live else 'auto'), style='Muted.TLabel').pack(anchor='w',
                                                                                                pady=(10, 0))

    def render_offers(self, parent, v):
        box = self.card(parent)
        box.pack(fill='x', pady=(14, 0))
        ttk.Label(box, text=self.t('offers'), style='H2.TLabel').pack(anchor='w', pady=(0, 4))
        if v['offers'] is None:
            ttk.Label(box, text=self.t('offers_wait'), style='CardMuted.TLabel', wraplength=660,
                      justify='left').pack(anchor='w')
            return
        ttk.Label(box, text=self.t('offers_note'), style='CardMuted.TLabel', wraplength=660,
                  justify='left').pack(anchor='w', pady=(0, 6))
        grid = ttk.Frame(box, style='Card.TFrame', borderwidth=0)
        grid.pack(fill='x')
        for c in range(2):
            grid.columnconfigure(c, weight=1, uniform='o')
        for g, goods in enumerate(v['offers']):
            col = ttk.Frame(grid, style='Card.TFrame', borderwidth=0, padding=(0, 6, 12, 6))
            col.grid(row=g // 2, column=g % 2, sticky='nwe')
            ttk.Label(col, text=v['genres'][g]['genre'], font=self.F['bold'], style='Card.TLabel').pack(
                anchor='w', pady=(0, 2))
            for n, o in enumerate(goods, 1):
                row = ttk.Frame(col, style='Card.TFrame', borderwidth=0)
                row.pack(anchor='w', fill='x', pady=1)
                lab = self.badge(row, self.t('give', o['pts']), 'ok' if o['pts'] >= 30 else 'muted')
                lab.configure(width=6)
                lab.pack(side='left', anchor='n')
                mats = ' + '.join('%s ×%d' % (name, q) for name, q in o['items'])
                txt = ttk.Frame(row, style='Card.TFrame', borderwidth=0)
                txt.pack(side='left', fill='x')
                ttk.Label(txt, text='  %d. %s' % (n, mats), style='Card.TLabel').pack(anchor='w')
                if o['bonus']:
                    ttk.Label(txt, text='      ' + self.t('bonus_to', o['bonus'], o['bonus_to']),
                              style='CardMuted.TLabel').pack(anchor='w')


if __name__ == '__main__':
    FurnishingsApp().mainloop()
