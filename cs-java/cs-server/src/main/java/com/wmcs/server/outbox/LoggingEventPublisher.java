package com.wmcs.server.outbox;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** 无 MQ 环境（单测 / 未启用 RocketMQ 的本地开发）的兜底投递：只记日志并视为成功，保证 outbox 正常流转。 */
@Component
@ConditionalOnProperty(name = "wmcs.mq.enabled", havingValue = "false", matchIfMissing = true)
public class LoggingEventPublisher implements EventPublisher {

  private static final Logger log = LoggerFactory.getLogger(LoggingEventPublisher.class);

  @Override
  public void send(String topic, String key, String payload) {
    log.info("[mq-disabled] topic={} key={} payload={}", topic, key, payload);
  }
}
