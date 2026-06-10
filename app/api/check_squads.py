import asyncio
import json
import sys
from pathlib import Path

if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.api.sofascore_client import SofaScoreClient


def format_rating(value):
    if value is None:
        return "N/A"

    return f"{value:.2f}"


async def main():
    home_country = "France"
    away_country = "Germany"
    client = SofaScoreClient()

    try:
        def_result = await client.mean_rating_def(home_country, away_country)
        print(json.dumps(def_result, indent=4, ensure_ascii=False))

        attack_result = await client.mean_rating_attack(home_country, away_country)
        print(json.dumps(attack_result, indent=4, ensure_ascii=False))

        print("\nSUMMARY")
        print(
            f"{home_country}: "
            f"def={format_rating(def_result['home_def_rating'])}, "
            f"attack={format_rating(attack_result['home_attack_rating'])}"
        )
        print(
            f"{away_country}: "
            f"def={format_rating(def_result['away_def_rating'])}, "
            f"attack={format_rating(attack_result['away_attack_rating'])}"
        )
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
