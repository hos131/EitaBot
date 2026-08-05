"""EitaBot TTS/audio player.

RVC/Applio is intentionally not used.
This module only generates Edge TTS audio and plays it through FFmpeg.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import tempfile
import uuid
from collections import deque
from pathlib import Path

import discord
import edge_tts
import imageio_ffmpeg

from config import bot
from state import (
    tts_queues,
    is_processing,
    stay_mode,
    active_text_channels,
    active_voice_channels,
    current_voice,
)

logger = logging.getLogger("eitabot.player")

DEFAULT_VOICE = "ko-KR-SunHiNeural"

TEMP_DIR = Path(tempfile.gettempdir()) / "eitabot"
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def find_ffmpeg() -> str:
    """Find a usable FFmpeg executable."""

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        bundled_ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled_ffmpeg:
            return bundled_ffmpeg
    except Exception:
        logger.exception("FFmpeg를 찾지 못했습니다.")

    return "ffmpeg"


FFMPEG_EXECUTABLE = find_ffmpeg()

logger.info("FFmpeg: %s", FFMPEG_EXECUTABLE)


async def create_tts(
    text: str,
    voice: str,
    output_path: Path,
) -> None:
    """Generate an MP3 file using Microsoft Edge TTS."""

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
    )
    await communicate.save(str(output_path))


async def process_queue(
    guild_id: int,
    vc: discord.VoiceClient,
) -> None:
    """Generate and play queued TTS messages sequentially."""

    if is_processing.get(guild_id, False):
        return

    is_processing[guild_id] = True

    try:
        while tts_queues.get(guild_id):

            text = tts_queues[guild_id].popleft()

            tts_filename = (
                TEMP_DIR
                / f"tts_{uuid.uuid4().hex}.mp3"
            )

            try:
                voice = current_voice.get(
                    guild_id,
                    DEFAULT_VOICE,
                )

                await create_tts(
                    text,
                    voice,
                    tts_filename,
                )

                if not tts_filename.is_file():
                    logger.error(
                        "TTS 파일이 생성되지 않았습니다: %s",
                        tts_filename,
                    )
                    continue

                if not vc.is_connected():
                    logger.warning(
                        "음성 채널 연결이 끊어졌습니다."
                    )
                    break

                play_done = asyncio.Event()
                loop = asyncio.get_running_loop()

                def after_play(error):
                    if error:
                        logger.error(
                            "음성 재생 오류: %s",
                            error,
                        )

                    loop.call_soon_threadsafe(
                        play_done.set
                    )

                try:
                    source = discord.FFmpegPCMAudio(
                        str(tts_filename),
                        executable=FFMPEG_EXECUTABLE,
                        options="-vn",
                    )

                    vc.play(
                        source,
                        after=after_play,
                    )

                except Exception:
                    logger.exception(
                        "FFmpeg 재생 시작 실패"
                    )
                    continue

                try:
                    await asyncio.wait_for(
                        play_done.wait(),
                        timeout=90,
                    )
                except asyncio.TimeoutError:
                    logger.warning(
                        "음성 재생 시간이 초과되어 중지합니다."
                    )
                    if vc.is_playing():
                        vc.stop()

            except Exception:
                logger.exception(
                    "TTS 처리 중 오류가 발생했습니다."
                )

            finally:
                try:
                    tts_filename.unlink(
                        missing_ok=True
                    )
                except OSError:
                    logger.warning(
                        "임시 파일 삭제 실패: %s",
                        tts_filename,
                    )

    finally:
        is_processing[guild_id] = False

        if not stay_mode.get(guild_id, False):
            if vc and vc.is_connected():
                try:
                    await vc.disconnect()
                except Exception:
                    logger.exception(
                        "음성 채널 연결 종료 실패"
                    )


async def cleanup(
    guild_id: int,
    vc: discord.VoiceClient | None,
) -> None:
    """Clear guild state and disconnect from voice."""

    tts_queues[guild_id] = deque()
    is_processing[guild_id] = False
    stay_mode[guild_id] = False

    active_text_channels.pop(
        guild_id,
        None,
    )
    active_voice_channels.pop(
        guild_id,
        None,
    )

    if vc and vc.is_connected():
        try:
            await vc.disconnect()
        except Exception:
            logger.exception(
                "음성 채널 연결 종료 실패"
            )
