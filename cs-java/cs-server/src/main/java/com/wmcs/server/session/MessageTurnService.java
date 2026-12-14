package com.wmcs.server.session;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.id.Ulid;
import com.wmcs.common.trace.TraceIds;
import com.wmcs.server.infra.ai.AiRespondClient;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * 消息主链路（M3-T3.2，方案 §9.1）：幂等落库 → 会话锁 → 调 Python SSE → 事件透传 → 机器人消息落库。
 *
 * <p>降级（§9.1）：Python 不可用 → Java 内置 FAQ 精确匹配兜底话术；仍无 → 通用兜底 + 替代问法。 handoff MVP 恒为 null（Python 节点短路）。
 */
@Service
public class MessageTurnService {

  private static final Logger log = LoggerFactory.getLogger(MessageTurnService.class);
  static final int HISTORY_LIMIT = 20;

  private final SessionService sessionService;
  private final AiRespondClient aiClient;
  private final FaqFallbackService faqFallback;
  private final ObjectMapper objectMapper;
  private final ConcurrentHashMap<Long, ReentrantLock> conversationLocks =
      new ConcurrentHashMap<>();
  private final long lockWaitMillis;

  public MessageTurnService(
      SessionService sessionService,
      AiRespondClient aiClient,
      FaqFallbackService faqFallback,
      ObjectMapper objectMapper,
      @Value("${wmcs.session.turn-lock-wait:10s}") java.time.Duration lockWait) {
    this.sessionService = sessionService;
    this.aiClient = aiClient;
    this.faqFallback = faqFallback;
    this.objectMapper = objectMapper;
    this.lockWaitMillis = lockWait.toMillis();
  }

  public interface SseSink {
    void event(String name, JsonNode data) throws IOException;
  }

  /**
   * 执行一个用户回合并逐事件写出。返回后 SSE 已可关闭。
   *
   * @param clientMsgId 客户端幂等键；重复时把已落库的历史消息作为事件回放后返回
   */
  public void executeTurn(
      Conversation conversation, String clientMsgId, String text, String traceId, SseSink sink) {
    ReentrantLock lock =
        conversationLocks.computeIfAbsent(conversation.getId(), id -> new ReentrantLock());
    boolean acquired;
    try {
      acquired = lock.tryLock(lockWaitMillis, java.util.concurrent.TimeUnit.MILLISECONDS);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      acquired = false;
    }
    if (!acquired) {
      emitError(sink, "CS-CONV-409", "conversation is busy, please retry");
      return;
    }
    try {
      runLocked(conversation, clientMsgId, text, traceId, sink);
    } finally {
      lock.unlock();
    }
  }

  private void runLocked(
      Conversation conversation, String clientMsgId, String text, String traceId, SseSink sink) {
    Message userMessage =
        sessionService.appendUserMessage(conversation, clientMsgId, text, traceId);

    // 幂等回放：该 clientMsgId 已有机器人回复（重复提交）→ 直接回放，不再调 Python
    Message existingReply =
        sessionService.findBotReplyAfter(conversation.getId(), userMessage.getSeq());
    if (existingReply != null) {
      replay(conversation, userMessage, existingReply, sink);
      return;
    }

    String replyLocale = conversation.getReplyLocale();
    String messageId = Ulid.generate();
    safeEvent(sink, "message.started", objectMapper.createObjectNode().put("messageId", messageId));

    AiRespondClient.TurnStream stream = null;
    boolean fallback = false;
    String replyText = null;
    String replyDetectedLocale = null;
    JsonNode citations = null;
    JsonNode card = null;
    JsonNode slotsOut = null;
    try {
      stream = aiClient.openTurn(buildPayload(conversation, text, traceId));
      AiRespondClient.TurnEvent event;
      while ((event = stream.next()) != null) {
        switch (event.name()) {
          case "message.delta" -> {
            ObjectNode delta = event.data().deepCopy();
            delta.put("messageId", messageId);
            safeEvent(sink, "message.delta", delta);
          }
          case "message.completed" -> {
            replyText = event.data().path("reply").asText("");
            replyDetectedLocale = textOrNull(event.data().path("locale"));
            citations = event.data().path("citations");
            card = event.data().path("card");
            slotsOut = event.data().path("slots");
          }
          case "tool.step", "citation" -> safeEvent(sink, event.name(), event.data());
          default -> {
            // 未知事件不透传（协议收敛）
          }
        }
      }
      if (replyText == null || replyText.isBlank()) {
        // 空回复（如工具全失败时 Python 返回空 answer）同样视为失败，走 Java 兜底话术
        fallback = true;
      }
    } catch (Exception e) {
      log.warn(
          "ai respond failed for conversation {}: {}", conversation.getPublicId(), e.getMessage());
      fallback = true;
    } finally {
      if (stream != null) {
        stream.close();
      }
    }

    if (fallback) {
      replyText = fallbackReply(conversation, text);
      replyDetectedLocale = conversation.getReplyLocale();
      citations = null;
      card = null;
      slotsOut = null;
      // 兜底话术也要以 delta 流式发给客户端（协议一致，Widget 只消费 delta）
      ObjectNode delta = objectMapper.createObjectNode();
      delta.put("messageId", messageId);
      delta.put("text", replyText);
      delta.put("fallback", true);
      safeEvent(sink, "message.delta", delta);
    }

    // 自动语言跟随（§9.4）：未手动切换过时把识别语种写回 reply_locale
    if (replyDetectedLocale != null && !replyDetectedLocale.equals(conversation.getReplyLocale())) {
      sessionService.maybeFollowLocale(conversation, replyDetectedLocale);
    }

    Message botMessage =
        sessionService.appendBotMessage(
            conversation, replyText, replyDetectedLocale, citations, card, traceId);
    if (slotsOut != null && slotsOut.isObject() && !slotsOut.isEmpty()) {
      sessionService.updateState(conversation, slotsOut);
    }

    ObjectNode completed = objectMapper.createObjectNode();
    completed.put("messageId", botMessage.getPublicId());
    completed.put("seq", botMessage.getSeq());
    completed.put(
        "locale",
        replyDetectedLocale == null ? conversation.getReplyLocale() : replyDetectedLocale);
    completed.put("reply", replyText); // 客户端可据全文校正打字机结果
    if (card != null && card.isObject() && !card.isEmpty()) {
      completed.set("card", card); // 查件富卡片（T3.6）
    }
    if (citations != null && citations.isArray()) {
      completed.set("citations", citations);
    } else {
      completed.set("citations", objectMapper.createArrayNode());
    }
    completed.putNull("handoff"); // MVP 恒为 null（§9.2）
    safeEvent(sink, "message.completed", completed);
  }

  private JsonNode buildPayload(Conversation conversation, String text, String traceId) {
    ObjectNode payload = objectMapper.createObjectNode();
    payload.put("conversationId", conversation.getPublicId());
    payload.put("botVersionId", conversation.getBotVersionId());
    payload.put("replyLocale", conversation.getReplyLocale());

    JsonNode state = sessionService.state(conversation);
    JsonNode slots = state.path("slots");
    if (slots.isObject()) {
      payload.set("slots", slots);
    } else {
      payload.set("slots", objectMapper.createObjectNode());
    }

    ObjectNode message = payload.putObject("message");
    message.put("type", "text");
    message.put("text", text);

    payload.set("history", sessionService.recentHistory(conversation, HISTORY_LIMIT));
    payload.put("traceId", traceId == null ? TraceIds.current() : traceId);
    return payload;
  }

  private void replay(
      Conversation conversation, Message userMessage, Message botReply, SseSink sink) {
    String messageId = botReply.getPublicId();
    safeEvent(sink, "message.started", objectMapper.createObjectNode().put("messageId", messageId));
    String text = textOf(botReply);
    ObjectNode delta = objectMapper.createObjectNode();
    delta.put("messageId", messageId);
    delta.put("text", text);
    delta.put("replayed", true);
    safeEvent(sink, "message.delta", delta);

    ObjectNode completed = objectMapper.createObjectNode();
    completed.put("messageId", messageId);
    completed.put("seq", botReply.getSeq());
    completed.put("locale", botReply.getLocale());
    completed.set("citations", citationsOf(botReply));
    completed.putNull("handoff");
    safeEvent(sink, "message.completed", completed);
  }

  private String fallbackReply(Conversation conversation, String text) {
    String locale = conversation.getReplyLocale();
    String faq = faqFallback.match(text, locale);
    if (faq != null) {
      return faq;
    }
    if ("ar_SA".equals(locale)) {
      return "عذراً، لا أستطيع معالجة طلبك الآن. يمكنك تجربة أحد هذه الأسئلة:\n"
          + "- تتبع شحنتي\n- كم يستغرق التسليم؟\n- ما العناصر التي لا يمكن شحنها؟";
    }
    return "Sorry, I can't process your request right now. You can try one of these instead:\n"
        + "- Track my parcel\n- How long does delivery take?\n- What items cannot be shipped?";
  }

  private void emitError(SseSink sink, String code, String message) {
    ObjectNode error = objectMapper.createObjectNode();
    error.put("code", code);
    error.put("message", message);
    safeEvent(sink, "error", error);
  }

  private void safeEvent(SseSink sink, String name, JsonNode data) {
    try {
      sink.event(name, data);
    } catch (IOException e) {
      throw new IllegalStateException("sse write failed", e);
    }
  }

  private String textOf(Message message) {
    if (message.getContentJson() == null) {
      return "";
    }
    try {
      return objectMapper.readTree(message.getContentJson()).path("text").asText("");
    } catch (IOException e) {
      return "";
    }
  }

  private JsonNode citationsOf(Message message) {
    try {
      JsonNode content = objectMapper.readTree(message.getContentJson());
      JsonNode citations = content.path("citations");
      return citations.isArray() ? citations : objectMapper.createArrayNode();
    } catch (IOException e) {
      return objectMapper.createArrayNode();
    }
  }

  private static String textOrNull(JsonNode node) {
    if (node == null || node.isMissingNode() || node.isNull()) {
      return null;
    }
    String text = node.asText("");
    return text.isEmpty() ? null : text;
  }

  // ---------- SSE 写出工具（控制器复用） ----------

  public static void writeEvent(OutputStream out, String name, JsonNode data) throws IOException {
    String payload = "event: " + name + "\ndata: " + data.toString() + "\n\n";
    out.write(payload.getBytes(StandardCharsets.UTF_8));
    out.flush();
  }

  public static List<String> passthroughEvents() {
    return List.of(
        "message.started", "message.delta", "tool.step", "citation", "message.completed", "error");
  }
}
