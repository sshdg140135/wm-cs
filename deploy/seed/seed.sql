-- wm-cs MVP 种子数据
-- 品牌名 WM Logistics（用户确认，2026-12-18）；其余内容为演示样例，上线前由内容团队替换。

-- ========== 全局配置 ==========
INSERT IGNORE INTO config_entry (config_key, value_json, updated_by) VALUES
('locales',        '{"primary":"en_US","supported":["en_US","ar_SA"],"rtl":["ar_SA"]}', 'seed'),
('brand',          '{"name":"WM Logistics","tone":"professional, courteous, concise"}', 'seed'),
('welcome',        '{"en_US":"Hi! I am the WM Logistics assistant. How can I help you today?","ar_SA":"مرحباً! أنا مساعد WM Logistics. كيف يمكنني مساعدتك اليوم؟"}', 'seed'),
('quick_replies',  '[{"en_US":"Track my shipment","ar_SA":"تتبع شحنتي","action":"track"},{"en_US":"Delivery time","ar_SA":"وقت التسليم","action":"estimate"},{"en_US":"Shipping restrictions","ar_SA":"قيود الشحن","action":"faq"}]', 'seed'),
('thresholds',     '{"faq_direct_answer":0.86,"rag_min_score":0.55,"groundedness_min":0.70,"max_fallback_turns":2}', 'seed'),
('privacy_notice', '{"en_US":"This chat is recorded to improve our service. Do not share passwords or payment details.","ar_SA":"يتم تسجيل هذه المحادثة لتحسين خدمتنا. لا تشارك كلمات المرور أو بيانات الدفع."}', 'seed');

-- ========== AI 依赖配置（M3-T3.11 后台化；密钥留空 = 沿用环境变量/Secret） ==========
INSERT IGNORE INTO config_entry (config_key, value_json, updated_by) VALUES
('ai_llm',       '{"provider":"openai","baseUrl":"https://api.openai.com/v1","apiKey":"","modelSmall":"gpt-4.1-mini","modelMedium":"gpt-4.1","modelLarge":"gpt-4.1","modelFallback":"gpt-4.1-mini","temperature":0.2,"timeoutSeconds":30}', 'seed'),
('ai_embedding', '{"provider":"","baseUrl":"https://dashscope.aliyuncs.com/compatible-mode/v1","apiKey":"","model":"text-embedding-v4","dims":1024}', 'seed'),
('ai_rerank',    '{"enabled":true,"baseUrl":"https://dashscope.aliyuncs.com/compatible-mode/v1","apiKey":"","model":"qwen3.7-text-rerank","topN":6,"timeoutSeconds":2}', 'seed'),
('kb_settings',  '{"retrievalTopN":20,"topKEach":40,"faqDirectThreshold":0.86,"faqSuggestThreshold":0.72,"chunkMaxTokens":600,"chunkOverlapTokens":80,"maxSuggestions":3}', 'seed');

-- ========== Bot 实例 + v1 版本 ==========
INSERT IGNORE INTO bot (id, code, name, status, current_version_id) VALUES (1, 'bot_main', 'Main Support Bot', 1, 1);

INSERT IGNORE INTO flow_definition (code, version, graph_json, status) VALUES
('flow_standard', 1,
 '{"nodes":["ingest","guard_input","understand","router","faq_fast","rag_answer","tool_subgraph","smalltalk","no_answer","handoff","postprocess","guard_output"],"edges":"见 mvp-development-plan.md §8.2","handoff":"disabled"}',
 'published');

INSERT IGNORE INTO bot_version
  (id, bot_id, version, flow_ref, prompt_set_ref, model_policy_json, thresholds_json, tools_json,
   handoff_rule_set_ref, snapshot_json, status, published_at, created_by)
VALUES
  (1, 1, 1, 'flow_standard@1', 'main@1',
   '{"intent":"small","rag_answer":"large","tool_answer":"medium","translate":"small","guard":"small"}',
   '{"faq_direct_answer":0.86,"rag_min_score":0.55,"groundedness_min":0.70,"max_fallback_turns":2}',
   '[{"name":"track_shipment","enabled":true,"mode":"mock"},{"name":"estimate_delivery","enabled":true,"mode":"mock"},{"name":"list_exceptions","enabled":true,"mode":"mock"}]',
   'default@1',
   '{"flow_ref":"flow_standard@1","prompt_set_ref":"main@1","note":"initial seed"}',
   'published', CURRENT_TIMESTAMP(3), 'seed');

INSERT IGNORE INTO handoff_rule_set (code, version, rules_json, status) VALUES
('default', 1, '{"enabled":false,"note":"MVP 不做转人工"}', 'published');

-- ========== Prompt 模板（骨架版，M2 完善） ==========
INSERT IGNORE INTO prompt_template (code, scene, locale, content, version, status) VALUES
('main', 'system', '*',
 'You are the customer service assistant for WM Logistics, a cross-border parcel company. Tone: professional, courteous, concise. Answer only from the provided context. If the context is insufficient, say you cannot confirm and offer alternatives. Never invent tracking events, prices, or delivery dates.',
 1, 'published'),
('main', 'rag_answer', '*',
 'Answer the user question using ONLY the context below. Cite the source title. If the context does not contain the answer, reply with "no_answer".\n\nContext:\n{{context}}',
 1, 'published'),
('main', 'translate', '*',
 'Translate the following text into {{target_locale}}. Preserve numbers, tracking IDs, and formatting. Output only the translation.\n\n{{text}}',
 1, 'published');

-- ========== 工具定义（Mock 契约骨架） ==========
INSERT IGNORE INTO tool_definition (code, contract_json, mode, status) VALUES
('track_shipment', '{"input":{"type":"object","required":["tracking_no"],"properties":{"tracking_no":{"type":"string"}}},"output":{"type":"object","properties":{"status":{"type":"string"},"events":{"type":"array"}}}}', 'mock', 1),
('estimate_delivery', '{"input":{"type":"object","required":["tracking_no"],"properties":{"tracking_no":{"type":"string"}}},"output":{"type":"object","properties":{"eta_from":{"type":"string"},"eta_to":{"type":"string"}}}}', 'mock', 1),
('list_exceptions', '{"input":{"type":"object","properties":{"tracking_no":{"type":"string"}}},"output":{"type":"object","properties":{"exceptions":{"type":"array"}}}}', 'mock', 1);

-- ========== 样例文章（M4-T4.1 内容准备：en_US 6 篇 / ar_SA 6 篇，覆盖查件/清关/时效/改派/禁运品/异常） ==========
-- 组织方式：一篇文章行 = 一个语言版本（ingest 按 current_version_id 摄取单版本，双语内容即两条独立文章）。
INSERT IGNORE INTO kb_article (id, category, tags, status, current_version_id, created_by) VALUES
(1,  'customs',     '["customs","clearance"]', 'published', 1, 'seed'),
(2,  'delivery',    '["delivery","eta"]', 'published', 2, 'seed'),
(3,  'customs',     '["customs","clearance"]', 'published', 3, 'seed'),
(4,  'tracking',    '["tracking","status"]', 'published', 4, 'seed'),
(5,  'address',     '["address","redelivery"]', 'published', 7, 'seed'),
(6,  'restrictions','["restrictions","prohibited"]', 'published', 9, 'seed'),
(7,  'exceptions',  '["exceptions","delivery-failed"]', 'published', 11, 'seed'),
(8,  'delivery',    '["delivery","eta"]', 'published', 5, 'seed'),
(9,  'tracking',    '["tracking","status"]', 'published', 6, 'seed'),
(10, 'address',     '["address","redelivery"]', 'published', 8, 'seed'),
(11, 'restrictions','["restrictions","prohibited"]', 'published', 10, 'seed'),
(12, 'exceptions',  '["exceptions","delivery-failed"]', 'published', 12, 'seed');

INSERT IGNORE INTO kb_article_version (id, article_id, locale, title, content_md, version, review_state, published_at) VALUES
(1, 1, 'en_US', 'Customs Clearance Guide',
 '# Customs Clearance Guide\n\n## What is customs clearance?\nEvery cross-border parcel must pass customs before final delivery. Clearance usually takes 1-3 business days after the parcel arrives at the destination country.\n\n## Why is my parcel held at customs?\nA parcel can be held if the declared value is missing, the item requires an import licence, or duties have not been paid. You will receive a notification with the required action.\n\n## What should I prepare?\n- A copy of your ID or passport\n- The purchase receipt\n- Any licence required for restricted goods\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(2, 2, 'en_US', 'Delivery Time Estimates',
 '# Delivery Time Estimates\n\n## Standard delivery\nStandard cross-border delivery takes 5-10 business days depending on the destination country and customs processing.\n\n## Express delivery\nExpress delivery takes 2-5 business days. Delays may occur during public holidays or peak season.\n\n## Tracking your parcel\nYou can track your parcel at any time with the tracking number provided in your confirmation email.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(3, 3, 'ar_SA', 'دليل التخليص الجمركي',
 '# دليل التخليص الجمركي\n\n## ما هو التخليص الجمركي؟\nيجب أن تمر كل شحنة عبر الجمارك قبل التسليم النهائي. يستغرق التخليص عادةً من 1 إلى 3 أيام عمل بعد وصول الشحنة إلى بلد الوجهة.\n\n## لماذا تم احتجاز شحنتي؟\nقد يتم احتجاز الشحنة إذا كانت القيمة المعلنة مفقودة أو كان العنصر يتطلب ترخيص استيراد أو لم يتم دفع الرسوم. ستتلقى إشعاراً بالإجراء المطلوب.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(5, 8, 'ar_SA', 'تقديرات وقت التسليم',
 '# تقديرات وقت التسليم\n\n## التسليم العادي\nيستغرق التسليم العادي العابر للحدود من 5 إلى 10 أيام عمل حسب بلد الوجهة وإجراءات التخليص الجمركي.\n\n## التسليم السريع\n يستغرق التسليم السريع من 2 إلى 5 أيام عمل. قد تحدث تأخيرات خلال العطلات الرسمية أو مواسم الذروة.\n\n## تتبع شحنتك\nيمكنك تتبع شحنتك في أي وقت باستخدام رقم التتبع الموجود في بريد التأكيد.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(4, 4, 'en_US', 'Parcel Tracking Guide',
 '# Parcel Tracking Guide\n\n## Where to find your tracking number\nYour tracking number is sent in the shipping confirmation email and shown in your order details. It usually starts with two or three letters followed by digits, for example UAE1000000001.\n\n## How to track your parcel\nEnter the tracking number here in the chat or on the tracking page to see the latest status and the estimated delivery date. Status updates can take a few hours to appear after each scan.\n\n## What the statuses mean\n- Label created: the parcel is registered but not yet handed to the carrier\n- In transit: the parcel is moving between sorting facilities\n- Customs hold: the parcel is waiting for customs clearance\n- Out for delivery: the courier is delivering it today\n- Delivered: the parcel has been handed over to the recipient\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(6, 9, 'ar_SA', 'دليل تتبع الشحنة',
 '# دليل تتبع الشحنة\n\n## من أين أحصل على رقم التتبع؟\nيُرسل رقم التتبع في بريد تأكيد الشحن ويظهر في تفاصيل طلبك. يبدأ عادةً بحرفين أو ثلاثة أحرف تتبعها أرقام، مثل UAE1000000001.\n\n## كيف أتتبع شحنتي؟\nأدخل رقم التتبع هنا في المحادثة أو في صفحة التتبع لعرض آخر حالة وموعد التسليم المتوقع. قد تستغرق تحديثات الحالة بضع ساعات لتظهر بعد كل مسح.\n\n## ماذا تعني الحالات؟\n- تم إنشاء البوليصة: الشحنة مسجلة ولكن لم تُسلَّم للناقل بعد\n- قيد النقل: الشحنة تنتقل بين مراكز الفرز\n- احتجاز جمركي: الشحنة في انتظار التخليص الجمركي\n- خرجت للتسليم: المندوب سيوصّلها اليوم\n- تم التسليم: تم تسليم الشحنة إلى المستلم\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(7, 5, 'en_US', 'Changing Your Delivery Address',
 '# Changing Your Delivery Address\n\n## Before dispatch\nIf the parcel has not been handed to the carrier yet, contact support to update the address. Address changes before dispatch are free of charge.\n\n## After dispatch\nOnce the parcel is in transit, we can request a redelivery or an address change with the carrier. Availability depends on the destination country and the current parcel status.\n\n## Redirect to a pickup point\nIn many areas the courier can deliver to a nearby pickup point instead of your home address. Ask support to arrange it before the first delivery attempt.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(8, 10, 'ar_SA', 'تغيير عنوان التسليم',
 '# تغيير عنوان التسليم\n\n## قبل الإرسال\nإذا لم تُسلَّم الشحنة للناقل بعد، تواصل مع الدعم لتحديث العنوان. تغيير العنوان قبل الإرسال مجاني.\n\n## بعد الإرسال\nبعد أن تصبح الشحنة قيد النقل، يمكننا طلب إعادة تسليم أو تغيير العنوان لدى الناقل. يتوقف ذلك على بلد الوجهة وحالة الشحنة الحالية.\n\n## التحويل إلى نقطة استلام\nفي مناطق كثيرة يمكن للمندوب التسليم إلى نقطة استلام قريبة بدلاً من عنوان منزلك. اطلب من الدعم ترتيب ذلك قبل أول محاولة تسليم.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(9, 6, 'en_US', 'Restricted and Prohibited Items',
 '# Restricted and Prohibited Items\n\n## Prohibited items\nWeapons, counterfeit goods, narcotics and flammable liquids cannot be shipped under any circumstances.\n\n## Restricted items\nLithium batteries, cosmetics, food and liquids can be shipped only with the required documents and only to some destinations. Check the destination rules before ordering.\n\n## What happens if a restricted item is found\nA parcel containing a restricted or undeclared item may be held for inspection, returned to the sender, or confiscated by customs. Shipping fees are not refunded in that case.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(10, 11, 'ar_SA', 'السلع المحظورة والمقيدة',
 '# السلع المحظورة والمقيدة\n\n## السلع المحظورة\nلا يمكن شحن الأسلحة أو السلع المقلدة أو المخدرات أو السوائل القابلة للاشتعال تحت أي ظرف.\n\n## السلع المقيدة\nيمكن شحن بطاريات الليثيوم ومستحضرات التجميل والأغذية والسوائل فقط مع المستندات المطلوبة وإلى وجهات محددة. تحقق من قواعد بلد الوجهة قبل الطلب.\n\n## ماذا يحدث إذا وُجدت سلعة مقيدة\nقد تُحتجز الشحنة التي تحتوي على سلعة مقيدة أو غير مصرح بها للتفتيش أو تُعاد إلى المرسل أو تصادرها الجمارك. ولا تُرد رسوم الشحن في هذه الحالة.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(11, 7, 'en_US', 'Delivery Exceptions and Failed Attempts',
 '# Delivery Exceptions and Failed Attempts\n\n## Why deliveries fail\nThe most common reasons are an incorrect address, an unreachable phone number, or nobody being available at home.\n\n## What happens next\nThe courier usually makes one more attempt on the next business day, or leaves the parcel at a nearby pickup point with a notification.\n\n## Customs-related exceptions\nIf the parcel is held at customs, you will receive a notification describing the documents or duties required. Reply with the requested documents to release the parcel.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(12, 12, 'ar_SA', 'استثناءات التسليم والمحاولات الفاشلة',
 '# استثناءات التسليم والمحاولات الفاشلة\n\n## لماذا تفشل محاولات التسليم\nالأسباب الأكثر شيوعاً هي عنوان غير صحيح أو رقم هاتف غير قابل للوصول أو عدم وجود أحد في المنزل.\n\n## ماذا يحدث بعد ذلك\nعادةً ما يقوم المندوب بمحاولة أخرى في يوم العمل التالي، أو يترك الشحنة في نقطة استلام قريبة مع إشعار.\n\n## الاستثناءات المتعلقة بالجمارك\nإذا احتُجزت الشحنة لدى الجمارك، فستتلقى إشعاراً يوضح المستندات أو الرسوم المطلوبة. أرسل المستندات المطلوبة للإفراج عن الشحنة.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3));

-- ========== FAQ（M4-T4.1：15 条，覆盖查件/清关/时效/改派/禁运品；显式 id 保证 seed 幂等） ==========
INSERT IGNORE INTO faq_entry (id, category, priority, status) VALUES
(1, 'tracking', 10, 'published'),
(2, 'delivery', 5, 'published'),
(3, 'restrictions', 5, 'published'),
(4, 'tracking', 8, 'published'),
(5, 'tracking', 6, 'published'),
(6, 'customs', 9, 'published'),
(7, 'customs', 7, 'published'),
(8, 'delivery', 6, 'published'),
(9, 'delivery', 6, 'published'),
(10, 'address', 8, 'published'),
(11, 'address', 6, 'published'),
(12, 'restrictions', 7, 'published'),
(13, 'restrictions', 5, 'published'),
(14, 'delivery', 7, 'published'),
(15, 'tracking', 5, 'published');

-- 问法：既有 6 条显式 id 1-6；新增从 101 起（兼容存量库已自增的 id）
INSERT IGNORE INTO faq_variant (id, faq_id, locale, question) VALUES
(1, 1, 'en_US', 'How can I track my parcel?'),
(2, 1, 'en_US', 'Where is my shipment?'),
(3, 1, 'ar_SA', 'كيف يمكنني تتبع شحنتي؟'),
(4, 2, 'en_US', 'How long does delivery take?'),
(5, 2, 'ar_SA', 'كم يستغرق التسليم؟'),
(6, 3, 'en_US', 'What items cannot be shipped?'),
(101, 3, 'ar_SA', 'ما هي العناصر التي لا يمكن شحنها؟'),
(102, 4, 'en_US', 'My tracking number is not working'),
(103, 4, 'ar_SA', 'رقم التتبع الخاص بي لا يعمل'),
(104, 5, 'en_US', 'The tracking status has not changed for several days'),
(105, 5, 'ar_SA', 'لم تتغير حالة التتبع منذ عدة أيام'),
(106, 6, 'en_US', 'My parcel is held at customs. What should I do?'),
(107, 6, 'en_US', 'Why is my package stuck in customs?'),
(108, 6, 'ar_SA', 'شحنتي محتجزة في الجمارك. ماذا أفعل؟'),
(109, 7, 'en_US', 'Do I need to pay customs duties?'),
(110, 7, 'ar_SA', 'هل يجب أن أدفع الرسوم الجمركية؟'),
(111, 8, 'en_US', 'Can I choose a delivery time window?'),
(112, 8, 'ar_SA', 'هل يمكنني اختيار فترة زمنية للتسليم؟'),
(113, 9, 'en_US', 'Why is my delivery delayed?'),
(114, 9, 'ar_SA', 'لماذا تأخر التسليم؟'),
(115, 10, 'en_US', 'Can I change the delivery address after dispatch?'),
(116, 10, 'ar_SA', 'هل يمكنني تغيير عنوان التسليم بعد الإرسال؟'),
(117, 11, 'en_US', 'Can I redirect my parcel to a pickup point?'),
(118, 11, 'ar_SA', 'هل يمكنني تحويل شحنتي إلى نقطة استلام؟'),
(119, 12, 'en_US', 'Can I ship lithium batteries?'),
(120, 12, 'ar_SA', 'هل يمكنني شحن بطاريات الليثيوم؟'),
(121, 13, 'en_US', 'Can I ship food or cosmetics?'),
(122, 13, 'ar_SA', 'هل يمكنني شحن المواد الغذائية أو مستحضرات التجميل؟'),
(123, 14, 'en_US', 'What happens if I miss the delivery?'),
(124, 14, 'ar_SA', 'ماذا يحدث إذا فاتتني محاولة التسليم؟'),
(125, 15, 'en_US', 'How do I get my tracking number?'),
(126, 15, 'ar_SA', 'كيف أحصل على رقم التتبع؟');

-- 答案：既有 5 条 id 1-5；新增从 101 起
INSERT IGNORE INTO faq_answer (id, faq_id, locale, answer_md) VALUES
(1, 1, 'en_US', 'You can track your parcel with the tracking number from your confirmation email. Enter it in the tracking page or ask me with the tracking number here.'),
(2, 1, 'ar_SA', 'يمكنك تتبع شحنتك باستخدام رقم التتبع الموجود في بريد التأكيد. أدخله في صفحة التتبع أو اسألني برقم التتبع هنا.'),
(3, 2, 'en_US', 'Standard delivery takes 5-10 business days; express takes 2-5 business days, excluding customs delays.'),
(4, 2, 'ar_SA', 'يستغرق التسليم العادي من 5 إلى 10 أيام عمل، والتسليم السريع من 2 إلى 5 أيام عمل، باستثناء تأخيرات الجمارك.'),
(5, 3, 'en_US', 'Batteries, flammable liquids, weapons and counterfeit goods cannot be shipped. Contact us for a full restricted-items list.'),
(101, 3, 'ar_SA', 'لا يمكن شحن البطاريات والسوائل القابلة للاشتعال والأسلحة والسلع المقلدة. تواصل معنا للحصول على القائمة الكاملة للسلع المقيدة.'),
(102, 4, 'en_US', 'A tracking number can take up to 24 hours to activate after the parcel is handed to the carrier. Please check the number for typos and try again later. If it still does not work after 24 hours, contact support with your order number.'),
(103, 4, 'ar_SA', 'قد يستغرق رقم التتبع حتى 24 ساعة ليصبح فعالاً بعد تسليم الشحنة للناقل. تحقق من عدم وجود خطأ في الرقم وحاول لاحقاً. إذا لم يعمل بعد 24 ساعة، تواصل مع الدعم مع رقم طلبك.'),
(104, 5, 'en_US', 'Status updates usually appear within a few hours after each scan. If there has been no update for more than 3 business days, your parcel may be waiting for a flight or in customs. Contact support and we will check with the carrier.'),
(105, 5, 'ar_SA', 'تظهر تحديثات الحالة عادةً خلال بضع ساعات بعد كل مسح. إذا لم يكن هناك تحديث لأكثر من 3 أيام عمل، فقد تكون شحنتك في انتظار رحلة أو لدى الجمارك. تواصل مع الدعم وسنتحقق مع الناقل.'),
(106, 6, 'en_US', 'A parcel is held at customs when documents or duties are missing. Check the notification sent to you, upload the requested documents (ID, purchase receipt or licence), or ask me to check the exception details with your tracking number.'),
(107, 6, 'ar_SA', 'تُحتجز الشحنة لدى الجمارك عندما تكون المستندات أو الرسوم ناقصة. راجع الإشعار المرسل إليك وارفع المستندات المطلوبة (الهوية أو فاتورة الشراء أو الترخيص)، أو اسألني عن تفاصيل الاستثناء برقم التتبع.'),
(108, 7, 'en_US', 'Import duties and taxes are set by the destination country. If duties are due, you will receive a payment notification before delivery. We never collect duties silently: the amount and the reason are always shown in the notification.'),
(109, 7, 'ar_SA', 'تُحدد الرسوم والضرائب الجمركية من قبل بلد الوجهة. إذا كانت هناك رسوم مستحقة، فستتلقى إشعار دفع قبل التسليم. لا نحصّل أي رسوم دون إشعار يوضح المبلغ والسبب.'),
(110, 8, 'en_US', 'Time windows depend on the destination and the courier. Where available, you can pick a morning or afternoon window from the delivery notification. If no window is offered, the courier will deliver during working hours.'),
(111, 8, 'ar_SA', 'تعتمد الفترات الزمنية على بلد الوجهة والناقل. حيثما توفر ذلك، يمكنك اختيار فترة صباحية أو مسائية من إشعار التسليم. إذا لم تُعرض أي فترة، فسيقوم المندوب بالتسليم خلال ساعات العمل.'),
(112, 9, 'en_US', 'Delays are usually caused by customs processing, public holidays or peak season. Check the latest tracking status first. If the parcel has not moved for 3 business days, contact support and we will open an investigation with the carrier.'),
(113, 9, 'ar_SA', 'عادةً ما تكون التأخيرات بسبب إجراءات الجمارك أو العطلات الرسمية أو مواسم الذروة. تحقق من آخر حالة تتبع أولاً. إذا لم تتحرك الشحنة لمدة 3 أيام عمل، تواصل مع الدعم وسنفتح تحقيقاً مع الناقل.'),
(114, 10, 'en_US', 'If the parcel has not been dispatched yet, we can change the address for free. After dispatch, we can request a redelivery or address change with the carrier, subject to the destination country rules.'),
(115, 10, 'ar_SA', 'إذا لم تُرسل الشحنة بعد، يمكننا تغيير العنوان مجاناً. بعد الإرسال، يمكننا طلب إعادة تسليم أو تغيير العنوان لدى الناقل وفقاً لقواعد بلد الوجهة.'),
(116, 11, 'en_US', 'Yes, in most areas the courier can deliver to a nearby pickup point. Ask support to arrange it before the first delivery attempt, and bring your ID and tracking number when you collect the parcel.'),
(117, 11, 'ar_SA', 'نعم، في معظم المناطق يمكن للمندوب التسليم إلى نقطة استلام قريبة. اطلب من الدعم ترتيب ذلك قبل أول محاولة تسليم، وأحضر هويتك ورقم التتبع عند استلام الشحنة.'),
(118, 12, 'en_US', 'Lithium batteries are restricted: small batteries installed in devices may be accepted, but loose or damaged batteries are prohibited. Availability also depends on the destination country. Ask support to confirm before shipping.'),
(119, 12, 'ar_SA', 'بطاريات الليثيوم من السلع المقيدة: قد تُقبل البطاريات الصغيرة المثبتة داخل الأجهزة، لكن البطاريات المفكوكة أو التالفة محظورة. يعتمد القبول أيضاً على بلد الوجهة. اسأل الدعم للتأكد قبل الشحن.'),
(120, 13, 'en_US', 'Food and cosmetics can be shipped only to some destinations and only with the required documents (ingredient list, permits). Perishable food is not accepted. Check with support before ordering.'),
(121, 13, 'ar_SA', 'يمكن شحن الأغذية ومستحضرات التجميل إلى وجهات محددة فقط ومع المستندات المطلوبة (قائمة المكونات والتصاريح). لا تُقبل الأغذية القابلة للتلف. تحقق مع الدعم قبل الطلب.'),
(122, 14, 'en_US', 'If nobody is available, the courier will try again on the next business day or leave the parcel at a nearby pickup point with a notification. You can also ask support to reschedule the delivery.'),
(123, 14, 'ar_SA', 'إذا لم يكن هناك أحد متاح، فسيحاول المندوب مرة أخرى في يوم العمل التالي أو يترك الشحنة في نقطة استلام قريبة مع إشعار. يمكنك أيضاً أن تطلب من الدعم إعادة جدولة التسليم.'),
(124, 15, 'en_US', 'Your tracking number is included in the shipping confirmation email and in your order details. If you cannot find it, contact support with your order number and we will resend it.'),
(125, 15, 'ar_SA', 'رقم التتبع موجود في بريد تأكيد الشحن وفي تفاصيل طلبك. إذا لم تجده، تواصل مع الدعم مع رقم طلبك وسنعيد إرساله.');

-- ========== 管理员账号（MVP 简化认证；密码 admin123，仅本地） ==========
INSERT IGNORE INTO staff (user_code, name, password_hash, role, status) VALUES
('admin', 'Administrator', '$2b$10$reL8nsPvBR0cmRQ3KkRCn./7UBguG9pmQp2vLlTawpb1odohGJnWy', 'admin', 1);
-- ========== 未命中问题样例（M1-T1.12 未命中问题页演示；M2 接通后由机器人写入） ==========
INSERT IGNORE INTO unanswered_question (id, locale, question, cluster_id, resolved) VALUES
(1, 'en_US', 'Can I change the delivery address after dispatch?', NULL, 0),
(2, 'ar_SA', 'هل يمكنني تغيير عنوان التسليم بعد الإرسال؟', NULL, 0),
(3, 'en_US', 'Do you ship to remote islands?', NULL, 1);
