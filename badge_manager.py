#!/usr/bin/env python3
"""CactusCon 14 Badge Manager - GUI tool for badge modding over serial REPL."""

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser
import threading
import glob
import time

try:
    import serial
except ImportError:
    serial = None

# ─── Badge Data ───────────────────────────────────────────────────────────────

CREATURES_BY_ELEMENT = {
    'Cacti': ['hacktarchu', 'hackachu', 'hackachimon'],
    'Electricity': ['voltiny', 'voltqueen', 'voltreign'],
    'Poison': ['cinderlet', 'cinderserp', 'cindervipe'],
    'Radiowaves': ['blipbat', 'glyphbat', 'runewing'],
    'Shadow': ['cipherkit', 'enigmox', 'cryptilox'],
}

ALL_CREATURES = []
for line in CREATURES_BY_ELEMENT.values():
    ALL_CREATURES.extend(line)

ALL_ACHIEVEMENTS = [
    'first_battle', 'clean_care', 'collector', 'win_streak_3',
    'loss_streak_3', 'tough_love', 'sweet_tooth', 'temper_max',
    'focus', 'rage', 'work_play',
    'sao_unlock_hackachu', 'sao_unlock_enigmox', 'sao_unlock_glyphbat',
]

ACHIEVEMENT_LABELS = {
    'first_battle': 'First Battle',
    'clean_care': 'Clean Care',
    'collector': 'Collector',
    'win_streak_3': '3 Win Streak',
    'loss_streak_3': '3 Loss Streak',
    'tough_love': 'Tough Love',
    'sweet_tooth': 'Sweet Tooth',
    'temper_max': 'Max Temperament',
    'focus': 'Focus (CTF)',
    'rage': 'Rage (CTF)',
    'work_play': 'Work Hard Play Hard (CTF)',
    'sao_unlock_hackachu': 'SAO: Hackachu',
    'sao_unlock_enigmox': 'SAO: Enigmox',
    'sao_unlock_glyphbat': 'SAO: Glyphbat',
}

LED_PRESETS = [
    ('Red', (255, 0, 0)),
    ('Green', (0, 255, 0)),
    ('Blue', (0, 0, 255)),
    ('CC Green', (0, 180, 0)),
    ('Cyan', (0, 255, 255)),
    ('Yellow', (255, 255, 0)),
    ('White', (255, 255, 255)),
    ('Off', (0, 0, 0)),
]

STAT_FIELDS = ['level', 'hp', 'max_hp', 'attack', 'defense', 'sp_attack', 'sp_defense', 'speed']
STAT_LABELS = {
    'level': 'Level', 'hp': 'HP', 'max_hp': 'Max HP',
    'attack': 'Attack', 'defense': 'Defense',
    'sp_attack': 'Sp. Atk', 'sp_defense': 'Sp. Def', 'speed': 'Speed',
}


# ─── Serial Backend ───────────────────────────────────────────────────────────

class BadgeConnection:
    def __init__(self):
        self.ser = None
        self.lock = threading.Lock()
        self._initialized = False

    @property
    def connected(self):
        return self.ser is not None and self.ser.is_open

    @staticmethod
    def find_ports():
        ports = glob.glob('/dev/cu.usbserial-*') + glob.glob('/dev/ttyUSB*')
        return sorted(ports)

    def connect(self, port):
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.ser = serial.Serial(port, 115200, timeout=2)
        time.sleep(0.3)
        self.ser.write(b'\x03\x03')
        time.sleep(1)
        self.ser.read(self.ser.in_waiting)
        self._initialized = False

    def disconnect(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.ser = None
        self._initialized = False

    def cmd(self, command, wait=1.5):
        if not self.connected:
            return '[not connected]'
        with self.lock:
            self.ser.write(b'\r\n')
            time.sleep(0.15)
            self.ser.read(self.ser.in_waiting)
            self.ser.write((command + '\r\n').encode())
            time.sleep(wait)
            raw = self.ser.read(self.ser.in_waiting)
            return raw.decode('utf-8', errors='replace')

    def init_imports(self):
        if self._initialized:
            return
        self.cmd('from cactuscon import config as cfg')
        self.cmd('from cactuscon.hw.pixels import NeoPixel')
        self.cmd('from machine import Pin')
        self.cmd('np = NeoPixel(Pin(cfg.PIN_NEOPIXEL), cfg.NUM_NEOPIXELS)')
        self.cmd('from cactuscon.game.engine.characters import get_character_registry')
        self.cmd('_reg = get_character_registry()')
        self.cmd('from cactuscon.prefs import prefs, make_key')
        self._initialized = True


# ─── Main Application ─────────────────────────────────────────────────────────

class BadgeManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('CactusCon 14 Badge Manager')
        self.geometry('720x700')
        self.minsize(720, 600)

        if serial is None:
            messagebox.showerror('Missing Dependency',
                                 'pyserial is required.\nInstall with: pip install pyserial')
            self.destroy()
            return

        self.badge = BadgeConnection()
        self.console_log = []

        self._build_ui()
        self._refresh_ports()
        self._update_status()

    # ─── UI Construction ──────────────────────────────────────────────────

    def _build_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill='x')

        ttk.Label(top, text='Port:').pack(side='left')
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(top, textvariable=self.port_var, width=24, state='readonly')
        self.port_combo.pack(side='left', padx=(4, 8))

        ttk.Button(top, text='Refresh', command=self._refresh_ports, width=7).pack(side='left')

        self.connect_btn = ttk.Button(top, text='Connect', command=self._toggle_connect, width=10)
        self.connect_btn.pack(side='left', padx=(8, 12))

        self.status_label = ttk.Label(top, text='Disconnected', foreground='gray')
        self.status_label.pack(side='left')

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True, padx=8, pady=(0, 8))

        self._build_led_tab()
        self._build_creature_tab()
        self._build_achievement_tab()
        self._build_player_tab()
        self._build_tools_tab()
        self._build_console_tab()

    # ── LED Tab ───────────────────────────────────────────────────────────

    def _build_led_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text='  LEDs  ')

        # Presets - color swatch + ttk button (dark-mode safe)
        preset_frame = ttk.LabelFrame(tab, text='Color Presets', padding=6)
        preset_frame.pack(fill='x', pady=(0, 4))

        for i, (name, rgb) in enumerate(LED_PRESETS):
            row, col = divmod(i, 4)
            hex_color = f'#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}'
            swatch = tk.Canvas(preset_frame, width=14, height=14, bg=hex_color,
                               highlightthickness=1, highlightbackground='#888',
                               cursor='hand2')
            swatch.grid(row=row, column=col * 2, padx=(6, 0), pady=2)
            swatch.bind('<Button-1>', lambda e, r=rgb: self._set_leds(r))
            btn = ttk.Button(preset_frame, text=name, width=8,
                             command=lambda r=rgb: self._set_leds(r))
            btn.grid(row=row, column=col * 2 + 1, padx=(2, 6), pady=2)

        # Custom color
        custom_frame = ttk.LabelFrame(tab, text='Custom Color', padding=6)
        custom_frame.pack(fill='x', pady=(0, 4))

        slider_frame = ttk.Frame(custom_frame)
        slider_frame.pack(fill='x')

        self.rgb_vars = {}
        for i, (ch, color) in enumerate([('R', 'red'), ('G', 'green'), ('B', 'blue')]):
            ttk.Label(slider_frame, text=ch, width=2).grid(row=i, column=0)
            var = tk.IntVar(value=0)
            self.rgb_vars[ch] = var
            scale = ttk.Scale(slider_frame, from_=0, to=255, variable=var, orient='horizontal',
                              command=lambda _: self._update_preview())
            scale.grid(row=i, column=1, sticky='ew', padx=4)
            lbl = ttk.Label(slider_frame, textvariable=var, width=4)
            lbl.grid(row=i, column=2)
        slider_frame.columnconfigure(1, weight=1)

        bottom_custom = ttk.Frame(custom_frame)
        bottom_custom.pack(fill='x', pady=(4, 0))

        self.color_preview = tk.Canvas(bottom_custom, width=32, height=32, bg='black',
                                       highlightthickness=1, highlightbackground='gray')
        self.color_preview.pack(side='left')

        ttk.Button(bottom_custom, text='Pick Color...', command=self._pick_color).pack(side='left', padx=8)
        ttk.Button(bottom_custom, text='Apply to All LEDs', command=self._apply_custom_color).pack(side='left')

        # Individual LEDs
        indiv_frame = ttk.LabelFrame(tab, text='Individual LEDs (applies custom color)', padding=6)
        indiv_frame.pack(fill='x', pady=(0, 4))

        for i in range(6):
            ttk.Button(indiv_frame, text=f'LED {i}', width=7,
                       command=lambda idx=i: self._set_single_led(idx)).pack(side='left', padx=3)

        # Animations
        anim_frame = ttk.LabelFrame(tab, text='Animations', padding=6)
        anim_frame.pack(fill='x')

        ttk.Button(anim_frame, text='Rainbow', command=self._led_rainbow).pack(side='left', padx=4)
        ttk.Button(anim_frame, text='Chase', command=self._led_chase).pack(side='left', padx=4)
        ttk.Separator(anim_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        self.auto_rainbow_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(anim_frame, text='Auto Rainbow (persistent)',
                        variable=self.auto_rainbow_var,
                        command=self._toggle_auto_rainbow).pack(side='left', padx=4)

    # ── Creature Tab ──────────────────────────────────────────────────────

    def _build_creature_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text=' Creatures ')

        sel_frame = ttk.Frame(tab)
        sel_frame.pack(fill='x', pady=(0, 6))

        ttk.Label(sel_frame, text='Creature:').pack(side='left')
        self.creature_var = tk.StringVar(value=ALL_CREATURES[0])
        self.creature_combo = ttk.Combobox(sel_frame, textvariable=self.creature_var,
                                           values=ALL_CREATURES, state='readonly', width=20)
        self.creature_combo.pack(side='left', padx=(4, 12))

        ttk.Button(sel_frame, text='Read Stats', command=self._read_creature).pack(side='left', padx=4)

        stats_frame = ttk.LabelFrame(tab, text='Stats', padding=8)
        stats_frame.pack(fill='x', pady=(0, 6))

        self.stat_entries = {}
        for i, field in enumerate(STAT_FIELDS):
            row, col = divmod(i, 4)
            ttk.Label(stats_frame, text=STAT_LABELS[field] + ':').grid(row=row, column=col * 2, sticky='e', padx=(6, 4))
            entry = ttk.Entry(stats_frame, width=8)
            entry.grid(row=row, column=col * 2 + 1, sticky='w')
            self.stat_entries[field] = entry

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill='x', pady=3)

        ttk.Button(btn_frame, text='Set Stats on Badge', command=self._write_creature).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Max This Creature', command=self._max_creature).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Max ALL Creatures', command=self._max_all_creatures).pack(side='left', padx=4)

        nvs_frame = ttk.LabelFrame(tab, text='Persist to NVS (survives reboot)', padding=6)
        nvs_frame.pack(fill='x', pady=(6, 0))

        ttk.Button(nvs_frame, text='Save This Creature to NVS',
                   command=self._save_creature_nvs).pack(side='left', padx=4)
        ttk.Button(nvs_frame, text='Save ALL Creatures to NVS',
                   command=self._save_all_creatures_nvs).pack(side='left', padx=4)

    # ── Achievement Tab ───────────────────────────────────────────────────

    def _build_achievement_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text=' Achievements ')

        list_frame = ttk.LabelFrame(tab, text='Achievements', padding=6)
        list_frame.pack(fill='both', expand=True, pady=(0, 4))

        canvas = tk.Canvas(list_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas)

        inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=inner, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        self.ach_vars = {}
        for i, ach_id in enumerate(ALL_ACHIEVEMENTS):
            var = tk.BooleanVar(value=False)
            self.ach_vars[ach_id] = var
            cb = ttk.Checkbutton(inner, text=ACHIEVEMENT_LABELS.get(ach_id, ach_id), variable=var)
            cb.grid(row=i, column=0, sticky='w', padx=4, pady=1)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill='x')

        ttk.Button(btn_frame, text='Read from Badge', command=self._read_achievements).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Select All', command=self._select_all_achievements).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Bypass Unlock Codes', command=self._bypass_unlocks).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Save to NVS', command=self._save_achievements_nvs).pack(side='left', padx=4)

    # ── Player Stats Tab ──────────────────────────────────────────────────

    def _build_player_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text=' Player ')

        fields_frame = ttk.LabelFrame(tab, text='Player Stats', padding=8)
        fields_frame.pack(fill='x', pady=(0, 6))

        player_fields = [
            ('handle', 'Handle', 20),
            ('pl_xp', 'XP', 10),
            ('pl_lvl', 'Level', 10),
            ('pl_win', 'Wins', 10),
            ('pl_loss', 'Losses', 10),
            ('ws', 'Win Streak', 10),
            ('ls', 'Loss Streak', 10),
        ]

        self.player_entries = {}
        for i, (key, label, width) in enumerate(player_fields):
            row, col = divmod(i, 3)
            ttk.Label(fields_frame, text=label + ':').grid(row=row, column=col * 2, sticky='e', padx=(8, 4), pady=2)
            entry = ttk.Entry(fields_frame, width=width)
            entry.grid(row=row, column=col * 2 + 1, sticky='w', pady=2)
            self.player_entries[key] = entry

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill='x', pady=3)

        ttk.Button(btn_frame, text='Read from Badge', command=self._read_player).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Write to Badge', command=self._write_player).pack(side='left', padx=4)
        ttk.Button(btn_frame, text='Max Everything', command=self._max_player).pack(side='left', padx=4)

        nvs_frame = ttk.LabelFrame(tab, text='Persist to NVS', padding=6)
        nvs_frame.pack(fill='x', pady=(6, 0))

        ttk.Button(nvs_frame, text='Save Player Stats to NVS', command=self._save_player_nvs).pack(side='left', padx=4)

    # ── Tools Tab ─────────────────────────────────────────────────────────

    def _build_tools_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text=' Tools ')

        # Badge info
        info_frame = ttk.LabelFrame(tab, text='Badge Info', padding=6)
        info_frame.pack(fill='x', pady=(0, 6))

        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill='x')

        self.info_labels = {}
        for i, (key, label) in enumerate([
            ('device_id', 'Device ID'),
            ('bt_name', 'BT Name'),
            ('fw_ver', 'Firmware'),
            ('auto_battle', 'Auto Battle'),
            ('auto_rainbow', 'Auto Rainbow'),
        ]):
            ttk.Label(info_grid, text=label + ':').grid(row=i, column=0, sticky='e', padx=(4, 8), pady=1)
            lbl = ttk.Label(info_grid, text='--', foreground='gray')
            lbl.grid(row=i, column=1, sticky='w', pady=1)
            self.info_labels[key] = lbl

        ttk.Button(info_frame, text='Refresh Info', command=self._read_badge_info).pack(anchor='w', pady=(4, 0))

        # Quick actions
        quick_frame = ttk.LabelFrame(tab, text='Quick Actions', padding=6)
        quick_frame.pack(fill='x', pady=(0, 6))

        row1 = ttk.Frame(quick_frame)
        row1.pack(fill='x', pady=2)

        ttk.Button(row1, text='Nuke & Max Everything',
                   command=self._nuke_and_max).pack(side='left', padx=4)
        ttk.Label(row1, text='Max all creatures, achievements, and player stats',
                  foreground='gray').pack(side='left', padx=8)

        row2 = ttk.Frame(quick_frame)
        row2.pack(fill='x', pady=2)

        ttk.Button(row2, text='Export Badge Data',
                   command=self._export_badge_data).pack(side='left', padx=4)
        ttk.Label(row2, text='Dump all stats and config to console',
                  foreground='gray').pack(side='left', padx=8)

        # Config toggles
        toggle_frame = ttk.LabelFrame(tab, text='Config Toggles (written to NVS)', padding=6)
        toggle_frame.pack(fill='x', pady=(0, 6))

        toggle_row1 = ttk.Frame(toggle_frame)
        toggle_row1.pack(fill='x', pady=2)

        self.auto_battle_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggle_row1, text='Auto Battle Mode',
                        variable=self.auto_battle_var,
                        command=self._toggle_auto_battle).pack(side='left', padx=4)
        ttk.Label(toggle_row1, text='Badge auto-accepts and fights battles',
                  foreground='gray').pack(side='left', padx=8)

        toggle_row2 = ttk.Frame(toggle_frame)
        toggle_row2.pack(fill='x', pady=2)

        self.tools_auto_rainbow_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggle_row2, text='Auto Rainbow LEDs',
                        variable=self.tools_auto_rainbow_var,
                        command=self._toggle_auto_rainbow_from_tools).pack(side='left', padx=4)
        ttk.Label(toggle_row2, text='LEDs cycle rainbow colors automatically',
                  foreground='gray').pack(side='left', padx=8)

        # System
        danger_frame = ttk.LabelFrame(tab, text='System', padding=6)
        danger_frame.pack(fill='x')

        danger_row = ttk.Frame(danger_frame)
        danger_row.pack(fill='x', pady=2)

        ttk.Button(danger_row, text='Soft Reboot Badge',
                   command=self._reboot_badge).pack(side='left', padx=4)
        ttk.Button(danger_row, text='Re-launch App',
                   command=self._relaunch_app).pack(side='left', padx=4)
        ttk.Label(danger_row, text='Reboot restarts MicroPython, re-launch runs the badge app',
                  foreground='gray').pack(side='left', padx=8)

    # ── Console Tab ───────────────────────────────────────────────────────

    def _build_console_tab(self):
        tab = ttk.Frame(self.notebook, padding=(12, 6))
        self.notebook.add(tab, text=' Console ')

        self.console_text = tk.Text(tab, font=('Courier', 11), bg='#1e1e1e', fg='#d4d4d4',
                                    insertbackground='white', wrap='word')
        self.console_text.pack(fill='both', expand=True, pady=(0, 4))

        scrollbar = ttk.Scrollbar(self.console_text, command=self.console_text.yview)
        self.console_text.configure(yscrollcommand=scrollbar.set)

        input_frame = ttk.Frame(tab)
        input_frame.pack(fill='x')

        self.cmd_var = tk.StringVar()
        cmd_entry = ttk.Entry(input_frame, textvariable=self.cmd_var, font=('Courier', 11))
        cmd_entry.pack(side='left', fill='x', expand=True, padx=(0, 4))
        cmd_entry.bind('<Return>', lambda e: self._send_console_cmd())

        ttk.Button(input_frame, text='Send', command=self._send_console_cmd).pack(side='right')

    # ─── Connection ───────────────────────────────────────────────────────

    def _refresh_ports(self):
        ports = BadgeConnection.find_ports()
        self.port_combo['values'] = ports
        if ports:
            self.port_var.set(ports[0])

    def _toggle_connect(self):
        if self.badge.connected:
            self.badge.disconnect()
            self._update_status()
            self._clear_badge_info()
        else:
            port = self.port_var.get()
            if not port:
                messagebox.showwarning('No Port', 'Select a serial port first.')
                return
            self.status_label.config(text='Connecting...', foreground='orange')
            self.update_idletasks()

            def do_connect():
                try:
                    self.badge.connect(port)
                    self.badge.init_imports()
                    self.after(0, lambda: self._update_status())
                    self._log(f'Connected to {port}')
                    self._do_read_badge_info()
                except Exception as e:
                    self.after(0, lambda: self._update_status())
                    self.after(0, lambda: messagebox.showerror('Connection Failed', str(e)))

            threading.Thread(target=do_connect, daemon=True).start()

    def _update_status(self):
        if self.badge.connected:
            self.status_label.config(text='Connected', foreground='green')
            self.connect_btn.config(text='Disconnect')
        else:
            self.status_label.config(text='Disconnected', foreground='gray')
            self.connect_btn.config(text='Connect')

    def _require_connection(self):
        if not self.badge.connected:
            messagebox.showwarning('Not Connected', 'Connect to a badge first.')
            return False
        return True

    # ─── Console Logging ──────────────────────────────────────────────────

    def _log(self, text):
        def update():
            self.console_text.insert('end', text + '\n')
            self.console_text.see('end')
        self.after(0, update)

    def _cmd_logged(self, command, wait=1.5):
        self._log(f'>>> {command}')
        result = self.badge.cmd(command, wait)
        lines = result.strip().split('\n')
        clean = []
        for line in lines:
            stripped = line.strip()
            if stripped and stripped != '>>>' and not stripped.startswith('>>>'):
                if stripped != command.strip():
                    clean.append(stripped)
        output = '\n'.join(clean)
        if output:
            self._log(output)
        return output

    # ─── LED Actions ──────────────────────────────────────────────────────

    def _set_leds(self, rgb):
        if not self._require_connection():
            return
        r, g, b = rgb
        self.rgb_vars['R'].set(r)
        self.rgb_vars['G'].set(g)
        self.rgb_vars['B'].set(b)
        self._update_preview()

        def do():
            self.badge.init_imports()
            self._cmd_logged(f'np.fill(({r}, {g}, {b})); np.write()')

        threading.Thread(target=do, daemon=True).start()

    def _apply_custom_color(self):
        r = self.rgb_vars['R'].get()
        g = self.rgb_vars['G'].get()
        b = self.rgb_vars['B'].get()
        self._set_leds((r, g, b))

    def _set_single_led(self, idx):
        if not self._require_connection():
            return
        r = self.rgb_vars['R'].get()
        g = self.rgb_vars['G'].get()
        b = self.rgb_vars['B'].get()

        def do():
            self.badge.init_imports()
            self._cmd_logged(f'np[{idx}] = ({r}, {g}, {b}); np.write()')

        threading.Thread(target=do, daemon=True).start()

    def _update_preview(self):
        r = self.rgb_vars['R'].get()
        g = self.rgb_vars['G'].get()
        b = self.rgb_vars['B'].get()
        self.color_preview.config(bg=f'#{r:02x}{g:02x}{b:02x}')

    def _pick_color(self):
        color = colorchooser.askcolor(title='Pick LED Color')
        if color and color[0]:
            r, g, b = [int(c) for c in color[0]]
            self.rgb_vars['R'].set(r)
            self.rgb_vars['G'].set(g)
            self.rgb_vars['B'].set(b)
            self._update_preview()

    def _led_rainbow(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            colors = [(255, 0, 0), (255, 127, 0), (255, 255, 0),
                      (0, 255, 0), (0, 0, 255), (75, 0, 130)]
            for i, c in enumerate(colors):
                self._cmd_logged(f'np[{i}] = {c}', wait=0.3)
            self._cmd_logged('np.write()')

        threading.Thread(target=do, daemon=True).start()

    def _led_chase(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            for color in ['(255,0,0)', '(0,255,0)', '(0,0,255)', '(128,0,255)', '(0,255,255)']:
                for i in range(6):
                    self._cmd_logged(f'np.fill((0,0,0)); np[{i}] = {color}; np.write()', wait=0.15)
            self._cmd_logged('np.fill((0,0,0)); np.write()')

        threading.Thread(target=do, daemon=True).start()

    def _toggle_auto_rainbow(self):
        if not self._require_connection():
            self.auto_rainbow_var.set(False)
            return
        enabled = self.auto_rainbow_var.get()
        self.tools_auto_rainbow_var.set(enabled)

        def do():
            self.badge.init_imports()
            if enabled:
                self._cmd_logged('from cactuscon.hw.pixels import NeoPixelController')
                self._cmd_logged('_npc = NeoPixelController(cfg.PIN_NEOPIXEL, cfg.NUM_NEOPIXELS)')
                self._cmd_logged('_npc.start_rainbow()')
                self._log('Auto rainbow started')
            else:
                self._cmd_logged('_npc.stop_blink()')
                self._cmd_logged('np.fill((0,0,0)); np.write()')
                self._log('Auto rainbow stopped')
            # Persist to config
            val = 'True' if enabled else 'False'
            self._cmd_logged(f'cfg.AUTO_RAINBOW = {val}')

        threading.Thread(target=do, daemon=True).start()

    # ─── Creature Actions ─────────────────────────────────────────────────

    def _read_creature(self):
        if not self._require_connection():
            return
        cid = self.creature_var.get()

        def do():
            self.badge.init_imports()
            self._cmd_logged(f'_c = _reg.get("{cid}")')
            for field in STAT_FIELDS:
                resp = self._cmd_logged(f'print(_c.base_stats.{field})')
                val = self._parse_value(resp)
                self.after(0, lambda f=field, v=val: self._set_entry(self.stat_entries[f], v))

        threading.Thread(target=do, daemon=True).start()

    def _write_creature(self):
        if not self._require_connection():
            return
        cid = self.creature_var.get()

        def do():
            self.badge.init_imports()
            self._cmd_logged(f'_c = _reg.get("{cid}")')
            for field in STAT_FIELDS:
                val = self.stat_entries[field].get().strip()
                if val:
                    self._cmd_logged(f'_c.base_stats.{field} = {val}')
            self._log(f'Stats applied to {cid} (in-memory)')

        threading.Thread(target=do, daemon=True).start()

    def _max_creature(self):
        maxvals = {'level': '99', 'hp': '255', 'max_hp': '255',
                   'attack': '99', 'defense': '99', 'sp_attack': '99',
                   'sp_defense': '99', 'speed': '99'}
        for field, val in maxvals.items():
            self._set_entry(self.stat_entries[field], val)
        self._write_creature()

    def _max_all_creatures(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            for cid in ALL_CREATURES:
                self._cmd_logged(f'_c = _reg.get("{cid}")')
                self._cmd_logged('_c.base_stats.level = 99')
                self._cmd_logged('_c.base_stats.hp = 255; _c.base_stats.max_hp = 255')
                self._cmd_logged('_c.base_stats.attack = 99; _c.base_stats.defense = 99')
                self._cmd_logged('_c.base_stats.sp_attack = 99; _c.base_stats.sp_defense = 99')
                self._cmd_logged('_c.base_stats.speed = 99')
            self._log('All 15 creatures maxed (in-memory)')

        threading.Thread(target=do, daemon=True).start()

    def _save_creature_nvs(self):
        if not self._require_connection():
            return
        cid = self.creature_var.get()
        level = self.stat_entries['level'].get().strip() or '99'
        xp = '999999'

        def do():
            self.badge.init_imports()
            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                self._cmd_logged(f'prefs.set_int32(make_key("cl", "{cid}"), {level})')
                self._cmd_logged(f'prefs.set_int32(make_key("cx", "{cid}"), {xp})')
                self._cmd_logged('prefs.end()')
            self._log(f'{cid} saved to NVS (level={level}, xp={xp})')

        threading.Thread(target=do, daemon=True).start()

    def _save_all_creatures_nvs(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                for cid in ALL_CREATURES:
                    self._cmd_logged(f'prefs.set_int32(make_key("cl", "{cid}"), 99)')
                    self._cmd_logged(f'prefs.set_int32(make_key("cx", "{cid}"), 999999)')
                self._cmd_logged('prefs.end()')
            self._log('All creatures saved to NVS')

        threading.Thread(target=do, daemon=True).start()

    # ─── Achievement Actions ──────────────────────────────────────────────

    def _read_achievements(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            resp = self._cmd_logged('prefs.begin("cactuscon", False); _a = prefs.get_string("ach", ""); prefs.end(); print(_a)')
            for ach_id in ALL_ACHIEVEMENTS:
                val = ach_id in resp
                self.after(0, lambda a=ach_id, v=val: self.ach_vars[a].set(v))

        threading.Thread(target=do, daemon=True).start()

    def _select_all_achievements(self):
        for var in self.ach_vars.values():
            var.set(True)

    def _bypass_unlocks(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            self._cmd_logged('from cactuscon import unlocks')
            self._cmd_logged('unlocks._verify_digest = lambda n, e: True')
            self._cmd_logged('from cactuscon.game.engine.achievements import Achievements')
            self._cmd_logged('_ach = Achievements(prefs)')
            for func in ['unlock_focus', 'unlock_rage', 'unlock_workhard_playhard',
                         'unlock_complete_1', 'unlock_complete_2', 'unlock_complete_3']:
                self._cmd_logged(f'print(unlocks.{func}(prefs, _ach, "BYPASS"))')
            self._log('All unlock codes bypassed')
            self.after(0, self._select_all_achievements)

        threading.Thread(target=do, daemon=True).start()

    def _save_achievements_nvs(self):
        if not self._require_connection():
            return
        selected = [ach_id for ach_id, var in self.ach_vars.items() if var.get()]

        def do():
            self.badge.init_imports()
            ach_str = ','.join(selected)
            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                self._cmd_logged(f'prefs.set_string("ach", "{ach_str}")')
                self._cmd_logged('prefs.end()')
            self._log(f'Achievements saved to NVS ({len(selected)} selected)')

        threading.Thread(target=do, daemon=True).start()

    # ─── Player Actions ───────────────────────────────────────────────────

    def _read_player(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            field_map = {
                'handle': 'prefs.begin("cactuscon", False); _v = prefs.get_string(make_key("hdl", "handle"), ""); prefs.end(); print(_v)',
                'pl_xp': 'prefs.begin("cactuscon", False); _v = prefs.get_int32(make_key("pl", "xp"), 0); prefs.end(); print(_v)',
                'pl_lvl': 'prefs.begin("cactuscon", False); _v = prefs.get_int32(make_key("pl", "lvl"), 0); prefs.end(); print(_v)',
                'pl_win': 'prefs.begin("cactuscon", False); _v = prefs.get_int32(make_key("pl", "win"), 0); prefs.end(); print(_v)',
                'pl_loss': 'prefs.begin("cactuscon", False); _v = prefs.get_int32(make_key("pl", "loss"), 0); prefs.end(); print(_v)',
                'ws': 'prefs.begin("cactuscon", False); _v = prefs.get_int32("ws", 0); prefs.end(); print(_v)',
                'ls': 'prefs.begin("cactuscon", False); _v = prefs.get_int32("ls", 0); prefs.end(); print(_v)',
            }
            for key, cmd_str in field_map.items():
                resp = self._cmd_logged(cmd_str)
                val = self._parse_value(resp)
                self.after(0, lambda k=key, v=val: self._set_entry(self.player_entries[k], v))

        threading.Thread(target=do, daemon=True).start()

    def _write_player(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            handle = self.player_entries['handle'].get().strip()
            int_fields = {
                'pl_xp': ('pl', 'xp'),
                'pl_lvl': ('pl', 'lvl'),
                'pl_win': ('pl', 'win'),
                'pl_loss': ('pl', 'loss'),
            }
            direct_fields = {'ws': 'ws', 'ls': 'ls'}

            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                if handle:
                    self._cmd_logged(f'prefs.set_string(make_key("hdl", "handle"), "{handle}")')
                for key, (prefix, suffix) in int_fields.items():
                    val = self.player_entries[key].get().strip()
                    if val:
                        self._cmd_logged(f'prefs.set_int32(make_key("{prefix}", "{suffix}"), {val})')
                for key, nvs_key in direct_fields.items():
                    val = self.player_entries[key].get().strip()
                    if val:
                        self._cmd_logged(f'prefs.set_int32("{nvs_key}", {val})')
                self._cmd_logged('prefs.end()')
            self._log('Player stats written to NVS')

        threading.Thread(target=do, daemon=True).start()

    def _max_player(self):
        maxvals = {
            'pl_xp': '999999', 'pl_lvl': '99',
            'pl_win': '999', 'pl_loss': '0',
            'ws': '99', 'ls': '0',
        }
        for key, val in maxvals.items():
            self._set_entry(self.player_entries[key], val)

    def _save_player_nvs(self):
        self._write_player()

    # ─── Tools Actions ────────────────────────────────────────────────────

    def _read_badge_info(self):
        if not self._require_connection():
            return
        threading.Thread(target=self._do_read_badge_info, daemon=True).start()

    def _do_read_badge_info(self):
        self.badge.init_imports()

        # Device ID
        resp = self._cmd_logged('import ubinascii, machine; print(ubinascii.hexlify(machine.unique_id()).decode())')
        dev_id = self._parse_value(resp) or '??'
        self.after(0, lambda: self.info_labels['device_id'].config(text=dev_id, foreground=''))

        # BT name
        resp = self._cmd_logged('print(cfg.BT_DEVICE_NAME)')
        bt = self._parse_value(resp) or '??'
        self.after(0, lambda: self.info_labels['bt_name'].config(text=bt, foreground=''))

        # Firmware version
        resp = self._cmd_logged('import sys; print(sys.version)')
        fw = self._parse_value(resp) or '??'
        self.after(0, lambda: self.info_labels['fw_ver'].config(text=fw, foreground=''))

        # Auto battle
        resp = self._cmd_logged('print(cfg.AUTO_BATTLE_MODE if hasattr(cfg, "AUTO_BATTLE_MODE") else "N/A")')
        ab = self._parse_value(resp) or '??'
        self.after(0, lambda: self.info_labels['auto_battle'].config(text=ab, foreground=''))
        if ab == 'True':
            self.after(0, lambda: self.auto_battle_var.set(True))

        # Auto rainbow
        resp = self._cmd_logged('print(cfg.AUTO_RAINBOW if hasattr(cfg, "AUTO_RAINBOW") else "N/A")')
        ar = self._parse_value(resp) or '??'
        self.after(0, lambda: self.info_labels['auto_rainbow'].config(text=ar, foreground=''))
        if ar == 'True':
            self.after(0, lambda: self.auto_rainbow_var.set(True))
            self.after(0, lambda: self.tools_auto_rainbow_var.set(True))

    def _clear_badge_info(self):
        for lbl in self.info_labels.values():
            lbl.config(text='--', foreground='gray')

    def _toggle_auto_battle(self):
        if not self._require_connection():
            self.auto_battle_var.set(False)
            return
        enabled = self.auto_battle_var.get()

        def do():
            self.badge.init_imports()
            val = 'True' if enabled else 'False'
            self._cmd_logged(f'cfg.AUTO_BATTLE_MODE = {val}')
            # Persist to NVS
            nval = '1' if enabled else '0'
            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                self._cmd_logged(f'prefs.set_int32("auto_battle", {nval})')
                self._cmd_logged('prefs.end()')
            state = 'enabled' if enabled else 'disabled'
            self._log(f'Auto battle {state} and saved to NVS')
            self.after(0, lambda: self.info_labels['auto_battle'].config(text=val))

        threading.Thread(target=do, daemon=True).start()

    def _toggle_auto_rainbow_from_tools(self):
        self.auto_rainbow_var.set(self.tools_auto_rainbow_var.get())
        self._toggle_auto_rainbow()

    def _nuke_and_max(self):
        if not self._require_connection():
            return
        if not messagebox.askyesno('Nuke & Max',
                                    'This will max all creatures, unlock all achievements,\n'
                                    'and set player stats to maximum.\n\nContinue?'):
            return

        def do():
            self.badge.init_imports()
            self._log('--- Nuke & Max: starting ---')

            # Max all creatures in memory
            for cid in ALL_CREATURES:
                self._cmd_logged(f'_c = _reg.get("{cid}")')
                self._cmd_logged('_c.base_stats.level = 99; _c.base_stats.hp = 255; _c.base_stats.max_hp = 255')
                self._cmd_logged('_c.base_stats.attack = 99; _c.base_stats.defense = 99')
                self._cmd_logged('_c.base_stats.sp_attack = 99; _c.base_stats.sp_defense = 99; _c.base_stats.speed = 99')

            # Bypass unlock codes
            self._cmd_logged('from cactuscon import unlocks')
            self._cmd_logged('unlocks._verify_digest = lambda n, e: True')
            self._cmd_logged('from cactuscon.game.engine.achievements import Achievements')
            self._cmd_logged('_ach = Achievements(prefs)')
            for func in ['unlock_focus', 'unlock_rage', 'unlock_workhard_playhard',
                         'unlock_complete_1', 'unlock_complete_2', 'unlock_complete_3']:
                self._cmd_logged(f'unlocks.{func}(prefs, _ach, "BYPASS")')

            # Write everything to NVS
            ach_str = ','.join(ALL_ACHIEVEMENTS)
            for ns in ['cactuscon', 'write']:
                self._cmd_logged(f'prefs.begin("{ns}", True, context="mod")')
                # Creatures
                for cid in ALL_CREATURES:
                    self._cmd_logged(f'prefs.set_int32(make_key("cl", "{cid}"), 99)')
                    self._cmd_logged(f'prefs.set_int32(make_key("cx", "{cid}"), 999999)')
                # Achievements
                self._cmd_logged(f'prefs.set_string("ach", "{ach_str}")')
                # Player stats
                self._cmd_logged('prefs.set_int32(make_key("pl", "xp"), 999999)')
                self._cmd_logged('prefs.set_int32(make_key("pl", "lvl"), 99)')
                self._cmd_logged('prefs.set_int32(make_key("pl", "win"), 999)')
                self._cmd_logged('prefs.set_int32(make_key("pl", "loss"), 0)')
                self._cmd_logged('prefs.set_int32("ws", 99)')
                self._cmd_logged('prefs.set_int32("ls", 0)')
                self._cmd_logged('prefs.end()')

            self._log('--- Nuke & Max: complete ---')
            self.after(0, self._select_all_achievements)

        threading.Thread(target=do, daemon=True).start()

    def _export_badge_data(self):
        if not self._require_connection():
            return

        def do():
            self.badge.init_imports()
            self._log('--- Badge Data Export ---')

            # Device info
            resp = self._cmd_logged('import ubinascii, machine; print("DeviceID:", ubinascii.hexlify(machine.unique_id()).decode())')
            resp = self._cmd_logged('print("BT_Name:", cfg.BT_DEVICE_NAME)')

            # Player stats
            self._log('\n[Player Stats]')
            for key, label in [('pl:xp', 'XP'), ('pl:lvl', 'Level'), ('pl:win', 'Wins'), ('pl:loss', 'Losses')]:
                prefix, suffix = key.split(':')
                self._cmd_logged(f'prefs.begin("cactuscon", False); _v = prefs.get_int32(make_key("{prefix}", "{suffix}"), 0); prefs.end(); print("{label}:", _v)')
            self._cmd_logged('prefs.begin("cactuscon", False); _v = prefs.get_int32("ws", 0); prefs.end(); print("WinStreak:", _v)')
            self._cmd_logged('prefs.begin("cactuscon", False); _v = prefs.get_int32("ls", 0); prefs.end(); print("LossStreak:", _v)')

            # Achievements
            self._log('\n[Achievements]')
            self._cmd_logged('prefs.begin("cactuscon", False); _a = prefs.get_string("ach", ""); prefs.end(); print("Achievements:", _a)')

            # Creature levels
            self._log('\n[Creature Levels]')
            for cid in ALL_CREATURES:
                self._cmd_logged(f'_c = _reg.get("{cid}"); print("{cid}:", "Lv" + str(_c.base_stats.level), "HP" + str(_c.base_stats.hp) + "/" + str(_c.base_stats.max_hp), "ATK" + str(_c.base_stats.attack), "DEF" + str(_c.base_stats.defense))')

            self._log('\n--- Export complete ---')

        threading.Thread(target=do, daemon=True).start()

    def _reboot_badge(self):
        if not self._require_connection():
            return
        if not messagebox.askyesno('Reboot', 'Soft reboot the badge?\nYou will need to reconnect.'):
            return

        def do():
            self._cmd_logged('import machine; machine.soft_reset()')
            self._log('Badge rebooting...')
            self.badge.disconnect()
            self.after(0, self._update_status)
            self.after(0, self._clear_badge_info)

        threading.Thread(target=do, daemon=True).start()

    def _relaunch_app(self):
        if not self._require_connection():
            return

        def do():
            self._log('Re-launching badge app...')
            self._cmd_logged('exec(open("main.py").read())', wait=3)
            self._log('App launched (serial REPL may be unavailable now)')

        threading.Thread(target=do, daemon=True).start()

    # ─── Console Actions ──────────────────────────────────────────────────

    def _send_console_cmd(self):
        if not self._require_connection():
            return
        command = self.cmd_var.get().strip()
        if not command:
            return
        self.cmd_var.set('')

        def do():
            self._cmd_logged(command)

        threading.Thread(target=do, daemon=True).start()

    # ─── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _set_entry(entry, value):
        entry.delete(0, 'end')
        entry.insert(0, str(value))

    @staticmethod
    def _parse_value(response):
        for line in response.strip().split('\n'):
            line = line.strip()
            if line and line != '>>>' and not line.startswith('>>>'):
                return line
        return ''


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == '__main__':
    app = BadgeManager()
    app.mainloop()
