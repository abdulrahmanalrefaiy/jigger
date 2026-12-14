import random
import re

# قائمة من العناوين الجاذبة التي يمكن استخدامها كبداية
BASE_TITLES = [
    "ما ضاع في",
    "سر",
    "ما يحدث عندما",
    "القصة وراء",
    "اللغز الذي",
    "السر المخبأ في",
    "الحدث الذي"
]

# كلمات أو عبارات إضافية لتخصيص الجزء المتبقي من العنوان
SUFFIX_TEMPLATES = [
    "حريق مكتبة الإسكندرية؟",
    "حريق مكتبة الإسكندرية عام {year}؟",
    "حريق مكتبة الإسكندرية وتأثيره على التاريخ؟",
    "حريق مكتبة الإسكندرية وما بعده؟",
    "حريق مكتبة الإسكندرية وكيف تم إنقاذ الكتب؟",
    "حريق مكتبة الإسكندرية وأسرار لم تُروَ بعد؟",
    "حريق مكتبة الإسكندرية في ظل التكنولوجيا الحديثة؟"
]

# قاعدة لتجنب تكرار العناوين الكاملة
existing_titles = set()

def generate_unique_title(year: int = 2026) -> str:
    """توليد عنوان فريد للقناة مع الحفاظ على العنصر الجاذب في البداية.
    يتم التحقق من عدم وجود العنوان مسبقًا في مجموعة العناوين الموجودة.
    """
    max_attempts = 10
    for _ in range(max_attempts):
        base = random.choice(BASE_TITLES)
        suffix_template = random.choice(SUFFIX_TEMPLATES)
        # استبدال المتغيرات إذا وجدت
        suffix = suffix_template.format(year=year)
        title = f"{base} {suffix}".strip()
        # إزالة المسافات الزائدة
        title = re.sub(r"\s+", " ", title)
        if title not in existing_titles:
            existing_titles.add(title)
            return title
    # إذا فشل في العثور على عنوان فريد بعد عدة محاولات، نضيف رقم عشوائي
    unique_id = random.randint(1000, 9999)
    title = f"{base} {suffix} ({unique_id})"
    existing_titles.add(title)
    return title

# مثال على الاستخدام
if __name__ == "__main__":
    for _ in range(5):
        print(generate_unique_title())
