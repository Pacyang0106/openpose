"""Create editable example BODY_25 templates from the supplied pose concepts."""
import json
from pathlib import Path


def person(cx, cy, arms, scale=90):
    points = [[0, 0, 0] for _ in range(25)]
    joints = {0: (0, -.65), 1: (0, 0), 2: (-.5, 0), 5: (.5, 0),
              8: (0, 1.5), 9: (-.35, 1.5), 12: (.35, 1.5),
              10: (-.35, 2.5), 13: (.35, 2.5), 11: (-.35, 3.5), 14: (.35, 3.5)}
    joints.update(dict(zip((3, 4, 6, 7), arms)))
    for key, (x, y) in joints.items():
        points[key] = [cx + x * scale, cy + y * scale, .95]
    return points


def defaults():
    chin = [(-1, .1), (.15, -.25), (1, .1), (-.15, -.25)]
    neutral = [(-.55, .7), (-.55, 1.4), (.55, .7), (.55, 1.4)]
    return {
        "hold_seconds": .6, "max_frame_gap": 1.2, "match_threshold": .48, "match_margin": .09,
        "presets": [
            {"name": "雙人托腮", "people": 2, "frequency": 220,
             "template": [person(320, 120, chin), person(320, 280, chin)]},
            {"name": "雙人愛心", "people": 2, "frequency": 330,
             "template": [person(215, 200, [(-.8, .6), (1.15, 1.8), (.7, -1.2), (1.15, -.45)]),
                          person(425, 200, [(-.7, -1.2), (-1.15, -.45), (.8, .6), (-1.15, 1.8)])]},
            {"name": "四人展臂", "people": 4, "frequency": 440,
             "template": [person(320, 125, [(-1.2, -.2), (-2.1, -.7), (1.2, -.2), (2.1, -.7)]),
                          person(255, 220, [(-1, -.7), (-1.4, -1.5), (-.2, .6), (.2, 1.3)]),
                          person(385, 220, [(.2, .6), (-.2, 1.3), (1, -.7), (1.4, -1.5)]),
                          person(320, 285, [(-.7, .7), (0, 1.3), (.7, .7), (0, 1.3)])]},
            {"name": "三人愛心", "people": 3, "frequency": 550,
             "template": [person(195, 180, [(-.7, .8), (.7, 1.7), (.3, -1.1), (1.1, -1.5)]),
                          person(445, 180, [(-.3, -1.1), (-1.1, -1.5), (.7, .8), (-.7, 1.7)]),
                          person(320, 350, [(-.5, .6), (.5, .1), (.5, .6), (-.5, .1)], 75)]},
            {"name": "四人探頭", "people": 4, "frequency": 660,
             "template": [person(210 + i * 60, 150 + i * 22, neutral) for i in range(4)]},
        ],
    }


if __name__ == "__main__":
    path = Path(__file__).with_name("config.json")
    if path.exists():
        raise SystemExit("config.json 已存在。請先備份後再重建。")
    path.write_text(json.dumps(defaults(), ensure_ascii=False, indent=2), encoding="utf-8")
