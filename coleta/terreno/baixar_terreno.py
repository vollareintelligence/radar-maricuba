"""Baixa relevo e mapas de Maricá no formato do Paper Terrain (MIT, Alexander Chen).

Relevo: AWS Terrain Tiles (formato terrarium; SRTM/Copernicus, cobertura mundial, uso livre).
Mapas:  Sentinel-2 cloudless 2016 (EOX, CC BY 4.0) e OpenStreetMap (ODbL, crédito obrigatório).
Saída:  site/terreno/places/marica-rj/assets/
"""
import io, math, json, sys, time
from pathlib import Path
import requests
from PIL import Image

LAT, LON, HALF_KM, ZOOM_DEM = -22.92, -42.853, 17.0, 11
SAIDA = Path('site/terreno/places/marica-rj/assets')
UA = {'User-Agent': 'LupaMarica/1.0 (prototipo terreno 3D; contato: https://lupamarica.com)'}
R = 6378137.0

def tilef(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y

def get(url, tent=4):
    for i in range(tent):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200 and r.content:
                return r.content
            print(f'  {r.status_code} {url}')
        except requests.RequestException as e:
            print(f'  erro {e} {url}')
        time.sleep(2 * (i + 1))
    raise SystemExit(f'Falhou: {url}')

def relevo():
    fx, fy = tilef(LAT, LON, ZOOM_DEM)
    tx, ty = int(fx), int(fy)
    for dy in range(3):
        for dx in range(3):
            b = get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{ZOOM_DEM}/{tx-1+dx}/{ty-1+dy}.png')
            (SAIDA / f'terrarium_{dx}_{dy}.png').write_bytes(b)
    m_px = 2 * math.pi * R * math.cos(math.radians(LAT)) / (256 * 2 ** ZOOM_DEM)
    pinPx, pinPy = (fx - (tx - 1)) * 256, (fy - (ty - 1)) * 256
    margem = HALF_KM * 1000 / m_px
    assert margem <= pinPx <= 768 - margem and margem <= pinPy <= 768 - margem, 'halfKm sai do mosaico'
    cx = math.radians(LON) * R
    cy = math.log(math.tan(math.pi / 4 + math.radians(LAT) / 2)) * R
    h = HALF_KM * 1000 / math.cos(math.radians(LAT))
    meta = {'lat': LAT, 'lon': LON, 'halfKm': HALF_KM, 'zoom': ZOOM_DEM, 'tx': tx, 'ty': ty,
            'pinPx': pinPx, 'pinPy': pinPy, 'mPerPx': m_px, 'bbox3857': [cx - h, cy - h, cx + h, cy + h]}
    (SAIDA / 'meta.json').write_text(json.dumps(meta, indent=2))
    print('Relevo: 9 blocos OK; meta.json gravado')
    return meta

def mapa(meta, modelo, z, nome, ext='png'):
    x0, y0, x1, y1 = meta['bbox3857']
    mundo = 2 * math.pi * R
    px = lambda mx: (mx + mundo / 2) / mundo * 256 * 2 ** z
    py = lambda my: (mundo / 2 - my) / mundo * 256 * 2 ** z
    gx0, gx1, gy0, gy1 = px(x0), px(x1), py(y1), py(y0)
    tx0, tx1, ty0, ty1 = int(gx0 // 256), int(gx1 // 256), int(gy0 // 256), int(gy1 // 256)
    tela = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    n = 0
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            img = Image.open(io.BytesIO(get(modelo.format(z=z, x=tx, y=ty)))).convert('RGB')
            tela.paste(img.resize((256, 256)), ((tx - tx0) * 256, (ty - ty0) * 256))
            n += 1
            time.sleep(0.15)   # educado com o servidor
    corte = tela.crop((round(gx0 - tx0 * 256), round(gy0 - ty0 * 256), round(gx1 - tx0 * 256), round(gy1 - ty0 * 256)))
    (SAIDA / 'layers/historical').mkdir(parents=True, exist_ok=True)
    corte.resize((2048, 2048), Image.LANCZOS).save(SAIDA / 'layers/historical' / nome, 'WEBP', quality=82)
    print(f'Mapa {nome}: {n} blocos z{z}')

if __name__ == '__main__':
    SAIDA.mkdir(parents=True, exist_ok=True)
    meta = relevo()
    mapa(meta, 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg', 13, 'satelite_2016.webp')
    mapa(meta, 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', 13, 'osm_modern.webp')
