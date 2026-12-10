package com.wmcs.server.infra.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JwtServiceTest {

  private static final String SECRET = "unit-test-secret-0123456789abcdef0123456789abcdef";

  private final JwtService jwtService =
      new JwtService(new JwtProperties(SECRET, Duration.ofHours(8)));

  @Test
  void issueAndVerifyRoundTrip() {
    String token = jwtService.issue(42L, "admin", "admin");
    AdminPrincipal principal = jwtService.verify(token);
    assertThat(principal.userId()).isEqualTo(42L);
    assertThat(principal.userCode()).isEqualTo("admin");
    assertThat(principal.role()).isEqualTo("admin");
    assertThat(principal.siteCode()).isEqualTo(JwtService.SITE_CODE_DEFAULT);
  }

  @Test
  void tamperedOrGarbageTokenIsUnauthorized() {
    String token = jwtService.issue(1L, "admin", "admin");
    // 翻转 payload 段首字符：签名不再匹配
    String[] parts = token.split("\\.");
    char first = parts[1].charAt(0);
    parts[1] = (first == 'A' ? 'B' : 'A') + parts[1].substring(1);
    String tampered = String.join(".", parts);
    assertThatThrownBy(() -> jwtService.verify(tampered))
        .isInstanceOf(BizException.class)
        .extracting(e -> ((BizException) e).errorCode())
        .isEqualTo(ErrorCode.AUTH_UNAUTHORIZED);
    assertThatThrownBy(() -> jwtService.verify("not-a-jwt")).isInstanceOf(BizException.class);
  }

  @Test
  void expiredTokenIsUnauthorized() {
    JwtService expiredIssuer = new JwtService(new JwtProperties(SECRET, Duration.ofSeconds(-10)));
    String expired = expiredIssuer.issue(1L, "admin", "admin");
    assertThatThrownBy(() -> jwtService.verify(expired))
        .isInstanceOf(BizException.class)
        .extracting(e -> ((BizException) e).errorCode())
        .isEqualTo(ErrorCode.AUTH_UNAUTHORIZED);
  }

  @Test
  void shortSecretIsRejectedAtStartup() {
    assertThatThrownBy(() -> new JwtService(new JwtProperties("too-short", Duration.ofHours(1))))
        .isInstanceOf(IllegalStateException.class)
        .hasMessageContaining("32 bytes");
  }
}
