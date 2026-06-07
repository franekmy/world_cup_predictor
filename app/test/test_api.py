import asyncio
import json

from api.sofascore_client import SofaScoreClient


async def main():
    client = SofaScoreClient()

    try:
        match, home_lineup, away_lineup = await client.get_match_lineups_from_search(
            "Mexico South Africa"
        )

        print("MATCH")
        print(match.get("name"))
        print("Match ID:", match.get("id"))
        print("Home:", match.get("homeTeam", {}).get("name"))
        print("Away:", match.get("awayTeam", {}).get("name"))

        print("\nLINEUPS")
        print("Home lineup size:", len(home_lineup))
        print("Away lineup size:", len(away_lineup))

        home_ids = client.get_player_ids(home_lineup)
        away_ids = client.get_player_ids(away_lineup)

        print("\nPLAYER IDS")
        print("Home IDs:", home_ids)
        print("Away IDs:", away_ids)

        all_ids = home_ids + away_ids

        print("\nFETCHING ATTRIBUTES")
        attributes = await client.get_players_attributes(all_ids[:3])

        print(json.dumps(attributes, indent=4, ensure_ascii=False))

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())