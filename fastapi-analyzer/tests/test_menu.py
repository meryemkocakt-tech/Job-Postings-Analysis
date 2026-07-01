"""
test_menu.py
============
Interaktif test menüsü — sunum için.
Çalıştırma: docker exec -it n8n-analyzer-1 python tests/test_menu.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# ── Renkler (terminal) ────────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
GRAY   = "\033[90m"
WHITE  = "\033[97m"

def c(text, color): return f"{color}{text}{RESET}"
def header(text):   print(f"\n{BOLD}{CYAN}{'═'*60}{RESET}\n{BOLD}{CYAN}  {text}{RESET}\n{BOLD}{CYAN}{'═'*60}{RESET}")
def success(text):  print(f"{GREEN}  ✓ {text}{RESET}")
def warn(text):     print(f"{YELLOW}  ⚠ {text}{RESET}")
def error(text):    print(f"{RED}  ✗ {text}{RESET}")
def info(text):     print(f"{GRAY}  → {text}{RESET}")
def sep():          print(f"{GRAY}  {'─'*56}{RESET}")


# ── Otomatik testler ──────────────────────────────────────────────────────────
AUTO_TESTS = {
    "1": {
        "name": "test_preprocessor.py",
        "desc": "Preprocessor — text temizleme, spell correction, dil tespiti"
    },
    "2": {
        "name": "test_ontology.py",
        "desc": "Ontology — tech term dict, alias mapping, pattern matching"
    },
    "3": {
        "name": "test_extractor.py",
        "desc": "Extractor — tech stack, kategori, seniority, remote tespiti"
    },
    "4": {
        "name": "test_groq_classifier.py",
        "desc": "Groq Classifier — LLM term sınıflandırma"
    },
    "5": {
        "name": "test_db_helpers.py",
        "desc": "DB Helpers — batch insert, dynamic term kaydetme"
    },
    "6": {
        "name": "test_analytics.py",
        "desc": "Analytics — term frequency, co-occurrence, salary, location"
    },
    "7": {
        "name": "test_api_endpoints.py",
        "desc": "API Endpoints — /health, /analyze, /analyze-batch"
    },
    "8": {
        "name": "test_edge_cases.py",
        "desc": "Edge Cases — sınır durumlar, negatif assertion testleri"
    },
    "9": {
        "name": "test_system_boundaries.py",
        "desc": "System Boundaries — bilinen sınırlar ve xfail testleri"
    },
    "0": {
        "name": None,
        "desc": "Tüm test dosyaları"
    },
}

# ── Manuel test modülleri ─────────────────────────────────────────────────────
MANUAL_MODULES = {
    "1":  "extract_tech_stack      — Metinden teknoloji tespiti",
    "2":  "extract_category        — İş ilanı kategorisi tespiti",
    "3":  "extract_seniority       — Deneyim seviyesi tespiti",
    "4":  "extract_is_remote       — Uzaktan çalışma tespiti",
    "5":  "clean_description       — HTML temizleme ve metin normalizasyonu",
    "6":  "detect_language         — Dil tespiti (Türkçe / İngilizce)",
    "7":  "preserve_technical_terms— Çok kelimeli terim koruma",
    "8":  "correct_spelling        — Yazım hatası düzeltme",
    "9":  "correct_token_fuzzy     — Fuzzy eşleştirme ile düzeltme",
    "10": "add_to_ontology         — Runtime'da yeni terim ekleme",
    "11": "get_tech_corpus         — Bilinen tüm alias'ları listele",
}


# ════════════════════════════════════════════════════════════════════════
# MANUEL TEST FONKSİYONLARI
# ════════════════════════════════════════════════════════════════════════

def manual_extract_tech_stack():
    from extractor import extract_tech_stack
    header("extract_tech_stack — Teknoloji Tespiti")
    print(f"  {GRAY}İş ilanı metni girin (Türkçe veya İngilizce):{RESET}")
    print(f"  {GRAY}Örnek: 'Python ve AWS deneyimi, Docker bilgisi tercih sebebidir'{RESET}\n")
    text = input(f"  {BOLD}>{RESET} ").strip()
    if not text:
        warn("Boş metin girildi.")
        return
    print()
    result = extract_tech_stack(text)
    if not result:
        warn("Hiçbir teknoloji tespit edilemedi.")
        info("Groq olmadan sadece seed dictionary kullanılıyor.")
    else:
        success(f"{sum(len(v) for v in result.values())} teknoloji tespit edildi:\n")
        category_tr = {
            "language": "Programlama Dilleri",
            "framework": "Framework'ler",
            "tool": "Araçlar",
            "cloud": "Bulut Platformları",
            "database": "Veritabanları",
            "concept": "Kavramlar",
            "other": "Diğer",
        }
        for cat, skills in result.items():
            label = category_tr.get(cat, cat)
            print(f"    {YELLOW}{label:25}{RESET}: {GREEN}{', '.join(skills)}{RESET}")


def manual_extract_category():
    from extractor import extract_category
    header("extract_category — İş Kategorisi Tespiti")
    print(f"  {GRAY}İş ilanı başlığı girin:{RESET}")
    print(f"  {GRAY}Örnek: 'Kıdemli Yazılım Mühendisi' veya 'Senior ML Engineer'{RESET}\n")
    title = input(f"  {BOLD}>{RESET} ").strip()
    if not title:
        warn("Boş başlık girildi.")
        return
    result = extract_category(title)
    print()
    success(f"Kategori: {BOLD}{result}{RESET}")
    categories = {
        "Backend": "Arka uç geliştirme",
        "Frontend": "Ön yüz geliştirme",
        "Fullstack": "Tam yığın geliştirme",
        "ML/AI": "Makine öğrenmesi / Yapay zeka",
        "Data": "Veri mühendisliği / analizi",
        "DevOps": "DevOps / altyapı",
        "Mobile": "Mobil geliştirme",
        "Security": "Siber güvenlik",
        "Product": "Ürün yönetimi",
        "QA": "Kalite güvence",
        "Hardware": "Gömülü sistem / donanım",
        "Other": "Teknik olmayan / sınıflandırılamayan",
    }
    info(categories.get(result, ""))


def manual_extract_seniority():
    from extractor import extract_seniority
    header("extract_seniority — Deneyim Seviyesi Tespiti")
    print(f"  {GRAY}İş ilanı başlığı girin:{RESET}")
    print(f"  {GRAY}Örnek: 'Stajyer Python Geliştirici' veya 'Lead Software Architect'{RESET}\n")
    title = input(f"  {BOLD}>{RESET} ").strip()
    if not title:
        warn("Boş başlık girildi.")
        return
    result = extract_seniority(title)
    print()
    success(f"Deneyim Seviyesi: {BOLD}{result}{RESET}")
    levels = {
        "Intern":  "Stajyer",
        "Junior":  "Junior / Yeni başlayan",
        "Mid":     "Orta seviye (varsayılan)",
        "Senior":  "Kıdemli",
        "Lead":    "Teknik lider / Baş mühendis",
        "Manager": "Yönetici / Direktör",
    }
    info(levels.get(result, ""))


def manual_extract_is_remote():
    from extractor import extract_is_remote
    header("extract_is_remote — Uzaktan Çalışma Tespiti")
    print(f"  {GRAY}Konum bilgisi girin:{RESET}")
    print(f"  {GRAY}Örnek: 'Remote', 'İstanbul, Türkiye', 'New York - Hybrid'{RESET}\n")
    location = input(f"  {BOLD}Konum >{RESET} ").strip()
    print(f"  {GRAY}work_from_home flag'i (e/h):{RESET} ", end="")
    wfh_input = input().strip().lower()
    wfh = wfh_input in ("e", "evet", "y", "yes", "1", "true")
    result = extract_is_remote(wfh, location)
    print()
    if result:
        success(f"Uzaktan çalışma: {BOLD}EVET{RESET}")
    else:
        info(f"Uzaktan çalışma: {BOLD}HAYIR{RESET}")


def manual_clean_description():
    from preprocessor import clean_description
    header("clean_description — Metin Temizleme")
    print(f"  {GRAY}HTML içerebilen ham metin girin:{RESET}")
    print(f"  {GRAY}Örnek: '<p>Python <b>developer</b></p>  ile   çalışacak'{RESET}\n")
    text = input(f"  {BOLD}>{RESET} ").strip()
    result = clean_description(text)
    print()
    success("Temizlenmiş metin:")
    print(f"    {WHITE}{result}{RESET}")
    info(f"Orijinal uzunluk: {len(text)} karakter")
    info(f"Temizlenmiş uzunluk: {len(result)} karakter")


def manual_detect_language():
    from preprocessor import detect_language
    header("detect_language — Dil Tespiti")
    print(f"  {GRAY}Dil tespiti yapılacak metin girin (en az 20 karakter önerilir):{RESET}\n")
    text = input(f"  {BOLD}>{RESET} ").strip()
    if not text:
        warn("Boş metin girildi.")
        return
    result = detect_language(text)
    print()
    if result == "turkish":
        success(f"Tespit edilen dil: {BOLD}Türkçe{RESET}")
    else:
        success(f"Tespit edilen dil: {BOLD}İngilizce{RESET}")
    if len(text) < 20:
        warn("Metin 20 karakterden kısa — varsayılan olarak İngilizce döndürülür.")


def manual_preserve_technical_terms():
    from preprocessor import preserve_technical_terms
    header("preserve_technical_terms — Çok Kelimeli Terim Koruma")
    print(f"  {GRAY}Metin girin — çok kelimeli teknik terimler korunacak:{RESET}")
    print(f"  {GRAY}Örnek: 'machine learning ve deep learning deneyimi, rest api bilgisi'{RESET}\n")
    text = input(f"  {BOLD}>{RESET} ").strip()
    if not text:
        warn("Boş metin girildi.")
        return
    result = preserve_technical_terms(text)
    print()
    success("Korunan metin:")
    print(f"    {WHITE}{result}{RESET}")
    sep()
    info("Değişen terimler:")
    from config import TECHNICAL_TERMS
    for original, protected in TECHNICAL_TERMS.items():
        if original.lower() in text.lower() and protected in result:
            print(f"    {YELLOW}'{original}'{RESET} → {GREEN}'{protected}'{RESET}")


def manual_correct_spelling():
    from preprocessor import correct_spelling
    header("correct_spelling — Yazım Hatası Düzeltme")
    print(f"  {GRAY}Yazım hatalı metin girin:{RESET}")
    print(f"  {GRAY}Örnek: 'kubernates ve pyyton deneyimi, javascrpit bilgisi'{RESET}\n")
    text = input(f"  {BOLD}>{RESET} ").strip()
    if not text:
        warn("Boş metin girildi.")
        return
    result = correct_spelling(text)
    print()
    if result == text:
        info("Değişiklik yapılmadı — bilinen yazım hatası bulunamadı.")
    else:
        success("Düzeltilmiş metin:")
        print(f"    {WHITE}{result}{RESET}")


def manual_correct_token_fuzzy():
    from preprocessor import correct_token_fuzzy
    header("correct_token_fuzzy — Fuzzy Eşleştirme")
    print(f"  {GRAY}Tek bir token (kelime) girin:{RESET}")
    print(f"  {GRAY}Örnek: 'pyhton', 'dockerr', 'kubernetees'{RESET}\n")
    token = input(f"  {BOLD}>{RESET} ").strip()
    if not token:
        warn("Boş token girildi.")
        return
    result = correct_token_fuzzy(token)
    print()
    if result == token.lower():
        info(f"Düzeltme yapılmadı: '{token}' olduğu gibi kaldı.")
    else:
        success(f"Düzeltme: '{token}' → '{result}'")


def manual_add_to_ontology():
    from ontology import add_to_ontology, ALIAS_TO_CANONICAL
    header("add_to_ontology — Yeni Terim Ekleme")
    print(f"  {GRAY}Runtime'a eklenecek yeni teknik terimi girin:{RESET}\n")
    term = input(f"  {BOLD}Terim >{RESET} ").strip()
    if not term:
        warn("Boş terim girildi.")
        return
    print(f"  {GRAY}Kategori (language/framework/tool/cloud/database/concept) [varsayılan: tool]:{RESET} ", end="")
    category = input().strip() or "tool"
    valid_cats = {"language", "framework", "tool", "cloud", "database", "concept"}
    if category not in valid_cats:
        warn(f"Geçersiz kategori. Geçerli değerler: {', '.join(valid_cats)}")
        return
    canonical = term.lower().replace(" ", "_").replace("-", "_")
    add_to_ontology(term.lower(), canonical, category)
    print()
    success(f"'{term}' terimi ontology'e eklendi.")
    info(f"Canonical: {canonical}")
    info(f"Kategori: {category}")
    sep()
    info("Doğrulama — eklenen terim tespit ediliyor mu?")
    from extractor import extract_tech_stack
    test_text = f"experience with {term} required"
    result = extract_tech_stack(test_text)
    all_techs = [t for techs in result.values() for t in techs]
    if canonical in all_techs:
        success(f"'{term}' extract_tech_stack ile tespit edilebildi.")
    else:
        warn(f"'{term}' henüz tespit edilemiyor olabilir.")


def manual_get_tech_corpus():
    from ontology import get_tech_corpus, ALIAS_TO_CANONICAL, CANONICAL_TO_CATEGORY
    header("get_tech_corpus — Bilinen Tüm Alias'lar")
    corpus = get_tech_corpus()
    print()
    info(f"Toplam alias sayısı: {BOLD}{len(corpus)}{RESET}")
    info(f"Toplam canonical sayısı: {BOLD}{len(CANONICAL_TO_CATEGORY)}{RESET}")
    sep()
    print(f"  {GRAY}Kategoriye göre filtrele? (language/framework/tool/cloud/database/concept/hepsi):{RESET} ", end="")
    cat_filter = input().strip().lower() or "hepsi"
    print()
    if cat_filter == "hepsi":
        items = list(CANONICAL_TO_CATEGORY.items())
    else:
        items = [(c, cat) for c, cat in CANONICAL_TO_CATEGORY.items() if cat == cat_filter]
    if not items:
        warn("Eşleşen terim bulunamadı.")
        return
    success(f"{len(items)} canonical terim:\n")
    for canonical, cat in sorted(items, key=lambda x: x[1]):
        aliases = [a for a, c in ALIAS_TO_CANONICAL.items() if c == canonical]
        alias_str = ", ".join(aliases[:4])
        if len(aliases) > 4:
            alias_str += f" ... (+{len(aliases)-4})"
        print(f"    {YELLOW}{canonical:20}{RESET} {GRAY}[{cat}]{RESET}  {WHITE}{alias_str}{RESET}")


# ── Dispatcher ────────────────────────────────────────────────────────────────
MANUAL_FUNCTIONS = {
    "1":  manual_extract_tech_stack,
    "2":  manual_extract_category,
    "3":  manual_extract_seniority,
    "4":  manual_extract_is_remote,
    "5":  manual_clean_description,
    "6":  manual_detect_language,
    "7":  manual_preserve_technical_terms,
    "8":  manual_correct_spelling,
    "9":  manual_correct_token_fuzzy,
    "10": manual_add_to_ontology,
    "11": manual_get_tech_corpus,
}


# ════════════════════════════════════════════════════════════════════════
# MENÜ AKIŞI
# ════════════════════════════════════════════════════════════════════════

def show_main_menu():
    header("Job Market Skill Analyzer — Test Menüsü")
    print(f"  {BOLD}1{RESET}  Otomatik Test Çalıştır  {GRAY}(pytest){RESET}")
    print(f"  {BOLD}2{RESET}  Manuel Test             {GRAY}(interaktif){RESET}")
    print(f"  {BOLD}q{RESET}  Çıkış")
    print()
    return input(f"  {BOLD}Seçim >{RESET} ").strip().lower()


def show_auto_menu():
    header("Otomatik Test — Dosya Seçin")
    for key, val in AUTO_TESTS.items():
        name = val["name"] or "Tüm dosyalar"
        print(f"  {BOLD}{key:2}{RESET}  {name:35} {GRAY}{val['desc']}{RESET}")
    print(f"\n  {BOLD}b{RESET}  Geri")
    print()
    return input(f"  {BOLD}Seçim >{RESET} ").strip().lower()


def run_auto_test(choice):
    import subprocess
    test_file = AUTO_TESTS.get(choice, {}).get("name")
    if choice == "0":
        cmd = ["python", "-m", "pytest", "tests/", "-v", "--tb=short"]
    elif test_file:
        cmd = ["python", "-m", "pytest", f"tests/{test_file}", "-v", "--tb=short"]
    else:
        warn("Geçersiz seçim.")
        return
    header(f"Çalıştırılıyor: {test_file or 'Tüm testler'}")
    print()
    result = subprocess.run(cmd, cwd="/app")
    print()
    if result.returncode == 0:
        success("Tüm testler geçti.")
    else:
        warn("Bazı testler başarısız oldu — yukarıdaki detaylara bakın.")


def show_manual_menu():
    header("Manuel Test — Modül Seçin")
    for key, desc in MANUAL_MODULES.items():
        print(f"  {BOLD}{key:3}{RESET}  {desc}")
    print(f"\n  {BOLD}b{RESET}   Geri")
    print()
    return input(f"  {BOLD}Seçim >{RESET} ").strip().lower()


def run_manual_test(choice):
    fn = MANUAL_FUNCTIONS.get(choice)
    if not fn:
        warn("Geçersiz seçim.")
        return
    try:
        fn()
    except KeyboardInterrupt:
        print()
        info("İptal edildi.")
    except Exception as e:
        error(f"Hata: {e}")
    print()
    input(f"  {GRAY}Devam etmek için Enter'a basın...{RESET}")


# ════════════════════════════════════════════════════════════════════════
# ANA DÖNGÜ
# ════════════════════════════════════════════════════════════════════════

def main():
    print(f"\n{BOLD}{CYAN}  Job Market Skill Analyzer{RESET}")
    print(f"  {GRAY}Group 13 — COM6064 Software Engineering{RESET}")

    while True:
        choice = show_main_menu()

        if choice == "q":
            print(f"\n  {GRAY}Çıkılıyor...{RESET}\n")
            break

        elif choice == "1":
            while True:
                auto_choice = show_auto_menu()
                if auto_choice == "b":
                    break
                elif auto_choice in AUTO_TESTS:
                    run_auto_test(auto_choice)
                    input(f"  {GRAY}Devam etmek için Enter'a basın...{RESET}")
                else:
                    warn("Geçersiz seçim.")

        elif choice == "2":
            while True:
                manual_choice = show_manual_menu()
                if manual_choice == "b":
                    break
                elif manual_choice in MANUAL_FUNCTIONS:
                    run_manual_test(manual_choice)
                else:
                    warn("Geçersiz seçim.")

        else:
            warn("Geçersiz seçim. 1, 2 veya q girin.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n  {GRAY}Çıkılıyor...{RESET}\n")
