"""Draws assets/icon.ico: a golden grid-snake with a blue powerfruit."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets"


def draw(size: int = 256) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, s - 4, s - 4], radius=s // 5, fill=(28, 31, 40, 255),
                        outline=(242, 200, 75, 255), width=max(2, s // 28))
    g = s / 8  # 8x8 drawing grid
    # snake path through grid points (col, row)
    path = [(1.5, 6.5), (1.5, 4.5), (3.5, 4.5), (3.5, 2.5), (6.5, 2.5)]
    w = int(g * 0.95)
    pts = [(x * g, y * g) for x, y in path]
    d.line(pts, fill=(201, 154, 28, 255), width=w + max(2, s // 40), joint="curve")
    d.line(pts, fill=(242, 200, 75, 255), width=w, joint="curve")
    for x, y in pts[1:-1]:
        r = w / 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=(242, 200, 75, 255))
    # head
    hx, hy = pts[-1]
    r = g * 0.72
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(250, 246, 235, 255))
    e = g * 0.16
    d.ellipse([hx + r * 0.15 - e, hy - r * 0.35 - e, hx + r * 0.15 + e, hy - r * 0.35 + e],
              fill=(20, 20, 26, 255))
    # fruit
    fx, fy, fr = 5.6 * g, 5.6 * g, g * 0.75
    d.ellipse([fx - fr, fy - fr, fx + fr, fy + fr], fill=(85, 180, 255, 255))
    d.ellipse([fx - fr * 0.45, fy - fr * 0.6, fx - fr * 0.05, fy - fr * 0.2],
              fill=(200, 235, 255, 255))
    d.polygon([(fx, fy - fr), (fx + fr * 0.7, fy - fr * 1.5), (fx + fr * 0.2, fy - fr * 0.9)],
              fill=(67, 196, 99, 255))
    return img


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    big = draw(256)
    big.save(OUT / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32),
                                      (16, 16)])
    big.save(OUT / "icon.png")
    print("wrote", OUT / "icon.ico")
