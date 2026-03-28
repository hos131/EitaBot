# process_queue, cleanup
import os
import uuid
import asyncio
import discord
import edge_tts
from config import bot
from state import tts_queues, is_processing, stay_mode, active_text_channels, active_voice_channels, current_voice  
from collections import deque

DEFAULT_VOICE = "ko-KR-SunHiNeural"  # 기본 목소리

async def process_queue(guild_id, vc):
    if is_processing.get(guild_id, False):
        return

    is_processing[guild_id] = True

    while tts_queues.get(guild_id):
        filename = None
        try:
            text = tts_queues[guild_id].popleft()
            filename = f"tts_{uuid.uuid4().hex}.mp3"

            # 서버별 목소리 적용
            voice = current_voice.get(guild_id, DEFAULT_VOICE)

            try:
                communicate = edge_tts.Communicate(text, voice)
                await communicate.save(filename)
            except Exception as e:
                print(f"TTS 생성 오류: {e}")
                continue

            play_done = asyncio.Event()

            def after_play(error, done=play_done):
                if error:
                    print(f"재생 오류: {error}")
                bot.loop.call_soon_threadsafe(done.set)

            try:
                vc.play(discord.FFmpegPCMAudio(filename), after=after_play)
            except discord.ClientException:
                print("FFmpeg 실행 실패.")
                continue

            try:
                await asyncio.wait_for(play_done.wait(), timeout=60)
            except asyncio.TimeoutError:
                vc.stop()

        finally:
            if filename and os.path.exists(filename):
                os.remove(filename)

    is_processing[guild_id] = False

    if not stay_mode.get(guild_id, False):
        if vc.is_connected():
            await vc.disconnect()

async def cleanup(guild_id, vc):
    tts_queues[guild_id] = deque()
    is_processing[guild_id] = False
    stay_mode[guild_id] = False
    active_text_channels.pop(guild_id, None)
    active_voice_channels.pop(guild_id, None)
    if vc and vc.is_connected():
        await vc.disconnect()