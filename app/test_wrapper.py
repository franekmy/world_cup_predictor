from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
import asyncio
import json

async def search(player_name):
    api = SofascoreAPI()
    search = Search(api, search_string=player_name)
    player = await search.search_all()
    return player

player_name = "Lionel Messi"
result = asyncio.run(search(player_name))
print(json.dumps(result["results"][0], indent = 4))

import asyncio
import json
from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
from sofascore_wrapper.player import Player
from sofascore_wrapper.match import Match


async def main():
    api = SofascoreAPI()

    try:
        # Search for Messi
        search = Search(api, search_string="Lionel Messi")
        result = await search.search_all()

        # Take first result
        messi = result["results"][0]["entity"]
        player_id = messi["id"]

        print(f"Found: {messi['name']}")
        print(f"Player ID: {player_id}")

        # Get player attributes
        player = Player(api, player_id)
        attributes = await player.attributes()

        print("\nMessi attribute overview:")
        print(json.dumps(attributes, indent=4))

    finally:
        await api.close()


#if __name__ == "__main__":
#    asyncio.run(main())