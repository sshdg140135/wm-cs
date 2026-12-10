package com.wmcs.common.id;

import java.security.SecureRandom;

/**
 * ULID 生成器（26 位 Crockford Base32：48-bit 毫秒时间 + 80-bit 随机）。
 *
 * <p>用于对外暴露的 public_id（如 conversation.public_id），同毫秒内字典序不保证单调。
 */
public final class Ulid {

  private static final char[] ENCODING = "0123456789ABCDEFGHJKMNPQRSTVWXYZ".toCharArray();
  private static final SecureRandom RANDOM = new SecureRandom();

  private Ulid() {}

  public static String generate() {
    return generate(System.currentTimeMillis());
  }

  static String generate(long timeMillis) {
    char[] out = new char[26];
    long t = timeMillis;
    for (int i = 9; i >= 0; i--) {
      out[i] = ENCODING[(int) (t & 31)];
      t >>>= 5;
    }
    byte[] rand = new byte[10];
    RANDOM.nextBytes(rand);
    for (int i = 0; i < 16; i++) {
      int idx = 0;
      for (int b = 0; b < 5; b++) {
        int bitPos = i * 5 + b;
        int bit = (rand[bitPos / 8] >> (7 - bitPos % 8)) & 1;
        idx = (idx << 1) | bit;
      }
      out[10 + i] = ENCODING[idx];
    }
    return new String(out);
  }
}
