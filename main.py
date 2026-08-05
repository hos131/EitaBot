"""EitaBot main entry point.

Linux/Dishost version.
Applio/RVC has been completely removed.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque

import discord

from config import bot, token
from player import cleanup, process_queue
from state import (
    tts_queues,
    is_processing,
    stay_mode,
    active_text_channels,
    active_voice_channels,
    current_voice,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("eitabot")

VOICE_MAP = {
    "1": ("ko-KR-SunHiNeural", "SunHi (여성)"),
    "2": ("ko-KR-InJoonNeural", "InJoon (남성1)"),
    "3": ("ko-KR-HyunsuMultilingualNeural", "Hyunsu (남성2)"),
}


@bot.event
async def on_ready():
    await bot.change_presence(
        status=discord.Status.online
    )

    logger.info(
        "%s 온라인 | 서버 %d개",
        bot.user,
        len(bot.guilds),
    )


@bot.event
async def on_disconnect():
    logger.warning("Discord 연결이 끊어졌습니다.")


@bot.event
async def on_resumed():
    logger.info("Discord 연결이 재개되었습니다.")


@bot.event
async def on_voice_state_update(member, before, after):
    if member == bot.user:
        return

    for vc in list(bot.voice_clients):
        if before.channel != vc.channel:
            continue

        human_members = [
            m for m in vc.channel.members
            if not m.bot
        ]

        if human_members:
            continue

        await asyncio.sleep(5)

        if not vc.is_connected():
            continue

        human_members = [
            m for m in vc.channel.members
            if not m.bot
        ]

        if not human_members:
            await cleanup(
                vc.guild.id,
                vc,
            )


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    logger.info(
        "메시지 감지: %s / %s",
        message.author,
        message.content,
    )

    await bot.process_commands(message)

    if message.content.startswith("/"):
        return

    if message.guild is None:
        return

    guild_id = message.guild.id

    if active_text_channels.get(guild_id) != message.channel.id:
        return

    if (
        message.author.voice is None
        or message.author.voice.channel is None
    ):
        return

    if (
        message.author.voice.channel.id
        != active_voice_channels.get(guild_id)
    ):
        return

    vc = discord.utils.get(
        bot.voice_clients,
        guild=message.guild,
    )

    if vc is None:
        return

    if guild_id not in tts_queues:
        tts_queues[guild_id] = deque()

    if len(tts_queues[guild_id]) >= 5:
        return

    tts_queues[guild_id].append(
        message.content
    )

    await process_queue(
        guild_id,
        vc,
    )


@bot.command(name="eeha")
async def start(ctx):
    if ctx.guild is None:
        return

    if (
        ctx.author.voice is None
        or ctx.author.voice.channel is None
    ):
        await ctx.send(
            "먼저 음성 채널에 입장하세요."
        )
        return

    guild_id = ctx.guild.id

    vc = discord.utils.get(
        bot.voice_clients,
        guild=ctx.guild,
    )

    if vc is not None:
        await ctx.send(
            "이미 음성 채널에 있습니다."
        )
        return

    try:
        vc = await ctx.author.voice.channel.connect()

        stay_mode[guild_id] = True
        tts_queues[guild_id] = deque()

        active_text_channels[guild_id] = (
            ctx.channel.id
        )
        active_voice_channels[guild_id] = (
            ctx.author.voice.channel.id
        )

        await ctx.send(
            "이하~(이타봇하이 라는 뜻)"
        )

        logger.info(
            "음성 채널 접속: %s",
            ctx.author.voice.channel.name,
        )

    except discord.opus.OpusNotLoaded:
        logger.exception("Opus 라이브러리 로드 실패")
        await ctx.send(
            "오디오 라이브러리 로드 실패"
        )

    except discord.ClientException:
        logger.exception("음성 채널 접속 실패")
        await ctx.send(
            "음성 채널 접속 실패"
        )

    except Exception:
        logger.exception("음성 채널 접속 중 오류")
        await ctx.send(
            "음성 채널 접속 중 오류"
        )


@bot.command(name="gn")
async def finish(ctx):
    if ctx.guild is None:
        return

    guild_id = ctx.guild.id

    vc = discord.utils.get(
        bot.voice_clients,
        guild=ctx.guild,
    )

    if vc is None:
        await ctx.send(
            "봇이 음성 채널에 없습니다."
        )
        return

    await ctx.send(
        "님들 빨리 자라 나 먼저 간다~"
    )

    await cleanup(
        guild_id,
        vc,
    )


@bot.command(name="voice")
async def voice(ctx, name: str | None = None):
    if ctx.guild is None:
        return

    guild_id = ctx.guild.id

    if name is None:
        current_voice[guild_id] = (
            "ko-KR-SunHiNeural"
        )

        await ctx.send(
            "기본 목소리(SunHi)로 변경되었습니다."
        )
        return

    key = name.upper()

    if key not in VOICE_MAP:
        model_list = "\n".join(
            f"`/voice {k}` - {label}"
            for k, (_, label) in VOICE_MAP.items()
        )

        await ctx.send(
            "사용 가능한 목소리:\n"
            f"{model_list}\n"
            "기본값으로 돌아가려면 `/voice`"
        )
        return

    voice_id, label = VOICE_MAP[key]

    current_voice[guild_id] = voice_id

    await ctx.send(
        f"목소리가 변경되었습니다: {label}"
    )


@bot.command(name="status")
async def status(ctx):
    if ctx.guild is None:
        return

    guild_id = ctx.guild.id

    vc = discord.utils.get(
        bot.voice_clients,
        guild=ctx.guild,
    )

    current = current_voice.get(
        guild_id,
        "ko-KR-SunHiNeural",
    )

    await ctx.send(
        "EitaBot 상태\n"
        f"- 온라인: {bot.is_ready()}\n"
        f"- 음성 채널: {'연결됨' if vc else '연결 안 됨'}\n"
        f"- Edge TTS: {current}\n"
        "- RVC/Applio: 사용하지 않음"
    )


@bot.event
async def on_command_error(ctx, error):
    if isinstance(
        error,
        discord.ext.commands.CommandNotFound,
    ):
        return

    logger.exception(
        "명령어 실행 오류: %s",
        error,
    )

    try:
        await ctx.send(
            f"명령어 실행 중 오류가 발생했습니다: `{error}`"
        )
    except Exception:
        pass


def main():
    logger.info("EitaBot 시작")
    logger.info("Applio/RVC: 완전 비활성화")
    bot.run(token)


if __name__ == "__main__":
    main()
