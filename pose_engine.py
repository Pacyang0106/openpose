"""Confidence-aware group pose matching using OpenPose BODY_25 coordinates."""
import itertools
import math
import time

# Upper body plus hips. Feet and face detail are omitted to tolerate framing.
PARTS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12)
SWAP = {2: 5, 5: 2, 3: 6, 6: 3, 4: 7, 7: 4, 9: 12, 12: 9}
CONFIDENCE = 0.25
MIN_VISIBLE = 7


def canonical_people(people):
    """Drop incomplete detections, preserving original pixel coordinates."""
    result = []
    for points in people:
        if len(points) != 25:
            continue
        clean = []
        for point in points:
            valid = len(point) == 3 and all(isinstance(v, (float, int)) and math.isfinite(v) for v in point)
            clean.append(list(point) if valid else [0, 0, 0])
        if sum(clean[k][2] >= CONFIDENCE for k in PARTS) < MIN_VISIBLE:
            continue
        if any(clean[k][2] < CONFIDENCE for k in (1, 2, 5)):
            continue
        result.append(clean)
    return result


def normalize(people):
    """Remove group translation and scale while preserving inter-person layout."""
    anchors = [p[k] for p in people for k in (1, 2, 5)]
    center_x = sum(p[0] for p in anchors) / len(anchors)
    center_y = sum(p[1] for p in anchors) / len(anchors)
    widths = [math.dist(p[2][:2], p[5][:2]) for p in people]
    scale = sum(widths) / len(widths)
    if scale < 1e-6:
        raise ValueError("肩膀寬度太小，請面向鏡頭。")
    return [[[(x - center_x) / scale, (y - center_y) / scale, c]
             for x, y, c in person] for person in people]


def mirrored(people):
    return [[[-person[SWAP.get(k, k)][0], person[SWAP.get(k, k)][1],
              person[SWAP.get(k, k)][2]] for k in range(25)] for person in people]


def person_distance(first, second):
    visible = [k for k in PARTS if min(first[k][2], second[k][2]) >= CONFIDENCE]
    if len(visible) < MIN_VISIBLE:
        return math.inf
    weights = [min(first[k][2], second[k][2]) for k in visible]
    error = sum(w * math.dist(first[k][:2], second[k][:2]) ** 2
                for k, w in zip(visible, weights))
    # Penalize missing joints so occlusion cannot improve the match.
    return math.sqrt(error / sum(weights)) + (len(PARTS) - len(visible)) * 0.025


def group_distance(current, target):
    if len(current) != len(target) or not current:
        return math.inf
    best = math.inf
    for variant in (current, mirrored(current)):
        for ordered in itertools.permutations(variant):
            distances = [person_distance(a, b) for a, b in zip(ordered, target)]
            # Require all participants to match, including the worst one.
            score = sum(distances) / len(distances) * 0.6 + max(distances) * 0.4
            best = min(best, score)
    return best


class PoseMatcher:
    def __init__(self, config):
        self.config = config
        self.candidate = None
        self.candidate_since = 0.0
        self.last_frame = None
        self.active = None

    def reset(self):
        self.candidate = self.active = None
        self.last_frame = None

    def update(self, people, now=None):
        now = time.monotonic() if now is None else now
        # A long inference gap breaks continuity and requires a fresh hold.
        if self.last_frame is not None and now - self.last_frame > self.config["max_frame_gap"]:
            self.candidate = self.active = None
        self.last_frame = now
        people = canonical_people(people)
        candidates = []
        if 1 <= len(people) <= 4:
            try:
                current = normalize(people)
                for index, preset in enumerate(self.config["presets"]):
                    if len(people) == preset["people"] and preset.get("template"):
                        candidates.append((group_distance(current, normalize(preset["template"])), index))
            except ValueError:
                pass
        candidates.sort()
        score, index = candidates[0] if candidates else (math.inf, None)
        margin = candidates[1][0] - score if len(candidates) > 1 else math.inf
        valid = score <= self.config["match_threshold"] and margin >= self.config["match_margin"]
        detected = index if valid else None
        if detected != self.candidate:
            self.candidate = detected
            self.candidate_since = now
        # Clear output on uncertain poses. Browser audio handles the short fade.
        self.active = detected if detected is not None and now - self.candidate_since >= self.config["hold_seconds"] else None
        return {
            "people": people,
            "people_count": len(people),
            "candidate": detected,
            "active": self.active,
            "frequency": self.config["presets"][self.active]["frequency"] if self.active is not None else None,
            "score": round(score, 3) if math.isfinite(score) else None,
            "progress": min(1, (now - self.candidate_since) / self.config["hold_seconds"]) if detected is not None else 0,
        }
