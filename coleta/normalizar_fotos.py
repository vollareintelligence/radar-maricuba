"""Padroniza as fotos dos vereadores (site/fotos) a partir dos originais (dados/fotos_originais).

1. Corta bordas brancas lisas (recortes que vieram do portal).
2. Acha o rosto (OpenCV, Haar) e enquadra todos na mesma escala: rosto com ~34% da altura,
   centro do rosto a ~40% do topo. Quadrado de 480 px.
3. Se não achar rosto, faz recorte central-superior.
Uso (uma vez, ou quando entrar foto nova): python coleta/normalizar_fotos.py
Requer: pip install "opencv-python-headless<5" (o 5.x não traz os detectores Haar)
"""
from pathlib import Path
import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
ORIG, DEST = RAIZ / 'dados' / 'fotos_originais', RAIZ / 'site' / 'fotos'
LADO, ROSTO, CENTRO_Y = 480, 0.34, 0.40
cascata = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')


def tirar_bordas(img, lim=243, frac=0.985):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    claro = g >= lim
    linhas = np.where(claro.mean(axis=1) < frac)[0]
    cols = np.where(claro.mean(axis=0) < frac)[0]
    if len(linhas) and len(cols):
        img = img[linhas[0]:linhas[-1] + 1, cols[0]:cols[-1] + 1]
    return img


def rosto(img):
    g = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    fs = cascata.detectMultiScale(g, scaleFactor=1.05, minNeighbors=6, minSize=(int(img.shape[1] * .15),) * 2)
    h = img.shape[0]
    fs = [r for r in fs if r[1] + r[3] / 2 < 0.55 * h]          # rosto fica na metade de cima (evita gravata/camisa)
    return max(fs, key=lambda r: r[2] * r[3]) if len(fs) else None


def altura_sem_recorte(img, lim=252):
    """Algumas fotos têm um retângulo branco puro no canto inferior direito (recorte do portal).
    Linha com recorte: borda direita branca pura e, logo à esquerda, roupa (escura).
    Devolve a altura útil acima do recorte (sobe no máximo 25% da foto)."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    canto = (g[:, int(w * 0.93):] >= lim).mean(axis=1)
    faixa = (g[:, int(w * 0.70):int(w * 0.85)] >= 200).mean(axis=1)
    linha_recorte = (canto > 0.95) & (faixa < 0.3)
    y = h
    while y > h * 0.75 and (linha_recorte[y - 1] or (y > h - 4)):
        y -= 1
    return y if h - y >= 6 and linha_recorte[h - 6:h].mean() > 0.5 else h


def enquadrar(img):
    img = img[:altura_sem_recorte(img)]
    h, w = img.shape[:2]
    r = rosto(img)
    if r is None:
        lado = min(h, w)
        x0, y0 = (w - lado) // 2, 0
    else:
        x, y, fw, fh = r
        lado = int(min(fh / ROSTO, h, w))
        cx, cy = x + fw / 2, y + fh / 2
        x0 = int(np.clip(cx - lado / 2, 0, w - lado))
        y0 = int(np.clip(cy - CENTRO_Y * lado, 0, h - lado))
    corte = img[y0:y0 + lado, x0:x0 + lado]
    interp = cv2.INTER_AREA if lado >= LADO else cv2.INTER_LANCZOS4
    return cv2.resize(corte, (LADO, LADO), interpolation=interp), r is not None


def main():
    DEST.mkdir(exist_ok=True)
    sem = []
    for f in sorted(ORIG.glob('*.jpg')):
        img = tirar_bordas(cv2.imread(str(f)))
        out, achou = enquadrar(img)
        if not achou:
            sem.append(f.name)
        cv2.imwrite(str(DEST / f.name), out, [cv2.IMWRITE_JPEG_QUALITY, 86])
    print(f'FOTOS: {len(list(ORIG.glob("*.jpg")))} padronizadas; sem rosto detectado: {sem or "nenhuma"}')


if __name__ == '__main__':
    main()
