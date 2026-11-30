from __future__ import annotations

DEMO_STEAM_ID = "demo-alex"
DEMO_NAME = "Alex"
DEMO_AVATAR = "/static/demo-avatar.svg"
DEMO_PROFILE = ""

# Short fallback copy if the Steam store does not answer when the button is clicked.
DEMO_CATALOG: tuple[tuple[int, str, str], ...] = (
    (1145350, "Hades II", "A run out of the underworld in the new game from Supergiant."),
    (2379780, "Balatro", "Poker hands built like a deck in a roguelike."),
    (1030300, "Hollow Knight: Silksong", "Hornet's story after Hollow Knight."),
    (413150, "Stardew Valley", "A farm, neighbors, and a season that always ends too soon."),
    (1245620, "ELDEN RING", "Open land and bosses that do not introduce themselves."),
    (292030, "The Witcher 3: Wild Hunt", "Geralt, contracts, and roads longer than the main plot."),
)


async def ensure_demo_friend(db) -> dict:
    return await db.upsert_friend(
        steam_id=DEMO_STEAM_ID,
        persona_name=DEMO_NAME,
        avatar_url=DEMO_AVATAR,
        profile_url=DEMO_PROFILE,
        is_demo=True,
    )
