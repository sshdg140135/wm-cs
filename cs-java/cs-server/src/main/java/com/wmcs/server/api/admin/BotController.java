package com.wmcs.server.api.admin;

import com.fasterxml.jackson.databind.JsonNode;
import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.bot.BotDto;
import com.wmcs.server.bot.BotService;
import com.wmcs.server.infra.auth.AdminPrincipal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** 管理端 Bot 与版本 API（M1-T1.1）：CRUD + :publish / :rollback / diff。 */
@RestController
@RequestMapping("/api/admin/v1/bots")
public class BotController {

  public record CreateVersionRequest(
      @NotBlank String flowRef,
      @NotBlank String promptSetRef,
      @NotNull JsonNode modelPolicy,
      @NotNull JsonNode thresholds,
      @NotNull JsonNode tools,
      @NotBlank String handoffRuleSetRef) {}

  private final BotService botService;

  public BotController(BotService botService) {
    this.botService = botService;
  }

  @GetMapping
  public ApiResponse<List<BotDto>> listBots() {
    return ApiResponse.ok(botService.listBots());
  }

  @GetMapping("/{botId}/versions")
  public ApiResponse<List<BotDto.BotVersionDto>> listVersions(@PathVariable long botId) {
    return ApiResponse.ok(botService.listVersions(botId));
  }

  @GetMapping("/{botId}/versions/{versionId}")
  public ApiResponse<BotDto.BotVersionDto> getVersion(
      @PathVariable long botId, @PathVariable long versionId) {
    return ApiResponse.ok(botService.getVersion(botId, versionId));
  }

  @PostMapping("/{botId}/versions")
  public ApiResponse<BotDto.BotVersionDto> createVersion(
      @PathVariable long botId,
      @Valid @RequestBody CreateVersionRequest request,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(
        botService.createVersion(
            botId,
            new BotService.BotVersionDraft(
                request.flowRef(),
                request.promptSetRef(),
                request.modelPolicy(),
                request.thresholds(),
                request.tools(),
                request.handoffRuleSetRef()),
            principal.userCode()));
  }

  @PostMapping("/{botId}/versions/{versionId}:publish")
  public ApiResponse<BotDto.BotVersionDto> publish(
      @PathVariable long botId,
      @PathVariable long versionId,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(botService.publish(botId, versionId, principal.userCode()));
  }

  @PostMapping("/{botId}/versions/{versionId}:rollback")
  public ApiResponse<BotDto.BotVersionDto> rollback(
      @PathVariable long botId,
      @PathVariable long versionId,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(botService.rollback(botId, versionId, principal.userCode()));
  }

  @GetMapping("/{botId}/versions:diff")
  public ApiResponse<BotDto.VersionDiff> diff(
      @PathVariable long botId, @RequestParam long from, @RequestParam long to) {
    return ApiResponse.ok(botService.diff(botId, from, to));
  }
}
