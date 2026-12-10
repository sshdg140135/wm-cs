package com.wmcs.server.infra.auth;

/**
 * 管理端登录主体（JWT claims 的运行时形态）。
 *
 * @param userId staff.id
 * @param userCode 登录标识
 * @param role staff.role（MVP 仅 admin 可访问管理端）
 * @param siteCode 站点编码；MVP 单实例固定 {@link JwtService#SITE_CODE_DEFAULT}
 */
public record AdminPrincipal(long userId, String userCode, String role, String siteCode) {

  /** 请求属性名：拦截器校验通过后写入，Controller 以 {@code @RequestAttribute} 取用。 */
  public static final String ATTRIBUTE = "wmcs.adminPrincipal";
}
