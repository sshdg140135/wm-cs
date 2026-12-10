package com.wmcs.server.infra.auth;

import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import javax.crypto.SecretKey;
import org.springframework.stereotype.Component;

/** 管理端 JWT 签发与校验（HS256，claims：userId / role / siteCode）。 */
@Component
public class JwtService {

  /** MVP 单实例，无站点数据域；claims 中 siteCode 固定占位，二期启用多站点时改为真实站点。 */
  public static final String SITE_CODE_DEFAULT = "DEFAULT";

  private final SecretKey key;
  private final Duration ttl;

  public JwtService(JwtProperties properties) {
    byte[] secret = properties.jwtSecret().getBytes(StandardCharsets.UTF_8);
    if (secret.length < 32) {
      throw new IllegalStateException("wmcs.auth.jwt-secret must be at least 32 bytes");
    }
    this.key = Keys.hmacShaKeyFor(secret);
    this.ttl = properties.jwtTtl();
  }

  public String issue(long userId, String userCode, String role) {
    Instant now = Instant.now();
    return Jwts.builder()
        .subject(userCode)
        .claim("userId", userId)
        .claim("role", role)
        .claim("siteCode", SITE_CODE_DEFAULT)
        .issuedAt(Date.from(now))
        .expiration(Date.from(now.plus(ttl)))
        .signWith(key, Jwts.SIG.HS256)
        .compact();
  }

  /** 校验签名与有效期，失败一律视为未认证。 */
  public AdminPrincipal verify(String token) {
    try {
      Claims claims = Jwts.parser().verifyWith(key).build().parseSignedClaims(token).getPayload();
      return new AdminPrincipal(
          ((Number) claims.get("userId")).longValue(),
          claims.getSubject(),
          claims.get("role", String.class),
          claims.get("siteCode", String.class));
    } catch (JwtException | IllegalArgumentException e) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid or expired token");
    }
  }
}
