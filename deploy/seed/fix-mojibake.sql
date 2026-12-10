-- 本地开发库一次性修复：T0.4 seed 曾以 latin1 客户端导入，阿语被双重编码（mojibake）
-- 原理：把已按 latin1 解读的字符还原为字节，再以 utf8mb4 重新解读；纯 ASCII 行转换前后不变，可全表执行
-- 使用：docker exec -i wmcs-mysql mysql --default-character-set=utf8mb4 -uroot -proot wmcs < deploy/seed/fix-mojibake.sql

UPDATE kb_article_version
SET title      = CONVERT(BINARY(CONVERT(title USING latin1)) USING utf8mb4),
    content_md = CONVERT(BINARY(CONVERT(content_md USING latin1)) USING utf8mb4)
WHERE title REGEXP '[ØÙ]' OR content_md REGEXP '[ØÙ]';

UPDATE faq_variant
SET question = CONVERT(BINARY(CONVERT(question USING latin1)) USING utf8mb4)
WHERE question REGEXP '[ØÙ]';

UPDATE faq_answer
SET answer_md = CONVERT(BINARY(CONVERT(answer_md USING latin1)) USING utf8mb4)
WHERE answer_md REGEXP '[ØÙ]';

UPDATE config_entry
SET value_json = CONVERT(BINARY(CONVERT(value_json USING latin1)) USING utf8mb4)
WHERE config_key IN ('welcome', 'quick_replies', 'privacy_notice')
  AND value_json REGEXP '[ØÙ]';