package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.stereotype.Service;

/** 未命中问题（M1-T1.12 配套只读接口）：按 resolved 过滤，支持标记已解决。 */
@Service
public class UnansweredQuestionService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final UnansweredQuestionMapper mapper;

  public UnansweredQuestionService(UnansweredQuestionMapper mapper) {
    this.mapper = mapper;
  }

  public List<Dto> list(Boolean resolved) {
    return mapper
        .selectList(
            Wrappers.<UnansweredQuestion>lambdaQuery()
                .eq(resolved != null, UnansweredQuestion::getResolved, resolved ? 1 : 0)
                .orderByDesc(UnansweredQuestion::getCreatedAt))
        .stream()
        .map(this::toDto)
        .toList();
  }

  public Dto resolve(long id) {
    UnansweredQuestion q = mapper.selectById(id);
    if (q == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "unanswered question not found: " + id);
    }
    q.setResolved(1);
    mapper.updateById(q);
    return toDto(mapper.selectById(id));
  }

  private Dto toDto(UnansweredQuestion q) {
    return new Dto(
        q.getId(),
        q.getLocale(),
        q.getQuestion(),
        q.getClusterId(),
        q.getResolved() != null && q.getResolved() == 1,
        q.getCreatedAt() == null ? null : q.getCreatedAt().format(TS));
  }

  public record Dto(
      long id,
      String locale,
      String question,
      String clusterId,
      boolean resolved,
      String createdAt) {}
}
