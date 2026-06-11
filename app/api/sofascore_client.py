import asyncio
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from sofascore_wrapper.api import SofascoreAPI
from sofascore_wrapper.search import Search
from sofascore_wrapper.match import Match
from sofascore_wrapper.player import Player
import numpy as np

from app.model.goals_model import predict_match_from_ratings


class SofaScoreClient:
    ATTRIBUTE_KEYS = ("attacking", "technical", "tactical", "defending", "creativity")
    GOALKEEPER_ATTRIBUTE_KEYS = (
        ("aerial", "aerialAbility"),
        ("anticipation",),
        ("ballDistribution", "ball distribution", "distribution"),
        ("saves", "saving"),
        ("tactical",),
    )
    COUNTRY_ALIASES = {
        "usa": {"usa", "united states", "united states of america", "us", "u.s.a."},
        "united states": {"usa", "united states", "united states of america", "us", "u.s.a."},
        "united states of america": {
            "usa",
            "united states",
            "united states of america",
            "us",
            "u.s.a.",
        },
        "czechia": {"czechia", "czech republic"},
        "czech republic": {"czechia", "czech republic"},
        "korea republic": {"korea republic", "south korea", "republic of korea"},
        "south korea": {"korea republic", "south korea", "republic of korea"},
        "cabo verde": {"cabo verde", "cape verde"},
        "cape verde": {"cabo verde", "cape verde"},
        "dr congo": {
            "dr congo",
            "congo dr",
            "democratic republic of the congo",
            "d r congo",
        },
        "congo dr": {
            "dr congo",
            "congo dr",
            "democratic republic of the congo",
            "d r congo",
        },
        "democratic republic of the congo": {
            "dr congo",
            "congo dr",
            "democratic republic of the congo",
            "d r congo",
        },
        "curacao": {"curacao", "curaçao"},
        "curaçao": {"curacao", "curaçao"},
    }

    def __init__(self) -> None:
        self.api = SofascoreAPI()

    async def close(self) -> None:
        await self.api.close()

    async def reset_api_session(self) -> None:
        try:
            await self.api.close()
        finally:
            self.api = SofascoreAPI()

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

    async def search_player_entity(
        self,
        player_name: str,
        country: str,
    ) -> dict[str, Any] | None:
        last_name = self.get_last_name(player_name)
        data: dict[str, Any] | None = None

        for attempt in range(2):
            try:
                search = Search(self.api, search_string=last_name)
                data = await search.search_all()
                break
            except Exception as error:
                if attempt == 0 and self.is_sofascore_connection_error(error):
                    await self.reset_api_session()
                    continue
                raise

        if data is None:
            return None

        candidates = [
            item["entity"]
            for item in data.get("results", [])
            if item.get("type") == "player" and isinstance(item.get("entity"), dict)
        ]

        if not candidates:
            return None

        for candidate in candidates:
            candidate_country = candidate.get("country", {}).get("name")
            if self.country_matches(candidate_country, country):
                return candidate

        return candidates[0]

    async def get_player_attributes_by_name(
        self,
        player_name: str,
        country: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        player = await self.search_player_entity(player_name, country)
        if player is None or player.get("id") is None:
            return None, None

        for attempt in range(2):
            try:
                attributes = await self.get_player_attributes(player["id"])
                break
            except Exception as error:
                if attempt == 0 and self.is_sofascore_connection_error(error):
                    await self.reset_api_session()
                    continue
                raise

        return player, attributes

    async def mean_rating_def(
        self,
        home_country: str,
        away_country: str,
    ) -> dict[str, Any]:
        squads = self.load_predicted_squads()
        home_details = await self.compute_team_def_rating(home_country, squads)
        away_details = await self.compute_team_def_rating(away_country, squads)

        return {
            "home_country": home_country,
            "away_country": away_country,
            "home_def_rating": home_details["def_rating"],
            "away_def_rating": away_details["def_rating"],
            "details": {
                home_country: home_details,
                away_country: away_details,
            },
        }

    async def mean_rating_attack(
        self,
        home_country: str,
        away_country: str,
    ) -> dict[str, Any]:
        squads = self.load_predicted_squads()
        home_details = await self.compute_team_attack_rating(home_country, squads)
        away_details = await self.compute_team_attack_rating(away_country, squads)

        return {
            "home_country": home_country,
            "away_country": away_country,
            "home_attack_rating": home_details["attack_rating"],
            "away_attack_rating": away_details["attack_rating"],
            "details": {
                home_country: home_details,
                away_country: away_details,
            },
        }

    async def predict_match(
        self,
        home_country: str,
        away_country: str,
        max_goals: int = 7,
    ) -> dict[str, Any]:
        squads = self.load_predicted_squads()
        self._get_country_squad(home_country, squads)
        self._get_country_squad(away_country, squads)

        defensive = await self.mean_rating_def(home_country, away_country)
        attacking = await self.mean_rating_attack(home_country, away_country)

        ratings = {
            "home_attack_rating": attacking["home_attack_rating"],
            "home_def_rating": defensive["home_def_rating"],
            "away_attack_rating": attacking["away_attack_rating"],
            "away_def_rating": defensive["away_def_rating"],
        }
        missing_ratings = [
            rating_name
            for rating_name, rating_value in ratings.items()
            if rating_value is None
        ]
        if missing_ratings:
            missing = ", ".join(missing_ratings)
            diagnostics = {
                "defensive": defensive,
                "attacking": attacking,
            }
            raise ValueError(
                "Could not predict match because player attributes could not "
                f"be resolved for: {missing}. Diagnostics: "
                f"{json.dumps(diagnostics, ensure_ascii=False)}"
            )

        prediction = predict_match_from_ratings(
            home_country=home_country,
            away_country=away_country,
            home_attack_rating=ratings["home_attack_rating"],
            home_def_rating=ratings["home_def_rating"],
            away_attack_rating=ratings["away_attack_rating"],
            away_def_rating=ratings["away_def_rating"],
            max_goals=max_goals,
        )
        prediction["diagnostics"] = {
            "defensive": defensive,
            "attacking": attacking,
        }

        return prediction

    async def get_position_attribute_values(
        self,
        country: str,
        players: list[str],
        attribute_type: str,
    ) -> tuple[list[float], list[dict[str, Any]], list[str]]:
        values: list[float] = []
        players_used: list[dict[str, Any]] = []
        players_missing: list[str] = []

        for player_name in players:
            try:
                player, attributes = await self.get_player_attributes_by_name(
                    player_name,
                    country,
                )

                overview = self.get_latest_attribute_overview(attributes)
                value = self._attribute_value(overview, attribute_type)

                if player is None:
                    players_missing.append(f"{player_name} | no player found")
                    continue

                if overview is None:
                    players_missing.append(
                        f"{player_name} | matched {player.get('name')} "
                        f"({player.get('id')}) but no current attribute overview"
                    )
                    continue

                if value is None:
                    players_missing.append(
                        f"{player_name} | matched {player.get('name')} "
                        f"({player.get('id')}) but no usable {attribute_type} value"
                    )
                    continue

                values.append(value)
                players_used.append(
                    {
                        "squad_name": player_name,
                        "matched_name": player.get("name"),
                        "player_id": player.get("id"),
                        "country": player.get("country", {}).get("name"),
                        "value": value,
                    }
                )

            except Exception as error:
                if self.is_sofascore_connection_error(error):
                    raise RuntimeError(
                        "SofaScore request failed before player attributes could "
                        f"be resolved: {type(error).__name__}: {error}"
                    ) from error

                players_missing.append(
                    f"{player_name} | ERROR: {type(error).__name__}: {error}"
                )

            finally:
                await asyncio.sleep(np.random.uniform(0.1, 1.0))

        return values, players_used, players_missing

    async def compute_team_def_rating(
        self,
        country: str,
        squads: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        squad = self._get_country_squad(country, squads)
        group_values: dict[str, list[float]] = {}
        players_used: list[dict[str, Any]] = []
        players_missing: list[str] = []

        for position, attribute_type in (
            ("GK", "goalkeeper"),
            ("DEF", "defending"),
            ("MID", "defending"),
        ):
            values, used, missing = await self.get_position_attribute_values(
                country,
                squad.get(position, []),
                attribute_type,
            )
            group_values[position] = values
            players_used.extend(used)
            players_missing.extend(missing)

        gk_mean = self.safe_mean(group_values["GK"])
        def_mean = self.safe_mean(group_values["DEF"])
        mid_mean = self.safe_mean(group_values["MID"])
        def_rating = self.weighted_mean(
            [
                (gk_mean, 2 / 5),
                (def_mean, 2 / 5),
                (mid_mean, 1 / 5),
            ]
        )

        return {
            "country": country,
            "def_rating": def_rating,
            "GK_mean": gk_mean,
            "DEF_mean": def_mean,
            "MID_mean": mid_mean,
            "players_used": players_used,
            "players_missing": players_missing,
        }

    async def compute_team_attack_rating(
        self,
        country: str,
        squads: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        squad = self._get_country_squad(country, squads)
        group_values: dict[str, list[float]] = {}
        players_used: list[dict[str, Any]] = []
        players_missing: list[str] = []

        for position in ("MID", "FWD"):
            values, used, missing = await self.get_position_attribute_values(
                country,
                squad.get(position, []),
                "attack",
            )
            group_values[position] = values
            players_used.extend(used)
            players_missing.extend(missing)

        mid_mean = self.safe_mean(group_values["MID"])
        fwd_mean = self.safe_mean(group_values["FWD"])
        attack_rating = self.weighted_mean(
            [
                (mid_mean, 1 / 3),
                (fwd_mean, 2 / 3),
            ]
        )

        return {
            "country": country,
            "attack_rating": attack_rating,
            "MID_mean": mid_mean,
            "FWD_mean": fwd_mean,
            "players_used": players_used,
            "players_missing": players_missing,
        }

    @staticmethod
    def load_predicted_squads() -> dict[str, dict[str, Any]]:
        squads_path = Path(__file__).resolve().parents[2] / "data" / "squads_2026.json"
        with squads_path.open(encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def get_last_name(player_name: str) -> str:
        parts = [
            part
            for part in player_name.strip().split()
            if not (len(part) == 2 and part.endswith("."))
        ]
        return parts[-1] if parts else player_name

    @staticmethod
    def safe_mean(values: list[float | int | None]) -> float | None:
        clean_values = [
            converted
            for value in values
            if (converted := SofaScoreClient._to_float(value)) is not None
        ]
        if not clean_values:
            return None
        return sum(clean_values) / len(clean_values)

    @staticmethod
    def weighted_mean(parts: list[tuple[float | None, float]]) -> float | None:
        valid_parts = [(value, weight) for value, weight in parts if value is not None]
        if not valid_parts:
            return None

        weight_sum = sum(weight for _, weight in valid_parts)
        if weight_sum == 0:
            return None

        return sum(value * weight for value, weight in valid_parts) / weight_sum

    @staticmethod
    def get_latest_attribute_overview(
        attributes: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        if not attributes:
            return None

        overviews: list[dict[str, Any]] = []
        for overview_key in ("playerAttributeOverviews", "averageAttributeOverviews"):
            value = attributes.get(overview_key, [])
            if isinstance(value, list):
                overviews.extend(
                    overview for overview in value if isinstance(overview, dict)
                )

        for overview in overviews:
            if overview.get("yearShift") == 0:
                return overview

        return None

    @classmethod
    def country_matches(
        cls,
        candidate_country: str | None,
        expected_country: str,
    ) -> bool:
        if not candidate_country:
            return False

        candidate = cls._normalize_country(candidate_country)
        expected = cls._normalize_country(expected_country)

        if candidate == expected:
            return True

        expected_aliases = cls.COUNTRY_ALIASES.get(expected, {expected})
        candidate_aliases = cls.COUNTRY_ALIASES.get(candidate, {candidate})

        return bool(expected_aliases & candidate_aliases)

    @classmethod
    def _normalize_country(cls, country: str) -> str:
        normalized = unicodedata.normalize("NFKD", country)
        ascii_country = normalized.encode("ascii", "ignore").decode("ascii")
        return ascii_country.lower().replace(".", "").strip()

    @classmethod
    def _get_country_squad(
        cls,
        country: str,
        squads: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        for squad_country, squad in squads.items():
            if cls.country_matches(squad_country, country):
                return squad

        raise ValueError(f"Country not found in data/squads_2026.json: {country}")

    @staticmethod
    def _attribute_value(
        overview: dict[str, Any] | None,
        attribute_type: str,
    ) -> float | None:
        if overview is None:
            return None

        if attribute_type == "attack":
            return SofaScoreClient.attacking_score(overview)

        if attribute_type == "goalkeeper":
            return SofaScoreClient.goalkeeper_score(overview)

        return SofaScoreClient._to_float(overview.get(attribute_type))

    @staticmethod
    def attacking_score(
        overview: dict[str, Any] | None,
    ) -> float | None:
        if overview is None:
            return None

        return SofaScoreClient.safe_mean(
            [
                overview.get("attacking"),
                overview.get("creativity"),
                overview.get("technical"),
            ]
        )

    @staticmethod
    def goalkeeper_score(
        overview: dict[str, Any] | None,
    ) -> float | None:
        if overview is None:
            return None

        values = [
            SofaScoreClient._first_attribute_value(overview, attribute_keys)
            for attribute_keys in SofaScoreClient.GOALKEEPER_ATTRIBUTE_KEYS
        ]
        return SofaScoreClient.safe_mean(values)

    @staticmethod
    def _first_attribute_value(
        overview: dict[str, Any],
        attribute_keys: tuple[str, ...],
    ) -> Any:
        for attribute_key in attribute_keys:
            if attribute_key in overview:
                return overview[attribute_key]

        return None

    @staticmethod
    def _to_float(value: Any) -> float | None:
        if value is None:
            return None

        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def is_sofascore_connection_error(error: Exception) -> bool:
        error_name = type(error).__name__
        error_text = str(error)
        return (
            error_name in {"TargetClosedError", "TimeoutError"}
            or "NoneType' object has no attribute 'goto" in error_text
            or "Failed to fetch" in error_text
            or "BrowserType.launch" in error_text
        )

    @staticmethod
    def get_player_ids(
        lineup: list[dict[str, Any]],
    ) -> list[int]:
        return [
            item["player"]["id"]
            for item in lineup
            if "player" in item and "id" in item["player"]
        ]


async def main() -> None:
    client = SofaScoreClient()

    try:
        defensive_ratings = await client.mean_rating_def("Mexico", "South Africa")
        attacking_ratings = await client.mean_rating_attack("Mexico", "South Africa")

        print(json.dumps(defensive_ratings, indent=4, ensure_ascii=False))
        print(json.dumps(attacking_ratings, indent=4, ensure_ascii=False))
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
