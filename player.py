import os
import sys
import uuid
import asyncio
import discord
import edge_tts
from config import bot
from state import tts_queues, is_processing, stay_mode, active_text_channels, active_voice_channels, current_voice, current_rvc_model
from collections import deque

APPLIO_PATH = "C:/Applio"
os.chdir(APPLIO_PATH)
sys.path.insert(0, APPLIO_PATH)
from core import run_infer_script

RVC_MODEL_MAP = {
    "DIO": {
        "pth": "C:/Applio/logs/Dio_Brando_v2/Dio_Brando_e160_s8160.pth",
        "index": "C:/Applio/logs/Dio_Brando_v2/added_IVF1091_Flat_nprobe_1_Dio_Brando_v2.index",
    },
    "REZE": {
        "pth": "C:/Applio/logs/RezeCSM/RezeCSM40k_550e_12100s.pth",
        "index": "C:/Applio/logs/RezeCSM/RezeCSM40k.index",
    },
    "RAMATTRA": {
        "pth": "C:/Applio/logs/Ramattra/Ramattra.pth",
        "index": "C:/Applio/logs/Ramattra/added_IVF1453_Flat_nprobe_1_Ramattra_v2.index",
    },
}
DEFAULT_VOICE = "ko-KR-SunHiNeural"

async def run_rvc(input_path: str, output_path: str, pth: str, index: str):
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, lambda: run_infer_script(
        pitch=0,
        index_rate=0.75,
        volume_envelope=1.0,
        protect=0.33,
        f0_method="rmvpe",
        input_path=input_path,
        output_path=output_path,
        pth_path=pth,
        index_path=index,
        split_audio=False,
        f0_autotune=False,
        f0_autotune_strength=1.0,
        proposed_pitch=False,
        proposed_pitch_threshold=155.0,
        clean_audio=True,
        clean_strength=0.7,
        export_format="MP3",
        embedder_model="contentvec",
    ))

async def process_queue(guild_id, vc):
    if is_processing.get(guild_id, False):
        return

    is_processing[guild_id] = True

    while tts_queues.get(guild_id):
        tts_filename = None
        rvc_filename = None
        try:
            text = tts_queues[guild_id].popleft()
            tts_filename = f"tts_{uuid.uuid4().hex}.mp3"
            rvc_filename = f"rvc_{uuid.uuid4().hex}.mp3"

            # edge-tts 생성
            voice = current_voice.get(guild_id, DEFAULT_VOICE)
            try:
                communicate = edge_tts.Communicate(text, voice)
                await communicate.save(tts_filename)
            except Exception as e:
                print(f"TTS 생성 오류: {e}")
                continue

            # [수정] RVC 모델이 설정된 경우만 변환, 아니면 edge-tts 그대로 재생
            model_key = current_rvc_model.get(guild_id)
            if model_key and model_key in RVC_MODEL_MAP:
                model = RVC_MODEL_MAP[model_key]
                try:
                    await run_rvc(tts_filename, rvc_filename, model["pth"], model["index"])
                    play_file = rvc_filename
                except Exception as e:
                    print(f"RVC 변환 오류: {e}")
                    play_file = tts_filename  # RVC 실패 시 edge-tts로 fallback
            else:
                play_file = tts_filename  # RVC 미설정 시 edge-tts 그대로 사용

            play_done = asyncio.Event()

            def after_play(error, done=play_done):
                if error:
                    print(f"재생 오류: {error}")
                bot.loop.call_soon_threadsafe(done.set)

            try:
                vc.play(discord.FFmpegPCMAudio(play_file), after=after_play)
            except discord.ClientException:
                print("FFmpeg 실행 실패.")
                continue

            try:
                await asyncio.wait_for(play_done.wait(), timeout=60)
            except asyncio.TimeoutError:
                vc.stop()

        finally:
            if tts_filename and os.path.exists(tts_filename):
                os.remove(tts_filename)
            if rvc_filename and os.path.exists(rvc_filename):
                os.remove(rvc_filename)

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