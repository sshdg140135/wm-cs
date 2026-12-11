package com.wmcs.server.session;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.StringRedisTemplate;

/**
 * 会话 token 存储装配：默认 Redis（7d 滑动）；无 Redis 环境（测试 / 本地降级）设 {@code wmcs.session.token-store=memory}
 * 回退内存实现。
 */
@Configuration
public class SessionConfig {

  @Bean
  public SessionTokenStore sessionTokenStore(
      @Value("${wmcs.session.token-store:redis}") String store,
      ObjectProvider<StringRedisTemplate> redisTemplate) {
    if ("memory".equalsIgnoreCase(store)) {
      return new InMemorySessionTokenStore();
    }
    StringRedisTemplate template = redisTemplate.getIfAvailable();
    if (template == null) {
      return new InMemorySessionTokenStore();
    }
    return new RedisSessionTokenStore(template);
  }
}
