package com.wmcs.server.config;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.server.infra.config.CacheConfig;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

/** 全局配置读写（方案 §10）：读走 Caffeine 本地缓存（TTL 60s，见 {@code CacheConfig}），写后全量失效。 */
@Service
public class ConfigService {

  public static final String CACHE_NAME = CacheConfig.CONFIG_CACHE;
  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final ConfigEntryMapper mapper;
  private final ObjectMapper objectMapper;

  public ConfigService(ConfigEntryMapper mapper, ObjectMapper objectMapper) {
    this.mapper = mapper;
    this.objectMapper = objectMapper;
  }

  @Cacheable(cacheNames = CACHE_NAME, key = "'all'")
  public List<ConfigEntryDto> listAll() {
    return mapper
        .selectList(Wrappers.<ConfigEntry>lambdaQuery().orderByAsc(ConfigEntry::getConfigKey))
        .stream()
        .map(this::toDto)
        .toList();
  }

  /** 按 key 读取（供其他模块内部调用）；key 不存在返回 404。 */
  @Cacheable(cacheNames = CACHE_NAME, key = "#key")
  public ConfigEntryDto get(String key) {
    return toDto(requireEntry(key));
  }

  /** 更新配置值并递增版本号；写后清理全部缓存条目。 */
  @CacheEvict(cacheNames = CACHE_NAME, allEntries = true)
  public ConfigEntryDto update(String key, JsonNode value, String updatedBy) {
    ConfigEntry entry = requireEntry(key);
    entry.setValueJson(value.toString());
    entry.setVersion(entry.getVersion() + 1);
    entry.setUpdatedBy(updatedBy);
    mapper.updateById(entry);
    return toDto(mapper.selectById(entry.getId()));
  }

  private ConfigEntry requireEntry(String key) {
    ConfigEntry entry =
        mapper.selectOne(
            Wrappers.<ConfigEntry>lambdaQuery().eq(ConfigEntry::getConfigKey, key).last("LIMIT 1"));
    if (entry == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "unknown config key: " + key);
    }
    return entry;
  }

  private ConfigEntryDto toDto(ConfigEntry entry) {
    JsonNode value;
    try {
      value = objectMapper.readTree(entry.getValueJson());
    } catch (JsonProcessingException e) {
      throw new BizException(
          ErrorCode.SYS_INTERNAL, "config value is not valid JSON: " + entry.getConfigKey());
    }
    String updatedAt = entry.getUpdatedAt() == null ? null : entry.getUpdatedAt().format(TS);
    return new ConfigEntryDto(
        entry.getConfigKey(), value, entry.getVersion(), entry.getUpdatedBy(), updatedAt);
  }
}
