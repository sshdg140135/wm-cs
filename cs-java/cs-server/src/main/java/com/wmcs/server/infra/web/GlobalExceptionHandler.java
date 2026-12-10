package com.wmcs.server.infra.web;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/** 全局异常 → 统一响应体（HTTP 状态与业务码对齐）。 */
@RestControllerAdvice
public class GlobalExceptionHandler {

  private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

  @ExceptionHandler(BizException.class)
  public ResponseEntity<ApiResponse<Void>> handleBiz(BizException e) {
    ErrorCode ec = e.errorCode();
    return ResponseEntity.status(ec.httpStatus()).body(ApiResponse.error(ec, e.getMessage()));
  }

  @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class})
  public ResponseEntity<ApiResponse<Void>> handleBadRequest(Exception e) {
    return ResponseEntity.status(ErrorCode.REQ_BAD_REQUEST.httpStatus())
        .body(ApiResponse.error(ErrorCode.REQ_BAD_REQUEST, null));
  }

  @ExceptionHandler(Exception.class)
  public ResponseEntity<ApiResponse<Void>> handleOther(Exception e) {
    log.error("unhandled exception", e);
    return ResponseEntity.status(ErrorCode.SYS_INTERNAL.httpStatus())
        .body(ApiResponse.error(ErrorCode.SYS_INTERNAL, null));
  }
}
