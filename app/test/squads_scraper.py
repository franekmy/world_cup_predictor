import re
import requests
from bs4 import BeautifulSoup
import json
from pathlib import Path


URL = "https://www.goal.com/en/lists/probable-line-ups-world-cup-2026-starters-and-expected-starting-xi-of-the-48-national-teams/blt0d21c342d47a4cc2"


def clean_team_name(header):
    """
    Converts:
    'PROBABLE ALGERIA LINEUP' -> 'Algeria'
    'PROBABLE LINEUP CZECH REPUBLIC' -> 'Czech Republic'
    """
    header = header.upper()
    header = header.replace("PROBABLE", "")
    header = header.replace("LINEUP", "")
    return header.strip().title()


def split_players(group):
    return [p.strip() for p in group.split(",") if p.strip()]


def parse_lineup(lineup_text):
    """
    Example:
    '(4-2-3-1): Zidane; Belghali, Belaid, Bensebaini, Ait-Nouri; Zerrouki, Boudaoui; Mahrez, Aouar, Chaibi; Gouiri'
    """
    formation_match = re.search(r"\((.*?)\):\s*(.*)", lineup_text)

    if not formation_match:
        return None

    formation = formation_match.group(1)
    players_text = formation_match.group(2)

    groups = [g.strip() for g in players_text.split(";") if g.strip()]

    if len(groups) < 3:
        return None

    gk = split_players(groups[0])
    defenders = split_players(groups[1])
    forwards = split_players(groups[-1])

    # Everything between DEF and FWD is treated as midfield/attacking midfield
    midfielders = []
    for group in groups[2:-1]:
        midfielders.extend(split_players(group))

    return {
        "formation": formation,
        "GK": gk,
        "DEF": defenders,
        "MID": midfielders,
        "FWD": forwards,
    }


def build_squads_dict():
    response = requests.get(URL, timeout=20)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text("\n")

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    squads_dict = {}

    current_team = None

    for line in lines:
        if "PROBABLE" in line.upper() and "LINEUP" in line.upper():
            current_team = clean_team_name(line)
            continue

        if current_team and re.match(r"^\(\d", line):
            parsed = parse_lineup(line)

            if parsed is not None:
                squads_dict[current_team] = parsed

            current_team = None

    return squads_dict


def add_senegal(squads_dict):
    squads_dict["Senegal"] = {
        "formation": "4-2-3-1",
        "GK": ["Mendy"],
        "DEF": ["Diatta", "Koulibaly", "Niakhaté", "Jakobs"],
        "MID": ["Idrissa Gueye", "Pape Gueye", "Ismaila Sarr", "Iliman Ndiaye", "Mané"],
        "FWD": ["Jackson"],
    }

    return squads_dict

def clean_team_keys(squads_dict):
    rename_map = {
        "Swiss": "Switzerland",
        "Bosnia": "Bosnia and Herzegovina",
        "Democratic Republic Of The Congo": "Congo DR",
    }

    for old, new in rename_map.items():
        if old in squads_dict:
            squads_dict[new] = squads_dict.pop(old)

    return squads_dict

SQUADS_PATH = Path("data/squads_2026.json")


def save_squads_dict(squads_dict, path=SQUADS_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(squads_dict, f, indent=4, ensure_ascii=False)


def load_squads_dict(path=SQUADS_PATH):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

if __name__ == "__main__":
    squads_dict = build_squads_dict()
    squads_dict = add_senegal(squads_dict)
    squads_dict = clean_team_keys(squads_dict)
    print("Number of teams found:", len(squads_dict))
    print(squads_dict.keys())
    save_squads_dict(squads_dict)

    print("Saved squads:", len(squads_dict))
    print("Saved to:", SQUADS_PATH)