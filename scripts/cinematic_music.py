#!/usr/bin/env python3
"""
Cinematic Mood Music Engine for Athar & BarMX (100% copyright-free).
Priority 1: Real studio royalty-free tracks placed in assets/music/<mood>/
Priority 2: Expressive multi-track MIDI (Grand Piano + Cello + Strings) rendered
            via FluidSynth (FluidR3_GM.sf2) with concert-hall reverb & FFmpeg mastering.
"""
import os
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

# Mood chord progressions (MIDI note numbers: bass root, pad triad/7th, melody pool)
MOODS = {
    "athar_signature": {  # Exclusive Athar Sonic Identity (D-minor/Dorian wonder + haunting motif)
        "bpm": 64,
        "chords": [
            (38, [50, 53, 57, 62], [74, 69, 70, 76, 74]),  # Dm (iconic rising/falling motif)
            (34, [46, 50, 53, 57], [69, 70, 74, 72, 69]),  # Bbmaj7 (warm mystery)
            (36, [48, 52, 55, 62], [72, 74, 76, 74, 72]),  # Cadd9 (discovery lift)
            (33, [45, 50, 52, 57], [69, 72, 74, 70, 69]),  # A7sus4 -> resolve
        ],
    },
    "nocturne": {  # Intimate Chopin-inspired D-minor (BarMX Latte Art / quiet reflection)
        "bpm": 66,
        "chords": [
            (38, [50, 53, 57, 62], [65, 69, 72, 74, 72, 69]),  # Dm
            (34, [46, 50, 53, 58], [62, 65, 69, 74, 70, 69]),  # Bbmaj7
            (31, [43, 46, 50, 55], [62, 67, 69, 70, 67, 65]),  # Gm7
            (33, [45, 49, 52, 55], [64, 67, 69, 73, 72, 69]),  # A7
        ],
    },
    "wonder": {  # Sweeping F-major / Lydian lift (Athar: astronomy, discovery, awe)
        "bpm": 72,
        "chords": [
            (41, [53, 57, 60, 64], [69, 72, 76, 77, 76, 72]),  # Fmaj7
            (43, [55, 59, 62, 66], [71, 74, 78, 79, 74, 71]),  # Gmaj7
            (38, [50, 53, 57, 60], [65, 69, 72, 74, 72, 69]),  # Dm7
            (36, [48, 52, 55, 59], [67, 72, 74, 76, 72, 67]),  # Cmaj7
        ],
    },
    "mystery": {  # Cinematic C-minor suspense (Athar: unsolved mysteries, deep sea)
        "bpm": 62,
        "chords": [
            (36, [48, 51, 55, 58], [63, 67, 70, 68, 67, 63]),  # Cm7
            (32, [44, 48, 51, 55], [63, 67, 68, 72, 68, 67]),  # Abmaj7
            (34, [46, 50, 53, 58], [62, 65, 69, 70, 65, 62]),  # Bb
            (31, [43, 47, 50, 55], [62, 65, 67, 71, 68, 67]),  # G
        ],
    },
    "melancholy": {  # Emotional A-minor (Athar: touching human stories, memory)
        "bpm": 60,
        "chords": [
            (33, [45, 48, 52, 55], [64, 69, 72, 71, 69, 64]),  # Am7
            (41, [53, 57, 60, 64], [64, 69, 72, 76, 72, 69]),  # Fmaj7
            (36, [48, 52, 55, 60], [67, 72, 74, 72, 67, 64]),  # C
            (40, [52, 55, 59, 62], [64, 67, 71, 74, 71, 67]),  # Em7
        ],
    },
}


def _vlq(n: int) -> bytes:
    """Encode integer as MIDI variable-length quantity."""
    out = [n & 0x7F]
    n >>= 7
    while n > 0:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _make_track(events: list) -> bytes:
    """Build a MIDI MTrk chunk from sorted (tick, bytes) tuples."""
    events.sort(key=lambda x: x[0])
    body = bytearray()
    last_tick = 0
    for tick, data in events:
        delta = max(0, int(tick) - last_tick)
        body += _vlq(delta) + data
        last_tick = int(tick)
    body += b"\x00\xff\x2f\x00"  # End of track
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def write_cinematic_midi(out_mid: Path, mood: str = "melancholy", duration: float = 60.0) -> None:
    cfg = MOODS.get(mood, MOODS["melancholy"])
    bpm = cfg["bpm"]
    tpq = 480
    sec_per_beat = 60.0 / bpm
    beats_total = int(duration / sec_per_beat) + 8
    bar_beats = 4
    chords = cfg["chords"]

    # Track 0: Tempo + Grand Piano (ch 0, prog 0)
    t_piano = [
        (0, b"\xff\x51\x03" + int(60_000_000 / bpm).to_bytes(3, "big")),
        (0, bytes([0xC0, 0])),       # Acoustic Grand Piano
        (0, bytes([0xB0, 7, 102])),  # Volume
        (0, bytes([0xB0, 91, 92])),  # Reverb send
        (0, bytes([0xB0, 93, 24])),  # Soft chorus
    ]
    # Track 1: Warm Cello (ch 1, prog 42)
    t_cello = [
        (0, bytes([0xC1, 42])),      # Cello
        (0, bytes([0xB1, 7, 82])),
        (0, bytes([0xB1, 91, 96])),
    ]
    # Track 3: Distant Harp shimmer (signature sparkle for discovery moments)
    t_harp = [
        (0, bytes([0xC3, 46])),      # Orchestral Harp
        (0, bytes([0xB3, 7, 58])),
        (0, bytes([0xB3, 91, 115])),
    ]
    # Track 2: String Ensemble Pad (ch 2, prog 48)
    t_strings = [
        (0, bytes([0xC2, 48])),      # String Ensemble 1
        (0, bytes([0xB2, 7, 68])),
        (0, bytes([0xB2, 91, 108])),
    ]

    bar = 0
    beat = 0
    while beat < beats_total:
        bass, pad, mel = chords[bar % len(chords)]
        bar_start = beat * tpq
        bar_len = bar_beats * tpq

        # Dynamic arc: gentle intro -> emotional swell -> breathing room
        phrase_pos = (bar % 8) / 7.0
        swell = 0.72 + 0.28 * abs(2.0 * phrase_pos - 1.0)
        if bar % 8 in (3, 4, 5):
            swell = min(1.0, swell + 0.12)

        # Sustain pedal down slightly after bar start, lift before next bar
        t_piano.append((bar_start + 15, bytes([0xB0, 64, 127])))
        t_piano.append((bar_start + bar_len - 30, bytes([0xB0, 64, 0])))

        # Broken emotional piano arpeggio (humanized velocity & micro-timing)
        arp_notes = [pad[0], pad[1], pad[2], pad[3], pad[2], pad[1]]
        step = bar_len // len(arp_notes)
        for i, note in enumerate(arp_notes):
            jitter = RNG.randint(-14, 18)
            start = max(bar_start, bar_start + i * step + jitter)
            vel = int(max(36, min(88, (48 + i * 4) * swell + RNG.randint(-5, 5))))
            t_piano.append((start, bytes([0x90, note, vel])))
            t_piano.append((start + int(step * 1.45), bytes([0x80, note, 0])))

        # Lyrical upper melody (sparse, breathing — NOT busy plinking)
        mel_slots = [0, 1.5, 2.75] if bar % 2 == 0 else [0.5, 2.0]
        for s_idx, slot in enumerate(mel_slots):
            m_note = RNG.choice(mel)
            start = bar_start + int(slot * tpq) + RNG.randint(-10, 16)
            dur = int((1.15 if s_idx == len(mel_slots) - 1 else 0.9) * tpq)
            vel = int(max(52, min(104, 74 * swell + RNG.randint(-6, 8))))
            t_piano.append((start, bytes([0x90, m_note, vel])))
            t_piano.append((start + dur, bytes([0x80, m_note, 0])))

        # Cello long sustained anchor note (enters from bar 1)
        if bar >= 0:
            c_vel = int(max(44, min(86, 66 * swell)))
            t_cello.append((bar_start, bytes([0x91, bass, c_vel])))
            t_cello.append((bar_start + bar_len - 40, bytes([0x81, bass, 0])))

        # Signature harp echo on the opening hook bar and every 4th bar
        if mood == "athar_signature" and bar % 4 == 0:
            for h_i, h_note in enumerate((74, 69, 70, 76, 74)):
                ht = bar_start + int(h_i * 0.5 * tpq)
                t_harp.append((ht, bytes([0x93, h_note, 62 - h_i * 4])))
                t_harp.append((ht + int(0.85 * tpq), bytes([0x83, h_note, 0])))

        # Strings swell gently on odd/climactic bars for film-score emotion
        if bar >= 1:
            for s_note in pad[:3]:
                s_vel = int(max(32, min(72, 48 * swell)))
                t_strings.append((bar_start + 40, bytes([0x92, s_note, s_vel])))
                t_strings.append((bar_start + bar_len - 60, bytes([0x82, s_note, 0])))
            # Expression curve (CC 11) swelling mid-bar
            for step_i, expr in enumerate((58, 76, 94, 108, 96, 74, 58)):
                et = bar_start + int(step_i * (bar_len / 7))
                t_strings.append((et, bytes([0xB2, 11, int(expr * swell)])))

        bar += 1
        beat += bar_beats

    header = b"MThd" + struct.pack(">IHHH", 6, 1, 4, tpq)
    out_mid.write_bytes(
        header + _make_track(t_piano) + _make_track(t_cello) + _make_track(t_strings) + _make_track(t_harp)
    )


def find_studio_track(mood: str) -> Path | None:
    """Return a real royalty-free track if the user placed files in assets/music/."""
    exts = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
    for folder in (MUSIC_ROOT / mood, MUSIC_ROOT):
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
    """Apply warm cinematic EQ (voice-friendly dip at 2.2kHz), subtle stereo width & smooth fades."""
    fo_start = max(0.0, duration - fade_out)
    af = (
        f"equalizer=f=180:width_type=o:width=1.2:g=2.5,"
        f"equalizer=f=2200:width_type=o:width=1.5:g=-3.0,"
        f"highshelf=f=8500:g=1.5,"
        f"stereotools=mlev=0.95:slev=1.18,"
        f"loudnorm=I=-18:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d={fade_in:.2f},"
        f"afade=t=out:st={fo_start:.2f}:d={fade_out:.2f}"
    )
    cmd = [
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(in_audio),
        "-t", f"{duration:.2f}",
        "-af", af,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def generate_cinematic_music(out_wav: Path, mood: str = "melancholy", duration: float = 60.0) -> str:
    """
    Generate or select mastered cinematic background music.
    Returns source label ('studio:<name>' or 'fluidsynth:<mood>').
    """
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
        print(f"[music] Rendered FluidSynth piano+cello+strings (mood={mood}, sf={Path(sf).name})")
        return f"fluidsynth:{mood}"

    raise RuntimeError(
        "No studio music found in assets/music/ and fluidsynth/FluidR3_GM.sf2 is not installed."
    )


if __name__ == "__main__":
    import sys
    m = sys.argv[1] if len(sys.argv) > 1 else "melancholy"
    d = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    o = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/test_cinematic.wav")
    src = generate_cinematic_music(o, mood=m, duration=d)
    print(f"[OK] Generated {o} via {src}")
