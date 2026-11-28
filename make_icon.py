"""Рисует иконку приложения (drop.ico) — синий квадрат со стрелкой «вниз, на приём»."""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = 256
BLUE = (37, 99, 235, 255)
WHITE = (255, 255, 255, 255)

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=56, fill=BLUE)

# стрелка вниз
x = S // 2
d.rounded_rectangle([x - 17, 52, x + 17, 140], radius=10, fill=WHITE)
d.polygon([(x - 52, 128), (x + 52, 128), (x, 190)], fill=WHITE)
# «подложка» — принимающая поверхность
d.rounded_rectangle([48, 200, S - 48, 216], radius=8, fill=WHITE)

path = os.path.join(HERE, "drop.ico")
img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(path)
