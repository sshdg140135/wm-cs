package com.wmcs.server.infra.auth;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/** 管理端鉴权装配：BCrypt、JWT 配置、拦截器路由。 */
@Configuration
@EnableConfigurationProperties(JwtProperties.class)
public class AuthConfig implements WebMvcConfigurer {

  private final AdminAuthInterceptor adminAuthInterceptor;
  private final InternalAuthInterceptor internalAuthInterceptor;

  public AuthConfig(
      AdminAuthInterceptor adminAuthInterceptor, InternalAuthInterceptor internalAuthInterceptor) {
    this.adminAuthInterceptor = adminAuthInterceptor;
    this.internalAuthInterceptor = internalAuthInterceptor;
  }

  @Bean
  public PasswordEncoder passwordEncoder() {
    return new BCryptPasswordEncoder();
  }

  @Override
  public void addInterceptors(InterceptorRegistry registry) {
    registry
        .addInterceptor(adminAuthInterceptor)
        .addPathPatterns("/api/admin/**")
        .excludePathPatterns("/api/admin/v1/auth/login");
    // 服务间内部接口（工具运行时 / runtime-config，T2.13 / T2.15）
    registry.addInterceptor(internalAuthInterceptor).addPathPatterns("/internal/**");
  }
}
