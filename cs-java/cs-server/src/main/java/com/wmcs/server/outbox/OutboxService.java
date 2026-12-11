package com.wmcs.server.outbox;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/**
 * Outbox 轮询（T1.6，方案 §9.5）：每 500ms 把 pending 事件投递给 {@link EventPublisher}。
 *
 * <p>成功 → status=sent + published_at；失败 → retry_count+1，保持 pending 等下一轮；连续失败超过 10 次记
 * failed（留给后续任务做告警）。
 */
@Service
public class OutboxService {

  public static final String TOPIC_KB = "kb_events"; // RocketMQ topic 仅允许 [%|a-zA-Z0-9_-]
  static final int MAX_RETRY = 10;
  private static final Logger log = LoggerFactory.getLogger(OutboxService.class);

  private final OutboxEventMapper mapper;
  private final EventPublisher publisher;

  public OutboxService(OutboxEventMapper mapper, EventPublisher publisher) {
    this.mapper = mapper;
    this.publisher = publisher;
  }

  public void pollOnce() {
    List<OutboxEvent> pending =
        mapper.selectList(
            Wrappers.<OutboxEvent>lambdaQuery()
                .eq(OutboxEvent::getStatus, "pending")
                .orderByAsc(OutboxEvent::getId)
                .last("LIMIT 50"));
    for (OutboxEvent e : pending) {
      try {
        publisher.send(topicFor(e), keyOf(e), e.getPayloadJson());
        e.setStatus("sent");
        e.setPublishedAt(LocalDateTime.now(ZoneOffset.UTC));
        mapper.updateById(e);
      } catch (Exception ex) {
        int retry = (e.getRetryCount() == null ? 0 : e.getRetryCount()) + 1;
        e.setRetryCount(retry);
        if (retry >= MAX_RETRY) {
          e.setStatus("failed");
        }
        mapper.updateById(e);
        log.warn("outbox publish failed id={} retry={}: {}", e.getId(), retry, ex.getMessage());
      }
    }
  }

  private static String topicFor(OutboxEvent e) {
    return TOPIC_KB;
  }

  private static String keyOf(OutboxEvent e) {
    return e.getAggregateType() + ":" + e.getAggregateId();
  }
}
