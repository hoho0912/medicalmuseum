"""서울 전체에 맞춘 1903년 지도에서 병원 둘레를 잘라 out/intro_1903/map1903.png 로 둔다(0.8 m/화소, 왼쪽 위 (-1300, 1500), 원점은 본관)."""
import pathlib
from PIL import Image
from pyproj import Transformer
Image.MAX_IMAGE_PIXELS = None
ROOT = pathlib.Path(__file__).resolve().parents[2]
E0, N0 = Transformer.from_crs(4326, 5186, always_xy=True).transform(126.998964, 37.578438)
i = Image.open(ROOT / 'sources/external_staging/keijo1903_seoul_20261230/keijo1903_seoul_tps_epsg5186.tif').convert('RGB')
px = lambda x, y: (round((E0 + x - 196150) / .8), round((555750 - (N0 + y)) / .8))
(ROOT / 'out/intro_1903').mkdir(parents=True, exist_ok=True)
i.crop((*px(-1300, 1500), *px(1300, -1300))).save(ROOT / 'out/intro_1903/map1903.png')
