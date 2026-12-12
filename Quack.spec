"""Build a standalone Windows app with the same duck icon as the Today window."""
from pathlib import Path

from PIL import Image

icon = Path(workpath) / "duck.ico"
with Image.open("assets/ducky_2_spritesheet.png") as sheet:
    duck = sheet.crop((0, 0, 32, 32))
    duck.resize((256, 256), Image.Resampling.NEAREST).save(icon)

app = Analysis(["quack/__main__.py"], pathex=[SPECPATH], datas=[("assets", "assets")])
exe = EXE(
    PYZ(app.pure),
    app.scripts,
    app.binaries,
    app.datas,
    name="Quack",
    console=False,
    upx=False,
    icon=str(icon),
)
