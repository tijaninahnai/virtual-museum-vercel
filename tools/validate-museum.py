#!/usr/bin/env python3
import json
import math
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
museum = root / "museum"
data = json.loads((museum / "data" / "rooms.json").read_text())
rooms = {r["id"]: r for r in data["rooms"]}
errors = []

if len(rooms) != len(data["rooms"]):
    errors.append("duplicate room ids")
if data.get("start") not in rooms:
    errors.append(f"start room {data.get('start')} does not exist")

capacities = {
    "terminal": 5, "bromo": 6, "north-gallery": 12,
    "ijen": 6, "tumpak": 14, "barelang": 12,
    "mall": 21, "prambanan": 6,
}

def contains(room, x, z):
    if room.get("outline"):
        inside = False
        points = room["outline"]
        for i, (ax, az) in enumerate(points):
            bx, bz = points[i - 1]
            if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
                inside = not inside
        return inside
    return any(
        abs(x - r["x"]) <= r["w"] / 2 and abs(z - r["z"]) <= r["d"] / 2
        for r in room.get("shape", [])
    )

def distance_to_edge(room, x, z):
    points = room.get("outline")
    if points:
        edges = zip(points, points[1:] + points[:1])
    else:
        edges = []
        for r in room.get("shape", []):
            x0, x1 = r["x"] - r["w"] / 2, r["x"] + r["w"] / 2
            z0, z1 = r["z"] - r["d"] / 2, r["z"] + r["d"] / 2
            edges.extend([((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)),
                          ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))])
    nearest = math.inf
    for (ax, az), (bx, bz) in edges:
        dx, dz = bx - ax, bz - az
        length = dx * dx + dz * dz
        t = 0 if length == 0 else max(0, min(1, ((x - ax) * dx + (z - az) * dz) / length))
        nearest = min(nearest, math.hypot(x - ax - t * dx, z - az - t * dz))
    return nearest

for rid, room in rooms.items():
    if len(room.get("frames", [])) != capacities.get(rid, len(room.get("frames", []))):
        errors.append(f"{rid}: expected {capacities[rid]} frames, found {len(room.get('frames', []))}")
    spawn = room.get("spawn")
    if not spawn:
        errors.append(f"{rid}: missing spawn")
    elif not contains(room, spawn["x"], spawn["z"]):
        errors.append(f"{rid}: spawn is outside its footprint")
    for door in room.get("doors", []):
        if door["to"] not in rooms:
            errors.append(f"{rid}: door points to missing room {door['to']}")
        elif not contains(rooms[door["to"]], door["spawn"]["x"], door["spawn"]["z"]):
            errors.append(f"{rid}: door arrival is outside {door['to']}")
        if distance_to_edge(room, door["x"], door["z"]) > 0.51:
            errors.append(f"{rid}: door at ({door['x']}, {door['z']}) is not on an outer wall")
    for frame in room.get("frames", []):
        if not contains(room, frame["x"], frame["z"]):
            errors.append(f"{rid}: frame is outside its footprint")
    for section in ("objects", "props"):
        for obj in room.get(section, []):
            model = obj.get("model")
            if model and not (museum / model).is_file():
                errors.append(f"{rid}: missing model {model}")
    for section in ("environment", "train"):
        model = room.get(section, {}).get("model")
        if model and not (museum / model).is_file():
            errors.append(f"{rid}: missing model {model}")
    for section in ("art", "murals"):
        for artwork in room.get(section, []):
            src = artwork.get("src")
            if src and not (museum / src).is_file():
                errors.append(f"{rid}: missing artwork {src}")
    window_src = room.get("windowView", {}).get("src")
    if window_src and not (museum / window_src).is_file():
        errors.append(f"{rid}: missing window view {window_src}")
    board = room.get("board")
    if board and board["to"] not in rooms:
        errors.append(f"{rid}: train points to missing room {board['to']}")
    elif board and not contains(rooms[board["to"]], board["spawn"]["x"], board["spawn"]["z"]):
        errors.append(f"{rid}: train arrival is outside {board['to']}")

index = json.loads((museum / "art/index.json").read_text())
for rel in index:
    if not (museum / "art" / rel).is_file():
        errors.append(f"art index missing file art/{rel}")

folder_rooms = {
    "airport": "terminal", "terminal": "terminal",
    "north": "north-gallery", "gallery": "north-gallery", "northgallery": "north-gallery",
    "tumpak": "tumpak", "sewu": "tumpak", "tumpaksewu": "tumpak",
    "bridge": "barelang", "barelang": "barelang",
    "kawah": "ijen", "ijen": "ijen", "bromo": "bromo",
    "mall": "mall", "shopping": "mall", "cinema": "mall", "bowling": "mall",
    "ice": "mall", "rink": "mall", "piste": "mall",
    "prambanan": "prambanan", "trambanan": "prambanan",
}

avatars = json.loads((museum / "data" / "avatars.json").read_text())
for character in avatars.get("characters", {}).values():
    model = character.get("file")
    if model and not (museum / "models" / model).is_file():
        errors.append(f"missing avatar model models/{model}")
for accessory in avatars.get("items", {}).values():
    model = accessory.get("file")
    if model and not (museum / "models" / "attributes" / model).is_file():
        errors.append(f"missing accessory model models/attributes/{model}")

for room in rooms.values():
    room_pictures = []
    for rel in index:
        folder = rel.split("/", 1)[0] if "/" in rel else None
        if folder:
            folder = folder.lower().replace("_", "").replace("-", "")
            if folder_rooms.get(folder, folder) == room["id"]:
                room_pictures.append(rel)
        elif room["id"] in ("terminal", "north-gallery", "prambanan", "barelang", "bromo", "ijen", "mall"):
            prefix = rel.split("_", 1)[0].lower()
            aliases = {
                "terminal": {"airport", "terminal"}, "north-gallery": {"north", "gallery"},
                "prambanan": {"prambanan", "trambanan"}, "barelang": {"barelang", "bridge"},
                "bromo": {"bromo"}, "ijen": {"ijen", "kawah"}, "mall": {"mall"},
            }
            if prefix in aliases.get(room["id"], set()):
                room_pictures.append(rel)
    if len(room_pictures) > capacities.get(room["id"], len(room_pictures)):
        print(f"Warning: {room['id']} has {len(room_pictures)} pictures for {capacities[room['id']]} frames; add frames to avoid overflow.")

if errors:
    print("Museum validation failed:")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)
print("Museum validation passed")
