package com.wmcs.common.trace;

import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.slf4j.MDC;

/** trace_id 工具：贯穿 Java → Python → LLM（W3C traceparent 兼容）。 */
public final class TraceIds {

  public static final String MDC_KEY = "traceId";
  public static final String HEADER = "X-Trace-Id";
  public static final String TRACEPARENT = "traceparent";

  private static final Pattern TRACEPARENT_PATTERN =
      Pattern.compile("^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$");
  private static final SecureRandom RANDOM = new SecureRandom();

  private TraceIds() {}

  /** 当前 trace id：优先取 MDC（由追踪桥写入或过滤器写入），缺省则生成。 */
  public static String current() {
    String v = MDC.get(MDC_KEY);
    return (v == null || v.isBlank()) ? generate() : v;
  }

  /** 生成 32 位小写十六进制 trace id。 */
  public static String generate() {
    byte[] bytes = new byte[16];
    RANDOM.nextBytes(bytes);
    return HexFormat.of().formatHex(bytes);
  }

  /** 从 W3C traceparent 头解析 trace id；不合法返回 null。 */
  public static String fromTraceparent(String header) {
    if (header == null) {
      return null;
    }
    Matcher m = TRACEPARENT_PATTERN.matcher(header.trim());
    return m.matches() ? m.group(1) : null;
  }
}
