import json
from urun_kontrol import ProductMatcher, ROOT

CASES = [
    ("test/01.png", "Hediyelik Spesiyal Çikolata"),
    ("test/02.png", "Tahin"),
    ("test/03.webp", "Sade-Kakaolu Dondurma (500 G.)"),
]


def run_tests(matcher):
    results = []
    for path, requested in CASES:
        result = matcher.check(path, requested)
        result["dosya"] = path
        results.append(result)

    return results


if __name__ == "__main__":
    results = run_tests(ProductMatcher())
    print(json.dumps(results, ensure_ascii=False, indent=2))
    (ROOT / "sonuclar.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")
