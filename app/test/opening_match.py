import asyncio
import json
from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
from sofascore_wrapper.match import Match


async def get_opening_game_squads():
    api = SofascoreAPI()

    try:
        search = Search(api, search_string="Mexico South Africa")
        data = await search.search_all()

        events = [
            item["entity"]
            for item in data.get("results", [])
            if item.get("type") in ["event", "match"]
        ]

        if not events:
            raise ValueError("No Mexico vs South Africa event found.")

        event = events[0]
        match_id = event["id"]

        print("Found match:")
        print(event.get("name"))
        print("Match ID:", match_id)

        match = Match(api, match_id)

        home_lineup = await match.lineups_home()
        away_lineup = await match.lineups_away()

        return {
            "match": event.get("name"),
            "match_id": match_id,
            "home_team": event.get("homeTeam", {}).get("name"),
            "away_team": event.get("awayTeam", {}).get("name"),
            "home_lineup": home_lineup,
            "away_lineup": away_lineup,
        }

    finally:
        await api.close()


if __name__ == "__main__":
    squads = asyncio.run(get_opening_game_squads())
    print(json.dumps(squads, indent=4, ensure_ascii=False))