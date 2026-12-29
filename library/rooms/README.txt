A DUNGEON IN TILES

tileset.png       floors, walls, kerbs, shades and liquids, 16 tiles across
props/            every prop in a file of its own; NAME_strip8.png holds the frames of those that move
level.tmx         an example for Tiled, with tileset.tsx and props.tsx
level.tscn        the same level for Godot 4.3 or later, with tileset.tres
room_painter.gd   lays the tiles from a plan of letters in Godot
autotile.json     the rules that choose each tile, for any other engine
plan.txt          the plan of the example

THE PLAN
One letter for each cell: # wall, . floor, w water, v lava, m swamp, i ice, o pit. Outside of the plan everything is wall.
Leave two rows of wall over a room, because the front of a wall is taller than a cell.

TILED
Open level.tmx. Its layers go one over the other: ground, edges (the kerbs of water and pits), shade, and then the props.
The class of a tile says what it is, and its collision shape what stops a walker.

GODOT
Copy the folder into your project and open level.tscn. Change "plan" in the inspector and the tiles lay themselves again.
A game that invents its dungeons calls lay(rows) on the same node, with one text for each row.
Walls are in physics layer 1, and water, lava and pits in layer 2. kind_at(cell) says what a cell is.
"Dark" is the darkness of the level: hide it, and the lights of the props, for a level in full light.

ANY OTHER ENGINE
Do this for each layer of autotile.json, from the first to the last, in every cell of the plan:
1. kind = letters[letter of the cell], and rule = rules[kind]. Without a rule the layer draws nothing there.
2. answer = 0. For each i, look at the cell that is near[i] = [columns to the right, rows down] away: if its kind is in asks, add 2^i.
3. which = table[answer]. -1 draws nothing.
4. version = one of choices[which].versions, by luck, as often as its weight says. The rare ones are cracks and stains: keep equal ones 7 cells apart.
5. tile = version[(row * wide + column % wide) % length of version].
6. Draw the tile at column (tile % columns) and row (tile / columns) of tileset.png.
In Tiled and Godot water and lava move by themselves; tileset.tsx has the frames of each tile.
