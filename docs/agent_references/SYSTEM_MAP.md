# الخريطة التشغيلية الكاملة للمنظومة (System Map for Kai 9000 & All 17 Agents)

## 1. المشاريع والقنوات الأساسية
- **BarMX / JIGGER (SaaS + تطبيق إدارة البارات والمقاهي):**
  - الموقع الرئيسي: `https://barmx.pages.dev/`
  - التطبيق التفاعلي: `https://barmx.pages.dev/app.html`
  - لوحة التحكم والاعتماد (17 وكيل): `https://barmx.pages.dev/status.html`
  - خريطة الموقع: `https://barmx.pages.dev/sitemap.xml`
  - نموذج التسعير: Pro `$19/mo` (شهرين مجاناً + إعداد القائمة مجاناً خلال 15 دقيقة)، الدفع عبر NOWPayments (USDT Polygon) أو Getly.
- **متجر Zero Capital على Getly:**
  - الرابط: `https://www.getly.store/store/zero-capital-mxcr84x9?sref=zero-capital-mxcr84x9`
  - المنتجات: قوالب الضيافة وإدارة التكاليف، باقات البارات والمطاعم، وأدوات B2B.
- **قناة أثر (Athar) على يوتيوب (2,400 مشترك):**
  - المحتوى: قصص أدبية وفلسفية وتاريخية عربية قبل النوم (بدون أي محتوى تجاري).
  - الوتيرة: **4 شورتس يومياً** (`03:00, 09:00, 15:00, 21:00 UTC`) + **حلقة طويلة يومياً** (`18:00 UTC`) مع صورة مصغّرة مخصصة.
- **قناة gigger app (`@barmx-d8r`) على يوتيوب:**
  - المحتوى: شورتس إنجليزية عملية لمشاكل البارات والـ Pour Cost % تحوّل المشاهدين إلى `https://barmx.pages.dev/`.
  - الوتيرة: كل 8 ساعات (`0 */8 * * *`).

## 2. البنية التقنية والمستودعات
- **GitHub Repo:** `abdulrahmanalrefaiy/jigger` (الفرع الرئيسي `main`)
  - سير العمل (`.github/workflows/`):
    1. `athar-shorts.yml`: شورتس أثر (4 مرات يومياً) -> `scripts/cloud_athar_short.py`
    2. `athar-daily-story.yml`: حلقة أثر الطويلة (يومياً) -> `scripts/cloud_athar_story.py`
    3. `barmx-jigger-reels.yml`: شورتس جيكر (كل 8 ساعات) -> `scripts/cloud_jigger_reel.py`
    4. `team-ops-research.yml`: أبحاث، سحب إحصائيات يوتيوب، R&D، محاسبة (كل 6 ساعات) -> `scripts/cloud_research_and_ops.py`
    5. `daily-rd-upgrade.yml`: البحث التنافسي، تحديث المراجع، ومقترحات التطوير اليومية (`04:00 UTC`) -> `scripts/cloud_daily_rd_upgrade.py`
  - ملفات المراجع الإلزامية (`docs/agent_references/`):
    - `ai_anti_patterns_and_qa.md` (قواعد منع أخطاء الذكاء الاصطناعي)
    - `video_production_playbook.md` (معايير الفيديو والـ CTR)
    - `product_rd_roadmap.md` (خارطة التطوير اليومية)
  - بوابة الفحص المشتركة: `scripts/agent_qa_guard.py`
- **Supabase Project:** `gwhwevsjfrqewvoeaquz` (`https://gwhwevsjfrqewvoeaquz.supabase.co`)
  - الجداول: `agent_roster` (17 وكيلاً)، `production_ledger` (سجل الإنتاج والأبحاث والاعتماد)، `analytics_events`.
  - الدوال السحابية (Edge Functions): `kai-bridge`، `notify-telegram`، `create-invoice`، `nowpayments-ipn`، `athar-autopilot`، `growth-autopilot`، `marketing-team`، `youtube-upload`، `smart-router`، `ai-advisor`، `send-email`.
- **Cloudflare Pages:** مشروع `barmx` (`barmx.pages.dev`).

## 3. قواعد التشغيل الأساسية
- استهلاك رصيد Gemini للأتمتة المتكررة = `$0` (الاعتماد على Groq + GitHub Actions + Supabase Edge Functions).
- البريد الصادر للعملاء: رسالة واحدة كل 30 دقيقة كحد أقصى لتفادي السبام.
- أي تطوير برمجي يومي يمر بفحص الصياغة ويُرفع في فرع مراجعة + `production_ledger` للاعتماد.
