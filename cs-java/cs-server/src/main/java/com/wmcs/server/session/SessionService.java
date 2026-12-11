package com.wmcs.server.session;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.common.id.Ulid;
import com.wmcs.server.bot.Bot;
import com.wmcs.server.bot.BotMapper;
import com.wmcs.server.bot.BotVersion;
import com.wmcs.server.bot.BotVersionMapper;
import com.wmcs.server.config.ConfigEntryDto;
import com.wmcs.server.config.ConfigService;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 会话服务（M3-T3.1，方案 §9.1）：匿名 token、创建会话、用户消息落库（clientMsgId 幂等）、历史分页、 回复语种切换（§9.4）。 */
@Service
public class SessionService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");
  static final int DEFAULT_PAGE = 20;
  static final int MAX_PAGE = 100;

  private final SessionTokenStore tokenStore;
  private final ConversationMapper conversationMapper;
  private final MessageMapper messageMapper;
  private final BotMapper botMapper;
  private final BotVersionMapper botVersionMapper;
  private final ConfigService configService;
  private final ObjectMapper objectMapper;

  public SessionService(
      SessionTokenStore tokenStore,
      ConversationMapper conversationMapper,
      MessageMapper messageMapper,
      BotMapper botMapper,
      BotVersionMapper botVersionMapper,
      ConfigService configService,
      ObjectMapper objectMapper) {
    this.tokenStore = tokenStore;
    this.conversationMapper = conversationMapper;
    this.messageMapper = messageMapper;
    this.botMapper = botMapper;
    this.botVersionMapper = botVersionMapper;
    this.configService = configService;
    this.objectMapper = objectMapper;
  }

  // ---------- 匿名 token（§4：UUID，7d 滑动） ----------

  public String issueToken() {
    return tokenStore.issue();
  }

  public void requireToken(String authorization) {
    String token = extractBearer(authorization);
    if (!tokenStore.validate(token)) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid session token");
    }
  }

  /** 会话归属校验：token 必须与该会话的 anonymous_token 一致（§9.1 步 1）。 */
  public Conversation requireOwned(String authorization, String conversationPublicId) {
    String token = extractBearer(authorization);
    if (!tokenStore.validate(token)) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid session token");
    }
    Conversation conversation =
        conversationMapper
            .selectList(
                Wrappers.<Conversation>lambdaQuery()
                    .eq(Conversation::getPublicId, conversationPublicId)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .orElseThrow(() -> new BizException(ErrorCode.REQ_NOT_FOUND, "conversation not found"));
    if (!token.equals(conversation.getAnonymousToken())) {
      throw new BizException(ErrorCode.AUTH_FORBIDDEN, "conversation does not belong to token");
    }
    return conversation;
  }

  // ---------- 引导信息（bootstrap） ----------

  public SessionDto.Locales locales() {
    JsonNode value = configService.get("locales").value();
    return new SessionDto.Locales(
        value.path("primary").asText("en_US"),
        textList(value.path("supported"), List.of("en_US", "ar_SA")),
        textList(value.path("rtl"), List.of("ar_SA")));
  }

  public SessionDto.Welcome welcome() {
    JsonNode value = configService.get("welcome").value();
    return new SessionDto.Welcome(
        value.path("en_US").asText("Hi! How can I help you today?"),
        value.path("ar_SA").asText("مرحباً! كيف يمكنني مساعدتك اليوم؟"));
  }

  public List<SessionDto.QuickReply> quickReplies() {
    JsonNode value = configService.get("quick_replies").value();
    if (!value.isArray()) {
      return List.of();
    }
    List<SessionDto.QuickReply> out = new java.util.ArrayList<>();
    for (JsonNode item : value) {
      out.add(
          new SessionDto.QuickReply(
              item.path("en_US").asText(""),
              item.path("ar_SA").asText(""),
              item.path("action").asText("")));
    }
    return out;
  }

  public SessionDto.SessionBootstrap bootstrap(String locale) {
    return new SessionDto.SessionBootstrap(issueToken(), locales(), welcome(), quickReplies());
  }

  // ---------- 创建会话 ----------

  @Transactional
  public SessionDto.ConversationCreated createConversation(String authorization, String locale) {
    String token = extractBearer(authorization);
    if (!tokenStore.validate(token)) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid session token");
    }
    long botVersionId = currentBotVersionId();
    String replyLocale = locale == null || locale.isBlank() ? locales().primary() : locale;
    if (!locales().supported().contains(replyLocale)) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "unsupported locale: " + replyLocale);
    }

    Conversation conversation = new Conversation();
    conversation.setPublicId(Ulid.generate());
    conversation.setBotVersionId(botVersionId);
    conversation.setAnonymousToken(token);
    conversation.setReplyLocale(replyLocale);
    conversation.setStateJson("{}");
    conversation.setStatus("bot");
    conversation.setStartedAt(LocalDateTime.now(ZoneOffset.UTC));
    conversationMapper.insert(conversation);

    SessionDto.Welcome welcome = welcome();
    String welcomeText = "ar_SA".equals(replyLocale) ? welcome.ar_SA() : welcome.en_US();
    SessionDto.WelcomeMessage welcomeMessage =
        new SessionDto.WelcomeMessage("bot", welcomeText, replyLocale, List.of());
    return new SessionDto.ConversationCreated(
        conversation.getPublicId(), botVersionId, replyLocale, welcomeMessage);
  }

  private long currentBotVersionId() {
    Bot bot =
        botMapper
            .selectList(Wrappers.<Bot>lambdaQuery().orderByAsc(Bot::getId).last("LIMIT 1"))
            .stream()
            .findFirst()
            .orElseThrow(() -> new BizException(ErrorCode.SYS_UNAVAILABLE, "no bot configured"));
    Long current = bot.getCurrentVersionId();
    if (current == null) {
      BotVersion latest =
          botVersionMapper
              .selectList(
                  Wrappers.<BotVersion>lambdaQuery()
                      .eq(BotVersion::getBotId, bot.getId())
                      .orderByDesc(BotVersion::getVersion)
                      .last("LIMIT 1"))
              .stream()
              .findFirst()
              .orElseThrow(() -> new BizException(ErrorCode.SYS_UNAVAILABLE, "no bot version"));
      current = latest.getId();
    }
    return current;
  }

  // ---------- 用户消息落库（幂等） ----------

  /**
   * 用户消息幂等落库（§9.1 步 2）：同 conversation 内 client_msg_id 重复 → 返回已存在消息，不重复落库。
   *
   * <p>seq 由 max(seq)+1 计算；MVP 单实例 + 会话锁（T3.2）下无并发冲突。
   */
  @Transactional
  public Message appendUserMessage(
      Conversation conversation, String clientMsgId, String text, String traceId) {
    Message existing = findByClientMsgId(conversation.getId(), clientMsgId);
    if (existing != null) {
      return existing;
    }
    Message message = new Message();
    message.setPublicId(Ulid.generate());
    message.setConversationId(conversation.getId());
    message.setSeq(nextSeq(conversation.getId()));
    message.setClientMsgId(clientMsgId);
    message.setSenderType("user");
    message.setContentType("text");
    message.setContentJson(contentOf(text));
    message.setLocale(conversation.getReplyLocale());
    message.setTraceId(traceId);
    messageMapper.insert(message);
    return message;
  }

  /** 机器人消息落库（T3.2 收到 done 后调用；卡片随 content.card 存储，T3.6）。 */
  @Transactional
  public Message appendBotMessage(
      Conversation conversation,
      String text,
      String locale,
      JsonNode citations,
      JsonNode card,
      String traceId) {
    ObjectNode content = objectMapper.createObjectNode();
    content.put("text", text == null ? "" : text);
    if (citations != null && citations.isArray() && !citations.isEmpty()) {
      content.set("citations", citations);
    }
    if (card != null && card.isObject() && !card.isEmpty()) {
      content.set("card", card);
      content.put("contentType", "card");
    }
    Message message = new Message();
    message.setPublicId(Ulid.generate());
    message.setConversationId(conversation.getId());
    message.setSeq(nextSeq(conversation.getId()));
    message.setSenderType("bot");
    message.setSenderId("bot");
    message.setContentType(card != null && card.isObject() && !card.isEmpty() ? "card" : "text");
    message.setContentJson(content.toString());
    message.setLocale(locale);
    message.setTraceId(traceId);
    messageMapper.insert(message);
    return message;
  }

  public Message findByClientMsgId(long conversationDbId, String clientMsgId) {
    if (clientMsgId == null) {
      return null;
    }
    return messageMapper
        .selectList(
            Wrappers.<Message>lambdaQuery()
                .eq(Message::getConversationId, conversationDbId)
                .eq(Message::getClientMsgId, clientMsgId)
                .last("LIMIT 1"))
        .stream()
        .findFirst()
        .orElse(null);
  }

  // ---------- 历史分页（T3.4） ----------

  /** 该用户消息之后的第一条机器人回复（T3.2 幂等回放用）；没有返回 null。 */
  public Message findBotReplyAfter(long conversationDbId, int userSeq) {
    return messageMapper
        .selectList(
            Wrappers.<Message>lambdaQuery()
                .eq(Message::getConversationId, conversationDbId)
                .gt(Message::getSeq, userSeq)
                .eq(Message::getSenderType, "bot")
                .orderByAsc(Message::getSeq)
                .last("LIMIT 1"))
        .stream()
        .findFirst()
        .orElse(null);
  }

  public SessionDto.MessagePage history(
      Conversation conversation, Integer beforeSeq, Integer afterSeq, Integer limit) {
    int pageSize = limit == null || limit <= 0 ? DEFAULT_PAGE : Math.min(limit, MAX_PAGE);

    if (afterSeq != null) {
      // 重连补齐：seq > afterSeq 升序（T3.4 / T3.8）
      List<Message> rows =
          messageMapper.selectList(
              Wrappers.<Message>lambdaQuery()
                  .eq(Message::getConversationId, conversation.getId())
                  .gt(Message::getSeq, afterSeq)
                  .orderByAsc(Message::getSeq)
                  .last("LIMIT " + pageSize));
      boolean hasMore =
          !rows.isEmpty()
              && messageMapper.selectCount(
                      Wrappers.<Message>lambdaQuery()
                          .eq(Message::getConversationId, conversation.getId())
                          .gt(Message::getSeq, rows.get(rows.size() - 1).getSeq()))
                  > 0;
      return new SessionDto.MessagePage(
          rows.stream().map(this::toView).toList(),
          rows.isEmpty() ? 0 : rows.get(0).getSeq(),
          hasMore);
    }

    // 向前翻页：seq < beforeSeq 降序取一页，再反转成时间正序
    List<Message> rows =
        messageMapper.selectList(
            Wrappers.<Message>lambdaQuery()
                .eq(Message::getConversationId, conversation.getId())
                .lt(beforeSeq != null, Message::getSeq, beforeSeq)
                .orderByDesc(Message::getSeq)
                .last("LIMIT " + (pageSize + 1)));
    boolean hasMore = rows.size() > pageSize;
    List<Message> page = rows.stream().limit(pageSize).toList();
    int nextBefore = page.isEmpty() ? 0 : page.get(page.size() - 1).getSeq();
    List<Message> ascending = new java.util.ArrayList<>(page);
    java.util.Collections.reverse(ascending);
    return new SessionDto.MessagePage(
        ascending.stream().map(this::toView).toList(), nextBefore, hasMore);
  }

  // ---------- 回复语种（§9.4） ----------

  @Transactional
  public SessionDto.ReplyLocaleUpdate updateReplyLocale(Conversation conversation, String locale) {
    if (locale == null || !locales().supported().contains(locale)) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "unsupported locale: " + locale);
    }
    conversation.setReplyLocale(locale);
    ObjectNode state = stateOf(conversation);
    state.put("locale_manual", true); // 手动切换后不再自动跟随（§9.4）
    conversation.setStateJson(state.toString());
    conversationMapper.updateById(conversation);
    return new SessionDto.ReplyLocaleUpdate(locale);
  }

  /** 自动语言跟随：仅在用户从未手动切换过时写回（§9.4）。 */
  @Transactional
  public void maybeFollowLocale(Conversation conversation, String detectedLocale) {
    if (detectedLocale == null || detectedLocale.isBlank()) {
      return;
    }
    ObjectNode state = stateOf(conversation);
    if (state.path("locale_manual").asBoolean(false)) {
      return;
    }
    if (!locales().supported().contains(detectedLocale)) {
      return;
    }
    conversation.setReplyLocale(detectedLocale);
    conversationMapper.updateById(conversation);
  }

  @Transactional
  public void updateState(Conversation conversation, JsonNode slotsOut) {
    ObjectNode state = stateOf(conversation);
    if (slotsOut != null && slotsOut.isObject()) {
      ObjectNode slots = state.putObject("slots");
      slotsOut.fields().forEachRemaining(e -> slots.set(e.getKey(), e.getValue()));
    }
    conversation.setStateJson(state.toString());
    conversationMapper.updateById(conversation);
  }

  // ---------- helpers ----------

  public JsonNode state(Conversation conversation) {
    try {
      return conversation.getStateJson() == null
          ? objectMapper.createObjectNode()
          : objectMapper.readTree(conversation.getStateJson());
    } catch (JsonProcessingException e) {
      return objectMapper.createObjectNode();
    }
  }

  private ObjectNode stateOf(Conversation conversation) {
    JsonNode state = state(conversation);
    return state instanceof ObjectNode object ? object : objectMapper.createObjectNode();
  }

  private int nextSeq(long conversationDbId) {
    Integer max =
        messageMapper
            .selectList(
                Wrappers.<Message>lambdaQuery()
                    .eq(Message::getConversationId, conversationDbId)
                    .orderByDesc(Message::getSeq)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .map(Message::getSeq)
            .orElse(0);
    return max + 1;
  }

  private SessionDto.MessageView toView(Message m) {
    JsonNode content;
    try {
      content = objectMapper.readTree(m.getContentJson());
    } catch (JsonProcessingException e) {
      content = objectMapper.createObjectNode();
    }
    return new SessionDto.MessageView(
        m.getPublicId(),
        m.getSeq(),
        m.getSenderType(),
        m.getContentType(),
        content,
        m.getLocale(),
        m.getCreatedAt() == null ? null : m.getCreatedAt().atOffset(ZoneOffset.UTC).format(TS));
  }

  private String contentOf(String text) {
    ObjectNode content = objectMapper.createObjectNode();
    content.put("text", text);
    return content.toString();
  }

  private static String extractBearer(String authorization) {
    if (authorization == null || !authorization.startsWith("Bearer ")) {
      return null;
    }
    return authorization.substring("Bearer ".length()).trim();
  }

  private static List<String> textList(JsonNode array, List<String> fallback) {
    if (!array.isArray()) {
      return fallback;
    }
    java.util.List<String> out = new java.util.ArrayList<>();
    for (JsonNode n : array) {
      out.add(n.asText());
    }
    return out.isEmpty() ? fallback : out;
  }

  /** 供 T3.2 组装历史用：最近 N 条消息的 {senderType, text} 列表。 */
  public ArrayNode recentHistory(Conversation conversation, int limit) {
    List<Message> rows =
        messageMapper.selectList(
            Wrappers.<Message>lambdaQuery()
                .eq(Message::getConversationId, conversation.getId())
                .orderByDesc(Message::getSeq)
                .last("LIMIT " + limit));
    ArrayNode out = objectMapper.createArrayNode();
    java.util.Collections.reverse(rows);
    for (Message m : rows) {
      ObjectNode item = out.addObject();
      item.put("senderType", m.getSenderType());
      item.put("text", textOf(m));
      item.put("locale", m.getLocale());
    }
    return out;
  }

  private String textOf(Message m) {
    try {
      return objectMapper.readTree(m.getContentJson()).path("text").asText("");
    } catch (JsonProcessingException e) {
      return "";
    }
  }

  public ConfigEntryDto privacyNotice() {
    return configService.get("privacy_notice");
  }
}
