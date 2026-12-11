package com.wmcs.server.session;

/** 匿名会话 token 存储（M3-T3.1，方案 §4：UUID，TTL 7 天滑动）。 */
public interface SessionTokenStore {

  /** 签发新 token 并写入存储。 */
  String issue();

  /** 校验存在性并滑动续期；不存在返回 false。 */
  boolean validate(String token);
}
