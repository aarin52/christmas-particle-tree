import math
import random
import struct
import wave
from pathlib import Path


SAMPLE_RATE = 44_100
DURATION = 24.0
SAMPLES = int(SAMPLE_RATE * DURATION)
TAU = math.tau


def hz(midi_note: float) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69.0) / 12.0))


def smooth_step(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def add_chime(left: list[float], right: list[float], start: float, midi_note: float, volume: float, pan: float) -> None:
    start_index = int(start * SAMPLE_RATE)
    length = min(int(2.15 * SAMPLE_RATE), SAMPLES - start_index)
    if length <= 0:
        return
    frequency = hz(midi_note)
    left_gain = volume * math.sqrt((1.0 - pan) * 0.5)
    right_gain = volume * math.sqrt((1.0 + pan) * 0.5)
    for offset in range(length):
        t = offset / SAMPLE_RATE
        attack = min(1.0, t / 0.012)
        decay = math.exp(-2.85 * t)
        shimmer = (
            math.sin(TAU * frequency * t)
            + 0.36 * math.sin(TAU * frequency * 2.006 * t + 0.3)
            + 0.12 * math.sin(TAU * frequency * 3.014 * t + 1.1)
        )
        value = shimmer * attack * decay
        index = start_index + offset
        left[index] += value * left_gain
        right[index] += value * right_gain


def build_audio() -> tuple[list[float], list[float]]:
    random.seed(20261225)
    left = [0.0] * SAMPLES
    right = [0.0] * SAMPLES

    chords = [
        [60, 64, 67, 71],  # Cmaj7
        [57, 60, 64, 67],  # Am7
        [53, 57, 60, 64],  # Fmaj7
        [55, 59, 62, 64],  # G6
        [60, 64, 67, 71],  # Cmaj7
    ]
    segment = DURATION / len(chords)

    filtered_noise = 0.0
    random_source = random.Random(31)
    for index in range(SAMPLES):
        t = index / SAMPLE_RATE
        segment_index = min(len(chords) - 1, int(t / segment))
        segment_time = t - segment_index * segment
        envelope = min(
            smooth_step(segment_time / 1.1),
            smooth_step((segment - segment_time) / 1.2),
        )
        tremolo = 0.86 + 0.14 * math.sin(TAU * 0.105 * t)
        pad = 0.0
        for voice_index, note in enumerate(chords[segment_index]):
            frequency = hz(note)
            detune = 1.0 + (voice_index - 1.5) * 0.0007
            pad += math.sin(TAU * frequency * detune * t + voice_index * 0.8)
            pad += 0.22 * math.sin(TAU * frequency * 0.5 * t + voice_index * 1.4)
        pad *= 0.027 * envelope * tremolo

        drone = 0.009 * math.sin(TAU * hz(36) * t) * (0.8 + 0.2 * math.sin(TAU * 0.06 * t))
        filtered_noise = filtered_noise * 0.997 + random_source.uniform(-1.0, 1.0) * 0.003
        air = filtered_noise * 0.012 * envelope

        shimmer = 0.006 * math.sin(TAU * hz(84) * t + 2.4) * (0.45 + 0.55 * math.sin(TAU * 0.08 * t) ** 2)
        left[index] = pad * 0.94 + drone + air * 1.08 + shimmer
        right[index] = pad * 1.06 + drone + air * 0.92 - shimmer

    melody = [
        (1.0, 76), (1.75, 79), (2.5, 83), (3.25, 81),
        (4.0, 79), (4.75, 76), (5.5, 72),
        (7.0, 81), (7.75, 84), (8.5, 81), (9.25, 79),
        (10.0, 76), (10.75, 72),
        (12.5, 84), (13.25, 81), (14.0, 79), (14.75, 76),
        (16.0, 74), (16.75, 79), (17.5, 83), (18.25, 86),
        (19.0, 84), (19.75, 79), (20.5, 76),
    ]
    for index, (start, note) in enumerate(melody):
        pan = -0.42 + (index % 5) * 0.21
        add_chime(left, right, start, note, 0.118, pan)

    for start, note in [(0.0, 60), (6.0, 57), (12.0, 53), (18.0, 55)]:
        add_chime(left, right, start, note - 12, 0.085, -0.08)
        add_chime(left, right, start + 0.08, note, 0.065, 0.16)

    for index in range(SAMPLES):
        fade_in = min(1.0, index / (SAMPLE_RATE * 1.2))
        fade_out = min(1.0, (SAMPLES - index) / (SAMPLE_RATE * 2.2))
        gain = fade_in * fade_out
        left[index] = max(-1.0, min(1.0, left[index] * gain))
        right[index] = max(-1.0, min(1.0, right[index] * gain))

    return left, right


def write_wav(path: Path, left: list[float], right: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for left_sample, right_sample in zip(left, right):
        frames.extend(struct.pack("<hh", int(left_sample * 32767), int(right_sample * 32767)))
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(frames)


if __name__ == "__main__":
    destination = Path(__file__).resolve().parent.parent / ".render-frames" / "music.wav"
    left_channel, right_channel = build_audio()
    write_wav(destination, left_channel, right_channel)
    print(destination)
