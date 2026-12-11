package com.wmcs.server.session;

import java.time.Duration;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;

/** Redis token 存储（生产默认）：key {@code session:token:<uuid>}，TTL 7 天滑动续期。 */
public class RedisSessionTokenStore implements SessionTokenStore {

  static final String KEY_PREFIX = "session:token:";
  private static final Duration TTL = Duration.ofDays(7);

  private final StringRedisTemplate redis;

  public RedisSessionTokenStore(StringRedisTemplate redis) {
    this.redis = redis;
  }

  @Override
  public String issue() {
    String token = UUID.randomUUID().toString();
    redis.opsForValue().set(KEY_PREFIX + token, "1", TTL);
    return token;
  }

  @Override
  public boolean validate(String token) {
    if (token == null || token.isBlank()) {
      return false;
    }
    String key = KEY_PREFIX + token;
    if (Boolean.TRUE.equals(redis.expire(key, TTL))) {
      return true;
    }
    return Boolean.TRUE.equals(redis.hasKey(key));
  }
}
