package com.wmcs.server.infra.auth;

import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

/** 管理端鉴权：校验 Bearer JWT，并要求 admin 角色（MVP 单角色）。 */
@Component
public class AdminAuthInterceptor implements HandlerInterceptor {

  private static final String BEARER_PREFIX = "Bearer ";

  private final JwtService jwtService;

  public AdminAuthInterceptor(JwtService jwtService) {
    this.jwtService = jwtService;
  }

  @Override
  public boolean preHandle(
      HttpServletRequest request, HttpServletResponse response, Object handler) {
    String header = request.getHeader("Authorization");
    if (header == null || !header.startsWith(BEARER_PREFIX)) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "missing bearer token");
    }
    AdminPrincipal principal = jwtService.verify(header.substring(BEARER_PREFIX.length()).trim());
    if (!"admin".equals(principal.role())) {
      throw new BizException(ErrorCode.AUTH_FORBIDDEN, "admin role required");
    }
    request.setAttribute(AdminPrincipal.ATTRIBUTE, principal);
    return true;
  }
}
