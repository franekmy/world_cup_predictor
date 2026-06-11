import json
from math import exp, factorial, tanh
from typing import Any


def beta(
    attack_rating: float,
    opponent_def_rating: float,
    home_advantage: float = 0.0,
    base_goals: float = 1.35,
    scale: float = 18.0,
    nonlinearity: float = 1.15,
) -> float:
    """Map attacking and defensive ratings to expected goals."""
    if base_goals <= 0:
        raise ValueError("base_goals must be positive")
    if scale <= 0:
        raise ValueError("scale must be positive")
    if nonlinearity <= 0:
        raise ValueError("nonlinearity must be positive")

    strength_gap = attack_rating - opponent_def_rating
    advantage = tanh(strength_gap / scale)

    if advantage >= 0:
        effect = abs(advantage) ** nonlinearity
    else:
        effect = -(abs(advantage) ** nonlinearity)

    return float(base_goals * exp(effect + home_advantage))


def estimate_goals(
    home_attack_rating: float,
    home_def_rating: float,
    away_attack_rating: float,
    away_def_rating: float,
    home_advantage: float = 0.18,
    base_goals: float = 1.35,
    scale: float = 18.0,
    nonlinearity: float = 1.15,
) -> dict[str, Any]:
    """Estimate expected goals for both teams from their ratings."""
    home_xg = beta(
        home_attack_rating,
        away_def_rating,
        home_advantage=home_advantage,
        base_goals=base_goals,
        scale=scale,
        nonlinearity=nonlinearity,
    )
    away_xg = beta(
        away_attack_rating,
        home_def_rating,
        home_advantage=0.0,
        base_goals=base_goals,
        scale=scale,
        nonlinearity=nonlinearity,
    )
    home_score = round(home_xg)
    away_score = round(away_xg)

    return {
        "home_xg": home_xg,
        "away_xg": away_xg,
        "rounded_score": {
            "home": home_score,
            "away": away_score,
        },
        "score": f"{home_score}:{away_score}",
    }


def poisson_pmf(k: int, lam: float) -> float:
    """Return the Poisson probability for k goals at rate lam."""
    if k < 0:
        raise ValueError("k must be >= 0")
    if lam < 0:
        raise ValueError("lam must be >= 0")
    if lam == 0:
        return 1.0 if k == 0 else 0.0

    return float(exp(-lam) * lam**k / factorial(k))


def score_probabilities(
    home_xg: float,
    away_xg: float,
    max_goals: int = 7,
) -> dict[tuple[int, int], float]:
    """Return independent Poisson probabilities for scorelines."""
    if max_goals < 0:
        raise ValueError("max_goals must be >= 0")

    probabilities: dict[tuple[int, int], float] = {}

    for home_goals in range(max_goals + 1):
        home_probability = poisson_pmf(home_goals, home_xg)
        for away_goals in range(max_goals + 1):
            away_probability = poisson_pmf(away_goals, away_xg)
            probabilities[(home_goals, away_goals)] = (
                home_probability * away_probability
            )

    return probabilities


def most_likely_score(
    home_xg: float,
    away_xg: float,
    max_goals: int = 7,
) -> tuple[tuple[int, int], float]:
    """Return the most likely scoreline and its probability."""
    probabilities = score_probabilities(home_xg, away_xg, max_goals=max_goals)
    return max(probabilities.items(), key=lambda item: item[1])


def win_draw_loss_probabilities(
    home_xg: float,
    away_xg: float,
    max_goals: int = 7,
) -> dict[str, float]:
    """Return normalized home-win, draw, and away-win probabilities."""
    probabilities = score_probabilities(home_xg, away_xg, max_goals=max_goals)
    home_win = 0.0
    draw = 0.0
    away_win = 0.0

    for (home_goals, away_goals), probability in probabilities.items():
        if home_goals > away_goals:
            home_win += probability
        elif home_goals == away_goals:
            draw += probability
        else:
            away_win += probability

    total = home_win + draw + away_win
    if total == 0:
        return {
            "home_win": 0.0,
            "draw": 0.0,
            "away_win": 0.0,
        }

    return {
        "home_win": home_win / total,
        "draw": draw / total,
        "away_win": away_win / total,
    }


def predict_match_from_ratings(
    home_country: str,
    away_country: str,
    home_attack_rating: float,
    home_def_rating: float,
    away_attack_rating: float,
    away_def_rating: float,
    max_goals: int = 7,
) -> dict[str, Any]:
    """Build a match prediction from already-computed team ratings."""
    goals = estimate_goals(
        home_attack_rating=home_attack_rating,
        home_def_rating=home_def_rating,
        away_attack_rating=away_attack_rating,
        away_def_rating=away_def_rating,
    )
    (home_goals, away_goals), score_probability = most_likely_score(
        goals["home_xg"],
        goals["away_xg"],
        max_goals=max_goals,
    )

    return {
        "home_country": home_country,
        "away_country": away_country,
        "ratings": {
            "home_attack_rating": home_attack_rating,
            "home_def_rating": home_def_rating,
            "away_attack_rating": away_attack_rating,
            "away_def_rating": away_def_rating,
        },
        "expected_goals": {
            "home_xg": goals["home_xg"],
            "away_xg": goals["away_xg"],
        },
        "rounded_score": goals["rounded_score"],
        "score": goals["score"],
        "most_likely_score": {
            "home": home_goals,
            "away": away_goals,
            "probability": score_probability,
        },
        "win_draw_loss": win_draw_loss_probabilities(
            goals["home_xg"],
            goals["away_xg"],
            max_goals=max_goals,
        ),
    }


if __name__ == "__main__":
    prediction = predict_match_from_ratings(
        home_country="France",
        away_country="Germany",
        home_attack_rating=82.0,
        home_def_rating=77.0,
        away_attack_rating=80.0,
        away_def_rating=75.0,
    )
    print(json.dumps(prediction, indent=4, ensure_ascii=False))
