import discord
from config import bot, token
from state import (tts_queues, is_processing, stay_mode,
                   active_text_channels, active_voice_channels, current_voice) 
from player import process_queue, cleanup
from collections import deque
import asyncio

@bot.event
async def on_ready():
    await bot.change_presence(status=discord.Status.online)
    print(f"{bot.user} 온라인")
    
@bot.event
async def on_voice_state_update(member, before, after):
    if member == bot.user:
        return

    for vc in bot.voice_clients:
        if before.channel == vc.channel:
            human_members = [m for m in vc.channel.members if not m.bot]
            if len(human_members) == 0:
                await asyncio.sleep(5)
                human_members = [m for m in vc.channel.members if not m.bot]
                if len(human_members) == 0:
                    await cleanup(vc.guild.id, vc)

@bot.event
async def on_message(message):
    print(f"메시지 감지: {message.author} / {message.content}")

    if message.author.bot:
        return

    await bot.process_commands(message)

    if message.content.startswith("/"):
        return

    guild_id = message.guild.id if message.guild else None
    if guild_id is None:
        return

    # 디버그용
    # print(f"채널 확인: {active_text_channels.get(guild_id)} / {message.channel.id}") 
    # print(f"음성 채널 확인: {active_voice_channels.get(guild_id)} / {message.author.voice}")

    if active_text_channels.get(guild_id) != message.channel.id:
        return

    if message.author.voice is None:
        return
    if message.author.voice.channel.id != active_voice_channels.get(guild_id):
        return

    vc = discord.utils.get(bot.voice_clients, guild=message.guild)
    if vc is None:
        return

    if guild_id not in tts_queues:
        tts_queues[guild_id] = deque()

    if len(tts_queues[guild_id]) >= 5:
        return

    tts_queues[guild_id].append(message.content)
    await process_queue(guild_id, vc)

@bot.command(name="eeha")
async def start(ctx):
    if ctx.author.voice is None:
        await ctx.send("</eeha로 음성 채널에 먼저 입장시켜야 합니다. >")
        return

    guild_id = ctx.guild.id
    vc = discord.utils.get(bot.voice_clients, guild=ctx.guild)

    if vc is not None:
        await ctx.send("<이미 음성 채널에 있습니다.>")
        return

    try:
        vc = await ctx.author.voice.channel.connect()
        stay_mode[guild_id] = True
        tts_queues[guild_id] = deque()
        active_text_channels[guild_id] = ctx.channel.id
        active_voice_channels[guild_id] = ctx.author.voice.channel.id
        await ctx.send("이하~(이타봇하이 라는 뜻)")
    except discord.ClientException:
        await ctx.send("<음성 채널 접속 실패>")
    except discord.opus.OpusNotLoaded:
        await ctx.send("<오디오 라이브러리 로드 실패>")

@bot.command(name="gn")
async def finish(ctx):
    guild_id = ctx.guild.id
    vc = discord.utils.get(bot.voice_clients, guild=ctx.guild)

    if vc is None:
        await ctx.send("<봇이 음성 채널에 없습니다.>")
        return

    await ctx.send("님들 빨리 자라 나 먼저 간다~")
    await cleanup(guild_id, vc)

# 목소리 변경 명령어
VOICE_MAP = {
    "1": ("ko-KR-SunHiNeural", "SunHi (여성)"),
    "2": ("ko-KR-InJoonNeural", "InJoon (남성1)"),
    "3": ("ko-KR-HyunsuMultilingualNeural", "Hyunsu (남성2)"),
}

@bot.command(name="voice")
async def voice(ctx, number: str = None):
    if number not in VOICE_MAP:
        await ctx.send(
            "사용 가능한 목소리:\n"
            "`/voice 1` → SunHi (여성)\n"
            "`/voice 2` → InJoon (남성1)\n"
            "`/voice 3` → Hyunsu (남성2)"
        )
        return

    guild_id = ctx.guild.id
    voice_name, label = VOICE_MAP[number]
    current_voice[guild_id] = voice_name
    await ctx.send(f"< 목소리 변경됨: {label} >")

bot.run(token)