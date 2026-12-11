package com.wmcs.server.api.internal;

import com.fasterxml.jackson.databind.JsonNode;
import com.wmcs.server.tool.ToolRuntime;
import java.util.Map;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 工具运行时内部接口（M2-T2.13，方案 §7.5）。
 *
 * <p>POST /internal/tools/{code}:invoke —— Python tool_subgraph 调用；返回内部契约 {@code {ok:true,data} |
 * {ok:false,errorCode}}，不走统一 ApiResponse（跨语言内部协议）。
 */
@RestController
@RequestMapping("/internal/tools")
public class InternalToolController {

  public record InvokeRequest(String conversationId, JsonNode params) {}

  private final ToolRuntime runtime;

  public InternalToolController(ToolRuntime runtime) {
    this.runtime = runtime;
  }

  @PostMapping("/{code}:invoke")
  public Map<String, Object> invoke(@PathVariable String code, @RequestBody InvokeRequest request) {
    ToolRuntime.Result result = runtime.invoke(code, request.params());
    if (result.ok()) {
      return Map.of("ok", true, "data", result.data());
    }
    return Map.of("ok", false, "errorCode", result.errorCode());
  }
}
