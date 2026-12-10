package com.wmcs.common.id;

/**
 * 雪花 ID 生成器：41-bit 毫秒时间 + 10-bit workerId + 12-bit 序列。
 *
 * <p>epoch 取 2024-01-01T00:00:00Z；单节点约 409.6 万 ID/秒。workerId 由部署环境注入 （MVP 单实例固定 0）。
 */
public final class SnowflakeIdGenerator {

  private static final long EPOCH = 1_704_067_200_000L;
  private static final long WORKER_ID_BITS = 10L;
  private static final long SEQUENCE_BITS = 12L;
  private static final long MAX_WORKER_ID = (1L << WORKER_ID_BITS) - 1;
  private static final long SEQUENCE_MASK = (1L << SEQUENCE_BITS) - 1;

  private final long workerId;
  private long lastTimestamp = -1L;
  private long sequence = 0L;

  public SnowflakeIdGenerator(long workerId) {
    if (workerId < 0 || workerId > MAX_WORKER_ID) {
      throw new IllegalArgumentException("workerId out of range: " + workerId);
    }
    this.workerId = workerId;
  }

  public synchronized long nextId() {
    long now = System.currentTimeMillis();
    if (now < lastTimestamp) {
      // 时钟回拨：等待追平（小幅回拨场景，MVP 足够）
      now = waitUntil(lastTimestamp);
    }
    if (now == lastTimestamp) {
      sequence = (sequence + 1) & SEQUENCE_MASK;
      if (sequence == 0) {
        now = waitUntil(lastTimestamp + 1);
      }
    } else {
      sequence = 0L;
    }
    lastTimestamp = now;
    return ((now - EPOCH) << (WORKER_ID_BITS + SEQUENCE_BITS))
        | (workerId << SEQUENCE_BITS)
        | sequence;
  }

  private static long waitUntil(long target) {
    long now = System.currentTimeMillis();
    while (now < target) {
      Thread.onSpinWait();
      now = System.currentTimeMillis();
    }
    return now;
  }
}
