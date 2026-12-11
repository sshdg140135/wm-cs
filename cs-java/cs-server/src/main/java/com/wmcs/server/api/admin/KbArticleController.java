package com.wmcs.server.api.admin;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.infra.auth.AdminPrincipal;
import com.wmcs.server.knowledge.KbArticleDto;
import com.wmcs.server.knowledge.KbArticleService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** 管理端文章 API（M1-T1.4）：CRUD + 多语言版本 + :publish / :rollback。 */
@RestController
@RequestMapping("/api/admin/v1/kb/articles")
public class KbArticleController {

  public record CreateArticleRequest(
      String category,
      List<String> tags,
      @NotBlank String locale,
      @NotBlank String title,
      @NotBlank String contentMd) {}

  public record AddVersionRequest(
      @NotBlank String locale, @NotBlank String title, @NotBlank String contentMd) {}

  private final KbArticleService articleService;

  public KbArticleController(KbArticleService articleService) {
    this.articleService = articleService;
  }

  @GetMapping
  public ApiResponse<List<KbArticleDto>> list(@RequestParam(required = false) String status) {
    return ApiResponse.ok(articleService.list(status));
  }

  @GetMapping("/{id}")
  public ApiResponse<KbArticleDto> get(@PathVariable long id) {
    return ApiResponse.ok(articleService.get(id));
  }

  @PostMapping
  public ApiResponse<KbArticleDto> create(
      @Valid @RequestBody CreateArticleRequest request,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(
        articleService.create(
            request.category(),
            request.tags() == null ? List.of() : request.tags(),
            request.locale(),
            request.title(),
            request.contentMd(),
            principal.userCode()));
  }

  @PostMapping("/{id}/versions")
  public ApiResponse<KbArticleDto.VersionDto> addVersion(
      @PathVariable long id, @Valid @RequestBody AddVersionRequest request) {
    return ApiResponse.ok(
        articleService.addVersion(id, request.locale(), request.title(), request.contentMd()));
  }

  @PostMapping("/{id}/versions/{versionId}:publish")
  public ApiResponse<KbArticleDto> publish(
      @PathVariable long id,
      @PathVariable long versionId,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(articleService.publish(id, versionId, principal.userCode()));
  }

  @PostMapping("/{id}/versions/{versionId}:rollback")
  public ApiResponse<KbArticleDto> rollback(
      @PathVariable long id,
      @PathVariable long versionId,
      @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(articleService.rollback(id, versionId, principal.userCode()));
  }
}
