package com.wmcs.server.outbox;

/**
 * 事件投递出口（T1.6）：生产实现为 RocketMQ 生产者；测试/本地无 MQ 时由配置切换到日志实现。
 *
 * <p>入参为 outbox_event 行的三元组，实现方自行决定 topic 与消息键。
 */
public interface EventPublisher {

  /**
   * 投递一条 outbox 事件。
   *
   * @param topic RocketMQ topic（如 {@code kb_events}）
   * @param key 消息业务键（用于顺序与去重，一般取 aggregateType:aggregateId）
   * @param payload 事件 JSON
   */
  void send(String topic, String key, String payload);
}
