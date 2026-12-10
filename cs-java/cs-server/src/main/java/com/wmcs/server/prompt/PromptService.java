package com.wmcs.server.prompt;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Prompt 模板管理（M1-T1.2）：code × scene × locale × version。
 *
 * <p>同一 (code, scene, locale) 同时只有一个 published 版本；发布新版本自动归档旧的。运行时会话按 bot_version.prompt_set_ref
 * 取本组合的已发布版本（T2.15 runtime-config 读取）。
 */
@Service
public class PromptService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final PromptTemplateMapper mapper;

  public PromptService(PromptTemplateMapper mapper) {
    this.mapper = mapper;
  }

  public List<PromptDto> list(String code) {
    return mapper
        .selectList(
            Wrappers.<PromptTemplate>lambdaQuery()
                .eq(code != null && !code.isBlank(), PromptTemplate::getCode, code)
                .orderByAsc(PromptTemplate::getCode)
                .orderByAsc(PromptTemplate::getScene)
                .orderByAsc(PromptTemplate::getLocale)
                .orderByDesc(PromptTemplate::getVersion))
        .stream()
        .map(this::toDto)
        .toList();
  }

  public List<PromptDto> versions(String code, String scene, String locale) {
    return mapper
        .selectList(
            Wrappers.<PromptTemplate>lambdaQuery()
                .eq(PromptTemplate::getCode, code)
                .eq(PromptTemplate::getScene, scene)
                .eq(PromptTemplate::getLocale, locale)
                .orderByDesc(PromptTemplate::getVersion))
        .stream()
        .map(this::toDto)
        .toList();
  }

  /** 新建草稿：version = 同组合最大值 + 1。 */
  public PromptDto create(String code, String scene, String locale, String content) {
    Integer max =
        mapper
            .selectList(
                Wrappers.<PromptTemplate>lambdaQuery()
                    .eq(PromptTemplate::getCode, code)
                    .eq(PromptTemplate::getScene, scene)
                    .eq(PromptTemplate::getLocale, locale)
                    .orderByDesc(PromptTemplate::getVersion)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .map(PromptTemplate::getVersion)
            .orElse(0);
    PromptTemplate p = new PromptTemplate();
    p.setCode(code);
    p.setScene(scene);
    p.setLocale(locale);
    p.setContent(content);
    p.setVersion(max + 1);
    p.setStatus("draft");
    mapper.insert(p);
    return toDto(mapper.selectById(p.getId()));
  }

  @Transactional
  public PromptDto publish(long id) {
    PromptTemplate p = mapper.selectById(id);
    if (p == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "prompt not found: " + id);
    }
    if ("published".equals(p.getStatus())) {
      return toDto(p);
    }
    mapper
        .selectList(
            Wrappers.<PromptTemplate>lambdaQuery()
                .eq(PromptTemplate::getCode, p.getCode())
                .eq(PromptTemplate::getScene, p.getScene())
                .eq(PromptTemplate::getLocale, p.getLocale())
                .eq(PromptTemplate::getStatus, "published"))
        .forEach(
            old -> {
              old.setStatus("archived");
              mapper.updateById(old);
            });
    p.setStatus("published");
    mapper.updateById(p);
    return toDto(mapper.selectById(id));
  }

  /** 运行时读取：指定组合当前发布的版本；无发布版本返回 null（由调用方决定兜底）。 */
  public PromptDto published(String code, String scene, String locale) {
    return mapper
        .selectList(
            Wrappers.<PromptTemplate>lambdaQuery()
                .eq(PromptTemplate::getCode, code)
                .eq(PromptTemplate::getScene, scene)
                .eq(PromptTemplate::getLocale, locale)
                .eq(PromptTemplate::getStatus, "published")
                .orderByDesc(PromptTemplate::getVersion)
                .last("LIMIT 1"))
        .stream()
        .findFirst()
        .map(this::toDto)
        .orElse(null);
  }

  private PromptDto toDto(PromptTemplate p) {
    LocalDateTime t = p.getCreatedAt();
    return new PromptDto(
        p.getId(),
        p.getCode(),
        p.getScene(),
        p.getLocale(),
        p.getContent(),
        p.getVersion(),
        p.getStatus(),
        t == null ? null : t.atOffset(ZoneOffset.UTC).format(TS));
  }
}
