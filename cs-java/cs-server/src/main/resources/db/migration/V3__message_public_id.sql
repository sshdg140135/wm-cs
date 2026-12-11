-- M3-T3.1：消息对外 ID（ULID）。V1 message 表只有自增 id，对外暴露与幂等回执需要稳定 ID。
ALTER TABLE message
  ADD COLUMN public_id CHAR(26) NULL COMMENT '对外 ULID' AFTER id;
UPDATE message SET public_id = CONCAT('LEGACY', LPAD(id, 20, '0')) WHERE public_id IS NULL;
ALTER TABLE message MODIFY COLUMN public_id CHAR(26) NOT NULL COMMENT '对外 ULID';
ALTER TABLE message ADD UNIQUE KEY uk_msg_public (public_id);
