package com.wmcs.server.outbox;

import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.exception.MQClientException;
import org.apache.rocketmq.client.producer.DefaultMQProducer;
import org.apache.rocketmq.common.message.Message;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** RocketMQ 生产者（T1.6）：{@code wmcs.mq.enabled=true} 时启用，单例 producer 全部 topic 复用。 */
@Component
@ConditionalOnProperty(name = "wmcs.mq.enabled", havingValue = "true")
public class RocketMqEventPublisher implements EventPublisher, AutoCloseable {

  private static final Logger log = LoggerFactory.getLogger(RocketMqEventPublisher.class);

  private final DefaultMQProducer producer;

  public RocketMqEventPublisher(
      @Value("${wmcs.mq.namesrv:localhost:9876}") String namesrv,
      @Value("${wmcs.mq.producer-group:wmcs-producer}") String group) {
    this.producer = new DefaultMQProducer(group);
    producer.setNamesrvAddr(namesrv);
    producer.setSendMsgTimeout(3000);
    try {
      producer.start();
      log.info("rocketmq producer started namesrv={}", namesrv);
    } catch (MQClientException e) {
      throw new IllegalStateException("failed to start rocketmq producer", e);
    }
  }

  @Override
  public void send(String topic, String key, String payload) {
    Message msg = new Message(topic, key, payload.getBytes(StandardCharsets.UTF_8));
    try {
      producer.send(msg);
    } catch (Exception e) {
      throw new IllegalStateException("rocketmq send failed: " + e.getMessage(), e);
    }
  }

  @Override
  public void close() {
    producer.shutdown();
  }
}
