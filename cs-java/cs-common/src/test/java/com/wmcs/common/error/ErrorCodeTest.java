package com.wmcs.common.error;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;

class ErrorCodeTest {

  private static final Pattern FORMAT = Pattern.compile("^CS-[A-Z]+-[0-9]{3}$");

  @Test
  void allCodesFollowFormat() {
    for (ErrorCode ec : ErrorCode.values()) {
      assertThat(ec.code()).matches(FORMAT);
      assertThat(ec.httpStatus()).isBetween(200, 599);
    }
  }
}
