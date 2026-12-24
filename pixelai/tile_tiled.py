"""Export a finite orthogonal Tiled map with editable tile IDs and prop overlay."""

import json
from PIL import Image, ImageChops


def export(out, scene, texture, ids, n, road_ids):
    width, height = len(ids[0]), len(ids)
    layers = []
    tilesets = []
    composed = Image.new("RGBA", scene.size)

    def tiles(name, image, grid, first, skip_zero):
        columns = image.width // n
        tilesets.append(
            dict(
                firstgid=first,
                name=name,
                image=name + ".png",
                imagewidth=image.width,
                imageheight=image.height,
                columns=columns,
                tilecount=columns * (image.height // n),
                tilewidth=n,
                tileheight=n,
                spacing=0,
                margin=0,
            )
        )
        data = []
        for y, row in enumerate(grid):
            for x, k in enumerate(row):
                if skip_zero and not k:
                    data.append(0)
                    continue
                data.append(first + k)
                u, v = k % columns * n, k // columns * n
                composed.paste(image.crop((u, v, u + n, v + n)), (x * n, y * n))
        layers.append(
            dict(
                id=len(layers) + 1,
                name=name,
                type="tilelayer",
                data=data,
                width=width,
                height=height,
                opacity=1,
                visible=True,
                x=0,
                y=0,
            )
        )

    tiles("atlas", texture, ids, 1, False)
    if road_ids:
        with Image.open(out / "road.png") as road:
            tiles("road", road, road_ids, 17, True)
    different = ImageChops.difference(scene, composed)
    mask = Image.new("L", scene.size)
    for channel in different.split():
        mask = ImageChops.lighter(mask, channel)
    overlay = Image.new("RGBA", scene.size)
    overlay.paste(scene, mask=mask.point(lambda c: 255 if c else 0))
    overlay.save(out / "props.png")
    layers.append(
        dict(
            id=len(layers) + 1,
            name="Props",
            type="imagelayer",
            image="props.png",
            x=0,
            y=0,
            opacity=1,
            visible=True,
        )
    )
    data = dict(
        type="map",
        version="1.10",
        orientation="orthogonal",
        infinite=False,
        renderorder="right-down",
        width=width,
        height=height,
        tilewidth=n,
        tileheight=n,
        layers=layers,
        tilesets=tilesets,
        nextlayerid=len(layers) + 1,
        nextobjectid=1,
    )
    (out / "level.tmj").write_text(json.dumps(data, indent=2))
