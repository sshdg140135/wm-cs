package com.wmcs.common.error;

/**
 * 统一错误码：{@code CS-<域>-<三位数>}。三位数对齐 HTTP 状态语义（如 409 冲突、501 未实现）。
 *
 * <p>域为大写字母缩写：OK 成功 / REQ 请求 / AUTH 认证 / CONV 会话 / TOOL 工具 / SYS 系统。
 */
public enum ErrorCode {
  OK("CS-OK-000", 200, "ok"),

  REQ_BAD_REQUEST("CS-REQ-400", 400, "invalid request"),
  REQ_NOT_FOUND("CS-REQ-404", 404, "resource not found"),

  AUTH_UNAUTHORIZED("CS-AUTH-401", 401, "unauthorized"),
  AUTH_FORBIDDEN("CS-AUTH-403", 403, "forbidden"),

  CONV_CLOSED("CS-CONV-409", 409, "conversation is closed"),
  CONV_HANDOFF_DISABLED("CS-CONV-501", 501, "handoff is not available in MVP"),

  TOOL_FAILED("CS-TOOL-502", 502, "tool invocation failed"),

  SYS_INTERNAL("CS-SYS-500", 500, "internal error"),
  SYS_UNAVAILABLE("CS-SYS-503", 503, "service temporarily unavailable");

  private final String code;
  private final int httpStatus;
  private final String defaultMessage;

  ErrorCode(String code, int httpStatus, String defaultMessage) {
    this.code = code;
    this.httpStatus = httpStatus;
    this.defaultMessage = defaultMessage;
  }

  public String code() {
    return code;
  }

  public int httpStatus() {
    return httpStatus;
  }

  public String defaultMessage() {
    return defaultMessage;
  }
}
