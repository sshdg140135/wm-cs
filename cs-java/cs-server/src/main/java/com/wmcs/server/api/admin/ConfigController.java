package com.wmcs.server.config;

import com.fasterxml.jackson.databind.JsonNode;
import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.infra.auth.AdminPrincipal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** 管理端全局配置 API（M0-T0.9）。 */
@RestController
@RequestMapping("/api/admin/v1/configs")
public class ConfigController {

  public record UpdateRequest(@NotNull JsonNode value) {}

  private final ConfigService configService;

  public ConfigController(ConfigService configService) {
    this.configService = configService;
  }

  @GetMapping
  public ApiResponse<List<ConfigEntryDto>> list() {
    return ApiResponse.ok(configService.listAll());
  }

  @GetMapping("/{key}")
  public ApiResponse<ConfigEntryDto> get(@PathVariable String key) {
    return ApiResponse.ok(configService.get(key));
  }

  @PutMapping("/{key}")
  public ApiResponse<ConfigEntryDto> update(
      @PathVariable String key,
      @Valid @RequestBody UpdateRequest request,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(configService.update(key, request.value(), principal.userCode()));
  }
}
