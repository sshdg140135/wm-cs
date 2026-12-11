package com.wmcs.server.api.admin;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.infra.auth.AdminPrincipal;
import com.wmcs.server.knowledge.FaqDto;
import com.wmcs.server.knowledge.FaqService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.time.LocalDate;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** 管理端 FAQ API（M1-T1.5）：条目（含问法/答案）CRUD + :publish。 */
@RestController
@RequestMapping("/api/admin/v1/kb/faq")
public class KbFaqController {

  public record VariantIn(@NotBlank String locale, @NotBlank String question) {}

  public record AnswerIn(@NotBlank String locale, @NotBlank String answerMd) {}

  public record SaveFaqRequest(
      String category,
      Integer priority,
      LocalDate effectiveFrom,
      LocalDate effectiveTo,
      @NotEmpty List<@Valid VariantIn> variants,
      @NotEmpty List<@Valid AnswerIn> answers) {}

  private final FaqService faqService;

  public KbFaqController(FaqService faqService) {
    this.faqService = faqService;
  }

  @GetMapping
  public ApiResponse<List<FaqDto>> list() {
    return ApiResponse.ok(faqService.list());
  }

  @GetMapping("/{id}")
  public ApiResponse<FaqDto> get(@PathVariable long id) {
    return ApiResponse.ok(faqService.get(id));
  }

  @PostMapping
  public ApiResponse<FaqDto> create(@Valid @RequestBody SaveFaqRequest request) {
    return ApiResponse.ok(faqService.create(toInput(request)));
  }

  @PutMapping("/{id}")
  public ApiResponse<FaqDto> update(
      @PathVariable long id, @Valid @RequestBody SaveFaqRequest request) {
    return ApiResponse.ok(faqService.update(id, toInput(request)));
  }

  @PostMapping("/{id}:publish")
  public ApiResponse<FaqDto> publish(
      @PathVariable long id, @RequestAttribute(AdminPrincipal.ATTRIBUTE) AdminPrincipal principal) {
    return ApiResponse.ok(faqService.publish(id, principal.userCode()));
  }

  private static FaqService.FaqInput toInput(SaveFaqRequest r) {
    return new FaqService.FaqInput(
        r.category(),
        r.priority(),
        r.effectiveFrom(),
        r.effectiveTo(),
        r.variants().stream()
            .map(v -> new FaqService.FaqInput.VariantIn(v.locale(), v.question()))
            .toList(),
        r.answers().stream()
            .map(a -> new FaqService.FaqInput.AnswerIn(a.locale(), a.answerMd()))
            .toList());
  }
}
