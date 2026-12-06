import sys, numpy as np
from PIL import Image, ImageFilter
def bloom(path, out, thr=0.62, amt=0.55):
    im = Image.open(path).convert('RGB'); a = np.asarray(im).astype(np.float32) / 255
    lum = a.max(-1, keepdims=True)
    br = np.clip((lum - thr) / (1 - thr), 0, 1) * a
    bi = Image.fromarray((br * 255).astype(np.uint8))
    acc = np.zeros_like(a)
    for r, w in ((4, 0.5), (12, 0.35), (32, 0.3)):
        acc += np.asarray(bi.filter(ImageFilter.GaussianBlur(r * im.width / 900))).astype(np.float32) / 255 * w
    o = 1 - (1 - a) * (1 - np.clip(acc * amt * 1.6, 0, 1))
    Image.fromarray((np.clip(o, 0, 1) * 255).astype(np.uint8)).save(out)
if __name__ == '__main__':
    ins = sys.argv[1:-1]; out = sys.argv[-1]
    ims = []
    for p in ins:
        bloom(p, p.replace('.png', '_b.png')); ims.append(Image.open(p.replace('.png', '_b.png')))
    H = max(i.height for i in ims)
    ims = [i.resize((int(i.width * H / i.height), H)) for i in ims]
    c = Image.new('RGB', (sum(i.width for i in ims), H)); x = 0
    for i in ims: c.paste(i, (x, 0)); x += i.width
    c.save(out)
