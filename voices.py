import asyncio
import edge_tts

async def list_korean_voices():
    voices = await edge_tts.list_voices()
    for v in voices:
        if v["Locale"].startswith("ko"):
            print(v["ShortName"], "/", v["Gender"])

asyncio.run(list_korean_voices())