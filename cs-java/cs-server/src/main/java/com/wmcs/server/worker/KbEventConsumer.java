package com.wmcs.server.worker;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.consumer.DefaultMQPushConsumer;
import org.apache.rocketmq.client.consumer.listener.ConsumeConcurrentlyStatus;
import org.apache.rocketmq.client.consumer.listener.MessageListenerConcurrently;
import org.apache.rocketmq.common.consumer.ConsumeFromWhere;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.SmartLifecycle;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * 知识发布事件消费者（M1-T1.6，方案 §9.5）：订阅 RocketMQ {@code kb_events}，把 {@code {type, id, versionId?}} 转发给
 * Python {@code POST /internal/rag/ingest}。
 *
 * <p>消费失败返回 RECONSUME_LATER（RocketMQ 自带重试 16 次后进死信），保证发布后最终一致。 仅在 {@code wmcs.mq.enabled=true}
 * 时启用；测试与本地无 MQ 环境不启动。
 */
@Component
@ConditionalOnProperty(name = "wmcs.mq.enabled", havingValue = "true")
public class KbEventConsumer implements SmartLifecycle {

  public static final String TOPIC_KB = "kb_events";
  private static final Logger log = LoggerFactory.getLogger(KbEventConsumer.class);

  private final ObjectMapper objectMapper;
  private final RestClient restClient;
  private final String namesrv;
  private final String consumerGroup;
  private final String aiBaseUrl;
  private final String internalToken;
  private DefaultMQPushConsumer consumer;
  private volatile boolean running;

  public KbEventConsumer(
      ObjectMapper objectMapper,
      @Value("${wmcs.mq.namesrv:localhost:9876}") String namesrv,
      @Value("${wmcs.mq.kb-consumer-group:wmcs-kb-ingest}") String consumerGroup,
      @Value("${wmcs.ai.base-url:http://localhost:8000}") String aiBaseUrl,
      @Value("${wmcs.ai.internal-token:dev-internal-token}") String internalToken) {
    this.objectMapper = objectMapper;
    this.namesrv = namesrv;
    this.consumerGroup = consumerGroup;
    this.aiBaseUrl = aiBaseUrl;
    this.internalToken = internalToken;
    this.restClient =
        RestClient.builder()
            .baseUrl(aiBaseUrl)
            // JDK HttpClient 默认对明文 HTTP 尝试 h2c 升级（发 Upgrade 头），uvicorn 会拒绝；
            // 显式钉 HTTP/1.1
            .requestFactory(
                new JdkClientHttpRequestFactory(
                    HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build()))
            .build();
  }

  @Override
  public void start() {
    consumer = new DefaultMQPushConsumer(consumerGroup);
    consumer.setNamesrvAddr(namesrv);
    consumer.setConsumeFromWhere(ConsumeFromWhere.CONSUME_FROM_LAST_OFFSET);
    try {
      consumer.subscribe(TOPIC_KB, "*");
      consumer.registerMessageListener(
          (MessageListenerConcurrently)
              (msgs, context) -> {
                for (var msg : msgs) {
                  String body = new String(msg.getBody(), StandardCharsets.UTF_8);
                  if (!handle(body)) {
                    return ConsumeConcurrentlyStatus.RECONSUME_LATER;
                  }
                }
                return ConsumeConcurrentlyStatus.CONSUME_SUCCESS;
              });
      consumer.start();
      running = true;
      log.info("kb event consumer started namesrv={} group={}", namesrv, consumerGroup);
    } catch (Exception e) {
      throw new IllegalStateException("failed to start kb event consumer", e);
    }
  }

  boolean handle(String body) {
    try {
      JsonNode node = objectMapper.readTree(body);
      String type = node.path("type").asText();
      long id = node.path("id").asLong();
      if (!"article".equals(type) && !"faq".equals(type)) {
        log.warn("ignoring kb event with unknown type: {}", body);
        return true;
      }
      restClient
          .post()
          .uri("/internal/rag/ingest")
          .header("X-Internal-Token", internalToken)
          .contentType(MediaType.APPLICATION_JSON)
          .body(body)
          .retrieve()
          .toBodilessEntity();
      log.info("ingest forwarded type={} id={}", type, id);
      return true;
    } catch (Exception e) {
      log.warn("ingest forward failed, will retry: {}", e.getMessage());
      return false;
    }
  }

  @Override
  public void stop() {
    if (consumer != null) {
      consumer.shutdown();
    }
    running = false;
  }

  @Override
  public boolean isRunning() {
    return running;
  }
}
