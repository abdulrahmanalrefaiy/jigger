#!/usr/bin/env python3
"""
Cinematic Mood Music Engine for Athar & BarMX (100% copyright-free).
8 distinct emotional moods + automatic Arabic/English story-mood detection.

Priority 1: Real studio royalty-free tracks placed in assets/music/<mood>/
Priority 2: Expressive 4-track MIDI (Grand Piano + Cello + Strings + Harp)
            rendered via FluidSynth (FluidR3_GM.sf2) with concert-hall reverb
            and voice-friendly FFmpeg cinematic mastering.
"""
import random
import shutil
import struct
import subprocess
from pathlib import Path

RNG = random.SystemRandom()
MUSIC_ROOT = Path("assets/music")
WORK = Path("/tmp/cinematic_music_work")
WORK.mkdir(parents=True, exist_ok=True)

SOUNDFONT_CANDIDATES = [
    "/usr/share/sounds/sf2/FluidR3_GM.sf2",
    "/usr/share/sounds/sf2/default-GM.sf2",
    "/usr/share/soundfonts/FluidR3_GM.sf2",
]

# 8 Emotional Cinematic Moods (MIDI note numbers: bass root, pad chord, lyrical melody)
MOODS = {
    "athar_signature": {  # Exclusive Athar Sonic Identity (D-minor/Dorian haunting 4-note motif)
        "bpm": 64,
        "harp_hook": (74, 69, 70, 76, 74),
        "pulse": False,
        "chords": [
            (38, [50, 53, 57, 62], [74, 69, 70, 76, 74]),  # Dm
            (34, [46, 50, 53, 57], [69, 70, 74, 72, 69]),  # Bbmaj7
            (36, [48, 52, 55, 62], [72, 74, 76, 74, 72]),  # Cadd9
            (33, [45, 50, 52, 57], [69, 72, 74, 70, 69]),  # A7sus4
        ],
    },
    "wonder": {  # Sweeping F-major / Lydian lift (astronomy, discovery, awe)
        "bpm": 72,
        "harp_hook": (69, 72, 76, 79),
        "pulse": False,
        "chords": [
            (41, [53, 57, 60, 64], [69, 72, 76, 77, 76, 72]),  # Fmaj7
            (43, [55, 59, 62, 66], [71, 74, 78, 79, 74, 71]),  # Gmaj7
            (38, [50, 53, 57, 60], [65, 69, 72, 74, 72, 69]),  # Dm7
            (36, [48, 52, 55, 59], [67, 72, 74, 76, 72, 67]),  # Cmaj7
        ],
    },
    "mystery": {  # Cinematic C-minor suspense (unsolved mysteries, deep sea, ruins)
        "bpm": 62,
        "harp_hook": (67, 63, 70, 68),
        "pulse": False,
        "chords": [
            (36, [48, 51, 55, 58], [63, 67, 70, 68, 67, 63]),  # Cm7
            (32, [44, 48, 51, 55], [63, 67, 68, 72, 68, 67]),  # Abmaj7
            (34, [46, 50, 53, 58], [62, 65, 69, 70, 65, 62]),  # Bb
            (31, [43, 47, 50, 55], [62, 65, 67, 71, 68, 67]),  # G
        ],
    },
    "melancholy": {  # Emotional A-minor (touching human stories, memory, sacrifice)
        "bpm": 60,
        "harp_hook": None,
        "pulse": False,
        "chords": [
            (33, [45, 48, 52, 55], [64, 69, 72, 71, 69, 64]),  # Am7
            (41, [53, 57, 60, 64], [64, 69, 72, 76, 72, 69]),  # Fmaj7
            (36, [48, 52, 55, 60], [67, 72, 74, 72, 67, 64]),  # C
            (40, [52, 55, 59, 62], [64, 67, 71, 74, 71, 67]),  # Em7
        ],
    },
    "nocturne": {  # Chopin-inspired intimate D-minor piano (BarMX Latte Art / calm)
        "bpm": 66,
        "harp_hook": None,
        "pulse": False,
        "chords": [
            (38, [50, 53, 57, 62], [65, 69, 72, 74, 72, 69]),  # Dm
            (34, [46, 50, 53, 58], [62, 65, 69, 74, 70, 69]),  # Bbmaj7
            (31, [43, 46, 50, 55], [62, 67, 69, 70, 67, 65]),  # Gm7
            (33, [45, 49, 52, 55], [64, 67, 69, 73, 72, 69]),  # A7
        ],
    },
    "triumph": {  # Inspiring G-major swell (breakthroughs, inventions, proud endings)
        "bpm": 76,
        "harp_hook": (67, 71, 74, 79),
        "pulse": False,
        "chords": [
            (43, [55, 59, 62, 66], [71, 74, 79, 78, 74]),      # Gmaj7
            (40, [52, 55, 59, 62], [71, 74, 76, 74, 71]),      # Em7
            (36, [48, 52, 55, 59], [72, 76, 79, 76, 72]),      # Cmaj7
            (38, [50, 54, 57, 62], [74, 76, 78, 74, 71]),      # D
        ],
    },
    "tension": {  # Subtle E-minor documentary pulse (high-stakes engineering, turning points)
        "bpm": 68,
        "harp_hook": None,
        "pulse": True,
        "chords": [
            (40, [52, 55, 59, 62], [64, 67, 69, 67, 64]),      # Em7
            (36, [48, 52, 55, 59], [64, 67, 71, 67, 64]),      # Cmaj7
            (38, [50, 54, 57, 62], [66, 69, 71, 69, 66]),      # D
            (35, [47, 51, 54, 59], [63, 66, 71, 69, 66]),      # B7
        ],
    },
    "cosmic_awe": {  # Wide B-minor atmospheric score (deep space, black holes, time, physics)
        "bpm": 56,
        "harp_hook": (71, 74, 78, 81, 78),
        "pulse": False,
        "chords": [
            (35, [47, 50, 54, 59], [71, 74, 78, 76, 74]),      # Bm
            (43, [55, 59, 62, 66], [71, 74, 79, 78, 74]),      # Gmaj7
            (38, [50, 54, 57, 62], [74, 76, 78, 74, 69]),      # D
            (42, [54, 57, 61, 64], [73, 76, 78, 74, 73]),      # F#m7
        ],
    },
}

MOOD_KEYWORDS = {
    "cosmic_awe": ("فضاء", "ثقب", "كوكب", "مجرة", "نجوم", "زمن", "كم", "space", "black hole", "galaxy", "time", "quantum", "cosmos"),
    "tension": ("انفجار", "كارثة", "خطر", "فشل", "إنقاذ", "سباق", "طوارئ", "حادث", "disaster", "crisis", "failure", "danger", "rescue", "seconds"),
    "triumph": ("اختراع", "نجاح", "انتصار", "إنجاز", "ثورة", "اكتشف", "invention", "breakthrough", "triumph", "genius", "built", "solved"),
    "mystery": ("لغز", "غموض", "اختفاء", "سري", "أعماق", "مجهول", "مفقود", "mystery", "secret", "vanished", "unknown", "deep sea", "unsolved"),
    "melancholy": ("فقدان", "رحيل", "ذاكرة", "حزن", "تضحية", "وداع", "ألم", "memory", "loss", "sacrifice", "forgotten", "farewell"),
    "wonder": ("مذهل", "عجائب", "هندسة", "طبيعة", "محيط", "بركان", "wonder", "amazing", "architecture", "nature", "ocean", "discovery"),
    "nocturne": ("قهوة", "لاتيه", "مقهى", "هدوء", "latte", "coffee", "espresso", "cafe", "calm", "barista"),
}


def detect_mood(text: str, default: str = "athar_signature") -> str:
    """Choose the best emotional mood from story title/script text."""
    low = (text or "").lower()
    best_mood = default
    best_hits = 0
    for mood, words in MOOD_KEYWORDS.items():
        hits = sum(1 for w in words if w in low)
        if hits > best_hits:
            best_hits = hits
            best_mood = mood
    return best_mood


def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n > 0:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _make_track(events: list) -> bytes:
    events.sort(key=lambda x: x[0])
    body = bytearray()
    last_tick = 0
    for tick, data in events:
        delta = max(0, int(tick) - last_tick)
        body += _vlq(delta) + data
        last_tick = int(tick)
    body += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def write_cinematic_midi(out_mid: Path, mood: str = "athar_signature", duration: float = 60.0) -> None:
    cfg = MOODS.get(mood, MOODS["athar_signature"])
    bpm = cfg["bpm"]
    tpq = 480
    sec_per_beat = 60.0 / bpm
    beats_total = int(duration / sec_per_beat) + 8
    bar_beats = 4
    chords = cfg["chords"]
    harp_hook = cfg.get("harp_hook")
    use_pulse = bool(cfg.get("pulse"))

    # Track 0: Grand Piano (ch 0, prog 0)
    t_piano = [
        (0, b"\xff\x51\x03" + int(60_000_000 / bpm).to_bytes(3, "big")),
        (0, bytes([0xC0, 0])),
        (0, bytes([0xB0, 7, 102])),
        (0, bytes([0xB0, 91, 94])),
        (0, bytes([0xB0, 93, 24])),
    ]
    # Track 1: Warm Cello (ch 1, prog 42)
    t_cello = [
        (0, bytes([0xC1, 42])),
        (0, bytes([0xB1, 7, 84])),
        (0, bytes([0xB1, 91, 98])),
    ]
    # Track 2: String Ensemble Pad (ch 2, prog 48)
    t_strings = [
        (0, bytes([0xC2, 48])),
        (0, bytes([0xB2, 7, 70])),
        (0, bytes([0xB2, 91, 110])),
    ]
    # Track 3: Distant Orchestral Harp shimmer (ch 3, prog 46)
    t_harp = [
        (0, bytes([0xC3, 46])),
        (0, bytes([0xB3, 7, 60])),
        (0, bytes([0xB3, 91, 116])),
    ]

    bar = 0
    beat = 0
    while beat < beats_total:
        bass, pad, mel = chords[bar % len(chords)]
        bar_start = beat * tpq
        bar_len = bar_beats * tpq

        # Dynamic emotional arc over 8-bar phrases
        phrase_pos = (bar % 8) / 7.0
        swell = 0.72 + 0.28 * abs(2.0 * phrase_pos - 1.0)
        if bar % 8 in (3, 4, 5):
            swell = min(1.0, swell + 0.14)

        # Sustain pedal for smooth legato warmth
        t_piano.append((bar_start + 15, bytes([0xB0, 64, 127])))
        t_piano.append((bar_start + bar_len - 30, bytes([0xB0, 64, 0])))

        # Broken emotional arpeggio or quiet tension pulse
        if use_pulse:
            pulse_step = tpq // 2
            for i in range(8):
                pt = bar_start + i * pulse_step + RNG.randint(-6, 8)
                p_note = pad[0] if i % 2 == 0 else pad[2]
                p_vel = int(max(34, min(72, (46 if i % 2 == 0 else 38) * swell)))
                t_piano.append((pt, bytes([0x90, p_note, p_vel])))
                t_piano.append((pt + int(pulse_step * 0.75), bytes([0x80, p_note, 0])))
        else:
            arp_notes = [pad[0], pad[1], pad[2], pad[3], pad[2], pad[1]]
            step = bar_len // len(arp_notes)
            for i, note in enumerate(arp_notes):
                jitter = RNG.randint(-14, 18)
                start = max(bar_start, bar_start + i * step + jitter)
                vel = int(max(36, min(88, (48 + i * 4) * swell + RNG.randint(-5, 5))))
                t_piano.append((start, bytes([0x90, note, vel])))
                t_piano.append((start + int(step * 1.45), bytes([0x80, note, 0])))

        # Sparse lyrical melody leaving space for narration
        mel_slots = [0, 1.5, 2.75] if bar % 2 == 0 else [0.5, 2.0]
        for s_idx, slot in enumerate(mel_slots):
            m_note = mel[s_idx % len(mel)] if bar % 4 == 0 else RNG.choice(mel)
            start = bar_start + int(slot * tpq) + RNG.randint(-10, 16)
            dur = int((1.2 if s_idx == len(mel_slots) - 1 else 0.9) * tpq)
            vel = int(max(50, min(104, 74 * swell + RNG.randint(-6, 8))))
            t_piano.append((start, bytes([0x90, m_note, vel])))
            t_piano.append((start + dur, bytes([0x80, m_note, 0])))

        # Cello deep anchor note
        c_vel = int(max(44, min(88, 66 * swell)))
        t_cello.append((bar_start, bytes([0x91, bass, c_vel])))
        t_cello.append((bar_start + bar_len - 40, bytes([0x81, bass, 0])))

        # Signature harp echo on hook & every 4th bar
        if harp_hook and bar % 4 == 0:
            for h_i, h_note in enumerate(harp_hook):
                ht = bar_start + int(h_i * 0.5 * tpq)
                hv = max(34, min(68, 62 - h_i * 4))
                t_harp.append((ht, bytes([0x93, h_note, hv])))
                t_harp.append((ht + int(0.85 * tpq), bytes([0x83, h_note, 0])))

        # Warm string swells from bar 1 onward
        if bar >= 1:
            for s_note in pad[:3]:
                s_vel = int(max(32, min(74, 50 * swell)))
                t_strings.append((bar_start + 40, bytes([0x92, s_note, s_vel])))
                t_strings.append((bar_start + bar_len - 60, bytes([0x82, s_note, 0])))
            for step_i, expr in enumerate((56, 76, 94, 110, 96, 74, 56)):
                et = bar_start + int(step_i * (bar_len / 7))
                t_strings.append((et, bytes([0xB2, 11, int(expr * swell)])))

        bar += 1
        beat += bar_beats

    header = b"MThd" + struct.pack(">IHHH", 6, 1, 4, tpq)
    out_mid.write_bytes(
        header
        + _make_track(t_piano)
        + _make_track(t_cello)
        + _make_track(t_strings)
        + _make_track(t_harp)
    )


def find_studio_track(mood: str) -> Path | None:
    exts = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
    for folder in (MUSIC_ROOT / mood, MUSIC_ROOT / "athar_signature", MUSIC_ROOT):
        if not folder.exists():
            continue
        files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts]
        if files:
            return RNG.choice(files)
    return None


def find_soundfont() -> str | None:
    for sf in SOUNDFONT_CANDIDATES:
        if Path(sf).exists():
            return sf
    return None


def master_audio(in_audio: Path, out_wav: Path, duration: float, fade_in: float = 2.0, fade_out: float = 3.5) -> None:
    fo_start = max(0.0, duration - fade_out)
    af = (
        "equalizer=f=180:width_type=o:width=1.2:g=2.5,"
        "equalizer=f=2200:width_type=o:width=1.5:g=-3.0,"
        "highshelf=f=8500:g=1.5,"
        "stereotools=mlev=0.95:slev=1.18,"
        "loudnorm=I=-18:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d={fade_in:.2f},"
        f"afade=t=out:st={fo_start:.2f}:d={fade_out:.2f}"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(in_audio),
            "-t", f"{duration:.2f}",
            "-af", af,
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def generate_cinematic_music(out_wav: Path, mood: str = "athar_signature", duration: float = 60.0) -> str:
    """Select studio track if present, otherwise render 4-track FluidSynth orchestral score."""
    out_wav = Path(out_wav)
    studio = find_studio_track(mood)
    if studio:
        master_audio(studio, out_wav, duration=duration)
        print(f"[music] Using real studio track: {studio.name} (mood={mood})")
        return f"studio:{studio.name}"

    sf = find_soundfont()
    fs_bin = shutil.which("fluidsynth")
    if sf and fs_bin:
        mid = WORK / f"{mood}.mid"
        raw_wav = WORK / f"{mood}_raw.wav"
        write_cinematic_midi(mid, mood=mood, duration=duration + 4.0)
        subprocess.run(
            [
                fs_bin, "-ni",
                "-r", "44100",
                "-g", "0.85",
                "-R", "1", "-C", "1",
                "-F", str(raw_wav),
                sf, str(mid),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        master_audio(raw_wav, out_wav, duration=duration)
        print(f"[music] Rendered FluidSynth 4-track score (mood={mood}, sf={Path(sf).name})")
        return f"fluidsynth:{mood}"

    raise RuntimeError(
        "No studio music found in assets/music/ and fluidsynth/FluidR3_GM.sf2 is not installed."
    )


if __name__ == "__main__":
    import sys
    m = sys.argv[1] if len(sys.argv) > 1 else "athar_signature"
    d = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    o = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/test_cinematic.wav")
    src = generate_cinematic_music(o, mood=m, duration=d)
    print(f"[OK] Generated {o} via {src}")
