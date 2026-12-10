package com.wmcs.server.api.admin;

import com.fasterxml.jackson.databind.JsonNode;
import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.tool.ToolDto;
import com.wmcs.server.tool.ToolService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** 管理端工具定义 API（M1-T1.3）：CRUD + Mock 故障开关。 */
@RestController
@RequestMapping("/api/admin/v1/tools")
public class ToolController {

  public record CreateToolRequest(
      @NotBlank String code, @NotNull JsonNode contract, String mode, String mockFault) {}

  public record UpdateToolRequest(JsonNode contract, String mode, String mockFault) {}

  public record FaultRequest(@NotBlank String mockFault) {}

  private final ToolService toolService;

  public ToolController(ToolService toolService) {
    this.toolService = toolService;
  }

  @GetMapping
  public ApiResponse<List<ToolDto>> list() {
    return ApiResponse.ok(toolService.list());
  }

  @GetMapping("/{code}")
  public ApiResponse<ToolDto> get(@PathVariable String code) {
    return ApiResponse.ok(toolService.get(code));
  }

  @PostMapping
  public ApiResponse<ToolDto> create(@Valid @RequestBody CreateToolRequest request) {
    return ApiResponse.ok(
        toolService.create(
            request.code(), request.contract(), request.mode(), request.mockFault()));
  }

  @PutMapping("/{code}")
  public ApiResponse<ToolDto> update(
      @PathVariable String code, @Valid @RequestBody UpdateToolRequest request) {
    return ApiResponse.ok(
        toolService.update(code, request.contract(), request.mode(), request.mockFault()));
  }

  /** 故障开关快捷入口（管理端切换后 Mock 行为立即变化）。 */
  @PutMapping("/{code}/fault")
  public ApiResponse<ToolDto> setFault(
      @PathVariable String code, @Valid @RequestBody FaultRequest request) {
    return ApiResponse.ok(toolService.setFault(code, request.mockFault()));
  }
}
