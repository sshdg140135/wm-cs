package com.wmcs.server.api.admin;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.knowledge.UnansweredQuestionService;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** 管理端未命中问题 API（M1-T1.12）：列表 + 标记已解决。 */
@RestController
@RequestMapping("/api/admin/v1/kb/unanswered")
public class UnansweredQuestionController {

  private final UnansweredQuestionService service;

  public UnansweredQuestionController(UnansweredQuestionService service) {
    this.service = service;
  }

  @GetMapping
  public ApiResponse<List<UnansweredQuestionService.Dto>> list(
      @RequestParam(required = false) Boolean resolved) {
    return ApiResponse.ok(service.list(resolved));
  }

  @PostMapping("/{id}:resolve")
  public ApiResponse<UnansweredQuestionService.Dto> resolve(@PathVariable long id) {
    return ApiResponse.ok(service.resolve(id));
  }
}
