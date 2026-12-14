RESIM_LINKI = "test/01.png"  # Doğrudan HTTP(S) adresi veya yerel dosya
URUN_ADI = "Hediyelik Spesiyal Çikolata"

import hashlib
import io
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from urllib.request import urlopen

import cv2
import easyocr
import numpy as np
import torch
from PIL import Image, ImageOps
from transformers import AutoImageProcessor, AutoModel

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("DINO_MODEL", "facebook/dinov2-small")
NAMES = {row["maktech_no"]: row["urun_adi"]
         for row in json.loads((ROOT / "urunler.json").read_text("utf-8"))}
# Pilot eşikleri. Kosinüs benzerliği ve en yakın farklı ürünle fark.
MIN_SIM = 0.78
MIN_GAP = 0.06
OCR_MIN = 0.40
DIRECTIONS = ("on", "arka", "sol", "sag", "ust", "alt")


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    return re.sub("[^a-z0-9]", "", text)


def read_image(source):
    with Image.open(source) as image:
        if image.width * image.height > 32_000_000:
            raise ValueError("Fotoğraf 32 megapiksel sınırını aşıyor.")
        return ImageOps.exif_transpose(image).convert("RGB")


def load_photo(link):
    if isinstance(link, bytes):
        return read_image(io.BytesIO(link))
    if str(link).lower().startswith(("http://", "https://")):
        with urlopen(str(link), timeout=30) as response:
            content = response.read(20_000_001)
        if len(content) > 20_000_000:
            raise ValueError("Fotoğraf 20 MB sınırını aşıyor.")
        return read_image(io.BytesIO(content))
    return read_image(ROOT / Path(link).expanduser())


def list_files():
    pattern = re.compile(r"(\d+)_(urun|koli)_(on|arka|sol|sag|ust|alt)\.(jpg|jpeg|png|webp)", re.I)
    files = {}
    for path in sorted((ROOT / "referans").rglob("*")):
        match = pattern.fullmatch(path.name)
        if match and path.is_file():
            code, kind, direction, _ = match.groups()
            key = code, kind.lower(), direction.lower()
            if key in files or code not in NAMES:
                raise ValueError(f"Yinelenen veya katalog dışı referans: {path.name}")
            files[key] = path
    for code in NAMES:
        for kind in ("urun", "koli"):
            for direction in DIRECTIONS:
                if (code, kind, direction) not in files:
                    raise ValueError(f"Eksik referans: {code}_{kind}_{direction}")
    return list(files.values())


def label_matches(text):
    clean = normalize(text)
    hits = []
    for code, name in NAMES.items():
        tokens = re.findall(r"[^\W\d_]+", name.split("(")[0])
        if tokens and all(normalize(token) in clean for token in tokens):
            hits.append(code)
    return hits


class ProductMatcher:
    def __init__(self):
        cv2.setNumThreads(2)
        self.paths = list_files()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        if self.device == "cpu":
            torch.set_num_threads(min(4, torch.get_num_threads()))
        self.processor = AutoImageProcessor.from_pretrained(MODEL, use_fast=False)
        self.model = AutoModel.from_pretrained(MODEL).eval().to(self.device)
        self.index = self.reference_vectors()
        self.reader = easyocr.Reader(["tr", "en"], gpu=self.device == "cuda",
                                     model_storage_directory=os.getenv("OCR_MODELS"), verbose=False)

    @torch.inference_mode()
    def embed(self, images):
        batch = self.processor(images=images, return_tensors="pt").to(self.device)
        vectors = self.model(**batch).last_hidden_state[:, 0, :]
        return torch.nn.functional.normalize(vectors, dim=-1).cpu().numpy()

    def reference_vectors(self):
        digest = hashlib.sha256((MODEL + str(self.model.config._commit_hash) + "cls-v1").encode())
        for path in self.paths:
            digest.update(path.name.encode())
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        cache = ROOT / ".cache"
        cache.mkdir(exist_ok=True)
        target = cache / (digest.hexdigest() + ".npy")
        if target.exists():
            return np.load(target, allow_pickle=False)
        batches = []
        for start in range(0, len(self.paths), 8):
            photos = [read_image(path) for path in self.paths[start:start + 8]]
            batches.append(self.embed(photos))
        vectors = np.concatenate(batches)
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
            np.save(temp, vectors)
        os.replace(temp.name, target)
        return vectors

    def read_label(self, image):
        photo = image.copy()
        photo.thumbnail((1280, 1280))
        # Küçük telefon görsellerinde ince yazılara daha fazla piksel ayır.
        settings = {"canvas_size": 1280, "mag_ratio": 1.6}
        if max(photo.size) < 900:
            settings = {"canvas_size": 1500, "mag_ratio": 2,
                        "text_threshold": 0.55, "low_text": 0.3}
        findings = []
        for angle in (0, 90, 180, 270):
            view = np.asarray(photo.rotate(angle, expand=True))
            results = self.reader.readtext(view, **settings)
            lines = " ".join(text for _, text, conf in results if conf >= OCR_MIN)
            weak = " ".join(text for _, text, conf in results if 0.15 <= conf < OCR_MIN)
            hits = label_matches(lines)
            hints = label_matches(lines + " " + weak)
            findings.append((hits, lines, angle, weak, hints))
            if hits:
                break
        return max(findings, key=lambda item: (bool(item[0]), bool(item[4]), len(item[1])))

    def check(self, source, product):
        expected = next((sku for sku, name in NAMES.items()
                         if normalize(name) == normalize(product) or sku == product), None)
        if expected is None:
            raise ValueError(f"Ürün bulunamadı: {product}. urunler.json dosyasını kontrol edin.")
        photo = load_photo(source)
        views = [photo.rotate(angle, expand=True) for angle in (0, 90, 180, 270)]
        scores = (self.index @ self.embed(views).T).max(axis=1)
        top = {}
        for path, score in zip(self.paths, scores):
            code = path.name.split("_")[0]
            if code not in top or score > top[code][0]:
                top[code] = float(score), path.name
        alternatives = sorted(
            (code for code in top if code != expected),
            key=lambda code: top[code][0], reverse=True
        )[:2]
        ranking = []
        for position, code in enumerate([expected, *alternatives]):
            score, filename = top[code]
            ranking.append({
                "rol": "Kontrol edilen ürün" if position == 0 else f"{position}. alternatif",
                "maktech_no": code,
                "urun": NAMES[code],
                "benzerlik_yuzde": round(100 * max(0, min(score, 1)), 2),
                "referans": filename,
            })
        if not alternatives:
            return dict(urun=NAMES[expected], karar="Ayırt edilemedi",
                        gerekce="Katalogda karşılaştırılacak başka ürün yok.", karsilastirma=ranking)
        rival = alternatives[0]
        selected_score, reference = top[expected]
        rival_score, rival_reference = top[rival]
        hits, label, angle, weak, hints = self.read_label(photo)
        gap = selected_score - rival_score
        visual_match = selected_score >= MIN_SIM and gap >= MIN_GAP
        visual_other = rival_score >= MIN_SIM and -gap >= MIN_GAP
        decision = "Ayırt edilemedi"
        reason = "Görsel benzerlik veya diğer üründen ayrışma yetersiz."
        if len(hits) > 1 or (visual_match and hits and expected not in hits) or (visual_other and expected in hits):
            reason = "Etiket ve görsel bulguları çelişkili veya birden fazla ürün okunuyor."
        elif visual_match:
            decision = "Ürün eşleşti"
            reason = "Görsel benzerlik ve puan farkı yeterli."
        elif visual_other and (not hits or rival in hits):
            decision = "Farklı ürün olabilir"
            reason = "Başka bir ürünün referansı belirgin biçimde daha yakın."
        elif hits:
            reason = "Etiket okundu. Görsel doğrulama için ek inceleme gerekiyor."
        elif expected in hints:
            reason = "Etikette ürün adını destekleyen düşük güvenli okumalar var. Manuel inceleme gerekiyor."
        return dict(karsilastirma=ranking, urun=NAMES[expected], karar=decision, gerekce=reason,
                    benzerlik=round(selected_score, 4), referans=reference,
                    diger_urun=NAMES[rival], diger_benzerlik=round(rival_score, 4),
                    diger_referans=rival_reference, fark=round(gap, 4),
                    ocr_urunleri=[NAMES[c] for c in hits], ocr_metin=label, ocr_donus=angle,
                    ocr_dusuk_guven=weak, ocr_olasi_urunler=[NAMES[c] for c in hints if c not in hits])


if __name__ == "__main__":
    matcher = ProductMatcher()
    result = matcher.check(RESIM_LINKI, URUN_ADI)
    for row in result["karsilastirma"]:
        percent = f"{row['benzerlik_yuzde']:.2f}".replace(".", ",")
        print(f"{row['rol']} · {row['urun']} · %{percent}")
    print(result["karar"], "—", result["gerekce"])
