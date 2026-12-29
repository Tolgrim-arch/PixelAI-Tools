@tool
extends Node2D
## Lays the tiles of this folder from a plan of letters, in the editor and while the game runs.
##
## # is a wall, . the floor, w water, v lava, o a pit. A space, and whatever is outside of the plan, is wall.
## Write in `plan` in the inspector, or call `lay(rows)` with a dungeon that your game invents. What you paint by hand stays
## until the plan changes. Made with PixelAI-Tools.

## A letter for each cell and a line for each row. Leave two rows of wall over every room, because its front is that tall.
@export_multiline var plan := "":
	set(value):
		plan = value
		if is_node_ready():
			lay(plan.split("\n", false))
## tileset.tres, from the folder of this script.
@export var tile_set: TileSet
## Another number takes other versions of the same tiles.
@export var luck := 1
## The plan that the tiles show now, so that a saved level keeps what you have painted by hand.
@export_storage var laid := ""

const RULES: JSON = preload("autotile.json")
## Cells between two equal cracks or stains. Closer than that they look like a stamp.
const APART := 7.0

var _kinds: Array[PackedStringArray] = []
var _marks := {}


func _ready() -> void:
	if plan != laid:
		lay(plan.split("\n", false))


## Paints a whole level. Each row is a text with a letter for each cell.
func lay(rows: PackedStringArray) -> void:
	_read(rows)
	laid = "\n".join(rows)
	_marks.clear()
	var columns := int(RULES.data.columns)
	var random := RandomNumberGenerator.new()
	random.seed = luck
	for layer: Dictionary in RULES.data.layers:
		var cells := _layer(layer.name.capitalize())
		cells.clear()
		for y in _kinds.size():
			for x in _kinds[y].size():
				var tile := _tile(layer.rules, x, y, random)
				if tile >= 0:
					@warning_ignore("integer_division")
					cells.set_cell(Vector2i(x, y), 0, Vector2i(tile % columns, tile / columns))


## What a cell is: wall, floor, water, lava or pit.
func kind_at(cell: Vector2i) -> String:
	if _kinds.is_empty():
		_read(laid.split("\n", false))
	if cell.y < 0 or cell.y >= _kinds.size() or cell.x < 0 or cell.x >= _kinds[cell.y].size():
		return "wall"
	return _kinds[cell.y][cell.x]


func _read(rows: PackedStringArray) -> void:
	var letters: Dictionary = RULES.data.letters
	_kinds.clear()
	for row in rows:
		var kinds := PackedStringArray()
		for letter in row:
			kinds.append(letters.get(letter, "wall"))
		_kinds.append(kinds)


func _tile(rules: Dictionary, x: int, y: int, random: RandomNumberGenerator) -> int:
	var rule = rules.get(kind_at(Vector2i(x, y)))
	if rule == null:
		return -1
	var answer := 0
	for bit in rule.near.size():
		if kind_at(Vector2i(x + int(rule.near[bit][0]), y + int(rule.near[bit][1]))) in rule.asks:
			answer |= 1 << bit
	var which := int(rule.table[answer])
	if which < 0:
		return -1
	var choice: Dictionary = rule.choices[which]
	var version: Array = choice.versions[_version(choice, Vector2(x, y), random)]
	var wide := int(choice.wide)
	return int(version[(y * wide + x % wide) % version.size()])


func _version(choice: Dictionary, cell: Vector2, random: RandomNumberGenerator) -> int:
	var often: float = choice.weights.max()
	var number := random.rand_weighted(PackedFloat32Array(choice.weights))
	if choice.weights[number] == often or int(choice.wide) > 1:
		return number
	var places: Array = _marks.get_or_add(choice.versions[number][0], [])
	for place: Vector2 in places:
		if place.distance_to(cell) < APART:
			return choice.weights.find(often)
	places.append(cell)
	return number


func _layer(title: String) -> TileMapLayer:
	var found := get_node_or_null(title) as TileMapLayer
	if found == null:
		found = TileMapLayer.new()
		found.name = title
		add_child(found)
	found.tile_set = tile_set
	return found
