package com.wmcs.server.api.admin.dto;

/** 管理端登录响应：token + 用户信息（契约见 api/openapi-admin.yaml）。 */
public record LoginResponse(String token, UserInfo user) {

  public record UserInfo(String userCode, String name, String role) {}
}
