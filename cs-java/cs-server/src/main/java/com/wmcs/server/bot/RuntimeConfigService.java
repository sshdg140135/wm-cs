package com.wmcs.server.bot;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.server.config.ConfigService;
import com.wmcs.server.prompt.PromptDto;
import com.wmcs.server.prompt.PromptService;
import java.util.List;
import org.springframework.stereotype.Service;

/**
 * Bot 版本运行时配置（M2-T2.15，方案 §7.4）：Python 每回合按版本读取的聚合视图。
 *
 * <p>返回 thresholds / tools / modelPolicy（来自版本行）+ prompts（按 prompt_set_ref 的 code 取各场景 published 文案，
 * locale 精确匹配优先、'*' 兜底）+ brand / timezone（全局配置）。Python 侧缓存 TTL 5min。
 */
@Service
public class RuntimeConfigService {

  public record RuntimeConfig(
      long botVersionId,
      String locale,
      JsonNode thresholds,
      JsonNode tools,
      JsonNode modelPolicy,
      JsonNode prompts,
      JsonNode brand,
      String timezone) {}

  private static final List<String> PROMPT_SCENES = List.of("system", "rag_answer", "translate");

  private final BotVersionMapper versionMapper;
  private final PromptService promptService;
  private final ConfigService configService;
  private final ObjectMapper objectMapper;

  public RuntimeConfigService(
      BotVersionMapper versionMapper,
      PromptService promptService,
      ConfigService configService,
      ObjectMapper objectMapper) {
    this.versionMapper = versionMapper;
    this.promptService = promptService;
    this.configService = configService;
    this.objectMapper = objectMapper;
  }

  public RuntimeConfig get(long botVersionId, String locale) {
    BotVersion version = versionMapper.selectById(botVersionId);
    if (version == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "bot version not found: " + botVersionId);
    }
    String promptCode = promptCodeOf(version.getPromptSetRef());

    ObjectNode prompts = objectMapper.createObjectNode();
    for (String scene : PROMPT_SCENES) {
      String content = publishedContent(promptCode, scene, locale);
      if (content != null) {
        prompts.put(scene, content);
      }
    }

    return new RuntimeConfig(
        version.getId(),
        locale,
        readTree(version.getThresholdsJson()),
        readTree(version.getToolsJson()),
        readTree(version.getModelPolicyJson()),
        prompts,
        brand(),
        "UTC");
  }

  /** prompt_set_ref 形如 {@code main@1}，取 @ 前的 code。 */
  static String promptCodeOf(String promptSetRef) {
    if (promptSetRef == null || promptSetRef.isBlank()) {
      return "main";
    }
    int at = promptSetRef.indexOf('@');
    return at > 0 ? promptSetRef.substring(0, at) : promptSetRef;
  }

  private String publishedContent(String code, String scene, String locale) {
    PromptDto exact = promptService.published(code, scene, locale);
    if (exact != null) {
      return exact.content();
    }
    PromptDto generic = promptService.published(code, scene, "*");
    return generic == null ? null : generic.content();
  }

  private JsonNode brand() {
    try {
      return configService.get("brand").value();
    } catch (BizException e) {
      return objectMapper.createObjectNode();
    }
  }

  private JsonNode readTree(String json) {
    if (json == null || json.isBlank()) {
      return objectMapper.createObjectNode();
    }
    try {
      return objectMapper.readTree(json);
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "invalid JSON in bot version config");
    }
  }
}
