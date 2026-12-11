package com.wmcs.server.outbox;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

/** Outbox 轮询调度（T1.6）：每 500ms 一轮，方案 §9.5。测试可关闭。 */
@Configuration
@EnableScheduling
@ConditionalOnProperty(
    name = "wmcs.outbox.scheduler.enabled",
    havingValue = "true",
    matchIfMissing = true)
public class OutboxScheduler {

  private final OutboxService outboxService;

  public OutboxScheduler(OutboxService outboxService) {
    this.outboxService = outboxService;
  }

  @Scheduled(fixedDelay = 500)
  public void poll() {
    outboxService.pollOnce();
  }
}
