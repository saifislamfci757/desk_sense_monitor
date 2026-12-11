"""Code-native Desk Sense brand mark, rendered at high resolution for crisp icons."""
from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent / 'assets'

def logo(size=256):
    scale = 4
    # Render geometry at 4x then downsample; no fonts or external assets required.
    canvas = Image.new('RGBA', (512 * scale, 512 * scale))
    d = ImageDraw.Draw(canvas)
    def box(coords):
        return tuple(int(v * scale) for v in coords)
    def rounded(coords, radius, fill, outline=None, width=1):
        d.rounded_rectangle(box(coords), radius * scale, fill, outline, width * scale)
    def line(points, fill, width):
        d.line([(int(x * scale), int(y * scale)) for x, y in points], fill=fill, width=width * scale, joint='curve')
    rounded((8, 8, 504, 504), 112, '#0c1727')
    rounded((21, 21, 491, 491), 101, '#102337', '#263d51', 2)
    rounded((86, 105, 426, 352), 34, '#142e40', '#77eed0', 15)
    line([(256, 355), (256, 398)], '#77eed0', 15)
    rounded((199, 393, 313, 407), 7, '#77eed0')
    d.ellipse(box((227, 145, 285, 203)), fill='#f0faf8')
    # Upright figure, relaxed shoulders, base aligned with the screen.
    line([(207, 303), (220, 239), (237, 226), (275, 226), (292, 239), (305, 303)], '#77eed0', 17)
    line([(256, 233), (256, 297)], '#f0faf8', 17)
    rounded((196, 299, 316, 313), 7, '#77eed0')
    # Small precision/status light.
    d.ellipse(box((383, 124, 397, 138)), fill='#a7f9dd')
    return canvas.resize((size, size), Image.Resampling.LANCZOS)

if __name__ == '__main__':
    ASSETS.mkdir(exist_ok=True)
    logo(1024).save(ASSETS / 'logo.png')
    logo(256).save(ASSETS / 'app.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
