"""Small contextual bandit for retrieval strategy, never verdicts.

Reviewer agreement is a proxy reward, not ground-truth legal accuracy.
UCB chooses between focused and expanded queries; both require source evidence.
"""
from __future__ import annotations

import math
from threading import Lock


class RetrievalBandit:
    actions = ("focused", "expanded")

    def __init__(self) -> None:
        self._stats: dict[tuple[str, str], tuple[int, float]] = {}
        self._seen: set[str] = set()
        self._lock = Lock()

    def choose(self, context: str) -> str:
        with self._lock:
            stats = {a: self._stats.get((context, a), (0, 0.0)) for a in self.actions}
            for action in self.actions:
                if stats[action][0] == 0:
                    return action
            total = sum(n for n, _ in stats.values())
            return max(self.actions, key=lambda a: stats[a][1] / stats[a][0] + math.sqrt(2 * math.log(total) / stats[a][0]))

    def update(self, claim_id: str, context: str, action: str, reward: float) -> None:
        if action not in self.actions or reward not in (-1.0, 1.0):
            return
        with self._lock:
            # Repeated reviews of the same claim cannot amplify the reward.
            if claim_id in self._seen:
                return
            n, total = self._stats.get((context, action), (0, 0.0))
            self._stats[(context, action)] = (n + 1, total + reward)
            self._seen.add(claim_id)

    def snapshot(self) -> list[dict]:
        with self._lock:
            return [
                {"context": context, "strategy": action, "reviews": n, "mean_reward": total / n}
                for (context, action), (n, total) in sorted(self._stats.items())
            ]
