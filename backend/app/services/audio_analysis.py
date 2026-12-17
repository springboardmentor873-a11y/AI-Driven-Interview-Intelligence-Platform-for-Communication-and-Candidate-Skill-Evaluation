
import re
import shutil
import subprocess
from pathlib import Path
from wave import open as open_wav


# FFmpeg executable: PATH first, then local installation fallback.
FFMPEG_PATH = (
    shutil.which("ffmpeg")
    or r"C:\Users\any\OneDrive\Documents\Downloads\ffmpeg-9.1-essentials_build\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
)


def analyze_interview_audio(
    audio_path: str,
    transcript: str | None = None,
    silence_threshold_db: int = -35,
    minimum_silence_seconds: float = 0.3,
    hesitation_pause_seconds: float = 0.5,
):
    """
    Analyze observable speech and silence patterns in an interview WAV file.

    Silence is treated as a delivery indicator, not proof of psychological
    hesitation or confidence.
    """

    path = Path(audio_path)

    if not path.exists():
        return {
            "status": "error",
            "message": "Audio file not found.",
        }

    if not FFMPEG_PATH or not Path(FFMPEG_PATH).exists():
        return {
            "status": "error",
            "message": "FFmpeg executable not found. Check FFMPEG_PATH.",
        }

    try:
        # Read exact WAV duration.
        with open_wav(str(path), "rb") as wav_file:
            sample_rate = wav_file.getframerate()
            total_frames = wav_file.getnframes()
            channels = wav_file.getnchannels()

        if sample_rate <= 0:
            raise ValueError("Invalid WAV sample rate.")

        duration = total_frames / sample_rate

        # Detect silence intervals using FFmpeg.
        command = [
            FFMPEG_PATH,
            "-hide_banner",
            "-i", str(path),
            "-af",
            f"silencedetect=noise={silence_threshold_db}dB:"
            f"d={minimum_silence_seconds}",
            "-f", "null",
            "-"
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

        if result.returncode != 0:
            return {
                "status": "error",
                "message": "FFmpeg audio analysis failed.",
                "details": result.stderr[-1500:],
            }

        output = result.stderr

        starts = re.findall(
            r"silence_start:\s*([0-9.]+)", output
        )
        ends = re.findall(
            r"silence_end:\s*([0-9.]+)", output
        )

        intervals = []
        end_index = 0

        for start_value in starts:
            start = float(start_value)

            # Match the next silence_end after this silence_start.
            while (
                end_index < len(ends)
                and float(ends[end_index]) < start
            ):
                end_index += 1

            if end_index < len(ends):
                end = float(ends[end_index])
                end_index += 1
            else:
                # Silence continuing until the end of the recording.
                end = duration

            start = max(0.0, min(start, duration))
            end = max(start, min(end, duration))

            if end > start:
                intervals.append({
                    "start_seconds": round(start, 2),
                    "end_seconds": round(end, 2),
                    "duration_seconds": round(end - start, 2),
                })

        total_silence = sum(
            item["duration_seconds"] for item in intervals
        )

        # Exclude silence at the beginning and end when counting
        # internal pauses between speech segments.
        internal_pauses = [
            item for item in intervals
            if item["start_seconds"] > 0.1
            and item["end_seconds"] < duration - 0.1
        ]

        long_pauses = [
            item for item in internal_pauses
            if item["duration_seconds"] >= hesitation_pause_seconds
        ]

        speech_duration = max(0.0, duration - total_silence)

        silence_percentage = (
            total_silence / duration * 100 if duration else 0
        )

        average_pause = (
            sum(p["duration_seconds"] for p in internal_pauses)
            / len(internal_pauses)
            if internal_pauses else 0
        )

        # WPM is calculated only when a transcript is supplied.
        word_count = None
        speaking_rate_wpm = None

        if transcript is not None:
            words = re.findall(r"\b[\w']+\b", transcript)
            word_count = len(words)

            if speech_duration > 0:
                speaking_rate_wpm = round(
                    word_count / speech_duration * 60, 2
                )

        return {
            "status": "success",
            "audio_duration_seconds": round(duration, 2),
            "sample_rate": sample_rate,
            "channels": channels,
            "speech_duration_seconds": round(speech_duration, 2),
            "total_silence_seconds": round(total_silence, 2),
            "silence_percentage": round(silence_percentage, 2),
            "total_internal_pauses": len(internal_pauses),
            "long_pause_count": len(long_pauses),
            "average_internal_pause_seconds": round(average_pause, 2),
            "internal_pause_details": internal_pauses,
            "long_pause_details": long_pauses,
            "transcript_word_count": word_count,
            "speaking_rate_wpm": speaking_rate_wpm,
            "limitations": [
                "Silence detection identifies low-volume intervals, not necessarily hesitation.",
                "Background noise and microphone quality can affect silence detection.",
                "Speaking rate requires a transcript and is an approximate measurement.",
                "Pauses alone cannot establish psychological confidence."
            ]
        }

    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc),
        }
