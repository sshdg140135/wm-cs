package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.server.outbox.OutboxEvent;
import com.wmcs.server.outbox.OutboxEventMapper;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * FAQ 管理（M1-T1.5）：条目 + 多语言问法/答案整体保存；发布 + 同事务写 outbox_event(kb.published)。
 *
 * <p>校验：答案按 locale 唯一（DB 唯一键语义，提前期校验给出 400）；问法允许同 locale 多条（多问法聚合命中）。
 */
@Service
public class FaqService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final FaqEntryMapper entryMapper;
  private final FaqVariantMapper variantMapper;
  private final FaqAnswerMapper answerMapper;
  private final OutboxEventMapper outboxMapper;
  private final ObjectMapper objectMapper;

  public FaqService(
      FaqEntryMapper entryMapper,
      FaqVariantMapper variantMapper,
      FaqAnswerMapper answerMapper,
      OutboxEventMapper outboxMapper,
      ObjectMapper objectMapper) {
    this.entryMapper = entryMapper;
    this.variantMapper = variantMapper;
    this.answerMapper = answerMapper;
    this.outboxMapper = outboxMapper;
    this.objectMapper = objectMapper;
  }

  public List<FaqDto> list() {
    return entryMapper
        .selectList(
            Wrappers.<FaqEntry>lambdaQuery()
                .orderByDesc(FaqEntry::getPriority)
                .orderByDesc(FaqEntry::getId))
        .stream()
        .map(this::toDto)
        .toList();
  }

  public FaqDto get(long id) {
    return toDto(requireEntry(id));
  }

  @Transactional
  public FaqDto create(FaqInput input) {
    validate(input);
    FaqEntry e = new FaqEntry();
    e.setCategory(input.category());
    e.setPriority(input.priority() == null ? 0 : input.priority());
    e.setStatus("draft");
    e.setEffectiveFrom(input.effectiveFrom());
    e.setEffectiveTo(input.effectiveTo());
    entryMapper.insert(e);
    replaceChildren(e.getId(), input);
    return toDto(entryMapper.selectById(e.getId()));
  }

  /** 整体替换问法与答案（FAQ 运营高频编辑，简单覆盖语义）。 */
  @Transactional
  public FaqDto update(long id, FaqInput input) {
    validate(input);
    FaqEntry e = requireEntry(id);
    e.setCategory(input.category());
    e.setPriority(input.priority() == null ? 0 : input.priority());
    e.setEffectiveFrom(input.effectiveFrom());
    e.setEffectiveTo(input.effectiveTo());
    entryMapper.updateById(e);
    replaceChildren(id, input);
    return toDto(entryMapper.selectById(id));
  }

  /** 发布：status→published + outbox(kb.published)。 */
  @Transactional
  public FaqDto publish(long id, String operator) {
    FaqEntry e = requireEntry(id);
    if (!"published".equals(e.getStatus())) {
      e.setStatus("published");
      entryMapper.updateById(e);

      OutboxEvent ev = new OutboxEvent();
      ev.setAggregateType("faq_entry");
      ev.setAggregateId(String.valueOf(id));
      ev.setEventType("kb.published");
      ev.setPayloadJson(writeJson(Map.of("type", "faq", "id", id, "operator", operator)));
      ev.setStatus("pending");
      ev.setRetryCount(0);
      outboxMapper.insert(ev);
    }
    return toDto(entryMapper.selectById(id));
  }

  private String writeJson(Object value) {
    try {
      return objectMapper.writeValueAsString(value);
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "failed to serialize json");
    }
  }

  private void validate(FaqInput input) {
    if (input.variants() == null || input.variants().isEmpty()) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "at least one variant is required");
    }
    if (input.answers() == null || input.answers().isEmpty()) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "at least one answer is required");
    }
    Set<String> answerLocales = new HashSet<>();
    for (FaqInput.AnswerIn a : input.answers()) {
      if (!answerLocales.add(a.locale())) {
        throw new BizException(ErrorCode.REQ_BAD_REQUEST, "duplicate answer locale: " + a.locale());
      }
    }
    if (input.effectiveFrom() != null
        && input.effectiveTo() != null
        && input.effectiveTo().isBefore(input.effectiveFrom())) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "effectiveTo must be after effectiveFrom");
    }
  }

  private void replaceChildren(long faqId, FaqInput input) {
    variantMapper.delete(Wrappers.<FaqVariant>lambdaQuery().eq(FaqVariant::getFaqId, faqId));
    answerMapper.delete(Wrappers.<FaqAnswer>lambdaQuery().eq(FaqAnswer::getFaqId, faqId));
    for (FaqInput.VariantIn v : input.variants()) {
      FaqVariant variant = new FaqVariant();
      variant.setFaqId(faqId);
      variant.setLocale(v.locale());
      variant.setQuestion(v.question());
      variantMapper.insert(variant);
    }
    for (FaqInput.AnswerIn a : input.answers()) {
      FaqAnswer answer = new FaqAnswer();
      answer.setFaqId(faqId);
      answer.setLocale(a.locale());
      answer.setAnswerMd(a.answerMd());
      answerMapper.insert(answer);
    }
  }

  private FaqEntry requireEntry(long id) {
    FaqEntry e = entryMapper.selectById(id);
    if (e == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "faq not found: " + id);
    }
    return e;
  }

  private FaqDto toDto(FaqEntry e) {
    List<FaqDto.VariantDto> variants =
        variantMapper
            .selectList(
                Wrappers.<FaqVariant>lambdaQuery()
                    .eq(FaqVariant::getFaqId, e.getId())
                    .orderByAsc(FaqVariant::getId))
            .stream()
            .map(v -> new FaqDto.VariantDto(v.getId(), v.getLocale(), v.getQuestion()))
            .toList();
    List<FaqDto.AnswerDto> answers =
        answerMapper
            .selectList(
                Wrappers.<FaqAnswer>lambdaQuery()
                    .eq(FaqAnswer::getFaqId, e.getId())
                    .orderByAsc(FaqAnswer::getId))
            .stream()
            .map(a -> new FaqDto.AnswerDto(a.getId(), a.getLocale(), a.getAnswerMd()))
            .toList();
    return new FaqDto(
        e.getId(),
        e.getCategory(),
        e.getPriority() == null ? 0 : e.getPriority(),
        e.getStatus(),
        e.getEffectiveFrom() == null ? null : e.getEffectiveFrom().toString(),
        e.getEffectiveTo() == null ? null : e.getEffectiveTo().toString(),
        fmt(e.getCreatedAt()),
        fmt(e.getUpdatedAt()),
        variants,
        answers);
  }

  private static String fmt(java.time.LocalDateTime t) {
    return t == null ? null : t.atOffset(java.time.ZoneOffset.UTC).format(TS);
  }

  /** 创建/更新入参（Controller 已做非空校验，这里做业务级校验）。 */
  public record FaqInput(
      String category,
      Integer priority,
      LocalDate effectiveFrom,
      LocalDate effectiveTo,
      List<VariantIn> variants,
      List<AnswerIn> answers) {

    public record VariantIn(String locale, String question) {}

    public record AnswerIn(String locale, String answerMd) {}
  }
}
