# Virtual Museum

The room layout, doors, frames and special exhibits are data-driven from
`museum/data/rooms.json`. The character scale and accessory fit data are in
`museum/data/avatars.json`.

## Run it

Browsers block the JSON, images and models when you open index.html directly. Serve the folder instead:

From the repository root:

    python3 -m http.server 8000 --directory museum

Or, from this `museum/` folder:

    python3 -m http.server 8000

If port 8000 is already in use, stop the existing server with Ctrl+C before starting another.

## Folders

- `art/<room-id>/`: paintings, photos and videos (.jpg, .jpeg, .png, .webp, .gif, .mp4 or .webm). `art/sunset-view.jpg` is the Terminal window view.
- `models/`: .glb files, including `Tijani.glb` and `aulia.glb` for visitors.
- `data/rooms.json`: defines every room. Most content changes happen here.
- `data/avatars.json`: avatar scales, recolourable meshes and accessory fits.
- `js/` and `css/`: the code. You shouldn't need to edit these to add content.

## Selfie camera

Open **Items** and choose **Open selfie camera** to pose with the phone, switch between
visitor and phone perspectives, and take screenshots of the museum scene. Photos stay
in the on-screen gallery for the current visit; select a thumbnail to download it.

## Add artwork

Put images or videos in `museum/art/<room-id>/`, then run these commands from the repository root:

    python3 tools/build-art-index.py
    python3 tools/validate-museum.py

Images fill their room's frames alphabetically. The validator reports pictures that exceed a room's frame capacity, so add frames in `data/rooms.json` rather than silently losing artwork.

## Room shapes

A room's `shape` is a list of rectangles `{ "x", "z", "w", "d" }`. `x` and `z` are the centre, `w` is the width along x, `d` is the depth along z, all in whole metres.

- Rectangle 12 by 40 (the Terminal): `[{ "x": 0, "z": 0, "w": 12, "d": 40 }]`
- L shape, 16 by 16 with an 8 by 8 arm off the north end of the east side:
  `[{ "x": 0, "z": 0, "w": 16, "d": 16 }, { "x": 12, "z": -4, "w": 8, "d": 8 }]`

Walls are built around the outside automatically. They are 0.3 m thick and stand just inside the outer edge, so place art about 0.4 m in from the edge.

## Doors

- `x`, `z`: a point near the doorway. The nearest outer wall is used and the door snaps onto it.
- `to`: id of the room it leads to
- `label`: sign above the doorway
- `spawn`: where the visitor appears in the target room. `yaw` sets the facing direction (0 faces -z, 3.1416 faces +z).
- `radius` (optional, default 1): how close the visitor must walk to trigger it

## Glazing (windows)

`glazing` is a list of glass sections on one wall: `side` (north, south, east or west), `from` and `to` along that wall, `panel` (width of each pane) and `post` (width of the thin posts between panes). The solid wall stays wherever there is no glazing, so you can put doors there.

`windowView` sets the picture seen through the glass: `src` is the file and `repeatEvery` is how many metres one copy covers.

## Conveyors (moving walkways)

`conveyors`: `x`, `z`, `w` (width), `d` (length), `speed` (m/s, along +z). The surface scrolls and carries the visitor. Set `speed` to 0 for a still walkway.

## Signs

`signs`: `text`, `x`, `y`, `z`, `ry` (which way it faces, same as art), `w`, `h` in metres.

## Art, objects and platforms

Art (`art`): `type` is `"image"` or `"video"`, `src` is the file under `art/`, `title` is shown in the viewer, `x`, `y`, `z` is the position (`y` is the centre height, 1.8 is eye level), `ry` is the rotation so the piece faces into the room (north wall 0, south wall 3.1416, east wall -1.5708, west wall 1.5708), and `w` is the width in metres.

Objects (`objects`): `model` is the .glb path, `title`, `x`, `z`, `ry` (turn), and either `length` (fits the largest side, good for planes) or `height`. `base` (optional) is a platform `{ w, d, h, color }` the object stands on. Objects and platforms block walking.

## Lighting

In `rooms.json`:
- `lighting.exposure`: overall brightness (top level)
- `lighting.fill`: soft general light (top level)
- per room `theme`: `ambient` (base light), `roomLight` (ceiling point lights), `spot` (art spotlights), `objectSpot` (object spotlights), `dust` (drifting dust motes, 0 to turn off), `tiles` (true for a tiled floor)

## Characters

The customizer uses the improved Tijani and Aulia models. Their exact scale, recolourable meshes and accessory placements are maintained in `data/avatars.json`.

## Murals, mist and fog

- `murals`: a picture on a wall, cropped to fill `w` by `h` metres (`x`, `y`, `z`, `ry` as for art). Unlit, so it keeps its colours.
- `theme.mist`: number of soft cloud sprites drifting near the floor.
- `theme.background` and `theme.fog` (`color`, `near`, `far`): set the sky colour and fog for that room.

For glazing, `post: 0` removes the posts so the glass runs continuously.

## Curved walls and outlines

A room can be drawn as an `outline`: a list of `[x, z]` points going round the room. Walls follow every edge, so a curve is a run of close points (the Bromo back wall uses 17). Use `outline` instead of `shape` when you need angles or curves.

- `murals` with `chain: [first, last]` bends a picture along those outline points. `center` is the point the wall curves around, so the picture sits just inside the wall.
- Art with no `src` is a blank frame, ready for an image later.
- `theme.smoke` is the number of smoke puffs rising through the room.
- Open-air outline rooms can set `noFloor: true`; `roadway` draws a surface from width and height-matched segments, useful when the walkable ground rises or falls.
