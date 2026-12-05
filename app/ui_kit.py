"""GUI shell shared by the MH Tri tools (furnishings, crowns): the same copy in every project.

It handles everything that doesn't depend on the content:
  - reads Dolphin's RAM live when the game is running;
  - otherwise finds the Dolphin save (or lets the user choose: folder, then file) and re-reads it
    every time the game saves;
  - header with source, character, language and "Change folder…" always at hand;
  - light/dark theme following the system.
The concrete app inherits from SaveApp and implements from_save, from_live and render.
"""
import json, locale, os, shutil, struct, subprocess, sys, threading, time
import tkinter as tk
from tkinter import filedialog, font as tkfont, ttk

import dolphin_mem as dm
import dolphin_save as ds

# ------------------------------------------------------------------ settings

def config_dir():
    if os.name == 'nt':
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
    elif sys.platform == 'darwin':
        base = os.path.expanduser('~/Library/Application Support')
    else:
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
    return os.path.join(base, 'mhtri-tools')


def load_settings(key):
    try:
        with open(os.path.join(config_dir(), key + '.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(key, data):
    try:
        os.makedirs(config_dir(), exist_ok=True)
        with open(os.path.join(config_dir(), key + '.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def resource(*parts):
    """Path of a data file, both from source and inside the PyInstaller executable."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def system_lang():
    try:
        loc = locale.getlocale()[0] or os.environ.get('LANG', '')
    except ValueError:
        loc = os.environ.get('LANG', '')
    if os.name == 'nt' and not loc:
        try:
            import ctypes
            loc = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '')
        except Exception:
            pass
    return 'it' if (loc or '').lower().startswith('it') else 'en'


# ------------------------------------------------------------------ theme

LIGHT = dict(bg='#edf2f1', surface='#ffffff', sunk='#e2eae8', line='#c9d5d2', ink='#13201f', muted='#566866',
             accent='#a95a17', accent_soft='#f4e3d2', sea='#1d6a65', sea_soft='#d6ebe8',
             ok='#26764a', ok_soft='#dcefe3', bad='#a83434', bad_soft='#f5dede', gold='#8a6400', gold_soft='#f7edc6')
DARK = dict(bg='#0e1615', surface='#15201e', sunk='#1b2826', line='#2b3b38', ink='#e3ebe9', muted='#92a4a0',
            accent='#e39445', accent_soft='#3a2a1a', sea='#5cbcb2', sea_soft='#173431',
            ok='#6cc48f', ok_soft='#173222', bad='#e78585', bad_soft='#3a1c1c', gold='#eac54f', gold_soft='#3a3213')


def system_dark():
    try:
        if os.name == 'nt':
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
                return winreg.QueryValueEx(k, 'AppsUseLightTheme')[0] == 0
        if sys.platform == 'darwin':
            r = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], capture_output=True, text=True,
                               timeout=2)
            return 'dark' in r.stdout.lower()
        r = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
                           capture_output=True, text=True, timeout=2)
        if 'dark' in r.stdout.lower():
            return True
        kde = os.path.expanduser('~/.config/kdeglobals')
        if os.path.exists(kde):
            txt = open(kde, encoding='utf-8', errors='replace').read()
            if 'ColorScheme=' in txt and 'dark' in txt.split('ColorScheme=')[1].split('\n')[0].lower():
                return True
            import re
            m = re.search(r'\[Colors:Window\][^\[]*?BackgroundNormal=(\d+),(\d+),(\d+)', txt)
            if m:
                return sum(int(x) for x in m.groups()) < 3 * 110
    except Exception:
        pass
    return False


# ------------------------------------------------------------------ shared texts

COMMON = {
    'it': {
        'save': 'Salvataggio', 'character': 'Personaggio', 'change': 'Cambia cartella…', 'file': 'Scegli file…',
        'updated': 'letto alle %s', 'auto': 'Si aggiorna da solo ogni volta che salvi in gioco.',
        'nf_title': 'Salvataggio non trovato',
        'nf_body': 'Non ho trovato il salvataggio di Monster Hunter Tri nelle cartelle di Dolphin. '
                   'Indica tu la cartella: va bene quella utente di Dolphin, la cartella Wii, '
                   'oppure quella che contiene i file data00.',
        'searched': 'Cartelle controllate', 'exists': 'presente', 'missing': 'assente',
        'none_here': 'Nessun salvataggio di MH Tri in questa cartella (cercato anche nelle sottocartelle).',
        'pick_title': 'Scegli il salvataggio', 'pick_body': 'In questa cartella ci sono più salvataggi. '
                      'Il primo è quello modificato più di recente.',
        'col_file': 'File', 'col_ver': 'Versione', 'col_time': 'Modificato', 'col_dir': 'Cartella',
        'use': 'Usa questo', 'cancel': 'Annulla',
        'read_err': 'Non riesco a leggere il salvataggio: %s',
        'bad_ck': 'Checksum non valido: il file potrebbe essere stato scritto a metà. Salva di nuovo in gioco.',
        'us_note': 'Versione americana: la struttura del salvataggio dovrebbe essere la stessa, ma non è verificata.',
        'jp_note': 'Versione giapponese: non supportata, i dati potrebbero essere sbagliati.',
        'gone': 'Il file non c\'è più. Scegli di nuovo la cartella.',
        'lang': 'Lingua',
        'live': 'Dal vivo da Dolphin (%s)',
        'no_live': 'Dolphin non sta eseguendo Monster Hunter Tri: mostro l\'ultimo salvataggio. '
                   'Appena avvii il gioco passo da solo alla lettura dal vivo.',
        'no_live_mac': 'macOS non permette di leggere la memoria di Dolphin: per la lettura dal vivo avvia l\'app '
                       'con sudo dal Terminale. Intanto mostro l\'ultimo salvataggio.',
        'wait_title': 'In attesa del personaggio',
        'wait_body': 'Dolphin sta eseguendo Monster Hunter Tri. Appena carichi il personaggio e sei in gioco, '
                     'qui compaiono i dati dal vivo.',
        'us_note_live': 'Versione americana: gli indirizzi in memoria sono ricavati da quelli europei, non verificati.',
    },
    'en': {
        'save': 'Save file', 'character': 'Character', 'change': 'Change folder…', 'file': 'Choose file…',
        'updated': 'read at %s', 'auto': 'Updates by itself every time you save in game.',
        'nf_title': 'Save file not found',
        'nf_body': 'I could not find the Monster Hunter Tri save in Dolphin\'s folders. '
                   'Pick the folder yourself: Dolphin\'s user folder, the Wii folder, '
                   'or the folder that holds the data00 files will all work.',
        'searched': 'Folders checked', 'exists': 'exists', 'missing': 'missing',
        'none_here': 'No MH Tri save in this folder (subfolders included).',
        'pick_title': 'Choose the save file', 'pick_body': 'This folder holds more than one save. '
                      'The first one is the most recently modified.',
        'col_file': 'File', 'col_ver': 'Version', 'col_time': 'Modified', 'col_dir': 'Folder',
        'use': 'Use this one', 'cancel': 'Cancel',
        'read_err': 'Cannot read the save file: %s',
        'bad_ck': 'Invalid checksum: the file may be half written. Save again in game.',
        'us_note': 'North American version: the save layout should be the same, but it is not verified.',
        'jp_note': 'Japanese version: not supported, the data may be wrong.',
        'gone': 'The file is gone. Pick the folder again.',
        'lang': 'Language',
        'live': 'Live from Dolphin (%s)',
        'no_live': 'Dolphin is not running Monster Hunter Tri: showing the last save. '
                   'As soon as you start the game the app switches to live reading by itself.',
        'no_live_mac': 'macOS does not allow reading Dolphin\'s memory: for live reading start the app with sudo '
                       'from Terminal. Meanwhile showing the last save.',
        'wait_title': 'Waiting for the character',
        'wait_body': 'Dolphin is running Monster Hunter Tri. Once your character is loaded and you are in game, '
                     'live data shows up here.',
        'us_note_live': 'North American version: memory addresses derived from the European ones, not verified.',
    },
}
LANGS = [('it', 'Italiano'), ('en', 'English')]


# ------------------------------------------------------------------ app

class SaveApp(tk.Tk):
    KEY = 'app'
    TITLE = {'it': 'App', 'en': 'App'}
    TEXT = {'it': {}, 'en': {}}
    MIN_SIZE = (720, 520)
    SIZE = (820, 860)

    def __init__(self):
        if os.name == 'nt':
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        super().__init__()
        self.settings = load_settings(self.KEY)
        self.lang = self.settings.get('lang') or system_lang()
        self.C = DARK if system_dark() else LIGHT
        self.path = None
        self.slot = self.settings.get('slot')
        self.stamp = None
        self.info = None
        self.state = {}          # the concrete app's memory between two reads (e.g. previous value)
        self.mem = None          # Dolphin's RAM, if the game is running
        self.mac_denied = False
        self._sig = None         # signature of the last screen drawn: redraw only when it changes
        self._wait = 0
        self._save_tick = 0
        self._style()
        self._build()
        self.minsize(*self.MIN_SIZE)
        h = min(self.SIZE[1], self.winfo_screenheight() - 80)
        self.geometry('%dx%d' % (min(self.SIZE[0], self.winfo_screenwidth() - 40), h))
        self._hidden_toggle()
        self.after(50, self.start)
        self.after(300, self._tick)

    def _hidden_toggle(self):
        """Linux: Tk's file dialog hides dot folders (e.g. Flatpak's ~/.var).
        Shows the "hidden files" toggle, off at first."""
        if os.name == 'nt' or sys.platform == 'darwin':
            return
        try:
            self.tk.call('tk_getOpenFile', '-foobar')
        except tk.TclError:
            pass
        try:
            self.tk.call('set', '::tk::dialog::file::showHiddenBtn', '1')
            self.tk.call('set', '::tk::dialog::file::showHiddenVar', '0')
        except tk.TclError:
            pass

    def _native_dialog(self, folder, start, title):
        """Linux: the desktop's native dialog (kdialog on KDE, zenity on GNOME and others). None = not available."""
        if os.name == 'nt' or sys.platform == 'darwin':
            return None
        kde = 'kde' in os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
        start = start or os.path.expanduser('~')
        cmd = None
        if shutil.which('kdialog') and (kde or not shutil.which('zenity')):
            cmd = ['kdialog', '--title', title, '--getexistingdirectory' if folder else '--getopenfilename', start]
        elif shutil.which('zenity'):
            cmd = ['zenity', '--file-selection', '--title', title, '--filename', start.rstrip('/') + '/'] + \
                  (['--directory'] if folder else [])
        if not cmd:
            return None
        res = {}

        def run():
            try:
                r = subprocess.run(cmd, capture_output=True, text=True)
                res['out'] = r.stdout.strip() if r.returncode == 0 else ''
            except OSError:
                res['out'] = None
        th = threading.Thread(target=run, daemon=True)
        th.start()
        while th.is_alive():          # keep the app window alive while the dialog is open
            self.update()
            time.sleep(0.03)
        return res.get('out')

    def ask_path(self, folder, start, title, parent=None):
        p = self._native_dialog(folder, start, title)
        if p is not None:
            return p
        if folder:
            return filedialog.askdirectory(parent=parent or self, initialdir=start, title=title)
        return filedialog.askopenfilename(parent=parent or self, initialdir=start, title=title)

    # ---- texts
    def t(self, key, *args):
        s = self.TEXT.get(self.lang, {}).get(key) or COMMON[self.lang].get(key) or \
            self.TEXT['en'].get(key) or COMMON['en'].get(key, key)
        return s % args if args else s

    # ---- style
    def _style(self):
        C = self.C
        self.configure(bg=C['bg'])
        base = tkfont.nametofont('TkDefaultFont')
        fam = base.actual('family')
        size = 13 if sys.platform == 'darwin' else 10
        base.configure(size=size)
        tkfont.nametofont('TkTextFont').configure(family=fam, size=size)
        self.F = {
            'base': base,
            'small': tkfont.Font(family=fam, size=size - 1),
            'bold': tkfont.Font(family=fam, size=size, weight='bold'),
            'h1': tkfont.Font(family=fam, size=size + 7, weight='bold'),
            'h2': tkfont.Font(family=fam, size=size + 2, weight='bold'),
            'big': tkfont.Font(family=fam, size=size + 4, weight='bold'),
            'badge': tkfont.Font(family=fam, size=size - 1, weight='bold'),
        }
        st = ttk.Style(self)
        st.theme_use('clam')
        st.configure('.', background=C['bg'], foreground=C['ink'], bordercolor=C['line'], lightcolor=C['line'],
                     darkcolor=C['line'], troughcolor=C['sunk'], focuscolor=C['sea'], font=base,
                     selectbackground=C['sea'], selectforeground=C['surface'], fieldbackground=C['surface'])
        st.configure('TFrame', background=C['bg'])
        st.configure('Card.TFrame', background=C['surface'], relief='solid', borderwidth=1)
        st.configure('TLabel', background=C['bg'], foreground=C['ink'])
        st.configure('Card.TLabel', background=C['surface'])
        st.configure('Muted.TLabel', foreground=C['muted'], font=self.F['small'])
        st.configure('CardMuted.TLabel', background=C['surface'], foreground=C['muted'], font=self.F['small'])
        st.configure('H1.TLabel', font=self.F['h1'])
        st.configure('H2.TLabel', background=C['surface'], font=self.F['h2'])
        st.configure('Big.TLabel', background=C['surface'], font=self.F['big'])
        st.configure('TCheckbutton', background=C['bg'], foreground=C['ink'], indicatorbackground=C['surface'],
                     indicatorforeground=C['ink'], focuscolor=C['bg'])
        st.map('TCheckbutton', background=[('active', C['bg'])], indicatorbackground=[('active', C['sunk'])])
        st.configure('TButton', background=C['sunk'], foreground=C['ink'], padding=(12, 5), relief='solid',
                     borderwidth=1, bordercolor=C['line'])
        st.map('TButton', background=[('active', C['sunk']), ('pressed', C['line'])])
        st.configure('Accent.TButton', background=C['accent'], foreground=C['surface'], bordercolor=C['accent'])
        st.map('Accent.TButton', background=[('active', C['accent']), ('pressed', C['ink'])])
        st.configure('TCombobox', arrowcolor=C['ink'], background=C['surface'], padding=4)
        st.map('TCombobox', fieldbackground=[('readonly', C['surface'])], foreground=[('readonly', C['ink'])],
               selectbackground=[('readonly', C['surface'])], selectforeground=[('readonly', C['ink'])])
        self.option_add('*TCombobox*Listbox.background', C['surface'])
        self.option_add('*TCombobox*Listbox.foreground', C['ink'])
        self.option_add('*TCombobox*Listbox.selectBackground', C['sea'])
        self.option_add('*TCombobox*Listbox.selectForeground', C['surface'])
        st.configure('Bar.Horizontal.TProgressbar', troughcolor=C['sunk'], background=C['sea'],
                     bordercolor=C['sunk'], lightcolor=C['sea'], darkcolor=C['sea'], thickness=8)
        st.configure('Full.Horizontal.TProgressbar', troughcolor=C['sunk'], background=C['accent'],
                     bordercolor=C['sunk'], lightcolor=C['accent'], darkcolor=C['accent'], thickness=8)
        st.configure('Treeview', background=C['surface'], fieldbackground=C['surface'], foreground=C['ink'],
                     rowheight=int(self.F['base'].metrics('linespace') * 1.7))
        st.configure('Treeview.Heading', background=C['sunk'], foreground=C['ink'], font=self.F['bold'],
                     relief='flat')
        st.map('Treeview', background=[('selected', C['sea'])], foreground=[('selected', C['surface'])])
        st.configure('Vertical.TScrollbar', background=C['line'], troughcolor=C['bg'], arrowcolor=C['muted'],
                     bordercolor=C['bg'], lightcolor=C['line'], darkcolor=C['line'], gripcount=0)
        st.map('Vertical.TScrollbar', background=[('active', C['muted'])])

    # ---- fixed layout
    def _build(self):
        self.title(self.TITLE[self.lang])
        try:                                     # window icon, if the app has one (icon.png)
            self._icon = tk.PhotoImage(file=resource('icon.png'))
            self.iconphoto(True, self._icon)
        except (tk.TclError, OSError):
            pass
        top = ttk.Frame(self, padding=(20, 16, 20, 8))
        top.pack(fill='x')
        self.h1 = ttk.Label(top, text=self.TITLE[self.lang], style='H1.TLabel')
        self.h1.grid(row=0, column=0, sticky='w')
        self.lang_box = ttk.Combobox(top, state='readonly', width=9, values=[n for _, n in LANGS])
        self.lang_box.current([c for c, _ in LANGS].index(self.lang))
        self.lang_box.bind('<<ComboboxSelected>>', self._lang_changed)
        self.lang_box.grid(row=0, column=2, sticky='e')
        line = ttk.Frame(top)
        line.grid(row=1, column=0, columnspan=3, sticky='we', pady=(8, 0))
        self.save_lbl = ttk.Label(line, style='Muted.TLabel')
        self.save_lbl.pack(side='left', fill='x', expand=True)
        self.change_btn = ttk.Button(line, text=self.t('change'), command=self.choose_folder)
        self.change_btn.pack(side='right')
        self.char_box = ttk.Combobox(line, state='readonly', width=16)
        self.char_box.bind('<<ComboboxSelected>>', self._char_changed)
        top.columnconfigure(0, weight=1)
        self.note = ttk.Label(self, style='Muted.TLabel', padding=(20, 0), wraplength=680)
        self.note.pack(fill='x')
        self.body = ttk.Frame(self, padding=(20, 8, 20, 16))
        self.body.pack(fill='both', expand=True)
        self.bind('<Configure>', lambda e: self.note.configure(wraplength=max(300, self.winfo_width() - 40)))

    def _lang_changed(self, _=None):
        self.lang = LANGS[self.lang_box.current()][0]
        self.settings['lang'] = self.lang
        save_settings(self.KEY, self.settings)
        self.title(self.TITLE[self.lang])
        self.h1.configure(text=self.TITLE[self.lang])
        self.change_btn.configure(text=self.t('change'))
        self.refresh(force=True)

    def _char_changed(self, _=None):
        if self.info:
            self.slot = self.info['chars'][self.char_box.current()][0]
            self.settings['slot'] = self.slot
            save_settings(self.KEY, self.settings)
            self.state = {}
            self.refresh(force=True)

    # ---- choosing the save
    def start(self):
        self._try_attach()
        if self.mem:
            return
        p = self.settings.get('save')
        if p and ds.is_save(p):
            return self.use(p, keep_slot=True)
        saves = ds.find_saves()
        if saves:
            return self.use(saves[0]['path'])
        self.show_not_found()

    def use(self, path, keep_slot=False):
        self.path = os.path.normpath(path)
        if not keep_slot:
            self.slot = None
        self.settings.update(save=self.path, slot=self.slot)
        save_settings(self.KEY, self.settings)
        self.state = {}
        self.stamp = None
        self.refresh(force=True)

    def choose_folder(self):
        start = os.path.dirname(self.path) if self.path else next(
            (d for d in ds.dolphin_user_dirs() if os.path.isdir(d)), os.path.expanduser('~'))
        folder = self.ask_path(True, start, self.t('change').rstrip('…'))
        if not folder:
            return
        self.configure(cursor='watch')
        self.update_idletasks()
        try:
            saves = ds.find_saves_in(folder)
        finally:
            self.configure(cursor='')
        if len(saves) == 1:
            self.use(saves[0]['path'])
        else:
            self.pick_dialog(folder, saves)

    def choose_file(self, parent=None):
        p = self.ask_path(False, os.path.dirname(self.path) if self.path else None, self.t('file').rstrip('…'),
                          parent)
        if not p:
            return False
        if not ds.is_save(p):
            self.flash(self.t('none_here'))
            return False
        self.use(p)
        return True

    def pick_dialog(self, folder, saves):
        C = self.C
        w = tk.Toplevel(self, bg=C['bg'])
        w.title(self.t('pick_title'))
        w.transient(self)
        f = ttk.Frame(w, padding=18)
        f.pack(fill='both', expand=True)
        ttk.Label(f, text=self.t('pick_title'), font=self.F['h2']).pack(anchor='w')
        ttk.Label(f, text=folder, style='Muted.TLabel').pack(anchor='w', pady=(2, 10))
        if not saves:
            ttk.Label(f, text=self.t('none_here'), wraplength=520).pack(anchor='w', pady=(0, 12))
            tree = None
        else:
            ttk.Label(f, text=self.t('pick_body'), wraplength=620).pack(anchor='w', pady=(0, 8))
            def rel(p):
                r = os.path.relpath(os.path.dirname(p), folder)
                return '.' if r == '.' else ds.short_path(r, 5) if not r.startswith('..') else os.path.dirname(p)
            cols = ('file', 'ver', 'time', 'dir')
            tree = ttk.Treeview(f, columns=cols, show='headings', height=min(8, len(saves)), selectmode='browse')
            for c, k, wd in zip(cols, ('col_file', 'col_ver', 'col_time', 'col_dir'), (70, 80, 110, 360)):
                tree.heading(c, text=self.t(k), anchor='w')
                tree.column(c, width=wd, anchor='w', stretch=(c == 'dir'))
            for i, s in enumerate(saves):
                code = {'eu': 'RMHP08', 'us': 'RMHE08', 'jp': 'RMHJ08'}[s['region']]
                tree.insert('', 'end', iid=str(i), values=(os.path.basename(s['path']), code,
                                                          ds.fmt_time(s['mtime']), rel(s['path'])))
            tree.selection_set('0')
            tree.pack(fill='both', expand=True)
        btns = ttk.Frame(f)
        btns.pack(fill='x', pady=(14, 0))

        def ok(_=None):
            if tree and tree.selection():
                p = saves[int(tree.selection()[0])]['path']
                w.destroy()
                self.use(p)

        def pick_file():
            if self.choose_file(w):
                w.destroy()
        ttk.Button(btns, text=self.t('cancel'), command=w.destroy).pack(side='right')
        if tree:
            ttk.Button(btns, text=self.t('use'), style='Accent.TButton', command=ok).pack(side='right', padx=8)
            tree.bind('<Double-1>', ok)
            w.bind('<Return>', ok)
        ttk.Button(btns, text=self.t('file'), command=pick_file).pack(side='left')
        w.bind('<Escape>', lambda e: w.destroy())
        w.update_idletasks()
        w.geometry('+%d+%d' % (self.winfo_rootx() + 40, self.winfo_rooty() + 60))
        w.grab_set()

    def show_not_found(self, msg=None):
        self.path = None
        self._sig = 'nf'
        self.save_lbl.configure(text='')
        self.char_box.pack_forget()
        self.change_btn.pack_forget()
        self.note.configure(text='')
        self.clear_body()
        card = self.card(self.body)
        card.pack(fill='x')
        ttk.Label(card, text=self.t('nf_title'), style='H2.TLabel').pack(anchor='w')
        ttk.Label(card, text=msg or self.t('nf_body'), style='Card.TLabel', wraplength=640, justify='left').pack(
            anchor='w', pady=(6, 12))
        ttk.Label(card, text=self.t('searched'), style='CardMuted.TLabel').pack(anchor='w')
        for d in ds.dolphin_user_dirs():
            ttk.Label(card, text='  %s  %s' % ('●' if os.path.isdir(d) else '○', d), wraplength=640,
                      style='CardMuted.TLabel').pack(anchor='w')
        row = ttk.Frame(card, style='Card.TFrame', borderwidth=0)
        row.pack(anchor='w', pady=(14, 0))
        ttk.Button(row, text=self.t('change'), style='Accent.TButton', command=self.choose_folder).pack(side='left')
        ttk.Button(row, text=self.t('file'), command=self.choose_file).pack(side='left', padx=8)

    # ---- reading and refreshing
    def _stat(self):
        try:
            s = os.stat(self.path)
            return (s.st_mtime, s.st_size)
        except OSError:
            return None

    def _tick(self):
        """Every 250 ms: Dolphin's RAM if the game is running, otherwise the save."""
        try:
            if self.mem and not self.mem.alive():
                self.mem.close()
                self.mem = None
                self._sig = None
                self.stamp = None
            if not self.mem:
                self._wait -= 1
                if self._wait <= 0:
                    self._wait = 8
                    self._try_attach()
            if self.mem:
                try:
                    model = self.from_live(self.mem)
                except (OSError, ValueError, struct.error):
                    model = None
                self.show_live(model)
            else:
                self._save_tick += 1
                if self._save_tick >= 4:
                    self._save_tick = 0
                    if self.path:
                        if self._stat() is None:
                            self.show_not_found(self.t('gone'))
                        else:
                            self.refresh()
                    elif self._sig != 'nf':
                        self.start()
        finally:
            self.after(250, self._tick)

    def _try_attach(self):
        try:
            self.mem = dm.attach()
            self.mac_denied = False
        except PermissionError:
            self.mem, self.mac_denied = None, True
        except Exception:
            self.mem = None
        if self.mem:
            self._sig = None

    def show_live(self, model):
        name = (model or {}).get('name') or ''
        self.char_box.pack_forget()
        if not self.change_btn.winfo_ismapped():
            self.change_btn.pack(side='right')
        game = self.mem.game.decode()
        self.save_lbl.configure(text='●  ' + self.t('live', game) + ('  ·  ' + name if name else ''),
                                foreground=self.C['ok'])
        notes = [self.t('us_note_live')] if self.mem.region == 'us' else []
        if self.mem.region == 'jp':
            notes.append(self.t('jp_note'))
        self.note.configure(text='  '.join(notes), foreground=self.C['accent'])
        ctx = {'mode': 'live', 'region': self.mem.region, 'lang': self.lang, 'name': name}
        if model is None:
            sig = ('wait', self.lang)
            if sig != self._sig:
                self._sig = sig
                self.clear_body()
                card = self.card(self.body)
                card.pack(fill='x')
                ttk.Label(card, text=self.t('wait_title'), style='H2.TLabel').pack(anchor='w')
                ttk.Label(card, text=self.t('wait_body'), style='Card.TLabel', wraplength=640,
                          justify='left').pack(anchor='w', pady=(6, 0))
            return
        self._draw(model, ctx)

    def _draw(self, model, ctx):
        sig = (ctx['mode'], self.lang, repr(model))
        if sig == self._sig:
            return
        self._sig = sig
        self.clear_body()
        self.render(self.body, model, ctx)

    def refresh(self, force=False):
        if self.mem:
            if force:
                self._sig = None
            return
        if not self.path:
            return
        st = self._stat()
        if st is None:
            return self.show_not_found(self.t('gone'))
        if st == self.stamp and not force:
            return
        try:
            info = ds.read_file(self.path)
        except (OSError, ValueError) as e:
            self.stamp = st
            return self.flash(self.t('read_err', e))
        self.stamp = st
        self.info = info
        if not self.change_btn.winfo_ismapped():
            self.change_btn.pack(side='right')
        slots = [s for s, _ in info['chars']]
        if self.slot not in slots:
            self.slot = info['current']
        if len(info['chars']) > 1:
            self.char_box.configure(values=['%s (%d)' % (n, s + 1) for s, n in info['chars']])
            self.char_box.current(slots.index(self.slot))
            self.char_box.pack(side='right', padx=8)
        else:
            self.char_box.pack_forget()
        region = ds.region_of(self.path) or 'eu'
        name = dict(info['chars'])[self.slot]
        self.save_lbl.configure(text='%s: %s  ·  %s  ·  %s' % (
            self.t('save'), ds.short_path(self.path, 4), name, self.t('updated', time.strftime('%H:%M:%S'))),
            foreground=self.C['muted'])
        notes = [self.t('no_live_mac') if getattr(self, 'mac_denied', False) else self.t('no_live')]
        if not info['checksum_ok']:
            notes.append(self.t('bad_ck'))
        if region == 'us':
            notes.append(self.t('us_note'))
        if region == 'jp':
            notes.append(self.t('jp_note'))
        self.note.configure(text='  '.join(notes), foreground=self.C['accent'])
        ctx = {'mode': 'save', 'region': region, 'lang': self.lang, 'path': self.path, 'slot': self.slot,
               'name': name, 'checksum_ok': info['checksum_ok']}
        if force:
            self._sig = None
        self._draw(self.from_save(ds.slot_block(info['data'], self.slot), ctx), ctx)

    def flash(self, msg):
        self.note.configure(text=msg, foreground=self.C['bad'])

    # ---- helpers for the concrete app
    def clear_body(self):
        for w in self.body.winfo_children():
            w.destroy()

    def card(self, parent, pad=16):
        """Card with a thin border. pad = inner margin."""
        C = self.C
        return tk.Frame(parent, bg=C['surface'], highlightthickness=1, highlightbackground=C['line'],
                        highlightcolor=C['line'], padx=pad, pady=pad)

    def badge(self, parent, text, kind):
        C = self.C
        fg, bg = {'ok': (C['ok'], C['ok_soft']), 'bad': (C['bad'], C['bad_soft']), 'sea': (C['sea'], C['sea_soft']),
                  'accent': (C['accent'], C['accent_soft']), 'gold': (C['gold'], C['gold_soft']), 'muted': (C['muted'], C['sunk'])}[kind]
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=self.F['badge'], padx=8, pady=2)

    def scroll_area(self, parent, card=False):
        """Vertically scrolling area (card=True: card background); returns the inner frame."""
        C = self.C
        st = {'style': 'Card.TFrame', 'borderwidth': 0} if card else {}
        outer = ttk.Frame(parent, **st)
        cv = tk.Canvas(outer, bg=C['surface' if card else 'bg'], highlightthickness=0, borderwidth=0)
        sb = ttk.Scrollbar(outer, orient='vertical', command=cv.yview)
        inner = ttk.Frame(cv, **st)
        win = cv.create_window((0, 0), window=inner, anchor='nw')
        def fit(_=None):
            cv.configure(scrollregion=cv.bbox('all'))
            need = inner.winfo_reqheight() > cv.winfo_height() + 1
            if need and not sb.winfo_ismapped():
                sb.pack(side='right', fill='y', before=cv)
            elif not need and sb.winfo_ismapped():
                sb.pack_forget()
                cv.yview_moveto(0)

        inner.bind('<Configure>', fit)
        cv.bind('<Configure>', lambda e: (cv.itemconfigure(win, width=e.width), fit()))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side='left', fill='both', expand=True)

        def wheel(e):
            if not sb.winfo_ismapped():
                return
            if e.num == 4:
                d = -1
            elif e.num == 5:
                d = 1
            else:
                d = -int(e.delta / 120) if abs(e.delta) >= 120 else -e.delta
            cv.yview_scroll(d, 'units')
        for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            cv.bind_all(seq, wheel)
        outer.pack(fill='both', expand=True)
        return inner

    # ---- to implement in the concrete app
    def from_save(self, block, ctx):
        """character block in the save -> model (comparable dict)"""
        raise NotImplementedError

    def from_live(self, mem):
        """Dolphin's RAM -> model, or None if the character is not loaded yet"""
        raise NotImplementedError

    def render(self, parent, model, ctx):
        raise NotImplementedError
