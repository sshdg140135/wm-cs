package com.wmcs.server.api.admin;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.prompt.PromptDto;
import com.wmcs.server.prompt.PromptService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** 管理端 Prompt 模板 API（M1-T1.2）：CRUD（版本化） + :publish。 */
@RestController
@RequestMapping("/api/admin/v1/prompts")
public class PromptController {

  public record CreatePromptRequest(
      @NotBlank String code,
      @NotBlank String scene,
      @NotBlank String locale,
      @NotBlank String content) {}

  private final PromptService promptService;

  public PromptController(PromptService promptService) {
    this.promptService = promptService;
  }

  @GetMapping
  public ApiResponse<List<PromptDto>> list(@RequestParam(required = false) String code) {
    return ApiResponse.ok(promptService.list(code));
  }

  @GetMapping("/versions")
  public ApiResponse<List<PromptDto>> versions(
      @RequestParam String code, @RequestParam String scene, @RequestParam String locale) {
    return ApiResponse.ok(promptService.versions(code, scene, locale));
  }

  @PostMapping
  public ApiResponse<PromptDto> create(@Valid @RequestBody CreatePromptRequest request) {
    return ApiResponse.ok(
        promptService.create(request.code(), request.scene(), request.locale(), request.content()));
  }

  @PostMapping("/{id}:publish")
  public ApiResponse<PromptDto> publish(@PathVariable long id) {
    return ApiResponse.ok(promptService.publish(id));
  }
}
