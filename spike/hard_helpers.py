import io
import numpy as np
from PIL import Image, ImageFilter
def hard(img, seed):
    """Kopie einer Kopie, 150 dpi: starke Unschärfe, Rauschen, grobes JPEG, 2,5 Grad schief."""
    img = img.resize((img.width // 2, img.height // 2), Image.LANCZOS).rotate(2.5, resample=Image.BICUBIC, fillcolor="white").filter(ImageFilter.GaussianBlur(1.0))
    r = np.random.default_rng(seed)
    a = np.asarray(img, dtype=np.float32) * .85 + r.normal(0, 18, (img.height, img.width, 1))
    buf = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).save(buf, "JPEG", quality=25)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
