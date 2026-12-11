package com.wmcs.server.session;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 内存 token 存储（测试与无 Redis 环境的降级实现；MVP 单实例可用）。
 *
 * <p>语义与 Redis 版一致：TTL 7 天，validate 时滑动续期。
 */
public class InMemorySessionTokenStore implements SessionTokenStore {

  private static final Duration TTL = Duration.ofDays(7);

  private final Map<String, Long> expiries = new ConcurrentHashMap<>();

  @Override
  public String issue() {
    String token = UUID.randomUUID().toString();
    expiries.put(token, System.currentTimeMillis() + TTL.toMillis());
    return token;
  }

  @Override
  public boolean validate(String token) {
    if (token == null) {
      return false;
    }
    Long expiry = expiries.get(token);
    if (expiry == null) {
      return false;
    }
    if (expiry < System.currentTimeMillis()) {
      expiries.remove(token);
      return false;
    }
    expiries.put(token, System.currentTimeMillis() + TTL.toMillis()); // 滑动续期
    return true;
  }
}
