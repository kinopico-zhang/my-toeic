"""一次性生成 My TOEIC 图标 (品牌色靛蓝 #4338CA + 白色 T 字形 + 翻卡下划线)。

产出四枚 PNG (RGB 无 alpha, 与家族同规矩: apple-touch-icon 180 / icon-192 /
icon-512 / favicon-32) + favicon.svg, 落两处:
    app/home/static/     独立部署的根 scope 页面 (登录/账号管理等)
    app/toeic/static/    /toeic scope 的 manifest 图标

与家族其它应用的图标字节互异 (根仓 test_app_icons 钉着)。字体用系统
DejaVu Serif Bold —— 生成环境的字体变了须重跑本脚本并提交新图标。
"""
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
BRAND = (67, 56, 202)          # #4338CA 靛蓝 (家族红黑之外)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
TARGETS = (REPO / "app" / "home" / "static",
           REPO / "app" / "toeic" / "static")

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" fill="#4338CA"/>
<text x="32" y="40" font-family="serif" font-weight="bold" font-size="34"
 fill="#fff" text-anchor="middle">T</text>
<rect x="18" y="46" width="28" height="4" rx="2" fill="#fff" opacity="0.9"/>
</svg>
"""


def _glyph(size: int) -> Image.Image:
    """满幅品牌色 + 白色 T + 下划线 (翻卡提示)。"""
    im = Image.new("RGB", (size, size), BRAND)
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, int(size * 0.52))
    bbox = draw.textbbox((0, 0), "T", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    # T 的视觉重心偏上, 纵向整体上移给下划线留位
    x = (size - tw) / 2 - bbox[0]
    y = (size - th) / 2 - bbox[1] - size * 0.06
    draw.text((x, y), "T", font=font, fill=(255, 255, 255))
    bar_h = max(2, round(size * 0.055))
    bar_w = round(size * 0.44)
    draw.rounded_rectangle(
        ((size - bar_w) / 2, y + th + size * 0.16,
         (size + bar_w) / 2, y + th + size * 0.16 + bar_h),
        radius=bar_h // 2, fill=(255, 255, 255))
    return im


def main() -> None:
    for target in TARGETS:
        target.mkdir(parents=True, exist_ok=True)
        _glyph(512).save(target / "icon-512.png")
        _glyph(192).save(target / "icon-192.png")
        _glyph(180).save(target / "apple-touch-icon.png")
        _glyph(32).save(target / "favicon-32.png")
        (target / "favicon.svg").write_text(SVG, encoding="utf-8")
    # home 侧的 favicon.svg 换成图标本体 (root scope 页面用)
    for name in ("icon-512.png", "icon-192.png", "apple-touch-icon.png",
                 "favicon-32.png", "favicon.svg"):
        src, dst = TARGETS[0] / name, TARGETS[1] / name
        assert src.read_bytes() == dst.read_bytes(), f"两处图标不一致: {name}"
    print("OK: 图标落两处 (home 静态 + toeic 静态), 4 PNG + favicon.svg")


if __name__ == "__main__":
    main()
