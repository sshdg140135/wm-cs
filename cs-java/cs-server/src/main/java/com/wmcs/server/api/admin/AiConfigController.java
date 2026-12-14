package com.wmcs.server.api.admin;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.config.AiConfigService;
import com.wmcs.server.infra.auth.AdminPrincipal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 管理端 AI 配置 API（M3-T3.11）：LLM / 向量模型 / 重排模型 / 知识库业务参数。
 *
 * <p>读取时密钥字段打码；PUT 为浅合并（空密钥或掩码值保留原密钥，其余字段覆盖）。
 */
@RestController
@RequestMapping("/api/admin/v1/ai-config")
public class AiConfigController {

  public record UpdateRequest(@NotNull JsonNode value) {}

  private final AiConfigService aiConfigService;

  public AiConfigController(AiConfigService aiConfigService) {
    this.aiConfigService = aiConfigService;
  }

  @GetMapping
  public ApiResponse<ObjectNode> get() {
    return ApiResponse.ok(aiConfigService.maskedAll());
  }

  @PutMapping("/{key}")
  public ApiResponse<ObjectNode> update(
      @PathVariable String key,
      @Valid @RequestBody UpdateRequest request,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(aiConfigService.update(key, request.value(), principal.userCode()));
  }
}
