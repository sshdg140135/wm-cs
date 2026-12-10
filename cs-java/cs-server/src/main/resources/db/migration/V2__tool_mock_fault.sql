-- M1-T1.3：工具故障开关（方案 §7.5：mock.fault 支持 timeout / error / empty 三档）
ALTER TABLE tool_definition
  ADD COLUMN mock_fault ENUM('none','timeout','error','empty') NOT NULL DEFAULT 'none'
  COMMENT 'Mock 故障注入档位（none=正常）'
  AFTER mode;