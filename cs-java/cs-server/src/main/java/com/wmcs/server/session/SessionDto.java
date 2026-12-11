package com.wmcs.server.session;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

/** 用户端会话 API DTO（M3-T3.1，契约见 api/openapi-user.yaml）。 */
public final class SessionDto {

  private SessionDto() {}

  public record Locales(String primary, List<String> supported, List<String> rtl) {}

  public record QuickReply(String en_US, String ar_SA, String action) {}

  public record Welcome(String en_US, String ar_SA) {}

  public record WelcomeMessage(
      String role, String text, String locale, List<String> quickReplies) {}

  /** POST /sessions 响应。 */
  public record SessionBootstrap(
      String sessionToken, Locales locales, Welcome welcome, List<QuickReply> quickReplies) {}

  /** POST /conversations 响应。 */
  public record ConversationCreated(
      String conversationId,
      long botVersionId,
      String replyLocale,
      WelcomeMessage welcomeMessage) {}

  /** 消息视图（历史分页与落库回执共用）。 */
  public record MessageView(
      String messageId,
      int seq,
      String senderType,
      String contentType,
      JsonNode content,
      String locale,
      String createdAt) {}

  public record MessagePage(List<MessageView> messages, int nextBeforeSeq, boolean hasMore) {}

  public record ReplyLocaleUpdate(String replyLocale) {}
}
