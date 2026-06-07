import asyncio
import json

from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
from sofascore_wrapper.player import Player


async def main():
    api = SofascoreAPI()

    try:
        search = Search(api, search_string="Lionel Messi")
        result = await search.search_all()

        if not result.get("results"):
            print("No results found")
            return

        first = result["results"][0]
        print(json.dumps(first, indent=4))

        messi = first["entity"]
        player_id = messi["id"]

        print(f"Found: {messi['name']}")
        print(f"Player ID: {player_id}")

        player = Player(api, player_id)
        attributes = await player.attributes()

        print(json.dumps(attributes, indent=4))

    finally:
        await api.close()


if __name__ == "__main__":
    asyncio.run(main())