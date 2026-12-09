package com.wmcs.common.api;

/**
 * 统一响应体（M0-T0.6 填充完整字段与错误码体系）。
 *
 * @param code 业务码，成功为 {@link #OK}
 * @param message 描述
 * @param traceId 链路 ID
 */
public record ApiResponse<T>(String code, String message, String traceId, T data) {

  public static final String OK = "CS-OK-000";
}
