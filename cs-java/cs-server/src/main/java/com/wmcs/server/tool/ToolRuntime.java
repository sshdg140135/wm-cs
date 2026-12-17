package com.wmcs.server.tool;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * 工具运行时（M2-T2.13，方案 §7.5）：按 tool_definition 的 mode / mock_fault 执行工具。
 *
 * <p>Mock 运单号语料固定（评测可复用）：UAE1000000001 在途 / 0002 清关滞留 / 0003 派送失败 / 0004 已签收 / 0005 丢件； 其他返回 {@code
 * {found:false, trackingNo}}（查无运单是正常结果，2026-12-17：话术由 LLM 组织）。 故障注入：none 正常、timeout 延迟后报错、error
 * 直接报错、empty 返回空 data。 返回值遵循内部契约 {@code {ok, data} | {ok:false, errorCode}}，不走统一
 * ApiResponse。TOOL_NOT_FOUND 仅表示工具定义不存在（配置错误）。
 */
@Service
public class ToolRuntime {

  public record Result(boolean ok, JsonNode data, String errorCode) {

    public static Result ok(JsonNode data) {
      return new Result(true, data, null);
    }

    public static Result fail(String errorCode) {
      return new Result(false, null, errorCode);
    }
  }

  private final ToolDefinitionMapper mapper;
  private final ObjectMapper objectMapper;
  private final long mockTimeoutMs;

  public ToolRuntime(
      ToolDefinitionMapper mapper,
      ObjectMapper objectMapper,
      @Value("${wmcs.tools.mock-timeout-ms:6000}") long mockTimeoutMs) {
    this.mapper = mapper;
    this.objectMapper = objectMapper;
    this.mockTimeoutMs = mockTimeoutMs;
  }

  public Result invoke(String code, JsonNode params) {
    ToolDefinition tool =
        mapper
            .selectList(
                Wrappers.<ToolDefinition>lambdaQuery()
                    .eq(ToolDefinition::getCode, code)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .orElse(null);
    if (tool == null) {
      return Result.fail("TOOL_NOT_FOUND");
    }
    if (tool.getStatus() == null || tool.getStatus() != 1) {
      return Result.fail("TOOL_DISABLED");
    }
    if (!"mock".equals(tool.getMode())) {
      return Result.fail("TOOL_REAL_MODE_UNAVAILABLE");
    }

    String fault = tool.getMockFault() == null ? "none" : tool.getMockFault();
    switch (fault) {
      case "timeout" -> {
        sleep(mockTimeoutMs);
        return Result.fail("TOOL_TIMEOUT");
      }
      case "error" -> {
        return Result.fail("TOOL_ERROR");
      }
      case "empty" -> {
        return Result.ok(objectMapper.createObjectNode());
      }
      default -> {
        // normal
      }
    }

    String trackingNo = textParam(params, "trackingNo", "tracking_no");
    JsonNode data =
        switch (code) {
          case "track_shipment" -> trackShipment(trackingNo);
          case "estimate_delivery" -> estimateDelivery(trackingNo, params);
          case "list_exceptions" -> listExceptions(trackingNo);
          default -> null;
        };
    return Result.ok(data);
  }

  // ---------- Mock 语料 ----------

  private JsonNode trackShipment(String trackingNo) {
    ObjectNode node = objectMapper.createObjectNode();
    String[] scenario = scenarioOf(trackingNo);
    if (scenario == null) {
      // 查无运单是正常结果（2026-12-17）：found=false 交给 LLM 组织话术，不当工具失败
      node.put("found", false);
      node.put("trackingNo", trackingNo == null ? "" : trackingNo);
      return node;
    }
    String statusCode = scenario[0];
    node.put("trackingNo", trackingNo);
    node.put("statusCode", statusCode);
    node.put("status", scenario[1]);
    ArrayNode events = node.putArray("events");
    LocalDateTime now = LocalDateTime.now(ZoneOffset.UTC);
    switch (statusCode) {
      case "in_transit" -> {
        addEvent(events, now.minusDays(2), "Dubai, AE", "Parcel picked up");
        addEvent(events, now.minusDays(1), "Dubai, AE", "Departed sorting center");
        node.put("estimatedDelivery", now.plusDays(3).toLocalDate().toString());
      }
      case "customs_hold" -> {
        addEvent(events, now.minusDays(4), "Dubai, AE", "Arrived at destination country");
        addEvent(events, now.minusDays(3), "Riyadh, SA", "Held by customs for inspection");
        node.put("estimatedDelivery", now.plusDays(5).toLocalDate().toString());
        ObjectNode ex = node.putObject("exception");
        ex.put("type", "customs_hold");
        ex.put("desc", "Shipment held by customs for inspection");
      }
      case "delivery_failed" -> {
        addEvent(events, now.minusDays(2), "Riyadh, SA", "Out for delivery");
        addEvent(events, now.minusDays(2), "Riyadh, SA", "Delivery attempted - recipient absent");
        node.put("estimatedDelivery", now.plusDays(1).toLocalDate().toString());
        ObjectNode ex = node.putObject("exception");
        ex.put("type", "recipient_absent");
        ex.put("desc", "Delivery attempted but recipient was not available");
      }
      case "delivered" -> {
        addEvent(events, now.minusDays(3), "Riyadh, SA", "Out for delivery");
        addEvent(events, now.minusDays(3), "Riyadh, SA", "Delivered - signed by recipient");
        node.put("estimatedDelivery", now.minusDays(3).toLocalDate().toString());
      }
      case "lost" -> {
        addEvent(events, now.minusDays(6), "Dubai, AE", "Departed sorting center");
        addEvent(events, now.minusDays(5), "Dubai, AE", "No further scans recorded");
        ObjectNode ex = node.putObject("exception");
        ex.put("type", "lost");
        ex.put("desc", "Parcel appears to be lost in transit");
      }
      default -> {
        // not_found already returned above
      }
    }
    return node;
  }

  private JsonNode estimateDelivery(String trackingNo, JsonNode params) {
    ObjectNode node = objectMapper.createObjectNode();
    String[] scenario = trackingNo == null ? null : scenarioOf(trackingNo);
    // 未给运单号 = 通用时效询问（保持默认估算）；给了但查无此单 = found=false（同 track_shipment）
    if (trackingNo != null && scenario == null) {
      node.put("found", false);
      node.put("trackingNo", trackingNo);
      return node;
    }
    String statusCode = scenario == null ? "in_transit" : scenario[0];
    switch (statusCode) {
      case "delivered" -> {
        node.put("minDays", 0);
        node.put("maxDays", 0);
        node.put("note", "already delivered");
      }
      case "customs_hold" -> {
        node.put("minDays", 5);
        node.put("maxDays", 8);
        node.put("note", "customs inspection may add time");
      }
      case "delivery_failed" -> {
        node.put("minDays", 1);
        node.put("maxDays", 3);
      }
      default -> {
        node.put("minDays", 3);
        node.put("maxDays", 5);
      }
    }
    JsonNode origin = params == null ? null : params.get("origin");
    JsonNode dest = params == null ? null : params.get("dest");
    if (origin != null && !origin.isNull()) {
      node.put("origin", origin.asText());
    }
    if (dest != null && !dest.isNull()) {
      node.put("dest", dest.asText());
    }
    return node;
  }

  private JsonNode listExceptions(String trackingNo) {
    ObjectNode node = objectMapper.createObjectNode();
    if (trackingNo != null && scenarioOf(trackingNo) == null) {
      // 给了运单号但查无此单：与 track_shipment 一致返回 found=false
      node.put("found", false);
      node.put("trackingNo", trackingNo);
      return node;
    }
    ArrayNode exceptions = node.putArray("exceptions");
    String[] scenario = trackingNo == null ? null : scenarioOf(trackingNo);
    if (scenario != null) {
      switch (scenario[0]) {
        case "customs_hold" ->
            addException(
                exceptions,
                "customs_hold",
                "Shipment held by customs",
                new String[] {
                  "Provide commercial invoice",
                  "Pay applicable duties",
                  "Contact support if held > 5 days"
                });
        case "delivery_failed" ->
            addException(
                exceptions,
                "recipient_absent",
                "Recipient was not available at delivery",
                new String[] {
                  "Schedule redelivery", "Update delivery address", "Choose a pickup point"
                });
        case "lost" ->
            addException(
                exceptions,
                "lost",
                "Parcel appears to be lost",
                new String[] {"Contact support to open a claim", "Provide proof of value"});
        default -> {
          // delivered / in_transit: no exceptions
        }
      }
    }
    return node;
  }

  /** 运单号 → {statusCode, 中文/英文场景名}；未知返回 null。 */
  private String[] scenarioOf(String trackingNo) {
    if (trackingNo == null) {
      return null;
    }
    return switch (trackingNo) {
      case "UAE1000000001" -> new String[] {"in_transit", "In transit"};
      case "UAE1000000002" -> new String[] {"customs_hold", "Held by customs"};
      case "UAE1000000003" ->
          new String[] {"delivery_failed", "Delivery failed - recipient absent"};
      case "UAE1000000004" -> new String[] {"delivered", "Delivered"};
      case "UAE1000000005" -> new String[] {"lost", "Parcel lost in transit"};
      default -> null;
    };
  }

  private static void addEvent(ArrayNode events, LocalDateTime time, String location, String desc) {
    ObjectNode e = events.addObject();
    e.put("time", time.withNano(0).toString() + "Z");
    e.put("location", location);
    e.put("desc", desc);
  }

  private static void addException(
      ArrayNode exceptions, String type, String desc, String[] actions) {
    ObjectNode e = exceptions.addObject();
    e.put("type", type);
    e.put("desc", desc);
    ArrayNode acts = e.putArray("actions");
    for (String a : actions) {
      acts.add(a);
    }
  }

  private static String textParam(JsonNode params, String... names) {
    if (params == null) {
      return null;
    }
    for (String name : names) {
      JsonNode v = params.get(name);
      if (v != null && !v.isNull() && !v.asText().isBlank()) {
        return v.asText();
      }
    }
    return null;
  }

  private static void sleep(long ms) {
    try {
      Thread.sleep(ms);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new BizException(ErrorCode.SYS_INTERNAL, "interrupted during mock timeout");
    }
  }
}
