import colorsys
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter


def mix(left, right, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(left, right))


def hue_rgb(hue, sat):
    return tuple(round(v * 255) for v in colorsys.hsv_to_rgb(hue / 360, sat / 100, 1))


def hex_color(rgb):
    return "#%02x%02x%02x" % rgb


@lru_cache(maxsize=4)
def spectrum(width, height):
    width, height = max(2, width), max(2, height)
    small = Image.new("RGB", (240, 48))
    small.putdata([hue_rgb(x * 360 / 239, 100 - y * 94 / 47) for y in range(48) for x in range(240)])
    return small.resize((width, height), Image.Resampling.BILINEAR)


def bulb_art(tint, intensity):
    bulb = Image.new("RGBA", (220, 296))
    pixels = bulb.load()
    for y in range(20, 211):
        if y < 107:
            radius = 76 * math.sqrt(max(0, 1 - ((y - 100) / 80) ** 2))
        elif y < 165:
            t = (y - 107) / 58
            radius = 75.7 - 25 * t**1.55
        else:
            t = (y - 165) / 46
            radius = 50.7 - 23 * (1 - (1 - t) ** 1.55)
        for x in range(math.ceil(110 - radius), int(110 + radius) + 1):
            u = (x - 110) / max(radius, 1)
            edge = math.sqrt(max(0, 1 - u * u))
            seam = 159 + 7 * (1 - u * u) - 2 * u
            if y < seam:
                bright = 0.25 + 0.44 * edge + 0.31 * math.exp(-(((x - 85) / 53) ** 2) - ((y - 74) / 67) ** 2)
                shell = mix((65, 65, 84), tint, intensity)
                white = mix((123, 125, 144), (255, 254, 251), min(1, intensity * 1.5))
                col = mix(tuple(round(v * 0.50) for v in shell), mix(shell, white, 0.075), bright)
                rim = 0.40 * math.exp(-(((abs(u) - 0.95) / 0.045) ** 2))
                col = mix(col, (255, 242, 229), rim)
            else:
                sheen = min(1, 0.20 + 0.55 * edge + 0.22 * math.exp(-(((u + 0.4) / 0.3) ** 2)))
                col = mix((45, 44, 57), (225, 222, 228), sheen)
                if y - seam < 2:
                    col = mix(col, (37, 34, 53), 0.45)
            pixels[x, y] = (*col, 255)
    draw = ImageDraw.Draw(bulb)
    draw.rounded_rectangle((83, 208, 137, 250), radius=7, fill="#525365")
    for i in range(4):
        y = 211 + i * 10
        draw.rounded_rectangle((83 + i, y, 137 - i, y + 7), radius=3, fill="#79798a")
        draw.line((87 + i, y + 2, 131 - i, y + 1), fill="#c3c1ca", width=2)
        draw.line((87 + i, y + 6, 132 - i, y + 4), fill="#363545", width=2)
    draw.polygon([(88, 250), (132, 250), (122, 260), (99, 260)], fill="#393947")
    draw.rounded_rectangle((100, 256, 122, 264), radius=4, fill="#888693")
    return bulb.crop((30, 17, 191, 267))


@lru_cache(maxsize=1)
def glass_layers():
    return bulb_art((0, 0, 0), 1), bulb_art((255, 255, 255), 1)


@lru_cache(maxsize=10)
def backdrop(width):
    height = 340
    size = (max(2, width // 5), 68)
    mask = Image.new("L", size)
    mask.putdata(
        [
            round(255 * math.exp(-(((x - size[0] / 2) / 23) ** 2) - ((y - 29) / 23) ** 2))
            for y in range(68)
            for x in range(size[0])
        ]
    )
    base = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        draw.line((0, y, width, y), fill=mix((41, 37, 53), (24, 23, 33), y / height))
    return base, mask.resize(base.size, Image.Resampling.BICUBIC)


@lru_cache(maxsize=10)
def stage(tint, level, lit, width=640):
    intensity = (0.16 + 0.84 * level / 100) if lit else 0.015
    background, halo = backdrop(width)
    scene = Image.composite(
        Image.new("RGB", background.size, tint), background, halo.point(lambda n: round(n * intensity * 0.48))
    ).convert("RGBA")
    dark, bright = glass_layers()
    tone = tuple(round(channel * (0.38 + 0.62 * intensity)) for channel in tint)
    channels = [
        Image.blend(dark.getchannel(ch), bright.getchannel(ch), value / 255) for ch, value in zip("RGB", tone)
    ]
    bulb = Image.merge("RGBA", (*channels, dark.getchannel("A")))
    if not lit:
        bulb = Image.blend(Image.new("RGBA", bulb.size, (28, 28, 38, 255)), bulb, 0.55)
        bulb.putalpha(dark.getchannel("A"))
    left, top = (width - bulb.width) // 2, (scene.height - bulb.height) // 2
    reflection = Image.new("RGBA", scene.size)
    draw = ImageDraw.Draw(reflection)
    draw.ellipse(
        (width // 2 - 46, scene.height - 30, width // 2 + 46, scene.height - 24),
        fill=(*tint, round(75 * intensity)),
    )
    scene = Image.alpha_composite(scene, reflection.filter(ImageFilter.GaussianBlur(7)))
    scene.alpha_composite(bulb, (left, top))
    return scene.convert("RGB")


def logo():
    img = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((2, 2, 94, 94), radius=27, fill="#ad9aff", outline="#d1c4ff", width=3)
    draw.arc((29, 19, 67, 59), 143, 397, fill="#242039", width=6)
    draw.line([(32, 51), (40, 62), (56, 62), (64, 51)], fill="#242039", width=5)
    draw.line((41, 70, 55, 70), fill="#242039", width=5)
    draw.line((45, 77, 51, 77), fill="#242039", width=4)
    return img
