package com.wmcs.server.infra.config;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** 本地缓存（方案 §10.2：Caffeine TTL 60s + 发布后失效）。命中率经 actuator metrics 可观测。 */
@Configuration
@EnableCaching
public class CacheConfig {

  /** 全局配置缓存名（与 ConfigService.CACHE_NAME 对应）。 */
  public static final String CONFIG_CACHE = "config";

  @Bean
  public CacheManager cacheManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setCaffeine(
        Caffeine.newBuilder()
            .expireAfterWrite(Duration.ofSeconds(60))
            .maximumSize(1_000)
            .recordStats());
    // 启动即创建，否则懒加载的缓存不会被 micrometer 绑定，cache.gets 指标不可见
    Cache eager = manager.getCache(CONFIG_CACHE);
    assert eager != null;
    return manager;
  }
}
