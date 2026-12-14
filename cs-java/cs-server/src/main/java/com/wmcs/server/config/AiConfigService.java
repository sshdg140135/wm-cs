package com.wmcs.server.config;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

/**
 * AI 配置聚合（M3-T3.11，配置后台化）：LLM 网关 / 向量模型 / 重排模型 / 知识库业务参数。
 *
 * <p>存储复用 {@code config_entry}（键名 ai_llm / ai_embedding / ai_rerank / kb_settings）；
 * 管理端读取时密钥字段打码（{@code ****}），写入时为空或掩码则保留原值；内部接口下发明文。
 */
@Service
public class AiConfigService {

  public static final String KEY_LLM = "ai_llm";
  public static final String KEY_EMBEDDING = "ai_embedding";
  public static final String KEY_RERANK = "ai_rerank";
  public static final String KEY_KB = "kb_settings";

  static final List<String> KEYS = List.of(KEY_LLM, KEY_EMBEDDING, KEY_RERANK, KEY_KB);

  /** 各配置键中的密钥字段名（下发 Python 时原名，管理端读取时打码）。 */
  static final Map<String, List<String>> SECRET_FIELDS =
      Map.of(
          KEY_LLM, List.of("apiKey"),
          KEY_EMBEDDING, List.of("apiKey"),
          KEY_RERANK, List.of("apiKey"));

  public static final String MASK = "****";

  private final ConfigService configService;
  private final ObjectMapper objectMapper;

  public AiConfigService(ConfigService configService, ObjectMapper objectMapper) {
    this.configService = configService;
    this.objectMapper = objectMapper;
  }

  /** 管理端读取：密钥字段打码（保留「是否已配置」信息）。 */
  public ObjectNode maskedAll() {
    ObjectNode out = objectMapper.createObjectNode();
    for (String key : KEYS) {
      out.set(key, mask(key, raw(key)));
    }
    return out;
  }

  /** 内部接口：明文下发（Python 装配用）。 */
  public ObjectNode rawAll() {
    ObjectNode out = objectMapper.createObjectNode();
    for (String key : KEYS) {
      out.set(key, raw(key));
    }
    return out;
  }

  /**
   * 管理端更新：与现有值做浅合并。
   *
   * <p>密钥字段语义：{@code null} = 显式清除（置空串）；空串或掩码 = 保留原值（防前端回写误清）。
   *
   * @return 打码后的最新值
   */
  public ObjectNode update(String key, JsonNode patch, String updatedBy) {
    if (!KEYS.contains(key)) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "unknown ai config key: " + key);
    }
    if (patch == null || !patch.isObject()) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "ai config value must be an object");
    }
    ObjectNode merged = raw(key).deepCopy();
    patch
        .fields()
        .forEachRemaining(
            entry -> {
              String field = entry.getKey();
              JsonNode value = entry.getValue();
              boolean secret = SECRET_FIELDS.getOrDefault(key, List.of()).contains(field);
              if (secret && value.isNull()) {
                merged.put(field, ""); // 显式清除
                return;
              }
              if (secret && (value.asText().isEmpty() || MASK.equals(value.asText()))) {
                return; // 保留原密钥
              }
              merged.set(field, value);
            });
    configService.update(key, merged, updatedBy);
    return mask(key, merged);
  }

  private ObjectNode raw(String key) {
    JsonNode value;
    try {
      value = configService.get(key).value();
    } catch (BizException e) {
      value = objectMapper.createObjectNode(); // 未播种：按空配置处理，Python 回退 env
    }
    return value.isObject() ? (ObjectNode) value : objectMapper.createObjectNode();
  }

  private ObjectNode mask(String key, ObjectNode value) {
    ObjectNode copy = value.deepCopy();
    for (String field : SECRET_FIELDS.getOrDefault(key, List.of())) {
      JsonNode v = copy.get(field);
      if (v != null && !v.asText().isEmpty()) {
        copy.put(field, MASK);
      }
    }
    return copy;
  }

  /** 配置指纹：Python 侧据此判断是否需要热重建依赖（不含密钥明文）。 */
  public String fingerprint() {
    StringBuilder sb = new StringBuilder();
    for (String key : KEYS) {
      ObjectNode node = mask(key, raw(key));
      sb.append(key).append('=').append(node.toString()).append('\n');
    }
    return sb.toString();
  }
}
