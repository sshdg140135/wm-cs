package com.wmcs.common.id;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class IdGeneratorsTest {

  @Test
  void ulidIsTwentySixCrockfordChars() {
    String id = Ulid.generate();
    assertThat(id).hasSize(26).matches("^[0-9A-HJKMNP-TV-Z]{26}$");
    assertThat(Ulid.generate()).isNotEqualTo(id);
  }

  @Test
  void snowflakeIsMonotonicAndUnique() {
    SnowflakeIdGenerator gen = new SnowflakeIdGenerator(0);
    Set<Long> ids = new HashSet<>();
    long prev = -1;
    for (int i = 0; i < 10_000; i++) {
      long id = gen.nextId();
      assertThat(id).isGreaterThan(prev);
      assertThat(ids.add(id)).isTrue();
      prev = id;
    }
  }
}
