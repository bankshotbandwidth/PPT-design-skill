"""Development only. Refresh the single offline sheet from actual ppt example output."""
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.core.design_examples import lookup_examples
from scripts.core.renderer_html import render_deck_screenshots
from scripts.core.skeleton_expander import compile_blueprint_to_pptd

# Keys are the exact names accepted by the CLI. No separate slide templates.
NAMES = ("split_overlay", "top_bottom_editorial", "cover_editorial",
         "center_poster", "canvas", "type_overlay",
         "panorama", "contour", "callouts",
         "isometric", "number_backdrop", "before_after",
         "classic_line", "image_left", "banner_echo")
OUTPUT = ROOT / "assets/themes/design_gallery.jpg"


def build():
    w, h, pad, label = 432, 243, 16, 41
    font = ImageFont.truetype(str(ROOT / "assets/fonts/13-Noto-Sans-SC.ttf"), 21)
    sheet = Image.new("RGB", (3*(w+pad)+pad, ((len(NAMES)+2)//3)*(h+label+pad)+pad), "#E8EDF2")
    draw = ImageDraw.Draw(sheet)
    examples = lookup_examples(ROOT, list(NAMES))
    (ROOT / "workspace").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "workspace") as temp:
        for i, key in enumerate(NAMES):
            base = Path(temp) / key
            base.mkdir()
            src = base / "page.yaml"
            src.write_text(yaml.safe_dump(examples[key]["blueprint"], allow_unicode=True), encoding="utf8")
            report = {}
            deck = compile_blueprint_to_pptd(src, base / "deck", report=report)
            if report.get("missing_media") or report.get("truncated_details"):
                raise ValueError(key)
            result = render_deck_screenshots(deck, base / "preview", scale=1, make_sheet=False)
            if result["external_urls_blocked"]:
                raise ValueError(key)
            x, y = pad + i % 3*(w+pad), pad + i // 3*(h+label+pad)
            with Image.open(result["pages"][0]) as page:
                sheet.paste(page.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), (x,y))
            draw.rectangle((x,y+h,x+w-1,y+h+label-1), "#13243A")
            draw.text((x+13, y+h+4), key, font=font, fill="white")
    sheet.save(OUTPUT, quality=90, optimize=True, subsampling=0)


if __name__ == "__main__":
    build()
