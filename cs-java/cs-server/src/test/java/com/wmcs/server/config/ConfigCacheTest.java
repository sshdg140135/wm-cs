package com.wmcs.server.config;

import static org.assertj.core.api.Assertions.assertThat;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

/** T0.9 验收补充：Caffeine 缓存命中（直接改库后读仍返回缓存值，再走更新接口后读到新值）。 */
@SpringBootTest
class ConfigCacheTest {

  @Autowired private ConfigService configService;
  @Autowired private ConfigEntryMapper mapper;
  @Autowired private ObjectMapper objectMapper;

  @Test
  void cachedReadSurvivesDirectDbWriteAndEvictionRestoresFreshness() throws Exception {
    String key = "welcome";
    configService.update(key, objectMapper.readTree("{\"en_US\":\"v1\"}"), "test");
    assertThat(configService.get(key).value().path("en_US").asText()).isEqualTo("v1");

    // 绕过服务直接改库：缓存未失效，读到的仍是旧值 → 证明缓存生效
    ConfigEntry entry =
        mapper.selectOne(
            Wrappers.<ConfigEntry>lambdaQuery().eq(ConfigEntry::getConfigKey, key).last("LIMIT 1"));
    entry.setValueJson("{\"en_US\":\"bypassed\"}");
    mapper.updateById(entry);
    assertThat(configService.get(key).value().path("en_US").asText()).isEqualTo("v1");

    // 走服务更新触发 @CacheEvict，随后读到新值
    configService.update(key, objectMapper.readTree("{\"en_US\":\"v2\"}"), "test");
    assertThat(configService.get(key).value().path("en_US").asText()).isEqualTo("v2");
  }
}
