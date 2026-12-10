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
