import numpy as np
import pygame
import customtkinter as ctk
from pynput import keyboard
import threading
import time

pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
pygame.mixer.set_num_channels(32)
SAMPLE_RATE = 44100

MELODY_VOLUME = 0.45
CHORD_VOLUME = 0.11
DRUM_VOLUME = 0.22
current_bpm = 120

base_notes = {
    'a': ('C', 261.63), 's': ('D', 293.66), 'd': ('E', 329.63),
    'f': ('F', 349.23), 'g': ('G', 392.00), 'h': ('A', 440.00),
    'j': ('B', 493.88), 'k': ('C', 523.25),
    'w': ('C#', 277.18), 'e': ('D#', 311.13), 't': ('F#', 369.99),
    'y': ('G#', 415.30), 'u': ('A#', 466.16),
}

# 根音頻率（第3八度，適合當和弦低音）
ROOT_FREQ = {
    'C': 130.81, 'C#': 138.59, 'D': 146.83, 'D#': 155.56,
    'E': 164.81, 'F': 174.61, 'F#': 185.00, 'G': 196.00,
    'G#': 207.65, 'A': 220.00, 'A#': 233.08, 'B': 246.94
}

NOTE_ORDER = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

def build_chord(root, chord_type):
    """根據根音與種類回傳頻率列表"""
    if root not in ROOT_FREQ:
        return [ROOT_FREQ['C'], ROOT_FREQ['E'], ROOT_FREQ['G']]
    base = ROOT_FREQ[root]
    idx = NOTE_ORDER.index(root)

    def f(semitones):
        return base * (2 ** (semitones / 12))

    if chord_type == "大三和弦":
        return [base, f(4), f(7)]
    elif chord_type == "小三和弦":
        return [base, f(3), f(7)]
    elif chord_type == "屬七":
        return [base, f(4), f(7), f(10)]
    elif chord_type == "大七":
        return [base, f(4), f(7), f(11)]
    elif chord_type == "小七":
        return [base, f(3), f(7), f(10)]
    else:
        return [base, f(4), f(7)]

# 預設風格
styles = {
    "流行": {
        "chords": [[130.81, 164.81, 196.00], [98.00, 123.47, 146.83],
                   [110.00, 130.81, 164.81], [87.31, 110.00, 130.81]],
        "bars_per_chord": 2, "description": "C - G - Am - F"
    },
    "Lo-fi": {
        "chords": [[130.81, 164.81, 196.00], [110.00, 130.81, 164.81],
                   [87.31, 110.00, 130.81], [98.00, 123.47, 146.83]],
        "bars_per_chord": 2, "description": "較慢、放鬆"
    },
    "爵士": {
        "chords": [[130.81, 164.81, 196.00, 233.08], [123.47, 155.56, 185.00, 233.08],
                   [110.00, 130.81, 164.81, 196.00], [116.54, 146.83, 174.61, 220.00]],
        "bars_per_chord": 2, "description": "加入 7 和弦"
    },
    "電子": {
        "chords": [[130.81, 196.00], [98.00, 146.83], [110.00, 164.81], [87.31, 130.81]],
        "bars_per_chord": 1, "description": "節奏較快"
    },
    "自訂": {
        "chords": [[130.81, 164.81, 196.00], [98.00, 123.47, 146.83],
                   [110.00, 130.81, 164.81], [87.31, 110.00, 130.81]],
        "bars_per_chord": 2, "description": "使用者自訂"
    }
}

current_style = "流行"
current_octave = 4
active_notes = {}
running = True
accomp_running = True

# 自訂進行（顯示用名稱 + 實際頻率）
custom_progression = [
    ("C 大三和弦", build_chord("C", "大三和弦")),
    ("G 大三和弦", build_chord("G", "大三和弦")),
    ("A 小三和弦", build_chord("A", "小三和弦")),
    ("F 大三和弦", build_chord("F", "大三和弦")),
]

def get_frequency(base_freq, note_name, key):
    freq = base_freq * (2 ** (current_octave - 4))
    full_name = f"{note_name}{current_octave + 1 if key == 'k' else current_octave}"
    return full_name, freq

def generate_tone(frequency, duration, volume=0.3):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    wave = volume * np.sin(2 * np.pi * frequency * t)
    fade_in = int(SAMPLE_RATE * 0.02)
    fade_out = int(SAMPLE_RATE * 0.05)
    if fade_in < len(wave):
        wave[:fade_in] *= np.linspace(0, 1, fade_in)
    if fade_out < len(wave):
        wave[-fade_out:] *= np.linspace(1, 0, fade_out)
    wave = np.clip(wave * 32767, -32767, 32767).astype(np.int16)
    return pygame.sndarray.make_sound(np.column_stack((wave, wave)))

def generate_kick():
    t = np.linspace(0, 0.18, int(SAMPLE_RATE * 0.18), False)
    wave = DRUM_VOLUME * np.sin(2 * np.pi * (120 * np.exp(-t * 30)) * t) * np.exp(-t * 12)
    wave = np.clip(wave * 32767, -32767, 32767).astype(np.int16)
    return pygame.sndarray.make_sound(np.column_stack((wave, wave)))

def generate_snare():
    t = np.linspace(0, 0.12, int(SAMPLE_RATE * 0.12), False)
    wave = DRUM_VOLUME * 0.65 * np.random.uniform(-1, 1, len(t)) * np.exp(-t * 20)
    wave = np.clip(wave * 32767, -32767, 32767).astype(np.int16)
    return pygame.sndarray.make_sound(np.column_stack((wave, wave)))

def play_chord(freqs, duration):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    mixed = np.zeros_like(t)
    for freq in freqs:
        mixed += CHORD_VOLUME * np.sin(2 * np.pi * freq * t)
    fade = int(SAMPLE_RATE * 0.04)
    mixed[:fade] *= np.linspace(0, 1, fade)
    mixed[-fade:] *= np.linspace(1, 0, fade)
    mixed = np.clip(mixed * 32767, -32767, 32767).astype(np.int16)
    pygame.sndarray.make_sound(np.column_stack((mixed, mixed))).play()

def accompaniment_loop():
    idx = 0
    while running:
        if accomp_running:
            style = styles[current_style]
            chords = style["chords"]
            if not chords:
                time.sleep(0.2)
                continue
            duration = (60 / current_bpm) * 4 * style.get("bars_per_chord", 2)
            play_chord(chords[idx % len(chords)], duration)
            time.sleep(max(0.1, duration * 0.98))
            idx += 1
        else:
            time.sleep(0.1)

def drum_loop():
    beat = 0
    while running:
        if accomp_running:
            interval = 60 / current_bpm
            if beat % 4 == 0:
                generate_kick().play()
            elif beat % 4 == 2:
                generate_kick().play()
                generate_snare().play()
            beat += 1
            time.sleep(interval)
        else:
            time.sleep(0.1)

def on_press(key):
    global current_octave
    try:
        k = key.char.lower()
        if k == 'z' and current_octave > 2:
            current_octave -= 1
            app.octave_label.configure(text=f"八度：{current_octave}")
            return
        if k == 'c' and current_octave < 6:
            current_octave += 1
            app.octave_label.configure(text=f"八度：{current_octave}")
            return
        if k in base_notes and k not in active_notes:
            note_name, base_freq = base_notes[k]
            full_name, freq = get_frequency(base_freq, note_name, k)
            ch = generate_tone(freq, 4.0, MELODY_VOLUME).play()
            if ch:
                active_notes[k] = ch
            app.note_label.configure(text=f"音符：{full_name}")
            app.highlight_key(k, True)
    except AttributeError:
        pass

def on_release(key):
    try:
        k = key.char.lower()
        if k in active_notes:
            active_notes[k].fadeout(80)
            del active_notes[k]
            app.highlight_key(k, False)
    except AttributeError:
        pass
    if key == keyboard.Key.esc:
        on_closing()

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Live Companion")
        self.geometry("540x720")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        ctk.CTkLabel(self, text="Live Companion", font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(12, 2))
        ctk.CTkLabel(self, text="A~K 白鍵 | W E T Y U 半音 | Z/C 八度", font=ctk.CTkFont(size=12)).pack(pady=(0, 6))

        # 狀態列
        status = ctk.CTkFrame(self)
        status.pack(pady=4, padx=12, fill="x")
        self.note_label = ctk.CTkLabel(status, text="音符：—", font=ctk.CTkFont(size=14))
        self.note_label.pack(side="left", padx=12, pady=6)
        self.octave_label = ctk.CTkLabel(status, text=f"八度：{current_octave}", font=ctk.CTkFont(size=14))
        self.octave_label.pack(side="left", padx=10)
        self.style_label = ctk.CTkLabel(status, text="風格：流行", font=ctk.CTkFont(size=14))
        self.style_label.pack(side="left", padx=10)

        # BPM
        bpm_f = ctk.CTkFrame(self)
        bpm_f.pack(pady=6, padx=12, fill="x")
        ctk.CTkLabel(bpm_f, text="BPM", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(12, 6), pady=8)
        self.bpm_var = ctk.StringVar(value=str(current_bpm))
        self.bpm_entry = ctk.CTkEntry(bpm_f, textvariable=self.bpm_var, width=58, justify="center")
        self.bpm_entry.pack(side="left")
        self.bpm_entry.bind("<Return>", self.apply_bpm)
        self.bpm_entry.bind("<FocusOut>", self.apply_bpm)
        af = ctk.CTkFrame(bpm_f, fg_color="transparent")
        af.pack(side="left", padx=4)
        ctk.CTkButton(af, text="▲", width=26, height=18, command=lambda: self.change_bpm(5)).pack()
        ctk.CTkButton(af, text="▼", width=26, height=18, command=lambda: self.change_bpm(-5)).pack()

        # 音量
        vol_f = ctk.CTkFrame(self)
        vol_f.pack(pady=6, padx=12, fill="x")
        ctk.CTkLabel(vol_f, text="音量", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=12, pady=(6, 2))
        self._slider(vol_f, "主旋律", MELODY_VOLUME, self.set_mel)
        self._slider(vol_f, "和弦", CHORD_VOLUME, self.set_chord)
        self._slider(vol_f, "鼓", DRUM_VOLUME, self.set_drum)

        # 風格
        style_f = ctk.CTkFrame(self)
        style_f.pack(pady=6, padx=12, fill="x")
        ctk.CTkLabel(style_f, text="風格", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=12, pady=(6, 2))
        self.style_var = ctk.StringVar(value="流行")
        row = ctk.CTkFrame(style_f, fg_color="transparent")
        row.pack(padx=8, pady=(0, 6))
        for name in styles:
            ctk.CTkRadioButton(row, text=name, variable=self.style_var, value=name,
                               command=self.change_style).pack(side="left", padx=6)

        # ===== 自訂和弦選單 =====
        custom_f = ctk.CTkFrame(self)
        custom_f.pack(pady=6, padx=12, fill="x")
        ctk.CTkLabel(custom_f, text="自訂和弦進行（選單）", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=12, pady=(8, 4))

        sel = ctk.CTkFrame(custom_f, fg_color="transparent")
        sel.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(sel, text="根音").pack(side="left", padx=(0, 4))
        self.root_var = ctk.StringVar(value="C")
        ctk.CTkOptionMenu(sel, variable=self.root_var, values=NOTE_ORDER, width=70).pack(side="left", padx=4)
        ctk.CTkLabel(sel, text="種類").pack(side="left", padx=(10, 4))
        self.type_var = ctk.StringVar(value="大三和弦")
        ctk.CTkOptionMenu(sel, variable=self.type_var,
                          values=["大三和弦", "小三和弦", "屬七", "大七", "小七"], width=100).pack(side="left", padx=4)
        ctk.CTkButton(sel, text="加入和弦", width=80, command=self.add_chord).pack(side="left", padx=8)

        self.prog_label = ctk.CTkLabel(custom_f, text="目前進行：C - G - Am - F",
                                       font=ctk.CTkFont(size=13), wraplength=480)
        self.prog_label.pack(padx=12, pady=4, anchor="w")

        btn_row = ctk.CTkFrame(custom_f, fg_color="transparent")
        btn_row.pack(pady=(2, 8))
        ctk.CTkButton(btn_row, text="刪除最後", width=90, command=self.remove_last).pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="清空", width=70, command=self.clear_prog).pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="套用進行", width=90, fg_color="#27ae60", hover_color="#2ecc71",
                      command=self.apply_custom).pack(side="left", padx=4)

        # 可收納琴鍵
        self.keyboard_visible = True
        self.key_toggle_btn = ctk.CTkButton(self, text="收起琴鍵 ▲", width=120, command=self.toggle_keyboard)
        self.key_toggle_btn.pack(pady=(6, 2))
        self.keyboard_frame = ctk.CTkFrame(self)
        self.keyboard_frame.pack(pady=2, padx=12)
        self.build_keyboard()

        # 底部按鈕
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(pady=10)
        self.toggle_btn = ctk.CTkButton(bottom, text="暫停伴奏", width=110, command=self.toggle_accomp)
        self.toggle_btn.pack(side="left", padx=6)
        ctk.CTkButton(bottom, text="結束", width=110, fg_color="#c0392b", hover_color="#e74c3c",
                      command=on_closing).pack(side="left", padx=6)

        self.update_prog_label()

    def _slider(self, parent, text, init, cmd):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=1)
        ctk.CTkLabel(row, text=text, width=48).pack(side="left")
        s = ctk.CTkSlider(row, from_=0, to=1, number_of_steps=100, command=cmd)
        s.set(init)
        s.pack(side="left", fill="x", expand=True, padx=6)

    def build_keyboard(self):
        wf = ctk.CTkFrame(self.keyboard_frame, fg_color="transparent")
        wf.pack()
        self.white_keys = {}
        for key, label in [('a', 'C'), ('s', 'D'), ('d', 'E'), ('f', 'F'),
                           ('g', 'G'), ('h', 'A'), ('j', 'B'), ('k', 'C')]:
            b = ctk.CTkButton(wf, text=label, width=40, height=86,
                              fg_color="#f5f5f5", text_color="#111", hover_color="#ddd")
            b.pack(side="left", padx=1)
            self.white_keys[key] = b
        bf = ctk.CTkFrame(self.keyboard_frame, fg_color="transparent")
        bf.place(x=20, y=0)
        self.black_keys = {}
        for key, label in [('w', 'C#'), ('e', 'D#'), (None, None), ('t', 'F#'), ('y', 'G#'), ('u', 'A#')]:
            if key is None:
                ctk.CTkLabel(bf, text="", width=42).pack(side="left")
            else:
                b = ctk.CTkButton(bf, text=label, width=30, height=52,
                                  fg_color="#222", text_color="#eee", hover_color="#444")
                b.pack(side="left", padx=6)
                self.black_keys[key] = b

    def highlight_key(self, k, active):
        if k in self.white_keys:
            self.white_keys[k].configure(fg_color="#3b82f6" if active else "#f5f5f5",
                                         text_color="#fff" if active else "#111")
        elif k in self.black_keys:
            self.black_keys[k].configure(fg_color="#3b82f6" if active else "#222")

    def toggle_keyboard(self):
        if self.keyboard_visible:
            self.keyboard_frame.pack_forget()
            self.key_toggle_btn.configure(text="展開琴鍵 ▼")
        else:
            self.keyboard_frame.pack(pady=2, padx=12)
            self.key_toggle_btn.configure(text="收起琴鍵 ▲")
        self.keyboard_visible = not self.keyboard_visible

    def update_prog_label(self):
        if not custom_progression:
            self.prog_label.configure(text="目前進行：（空）")
        else:
            names = " - ".join(n.replace(" 大三和弦", "").replace(" 小三和弦", "m")
                               .replace(" 屬七", "7").replace(" 大七", "maj7").replace(" 小七", "m7")
                               for n, _ in custom_progression)
            self.prog_label.configure(text=f"目前進行：{names}")

    def add_chord(self):
        root = self.root_var.get()
        typ = self.type_var.get()
        name = f"{root} {typ}"
        freqs = build_chord(root, typ)
        custom_progression.append((name, freqs))
        self.update_prog_label()

    def remove_last(self):
        if custom_progression:
            custom_progression.pop()
            self.update_prog_label()

    def clear_prog(self):
        custom_progression.clear()
        self.update_prog_label()

    def apply_custom(self):
        if not custom_progression:
            return
        styles["自訂"]["chords"] = [freqs for _, freqs in custom_progression]
        self.style_var.set("自訂")
        self.change_style()
        self.style_label.configure(text="風格：自訂（已套用）")

    def change_bpm(self, d):
        global current_bpm
        current_bpm = max(40, min(240, current_bpm + d))
        self.bpm_var.set(str(current_bpm))

    def apply_bpm(self, e=None):
        global current_bpm
        try:
            current_bpm = max(40, min(240, int(self.bpm_var.get())))
        except ValueError:
            pass
        self.bpm_var.set(str(current_bpm))

    def set_mel(self, v):
        global MELODY_VOLUME
        MELODY_VOLUME = float(v)

    def set_chord(self, v):
        global CHORD_VOLUME
        CHORD_VOLUME = float(v)

    def set_drum(self, v):
        global DRUM_VOLUME
        DRUM_VOLUME = float(v)

    def change_style(self):
        global current_style
        current_style = self.style_var.get()
        self.style_label.configure(text=f"風格：{current_style}")

    def toggle_accomp(self):
        global accomp_running
        accomp_running = not accomp_running
        self.toggle_btn.configure(text="繼續伴奏" if not accomp_running else "暫停伴奏")

def on_closing():
    global running
    running = False
    pygame.mixer.stop()
    app.destroy()

if __name__ == "__main__":
    threading.Thread(target=accompaniment_loop, daemon=True).start()
    threading.Thread(target=drum_loop, daemon=True).start()
    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.daemon = True
    listener.start()
    app = App()
    app.protocol("WM_DELETE_WINDOW", on_closing)
    app.mainloop()