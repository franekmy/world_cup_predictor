import asyncio
from typing import Any

from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
from sofascore_wrapper.match import Match
from sofascore_wrapper.player import Player


class SofaScoreClient:
    def __init__(self) -> None:
        self.api = SofascoreAPI()

    async def close(self) -> None:
        await self.api.close()

    async def search_match(
        self,
        search_string: str,
    ) -> dict[str, Any]:
        search = Search(self.api, search_string=search_string)
        data = await search.search_all()

        events = [
            item["entity"]
            for item in data.get("results", [])
            if item.get("type") in {"event", "match"}
        ]

        if not events:
            raise ValueError(f"No match found for search: {search_string}")

        return events[0]

    async def get_match_id(
        self,
        search_string: str,
    ) -> int:
        match = await self.search_match(search_string)
        return match["id"]

    async def get_home_lineup(
        self,
        match_id: int,
    ) -> list[dict[str, Any]]:
        match = Match(self.api, match_id)
        return await match.lineups_home()

    async def get_away_lineup(
        self,
        match_id: int,
    ) -> list[dict[str, Any]]:
        match = Match(self.api, match_id)
        return await match.lineups_away()

    async def get_match_lineups(
        self,
        match_id: int,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return (
            await self.get_home_lineup(match_id),
            await self.get_away_lineup(match_id),
        )

    async def get_match_lineups_from_search(
        self,
        search_string: str,
    ) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
        match = await self.search_match(search_string)
        home_lineup, away_lineup = await self.get_match_lineups(match["id"])

        return match, home_lineup, away_lineup

    async def get_player_attributes(
        self,
        player_id: int,
    ) -> dict[str, Any]:
        player = Player(self.api, player_id)
        return await player.attributes()

    async def get_players_attributes(
        self,
        player_ids: list[int],
    ) -> dict[int, dict[str, Any]]:
        results = await asyncio.gather(
            *(self.get_player_attributes(player_id) for player_id in player_ids)
        )

        return dict(zip(player_ids, results))

    @staticmethod
    def get_player_ids(
        lineup: list[dict[str, Any]],
    ) -> list[int]:
        return [
            item["player"]["id"]
            for item in lineup
            if "player" in item and "id" in item["player"]
        ]