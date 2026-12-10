package com.wmcs.server.infra.auth;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * 管理端 JWT 配置（方案 §4：HS256，8h）。
 *
 * @param jwtSecret 签名密钥，>= 32 字节
 * @param jwtTtl 令牌有效期
 */
@ConfigurationProperties(prefix = "wmcs.auth")
public record JwtProperties(String jwtSecret, @DefaultValue("8h") Duration jwtTtl) {}
