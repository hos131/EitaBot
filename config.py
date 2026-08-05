"""EitaBot configuration for Linux/Discord hosting."""

import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("eitabot")

token = os.getenv("DISCORD_TOKEN", "").strip()

if not token:
    raise RuntimeError(
        "DISCORD_TOKEN 환경변수가 설정되지 않았습니다. "
        "디스호스트 환경변수에 DISCORD_TOKEN을 등록하세요."
    )

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(
    command_prefix="/",
    intents=intents,
    help_command=None,
)

logger.info("DISCORD_TOKEN: 설정됨")
