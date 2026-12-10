-- wm-cs MVP 全量 DDL（开发方案 §5，单实例机器人版）
-- 作者约定：主键 BIGINT UNSIGNED（雪花 ID 由应用生成，AUTO_INCREMENT 仅兜底）；
-- 时间全 UTC DATETIME(3)；编码 utf8mb4_0900_ai_ci。

-- ========== 5.1 全局配置（单实例） ==========
CREATE TABLE config_entry (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  config_key  VARCHAR(128)    NOT NULL,
  value_json  JSON            NOT NULL,
  version     INT             NOT NULL DEFAULT 1,
  updated_by  VARCHAR(64)     NOT NULL,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_config (config_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='全局配置（单实例）';

-- ========== 5.2 智能体配置 ==========
CREATE TABLE bot (
  id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code               VARCHAR(64)     NOT NULL,
  name               VARCHAR(128)    NOT NULL,
  status             TINYINT         NOT NULL DEFAULT 1,
  current_version_id BIGINT UNSIGNED NULL,
  created_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_bot_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='智能体实例（MVP 单实例）';

CREATE TABLE bot_version (
  id                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  bot_id              BIGINT UNSIGNED NOT NULL,
  version             INT             NOT NULL,
  flow_ref            VARCHAR(128)    NOT NULL COMMENT 'flow code@version',
  prompt_set_ref      VARCHAR(128)    NOT NULL COMMENT 'prompt code@version',
  model_policy_json   JSON            NOT NULL COMMENT '{intent:small, answer:large, translate:small...}',
  thresholds_json     JSON            NOT NULL,
  tools_json          JSON            NOT NULL COMMENT '[{name, enabled, mode}]',
  handoff_rule_set_ref VARCHAR(128)   NOT NULL,
  snapshot_json       JSON            NOT NULL COMMENT '发布时全量快照，会话回溯用',
  status              ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  published_at        DATETIME(3)     NULL,
  created_by          VARCHAR(64)     NOT NULL,
  created_at          DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_bot_version (bot_id, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Bot 版本（不可变快照）';

CREATE TABLE flow_definition (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  version    INT             NOT NULL,
  graph_json JSON            NOT NULL COMMENT '节点/边/路由规则（声明式）',
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_flow (code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='流程定义';

CREATE TABLE prompt_template (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  scene      VARCHAR(32)     NOT NULL COMMENT 'system/rag_answer/tool_answer/handoff_summary/assist_draft/translate',
  locale     VARCHAR(10)     NOT NULL COMMENT 'll_CC；骨架可用 * 表示通用',
  content    MEDIUMTEXT      NOT NULL,
  version    INT             NOT NULL,
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_prompt (code, scene, locale, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Prompt 模板';

CREATE TABLE tool_definition (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code          VARCHAR(64)     NOT NULL,
  contract_json JSON            NOT NULL COMMENT '入参/出参 JSON Schema',
  mode          ENUM('mock','real') NOT NULL DEFAULT 'mock',
  status        TINYINT         NOT NULL DEFAULT 1,
  updated_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_tool_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='工具定义';

CREATE TABLE handoff_rule_set (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  version    INT             NOT NULL,
  rules_json JSON            NOT NULL,
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_handoff (code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='转人工规则集';

-- ========== 5.3 知识库 ==========
CREATE TABLE kb_article (
  id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  category           VARCHAR(64)     NULL,
  tags               JSON            NULL,
  status             ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  current_version_id BIGINT UNSIGNED NULL,
  created_by         VARCHAR(64)     NOT NULL,
  created_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_kb_article_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='RAG 文章（MVP 单套，无站点）';

CREATE TABLE kb_article_version (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  article_id   BIGINT UNSIGNED NOT NULL,
  locale       VARCHAR(10)     NOT NULL COMMENT 'll_CC',
  title        VARCHAR(256)    NOT NULL,
  content_md   MEDIUMTEXT      NOT NULL,
  version      INT             NOT NULL,
  review_state ENUM('draft','reviewed','stale') NOT NULL DEFAULT 'draft',
  published_at DATETIME(3)     NULL,
  created_at   DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_kb_av (article_id, locale, version),
  KEY idx_kb_av_state (review_state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='文章语言版本';

CREATE TABLE kb_chunk_index (
  chunk_id          CHAR(26)        NOT NULL COMMENT 'ULID',
  article_version_id BIGINT UNSIGNED NOT NULL,
  es_doc_id         VARCHAR(64)     NOT NULL,
  seq               INT             NOT NULL,
  meta_json         JSON            NOT NULL COMMENT '首部/章节路径/长度',
  created_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (chunk_id),
  KEY idx_chunk_av (article_version_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='ES 文档关联表';

CREATE TABLE faq_entry (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  category       VARCHAR(64)     NULL,
  priority       INT             NOT NULL DEFAULT 0,
  status         ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  effective_from DATE            NULL,
  effective_to   DATE            NULL,
  created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_faq_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 条目（MVP 单套）';

CREATE TABLE faq_variant (
  id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  faq_id   BIGINT UNSIGNED NOT NULL,
  locale   VARCHAR(10)     NOT NULL,
  question VARCHAR(512)    NOT NULL,
  PRIMARY KEY (id),
  KEY idx_variant_faq (faq_id, locale)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 问法';

CREATE TABLE faq_answer (
  id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  faq_id    BIGINT UNSIGNED NOT NULL,
  locale    VARCHAR(10)     NOT NULL,
  answer_md TEXT            NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_faq_answer (faq_id, locale)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 答案';

CREATE TABLE unanswered_question (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  locale      VARCHAR(10)     NOT NULL,
  question    VARCHAR(1024)   NOT NULL,
  cluster_id  VARCHAR(64)     NULL,
  resolved    TINYINT         NOT NULL DEFAULT 0,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_unanswered (resolved, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='未命中问题';

-- ========== 5.4 会话与消息（MVP 核心） ==========
CREATE TABLE conversation (
  id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  public_id         CHAR(26)        NOT NULL COMMENT 'ULID，对外暴露',
  bot_version_id    BIGINT UNSIGNED NOT NULL COMMENT '会话快照版本',
  anonymous_token   CHAR(36)        NOT NULL COMMENT '匿名会话 token',
  reply_locale      VARCHAR(10)     NOT NULL COMMENT '当前回复语种（只影响后续消息）',
  state_json        JSON            NOT NULL COMMENT '跨轮槽位：last_tracking_no/last_intent…',
  status            ENUM('bot','queued','agent','closed') NOT NULL DEFAULT 'bot',
  closed_reason     VARCHAR(32)     NULL COMMENT 'user_closed/agent_closed/timeout',
  assigned_agent_id BIGINT UNSIGNED NULL COMMENT '二期',
  started_at        DATETIME(3)     NOT NULL,
  queued_at         DATETIME(3)     NULL COMMENT '二期',
  agent_joined_at   DATETIME(3)     NULL COMMENT '二期',
  closed_at         DATETIME(3)     NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_conv_public (public_id),
  KEY idx_conv_token (anonymous_token, status),
  KEY idx_conv_started (status, started_at),
  KEY idx_conv_agent (assigned_agent_id, status)   -- 二期
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会话';

CREATE TABLE message (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  seq             INT             NOT NULL COMMENT '会话内自增序号',
  client_msg_id   VARCHAR(64)     NULL COMMENT '客户端幂等键',
  sender_type     ENUM('user','bot','agent','system') NOT NULL,
  sender_id       VARCHAR(64)     NULL COMMENT '坐席 userCode / bot code',
  content_type    VARCHAR(16)     NOT NULL DEFAULT 'text' COMMENT 'text/card/attachment',
  content_json    JSON            NOT NULL,
  locale          VARCHAR(10)     NULL COMMENT '本条消息实际语种',
  trace_id        CHAR(32)        NULL,
  created_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_msg_seq (conversation_id, seq),
  UNIQUE KEY uk_msg_client (conversation_id, client_msg_id),
  KEY idx_msg_conv_time (conversation_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='消息（量大，后续按月分区）';

CREATE TABLE message_attachment (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  message_id BIGINT UNSIGNED NOT NULL,
  type       VARCHAR(16)     NOT NULL,
  oss_key    VARCHAR(512)    NOT NULL,
  meta_json  JSON            NULL,
  PRIMARY KEY (id),
  KEY idx_att_msg (message_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 二期表：MVP 建表但不写入
CREATE TABLE handoff (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  reason          VARCHAR(32)     NOT NULL COMMENT 'user_request/low_confidence/sentiment/sensitive/tool_failure/unresolved',
  priority        ENUM('normal','high') NOT NULL DEFAULT 'normal',
  package_json    JSON            NOT NULL COMMENT '交接包：summary/entities/attempts/suggested_reply',
  status          ENUM('queued','accepted','cancelled') NOT NULL DEFAULT 'queued',
  queued_at       DATETIME(3)     NOT NULL,
  accepted_at     DATETIME(3)     NULL,
  agent_id        BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  KEY idx_handoff_conv (conversation_id),
  KEY idx_handoff_queue (status, priority, queued_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='转人工';

CREATE TABLE conversation_summary (
  conversation_id BIGINT UNSIGNED NOT NULL,
  summary         TEXT            NOT NULL,
  intent          VARCHAR(64)     NULL,
  result          VARCHAR(32)     NULL,
  tags            JSON            NULL,
  generated_by    VARCHAR(16)     NOT NULL COMMENT 'ai/agent',
  edited_by       VARCHAR(64)     NULL,
  updated_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (conversation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会话小结';

-- ========== 5.5 坐席与路由（二期表，V1 建表但不写入） ==========
CREATE TABLE staff (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_code     VARCHAR(64)     NOT NULL COMMENT '登录标识',
  name          VARCHAR(64)     NOT NULL,
  password_hash VARCHAR(128)    NOT NULL COMMENT 'bcrypt',
  role          ENUM('admin','supervisor','agent') NOT NULL DEFAULT 'agent',
  status        TINYINT         NOT NULL DEFAULT 1,
  created_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_staff_code (user_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='坐席/管理员';

-- 一个坐席只绑定一个站点（PK 即约束）
CREATE TABLE staff_site_binding (
  staff_id BIGINT UNSIGNED NOT NULL,
  site_id  BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (staff_id),
  KEY idx_ssb_site (site_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='坐席站点绑定（唯一）';

CREATE TABLE staff_skill (
  staff_id   BIGINT UNSIGNED NOT NULL,
  skill_code VARCHAR(32)     NOT NULL COMMENT 'tracking/customs/claims',
  level      TINYINT         NOT NULL DEFAULT 1,
  PRIMARY KEY (staff_id, skill_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE staff_presence (
  staff_id   BIGINT UNSIGNED NOT NULL,
  state      ENUM('offline','idle','busy','away') NOT NULL DEFAULT 'offline',
  capacity   TINYINT         NOT NULL DEFAULT 5,
  active_cnt TINYINT         NOT NULL DEFAULT 0,
  updated_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (staff_id),
  KEY idx_presence_state (state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE routing_queue (
  id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  site_id          BIGINT UNSIGNED NOT NULL,
  name             VARCHAR(64)     NOT NULL,
  skill_filter_json JSON           NULL,
  priority         INT             NOT NULL DEFAULT 0,
  status           TINYINT         NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  KEY idx_queue_site (site_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE assignment (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  agent_id        BIGINT UNSIGNED NOT NULL,
  accepted_at     DATETIME(3)     NOT NULL,
  ended_at        DATETIME(3)     NULL,
  end_reason      VARCHAR(32)     NULL,
  PRIMARY KEY (id),
  KEY idx_assign_conv (conversation_id),
  KEY idx_assign_agent (agent_id, ended_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ========== 5.6 平台表 ==========
CREATE TABLE llm_call_log (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  trace_id        CHAR(32)        NOT NULL,
  conversation_id BIGINT UNSIGNED NULL,
  site_id         BIGINT UNSIGNED NOT NULL DEFAULT 0,
  task            VARCHAR(32)     NOT NULL COMMENT 'intent/rag_answer/tool/translate/handoff_summary/assist_draft/guard',
  provider        VARCHAR(32)     NOT NULL DEFAULT 'openai',
  model           VARCHAR(64)     NOT NULL,
  prompt_version  VARCHAR(64)     NULL,
  input_tokens    INT             NOT NULL DEFAULT 0,
  output_tokens   INT             NOT NULL DEFAULT 0,
  cost_usd        DECIMAL(12,6)   NOT NULL DEFAULT 0,
  latency_ms      INT             NOT NULL DEFAULT 0,
  status          VARCHAR(16)     NOT NULL COMMENT 'ok/error/fallback',
  error_code      VARCHAR(64)     NULL,
  created_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_llm_site_time (site_id, created_at),
  KEY idx_llm_trace (trace_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='LLM 调用审计（AI 侧独占写）';

CREATE TABLE audit_log (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  site_id     BIGINT UNSIGNED NOT NULL DEFAULT 0,
  actor_type  VARCHAR(16)     NOT NULL COMMENT 'staff/system/user',
  actor_id    VARCHAR(64)     NOT NULL,
  action      VARCHAR(64)     NOT NULL,
  object_type VARCHAR(32)     NOT NULL,
  object_id   VARCHAR(64)     NOT NULL,
  diff_json   JSON            NULL,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_audit_time (created_at),
  KEY idx_audit_obj (object_type, object_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE outbox_event (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  aggregate_type VARCHAR(32)     NOT NULL,
  aggregate_id   VARCHAR(64)     NOT NULL,
  event_type     VARCHAR(64)     NOT NULL,
  payload_json   JSON            NOT NULL,
  status         ENUM('pending','sent','failed') NOT NULL DEFAULT 'pending',
  retry_count    TINYINT         NOT NULL DEFAULT 0,
  created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  published_at   DATETIME(3)     NULL,
  PRIMARY KEY (id),
  KEY idx_outbox_status (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='事务性发件箱';