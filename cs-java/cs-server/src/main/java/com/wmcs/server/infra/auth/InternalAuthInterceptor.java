package com.wmcs.server.infra.auth;

import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

/** 服务间内部接口鉴权（方案 §4 / §12.4）：校验 X-Internal-Token，仅 Python worker / AI 服务持有。 */
@Component
public class InternalAuthInterceptor implements HandlerInterceptor {

  private final String expectedToken;

  public InternalAuthInterceptor(
      @Value("${wmcs.ai.internal-token:dev-internal-token}") String expectedToken) {
    this.expectedToken = expectedToken;
  }

  @Override
  public boolean preHandle(
      HttpServletRequest request, HttpServletResponse response, Object handler) {
    String token = request.getHeader("X-Internal-Token");
    if (expectedToken == null || expectedToken.isBlank() || !expectedToken.equals(token)) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid internal token");
    }
    return true;
  }
}
