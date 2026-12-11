-- 测试专用最小 schema（H2 MySQL 模式）；只建当前任务涉及的表，DDL 以 V1 为准简化。
CREATE TABLE IF NOT EXISTS staff (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  user_code     VARCHAR(64)  NOT NULL,
  name          VARCHAR(64)  NOT NULL,
  password_hash VARCHAR(128) NOT NULL,
  role          VARCHAR(16)  NOT NULL DEFAULT 'agent',
  status        TINYINT      NOT NULL DEFAULT 1,
  created_at    TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (user_code)
);

CREATE TABLE IF NOT EXISTS config_entry (
  id          BIGINT       NOT NULL AUTO_INCREMENT,
  config_key  VARCHAR(128) NOT NULL,
  value_json  VARCHAR(4000) NOT NULL,
  version     INT          NOT NULL DEFAULT 1,
  updated_by  VARCHAR(64)  NOT NULL,
  created_at  TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at  TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (config_key)
);

-- admin / admin123（与 deploy/seed/seed.sql 相同 bcrypt 散列）
INSERT INTO staff (user_code, name, password_hash, role, status)
SELECT 'admin', 'Administrator', '$2b$10$reL8nsPvBR0cmRQ3KkRCn./7UBguG9pmQp2vLlTawpb1odohGJnWy', 'admin', 1
WHERE NOT EXISTS (SELECT 1 FROM staff WHERE user_code = 'admin');

-- agent / admin123：用于验证非 admin 角色被 403 拦截
INSERT INTO staff (user_code, name, password_hash, role, status)
SELECT 'agent', 'Agent', '$2b$10$reL8nsPvBR0cmRQ3KkRCn./7UBguG9pmQp2vLlTawpb1odohGJnWy', 'agent', 1
WHERE NOT EXISTS (SELECT 1 FROM staff WHERE user_code = 'agent');

INSERT INTO config_entry (config_key, value_json, updated_by)
SELECT 'brand', '{"name":"XX Logistics","tone":"professional, courteous, concise"}', 'seed'
WHERE NOT EXISTS (SELECT 1 FROM config_entry WHERE config_key = 'brand');

INSERT INTO config_entry (config_key, value_json, updated_by)
SELECT 'welcome', '{"en_US":"Hi! How can I help?","ar_SA":"مرحباً!"}', 'seed'
WHERE NOT EXISTS (SELECT 1 FROM config_entry WHERE config_key = 'welcome');
-- M1-T1.1 Bot / bot_version
CREATE TABLE IF NOT EXISTS bot (
  id                 BIGINT       NOT NULL AUTO_INCREMENT,
  code               VARCHAR(64)  NOT NULL,
  name               VARCHAR(128) NOT NULL,
  status             TINYINT      NOT NULL DEFAULT 1,
  current_version_id BIGINT       NULL,
  created_at         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (code)
);

CREATE TABLE IF NOT EXISTS bot_version (
  id                   BIGINT        NOT NULL AUTO_INCREMENT,
  bot_id               BIGINT        NOT NULL,
  version              INT           NOT NULL,
  flow_ref             VARCHAR(128)  NOT NULL,
  prompt_set_ref       VARCHAR(128)  NOT NULL,
  model_policy_json    VARCHAR(4000) NOT NULL,
  thresholds_json      VARCHAR(4000) NOT NULL,
  tools_json           VARCHAR(4000) NOT NULL,
  handoff_rule_set_ref VARCHAR(128)  NOT NULL,
  snapshot_json        VARCHAR(8000) NOT NULL,
  status               VARCHAR(16)   NOT NULL DEFAULT 'draft',
  published_at         TIMESTAMP(3)  NULL,
  created_by           VARCHAR(64)   NOT NULL,
  created_at           TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (bot_id, version)
);

INSERT INTO bot (id, code, name, status, current_version_id)
SELECT 1, 'bot_main', 'Main Support Bot', 1, NULL
WHERE NOT EXISTS (SELECT 1 FROM bot WHERE id = 1);

-- M1-T1.2 prompt_template
CREATE TABLE IF NOT EXISTS prompt_template (
  id         BIGINT        NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)   NOT NULL,
  scene      VARCHAR(32)   NOT NULL,
  locale     VARCHAR(10)   NOT NULL,
  content    VARCHAR(4000) NOT NULL,
  version    INT           NOT NULL,
  status     VARCHAR(16)   NOT NULL DEFAULT 'draft',
  created_at TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (code, scene, locale, version)
);

-- M1-T1.3 tool_definition（含 V2 mock_fault）
CREATE TABLE IF NOT EXISTS tool_definition (
  id            BIGINT        NOT NULL AUTO_INCREMENT,
  code          VARCHAR(64)   NOT NULL,
  contract_json VARCHAR(4000) NOT NULL,
  mode          VARCHAR(8)    NOT NULL DEFAULT 'mock',
  mock_fault    VARCHAR(16)   NOT NULL DEFAULT 'none',
  status        TINYINT       NOT NULL DEFAULT 1,
  updated_at    TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (code)
);

-- M1-T1.4 知识库：文章 / 版本 / chunk 关联
CREATE TABLE IF NOT EXISTS kb_article (
  id                 BIGINT       NOT NULL AUTO_INCREMENT,
  category           VARCHAR(64)  NULL,
  tags               VARCHAR(2000) NULL,
  status             VARCHAR(16)  NOT NULL DEFAULT 'draft',
  current_version_id BIGINT       NULL,
  created_by         VARCHAR(64)  NOT NULL,
  created_at         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS kb_article_version (
  id           BIGINT        NOT NULL AUTO_INCREMENT,
  article_id   BIGINT        NOT NULL,
  locale       VARCHAR(10)   NOT NULL,
  title        VARCHAR(256)  NOT NULL,
  content_md   VARCHAR(20000) NOT NULL,
  version      INT           NOT NULL,
  review_state VARCHAR(16)   NOT NULL DEFAULT 'draft',
  published_at TIMESTAMP(3)  NULL,
  created_at   TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE (article_id, locale, version)
);

CREATE TABLE IF NOT EXISTS kb_chunk_index (
  chunk_id           CHAR(26)  NOT NULL,
  article_version_id BIGINT    NOT NULL,
  es_doc_id          VARCHAR(64) NOT NULL,
  seq                INT       NOT NULL,
  meta_json          VARCHAR(4000) NOT NULL,
  created_at         TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (chunk_id)
);

-- M1-T1.5 FAQ：条目 / 问法 / 答案
CREATE TABLE IF NOT EXISTS faq_entry (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  category       VARCHAR(64)  NULL,
  priority       INT          NOT NULL DEFAULT 0,
  status         VARCHAR(16)  NOT NULL DEFAULT 'draft',
  effective_from DATE         NULL,
  effective_to   DATE         NULL,
  created_at     TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at     TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS faq_variant (
  id       BIGINT       NOT NULL AUTO_INCREMENT,
  faq_id   BIGINT       NOT NULL,
  locale   VARCHAR(10)  NOT NULL,
  question VARCHAR(512) NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS faq_answer (
  id        BIGINT       NOT NULL AUTO_INCREMENT,
  faq_id    BIGINT       NOT NULL,
  locale    VARCHAR(10)  NOT NULL,
  answer_md VARCHAR(20000) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE (faq_id, locale)
);

CREATE TABLE IF NOT EXISTS unanswered_question (
  id         BIGINT        NOT NULL AUTO_INCREMENT,
  locale     VARCHAR(10)   NOT NULL,
  question   VARCHAR(1024) NOT NULL,
  cluster_id VARCHAR(64)   NULL,
  resolved   TINYINT       NOT NULL DEFAULT 0,
  created_at TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id)
);

-- M1-T1.6 事务性发件箱
CREATE TABLE IF NOT EXISTS outbox_event (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  aggregate_type VARCHAR(32)  NOT NULL,
  aggregate_id   VARCHAR(64)  NOT NULL,
  event_type     VARCHAR(64)  NOT NULL,
  payload_json   VARCHAR(4000) NOT NULL,
  status         VARCHAR(16)  NOT NULL DEFAULT 'pending',
  retry_count    TINYINT      NOT NULL DEFAULT 0,
  created_at     TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  published_at   TIMESTAMP(3) NULL,
  PRIMARY KEY (id)
);

-- M2-T2.13 工具运行时种子（Mock 语料固定，见方案 §7.5）
INSERT INTO tool_definition (code, contract_json, mode, mock_fault, status)
SELECT 'track_shipment', '{"input":{"type":"object","required":["tracking_no"]}}', 'mock', 'none', 1
WHERE NOT EXISTS (SELECT 1 FROM tool_definition WHERE code = 'track_shipment');
INSERT INTO tool_definition (code, contract_json, mode, mock_fault, status)
SELECT 'estimate_delivery', '{"input":{"type":"object","required":["tracking_no"]}}', 'mock', 'none', 1
WHERE NOT EXISTS (SELECT 1 FROM tool_definition WHERE code = 'estimate_delivery');
INSERT INTO tool_definition (code, contract_json, mode, mock_fault, status)
SELECT 'list_exceptions', '{"input":{"type":"object"}}', 'mock', 'none', 1
WHERE NOT EXISTS (SELECT 1 FROM tool_definition WHERE code = 'list_exceptions');
