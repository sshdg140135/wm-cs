package com.wmcs.common.api;

import com.wmcs.common.error.ErrorCode;
import com.wmcs.common.trace.TraceIds;

/**
 * 统一响应体 {@code {code, message, traceId, data}}（方案 §4）。
 *
 * @param code 业务码，成功为 {@link ErrorCode#OK}
 * @param message 描述
 * @param traceId 链路 ID
 * @param data 业务数据
 */
public record ApiResponse<T>(String code, String message, String traceId, T data) {

  public static <T> ApiResponse<T> ok(T data) {
    return new ApiResponse<>(ErrorCode.OK.code(), "ok", TraceIds.current(), data);
  }

  public static ApiResponse<Void> ok() {
    return ok(null);
  }

  public static <T> ApiResponse<T> error(ErrorCode ec, String message) {
    return new ApiResponse<>(
        ec.code(), message == null ? ec.defaultMessage() : message, TraceIds.current(), null);
  }
}
