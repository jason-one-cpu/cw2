from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from ..models import Event


@dataclass
class Recommendation:
    event: Event
    score: float
    tag_score: float
    popularity_score: float
    recency_score: float
    matched_tags: list[str]
    bucket: str
    why: str


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _recency_score(event: Event) -> float:
    now = _utcnow()
    ref = event.start_time or event.created_at
    if not ref:
        return 0.2
    if event.start_time and event.start_time < now:
        return 0.0
    days = abs((ref - now).total_seconds()) / 86400.0
    return math.exp(-days / 14.0)


def _build_user_tag_weights(user) -> dict[int, int]:
    weights: dict[int, int] = {}
    for ev in user.registered_events:
        for t in ev.tags:
            weights[t.id] = weights.get(t.id, 0) + 1
    return weights


def recommend_for_user(user, candidates: Iterable[tuple[Event, int]], top_k: int = 12) -> list[Recommendation]:
    rows = list(candidates)
    now = _utcnow()

    max_pop = max((cnt for _, cnt in rows), default=1) or 1

    user_weights = _build_user_tag_weights(user)
    user_tag_ids = set(user_weights.keys())
    user_weight_sum = sum(user_weights.values()) or 1

    personalized: list[Recommendation] = []
    trending_pool: list[Recommendation] = []

    for ev, reg_count in rows:
        if getattr(ev, "owner_id", None) == user.id:
            continue
        if ev.start_time and ev.start_time < now:
            continue
        if user in ev.attendees:
            continue

        ev_tag_ids = {t.id for t in ev.tags}
        inter = user_tag_ids & ev_tag_ids
        matched_tags = [t.name for t in ev.tags if t.id in inter]

        tag_score = 0.0
        if user_weights and inter:
            tag_score = sum(user_weights[t] for t in inter) / user_weight_sum

        popularity_score = min((reg_count / max_pop), 1.0)
        recency_score = _recency_score(ev)

        personal_score = 0.65 * tag_score + 0.20 * popularity_score + 0.15 * recency_score
        trend_score = 0.60 * popularity_score + 0.40 * recency_score

        if tag_score > 0:
            why = f"Matched tags: {', '.join(matched_tags)}. Also considers popularity and how soon it happens."
            personalized.append(Recommendation(
                event=ev, score=personal_score,
                tag_score=tag_score, popularity_score=popularity_score, recency_score=recency_score,
                matched_tags=matched_tags, bucket="Personalized", why=why
            ))

        trending_pool.append(Recommendation(
            event=ev, score=trend_score,
            tag_score=tag_score, popularity_score=popularity_score, recency_score=recency_score,
            matched_tags=matched_tags, bucket="Trending",
            why="Trending: ranked by registrations (popularity) and upcoming/recency."
        ))

    personalized.sort(key=lambda r: r.score, reverse=True)
    result = personalized[:top_k]

    if len(result) < top_k:
        used = {r.event.id for r in result}
        fill = [r for r in sorted(trending_pool, key=lambda r: r.score, reverse=True) if r.event.id not in used]
        result.extend(fill[: (top_k - len(result))])

    return result
