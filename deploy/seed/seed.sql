-- wm-cs MVP 种子数据
-- 内容均为演示样例（品牌名 XX Logistics 占位，上线前由内容团队替换）。

-- ========== 全局配置 ==========
INSERT IGNORE INTO config_entry (config_key, value_json, updated_by) VALUES
('locales',        '{"primary":"en_US","supported":["en_US","ar_SA"],"rtl":["ar_SA"]}', 'seed'),
('brand',          '{"name":"XX Logistics","tone":"professional, courteous, concise"}', 'seed'),
('welcome',        '{"en_US":"Hi! I am the XX Logistics assistant. How can I help you today?","ar_SA":"مرحباً! أنا مساعد XX Logistics. كيف يمكنني مساعدتك اليوم؟"}', 'seed'),
('quick_replies',  '[{"en_US":"Track my shipment","ar_SA":"تتبع شحنتي","action":"track"},{"en_US":"Delivery time","ar_SA":"وقت التسليم","action":"estimate"},{"en_US":"Shipping restrictions","ar_SA":"قيود الشحن","action":"faq"}]', 'seed'),
('thresholds',     '{"faq_direct_answer":0.86,"rag_min_score":0.55,"groundedness_min":0.70,"max_fallback_turns":2}', 'seed'),
('privacy_notice', '{"en_US":"This chat is recorded to improve our service. Do not share passwords or payment details.","ar_SA":"يتم تسجيل هذه المحادثة لتحسين خدمتنا. لا تشارك كلمات المرور أو بيانات الدفع."}', 'seed');

-- ========== AI 依赖配置（M3-T3.11 后台化；密钥留空 = 沿用环境变量/Secret） ==========
INSERT IGNORE INTO config_entry (config_key, value_json, updated_by) VALUES
('ai_llm',       '{"provider":"openai","baseUrl":"https://api.openai.com/v1","apiKey":"","modelSmall":"gpt-4.1-mini","modelMedium":"gpt-4.1","modelLarge":"gpt-4.1","modelFallback":"gpt-4.1-mini","temperature":0.2,"timeoutSeconds":30}', 'seed'),
('ai_embedding', '{"provider":"dashscope","baseUrl":"https://dashscope.aliyuncs.com","apiKey":"","model":"text-embedding-v4","dims":1024}', 'seed'),
('ai_rerank',    '{"enabled":true,"baseUrl":"https://dashscope.aliyuncs.com","apiKey":"","model":"qwen3.7-text-rerank","topN":6,"timeoutSeconds":2}', 'seed'),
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
 'You are the customer service assistant for XX Logistics, a cross-border parcel company. Tone: professional, courteous, concise. Answer only from the provided context. If the context is insufficient, say you cannot confirm and offer alternatives. Never invent tracking events, prices, or delivery dates.',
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

-- ========== 样例文章（en_US 2 篇 + ar_SA 1 篇，内容为演示样例） ==========
INSERT IGNORE INTO kb_article (id, category, tags, status, current_version_id, created_by) VALUES
(1, 'customs', '["customs","clearance"]', 'published', 1, 'seed'),
(2, 'delivery', '["delivery","eta"]', 'published', 2, 'seed'),
(3, 'customs', '["customs","clearance"]', 'published', 3, 'seed');

INSERT IGNORE INTO kb_article_version (id, article_id, locale, title, content_md, version, review_state, published_at) VALUES
(1, 1, 'en_US', 'Customs Clearance Guide',
 '# Customs Clearance Guide\n\n## What is customs clearance?\nEvery cross-border parcel must pass customs before final delivery. Clearance usually takes 1-3 business days after the parcel arrives at the destination country.\n\n## Why is my parcel held at customs?\nA parcel can be held if the declared value is missing, the item requires an import licence, or duties have not been paid. You will receive a notification with the required action.\n\n## What should I prepare?\n- A copy of your ID or passport\n- The purchase receipt\n- Any licence required for restricted goods\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(2, 2, 'en_US', 'Delivery Time Estimates',
 '# Delivery Time Estimates\n\n## Standard delivery\nStandard cross-border delivery takes 5-10 business days depending on the destination country and customs processing.\n\n## Express delivery\nExpress delivery takes 2-5 business days. Delays may occur during public holidays or peak season.\n\n## Tracking your parcel\nYou can track your parcel at any time with the tracking number provided in your confirmation email.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3)),
(3, 3, 'ar_SA', 'دليل التخليص الجمركي',
 '# دليل التخليص الجمركي\n\n## ما هو التخليص الجمركي؟\nيجب أن تمر كل شحنة عبر الجمارك قبل التسليم النهائي. يستغرق التخليص عادةً من 1 إلى 3 أيام عمل بعد وصول الشحنة إلى بلد الوجهة.\n\n## لماذا تم احتجاز شحنتي؟\nقد يتم احتجاز الشحنة إذا كانت القيمة المعلنة مفقودة أو كان العنصر يتطلب ترخيص استيراد أو لم يتم دفع الرسوم. ستتلقى إشعاراً بالإجراء المطلوب.\n',
 1, 'reviewed', CURRENT_TIMESTAMP(3));

-- ========== 样例 FAQ（3 条） ==========
INSERT IGNORE INTO faq_entry (id, category, priority, status) VALUES
(1, 'tracking', 10, 'published'),
(2, 'delivery', 5, 'published'),
(3, 'restrictions', 5, 'published');

INSERT IGNORE INTO faq_variant (faq_id, locale, question) VALUES
(1, 'en_US', 'How can I track my parcel?'),
(1, 'en_US', 'Where is my shipment?'),
(1, 'ar_SA', 'كيف يمكنني تتبع شحنتي؟'),
(2, 'en_US', 'How long does delivery take?'),
(2, 'ar_SA', 'كم يستغرق التسليم؟'),
(3, 'en_US', 'What items cannot be shipped?');

INSERT IGNORE INTO faq_answer (faq_id, locale, answer_md) VALUES
(1, 'en_US', 'You can track your parcel with the tracking number from your confirmation email. Enter it in the tracking page or ask me with the tracking number here.'),
(1, 'ar_SA', 'يمكنك تتبع شحنتك باستخدام رقم التتبع الموجود في بريد التأكيد. أدخله في صفحة التتبع أو اسألني برقم التتبع هنا.'),
(2, 'en_US', 'Standard delivery takes 5-10 business days; express takes 2-5 business days, excluding customs delays.'),
(2, 'ar_SA', 'يستغرق التسليم العادي من 5 إلى 10 أيام عمل، والتسليم السريع من 2 إلى 5 أيام عمل، باستثناء تأخيرات الجمارك.'),
(3, 'en_US', 'Batteries, flammable liquids, weapons and counterfeit goods cannot be shipped. Contact us for a full restricted-items list.');

-- ========== 管理员账号（MVP 简化认证；密码 admin123，仅本地） ==========
INSERT IGNORE INTO staff (user_code, name, password_hash, role, status) VALUES
('admin', 'Administrator', '$2b$10$reL8nsPvBR0cmRQ3KkRCn./7UBguG9pmQp2vLlTawpb1odohGJnWy', 'admin', 1);
-- ========== 未命中问题样例（M1-T1.12 未命中问题页演示；M2 接通后由机器人写入） ==========
INSERT IGNORE INTO unanswered_question (id, locale, question, cluster_id, resolved) VALUES
(1, 'en_US', 'Can I change the delivery address after dispatch?', NULL, 0),
(2, 'ar_SA', 'هل يمكنني تغيير عنوان التسليم بعد الإرسال؟', NULL, 0),
(3, 'en_US', 'Do you ship to remote islands?', NULL, 1);
