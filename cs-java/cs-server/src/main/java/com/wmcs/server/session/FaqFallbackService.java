package com.wmcs.server.session;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wmcs.server.knowledge.FaqAnswer;
import com.wmcs.server.knowledge.FaqAnswerMapper;
import com.wmcs.server.knowledge.FaqEntry;
import com.wmcs.server.knowledge.FaqEntryMapper;
import com.wmcs.server.knowledge.FaqVariant;
import com.wmcs.server.knowledge.FaqVariantMapper;
import java.util.List;
import org.springframework.stereotype.Service;

/**
 * Java 内置 FAQ 精确兜底（M3-T3.2，方案 §9.1 降级）：Python 不可用时，按 locale + 问法精确匹配 MySQL。
 *
 * <p>仅做低成本的 exact-match（去空白、忽略大小写）；语义匹配仍由 Python 承担。
 */
@Service
public class FaqFallbackService {

  private final FaqVariantMapper variantMapper;
  private final FaqAnswerMapper answerMapper;
  private final FaqEntryMapper entryMapper;

  public FaqFallbackService(
      FaqVariantMapper variantMapper, FaqAnswerMapper answerMapper, FaqEntryMapper entryMapper) {
    this.variantMapper = variantMapper;
    this.answerMapper = answerMapper;
    this.entryMapper = entryMapper;
  }

  /** 命中返回答案 markdown；未命中返回 null。 */
  public String match(String text, String locale) {
    String normalized = normalize(text);
    if (normalized.isEmpty()) {
      return null;
    }
    List<FaqVariant> variants =
        variantMapper.selectList(
            Wrappers.<FaqVariant>lambdaQuery()
                .eq(FaqVariant::getLocale, locale)
                .orderByAsc(FaqVariant::getId)
                .last("LIMIT 500"));
    for (FaqVariant variant : variants) {
      if (!normalize(variant.getQuestion()).equals(normalized)) {
        continue;
      }
      if (!isPublished(variant.getFaqId())) {
        continue;
      }
      return answerMapper
          .selectList(
              Wrappers.<FaqAnswer>lambdaQuery()
                  .eq(FaqAnswer::getFaqId, variant.getFaqId())
                  .eq(FaqAnswer::getLocale, locale)
                  .last("LIMIT 1"))
          .stream()
          .findFirst()
          .map(FaqAnswer::getAnswerMd)
          .orElse(null);
    }
    return null;
  }

  private boolean isPublished(Long faqId) {
    FaqEntry entry = entryMapper.selectById(faqId);
    return entry != null && "published".equals(entry.getStatus());
  }

  private static String normalize(String text) {
    if (text == null) {
      return "";
    }
    return text.trim().replaceAll("\\s+", " ").toLowerCase();
  }
}
