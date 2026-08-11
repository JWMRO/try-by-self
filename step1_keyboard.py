import numpy as np
import pygame
from pynput import keyboard
import threading
import time

# ==================== 初始化 ====================
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
pygame.mixer.set_num_channels(32)

SAMPLE_RATE = 44100

# ===== 音量平衡（可自行微調）=====
MELODY_VOLUME = 0.45      # 主旋律比較大聲
CHORD_VOLUME = 0.11       # 和弦較輕
DRUM_VOLUME = 0.22        # 鼓點適中

# 鍵盤對應
key_to_note = {
    'a': ('C4', 261.63),
    's': ('D4', 293.66),
    'd': ('E4', 329.63),
    'f': ('F4', 349.23),
    'g': ('G4', 392.00),
    'h': ('A4', 440.00),
    'j': ('B4', 493.88),
    'k': ('C5', 523.25),
}

# 和弦進行
chord_progression = [
    [130.81, 164.81, 196.00],  # C
    [98.00, 123.47, 146.83],   # G
    [110.00, 130.81, 164.81],  # Am
    [87.31, 110.00, 130.81],   # F
]

# 記錄目前正在播放的聲音（按鍵 → Channel）
active_notes = {}
running = True

def generate_tone(frequency, duration, volume=0.3):
    """產生正弦波"""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    wave = volume * np.sin(2 * np.pi * frequency * t)

    # 淡入
    fade_in = int(SAMPLE_RATE * 0.02)
    if fade_in < len(wave):
        wave[:fade_in] *= np.linspace(0, 1, fade_in)

    # 淡出（只在結尾）
    fade_out = int(SAMPLE_RATE * 0.05)
    if fade_out < len(wave):
        wave[-fade_out:] *= np.linspace(1, 0, fade_out)

    wave = np.clip(wave, -1, 1)
    wave = (wave * 32767).astype(np.int16)
    stereo = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)

def generate_kick(duration=0.18):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    freq = 120 * np.exp(-t * 30)
    wave = DRUM_VOLUME * np.sin(2 * np.pi * freq * t) * np.exp(-t * 12)
    wave = (wave * 32767).astype(np.int16)
    stereo = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)

def generate_snare(duration=0.12):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    noise = np.random.uniform(-1, 1, len(t))
    wave = DRUM_VOLUME * 0.65 * noise * np.exp(-t * 20)
    wave = (wave * 32767).astype(np.int16)
    stereo = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)

def play_chord(freqs):
    duration = 1.9
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    mixed = np.zeros_like(t)

    for freq in freqs:
        mixed += CHORD_VOLUME * np.sin(2 * np.pi * freq * t)

    fade = int(SAMPLE_RATE * 0.04)
    mixed[:fade] *= np.linspace(0, 1, fade)
    mixed[-fade:] *= np.linspace(1, 0, fade)

    mixed = np.clip(mixed, -1, 1)
    mixed = (mixed * 32767).astype(np.int16)
    stereo = np.column_stack((mixed, mixed))
    sound = pygame.sndarray.make_sound(stereo)
    sound.play()

def accompaniment_loop():
    idx = 0
    while running:
        play_chord(chord_progression[idx])
        time.sleep(1.95)
        idx = (idx + 1) % len(chord_progression)

def drum_loop():
    beat = 0
    kick = generate_kick()
    snare = generate_snare()

    while running:
        if beat % 4 == 0:
            kick.play()
        elif beat % 4 == 2:
            kick.play()
            snare.play()

        beat += 1
        time.sleep(0.5)

def on_press(key):
    try:
        k = key.char.lower()
        if k in key_to_note and k not in active_notes:
            note_name, freq = key_to_note[k]
            print(f"按下：{note_name}")

            # 產生較長的聲音（約 4 秒），按住時可持續
            sound = generate_tone(freq, duration=4.0, volume=MELODY_VOLUME)
            channel = sound.play()

            if channel:
                active_notes[k] = channel

    except AttributeError:
        pass

def on_release(key):
    try:
        k = key.char.lower()
        if k in active_notes:
            # 放開按鍵時停止該聲音
            channel = active_notes[k]
            channel.fadeout(80)  # 短淡出，比較自然
            del active_notes[k]
            print(f"放開：{key_to_note[k][0]}")
    except AttributeError:
        pass

    if key == keyboard.Key.esc:
        global running
        running = False
        print("\n程式結束")
        pygame.mixer.stop()
        return False

# ==================== 主程式 ====================
print("=== 優化版：聲音平衡 + 按鍵放開才停止 ===")
print("主旋律會持續到你放開按鍵為止")
print("請按 A S D F G H J K 彈奏")
print("按 ESC 結束\n")

threading.Thread(target=accompaniment_loop, daemon=True).start()
threading.Thread(target=drum_loop, daemon=True).start()

with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
    listener.join()