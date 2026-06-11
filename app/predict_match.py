import asyncio
import json
import sys
from pathlib import Path

if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.api.sofascore_client import SofaScoreClient


async def main() -> None:
    client = SofaScoreClient()

    try:
        prediction = await client.predict_match("Mexico", "South Africa")
        print(json.dumps(prediction, indent=4, ensure_ascii=False))
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
