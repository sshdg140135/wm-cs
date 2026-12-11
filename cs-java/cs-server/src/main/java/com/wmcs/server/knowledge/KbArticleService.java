package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.server.outbox.OutboxEvent;
import com.wmcs.server.outbox.OutboxEventMapper;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 文章管理（M1-T1.4）：文章 + 多语言版本；发布/回滚 + 同事务写 outbox_event(kb.published)。
 *
 * <p>发布语义（design.md §7.2）：
 *
 * <ul>
 *   <li>发布某语言版本 = 该版本 review_state→reviewed、published_at 落库；文章 status→published， current_version_id
 *       指向该版本；
 *   <li>同 locale 的其他已发布版本标记 stale（主版本更新后旧翻译进入待更新列表）；
 *   <li>发布动作与 outbox 事件同事务提交，由 T1.6 轮询投递到 Python 摄取；
 *   <li>回滚 = 重新发布一个历史版本（内容不可变，不做编辑）。
 * </ul>
 */
@Service
public class KbArticleService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final KbArticleMapper articleMapper;
  private final KbArticleVersionMapper versionMapper;
  private final OutboxEventMapper outboxMapper;
  private final ObjectMapper objectMapper;

  public KbArticleService(
      KbArticleMapper articleMapper,
      KbArticleVersionMapper versionMapper,
      OutboxEventMapper outboxMapper,
      ObjectMapper objectMapper) {
    this.articleMapper = articleMapper;
    this.versionMapper = versionMapper;
    this.outboxMapper = outboxMapper;
    this.objectMapper = objectMapper;
  }

  public List<KbArticleDto> list(String status) {
    return articleMapper
        .selectList(
            Wrappers.<KbArticle>lambdaQuery()
                .eq(status != null && !status.isBlank(), KbArticle::getStatus, status)
                .orderByDesc(KbArticle::getId))
        .stream()
        .map(a -> toDto(a, false))
        .toList();
  }

  public KbArticleDto get(long id) {
    return toDto(requireArticle(id), true);
  }

  /** 新建文章 + 第一个语言版本（同事务）；版本号从 1 开始。 */
  @Transactional
  public KbArticleDto create(
      String category,
      List<String> tags,
      String locale,
      String title,
      String contentMd,
      String createdBy) {
    KbArticle a = new KbArticle();
    a.setCategory(category);
    a.setTags(writeJson(tags));
    a.setStatus("draft");
    a.setCreatedBy(createdBy);
    articleMapper.insert(a);

    insertVersion(a.getId(), locale, title, contentMd);
    return toDto(articleMapper.selectById(a.getId()), true);
  }

  /** 为已有文章追加某语言的新版本（version 按 article×locale 自增）。 */
  @Transactional
  public KbArticleDto.VersionDto addVersion(
      long articleId, String locale, String title, String contentMd) {
    requireArticle(articleId);
    KbArticleVersion v = insertVersion(articleId, locale, title, contentMd);
    return toVersionDto(v);
  }

  /** 发布某版本：校验归属 → 同 locale 旧版本 stale → 本版本 reviewed → 文章 current 指向它 → outbox。 */
  @Transactional
  public KbArticleDto publish(long articleId, long versionId, String operator) {
    KbArticle article = requireArticle(articleId);
    KbArticleVersion version = requireVersion(articleId, versionId);

    if ("reviewed".equals(version.getReviewState())
        && Objects.equals(article.getCurrentVersionId(), versionId)) {
      return toDto(article, true);
    }

    versionMapper
        .selectList(
            Wrappers.<KbArticleVersion>lambdaQuery()
                .eq(KbArticleVersion::getArticleId, articleId)
                .eq(KbArticleVersion::getLocale, version.getLocale())
                .ne(KbArticleVersion::getReviewState, "draft"))
        .forEach(
            other -> {
              other.setReviewState("stale");
              versionMapper.updateById(other);
            });

    version.setReviewState("reviewed");
    version.setPublishedAt(LocalDateTime.now(ZoneOffset.UTC));
    versionMapper.updateById(version);

    article.setStatus("published");
    article.setCurrentVersionId(version.getId());
    articleMapper.updateById(article);

    writeOutbox(articleId, version, operator);
    return toDto(articleMapper.selectById(articleId), true);
  }

  public KbArticleDto rollback(long articleId, long versionId, String operator) {
    KbArticleVersion version = requireVersion(articleId, versionId);
    if (version.getPublishedAt() == null) {
      throw new BizException(
          ErrorCode.REQ_BAD_REQUEST, "cannot roll back to a never-published version");
    }
    return publish(articleId, versionId, operator);
  }

  private void writeOutbox(long articleId, KbArticleVersion version, String operator) {
    OutboxEvent e = new OutboxEvent();
    e.setAggregateType("kb_article");
    e.setAggregateId(String.valueOf(articleId));
    e.setEventType("kb.published");
    e.setPayloadJson(
        writeJson(
            java.util.Map.of(
                "type",
                "article",
                "id",
                articleId,
                "versionId",
                version.getId(),
                "locale",
                version.getLocale(),
                "operator",
                operator)));
    e.setStatus("pending");
    e.setRetryCount(0);
    outboxMapper.insert(e);
  }

  private KbArticleVersion insertVersion(
      long articleId, String locale, String title, String contentMd) {
    Integer max =
        versionMapper
            .selectList(
                Wrappers.<KbArticleVersion>lambdaQuery()
                    .eq(KbArticleVersion::getArticleId, articleId)
                    .eq(KbArticleVersion::getLocale, locale)
                    .orderByDesc(KbArticleVersion::getVersion)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .map(KbArticleVersion::getVersion)
            .orElse(0);
    KbArticleVersion v = new KbArticleVersion();
    v.setArticleId(articleId);
    v.setLocale(locale);
    v.setTitle(title);
    v.setContentMd(contentMd);
    v.setVersion(max + 1);
    v.setReviewState("draft");
    versionMapper.insert(v);
    return versionMapper.selectById(v.getId());
  }

  private KbArticle requireArticle(long id) {
    KbArticle a = articleMapper.selectById(id);
    if (a == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "article not found: " + id);
    }
    return a;
  }

  private KbArticleVersion requireVersion(long articleId, long versionId) {
    KbArticleVersion v = versionMapper.selectById(versionId);
    if (v == null || !Objects.equals(v.getArticleId(), articleId)) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "article version not found: " + versionId);
    }
    return v;
  }

  private KbArticleDto toDto(KbArticle a, boolean withVersions) {
    List<KbArticleDto.VersionDto> versions = new ArrayList<>();
    KbArticleVersion current = null;
    if (withVersions) {
      versions =
          versionMapper
              .selectList(
                  Wrappers.<KbArticleVersion>lambdaQuery()
                      .eq(KbArticleVersion::getArticleId, a.getId())
                      .orderByAsc(KbArticleVersion::getLocale)
                      .orderByDesc(KbArticleVersion::getVersion))
              .stream()
              .map(this::toVersionDto)
              .toList();
    }
    if (a.getCurrentVersionId() != null) {
      current = versionMapper.selectById(a.getCurrentVersionId());
    }
    if (current == null) {
      // 未发布文章的「当前」展示回落为最近一版，方便列表/详情识别草稿内容（注意不写回 DB）
      current =
          versionMapper
              .selectList(
                  Wrappers.<KbArticleVersion>lambdaQuery()
                      .eq(KbArticleVersion::getArticleId, a.getId())
                      .orderByDesc(KbArticleVersion::getId)
                      .last("LIMIT 1"))
              .stream()
              .findFirst()
              .orElse(null);
    }
    return new KbArticleDto(
        a.getId(),
        a.getCategory(),
        readTags(a.getTags()),
        a.getStatus(),
        a.getCurrentVersionId(),
        current == null ? null : current.getVersion(),
        current == null ? null : current.getLocale(),
        current == null ? null : current.getTitle(),
        a.getCreatedBy(),
        fmt(a.getCreatedAt()),
        fmt(a.getUpdatedAt()),
        versions);
  }

  private KbArticleDto.VersionDto toVersionDto(KbArticleVersion v) {
    return new KbArticleDto.VersionDto(
        v.getId(),
        v.getArticleId(),
        v.getLocale(),
        v.getTitle(),
        v.getContentMd(),
        v.getVersion(),
        v.getReviewState(),
        fmt(v.getPublishedAt()),
        fmt(v.getCreatedAt()));
  }

  private List<String> readTags(String json) {
    if (json == null || json.isBlank()) {
      return List.of();
    }
    try {
      return objectMapper.readValue(json, new TypeReference<List<String>>() {});
    } catch (JsonProcessingException e) {
      return List.of();
    }
  }

  private String writeJson(Object value) {
    try {
      return objectMapper.writeValueAsString(value);
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "failed to serialize json");
    }
  }

  private static String fmt(LocalDateTime t) {
    return t == null ? null : t.atOffset(ZoneOffset.UTC).format(TS);
  }
}
