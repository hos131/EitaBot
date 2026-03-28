# 봇 객체, 환경변수
import discord
from discord.ext import commands
from dotenv import load_dotenv
import os

# 토큰 읽어오기
load_dotenv()

token = os.getenv("DISCORD_TOKEN")
if not token:
    raise ValueError(".env 파일에 DISCORD_TOKEN이 없습니다.")

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="/", intents=intents)