package com.wmcs.server.bot;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Bot / bot_version 管理（M1-T1.1）。
 *
 * <p>版本语义（design.md §6.7 / 方案 §10.2）：
 *
 * <ul>
 *   <li>发布 = 冻结：status→published、published_at 落库，snapshot_json 记录发布时的全量配置；
 *   <li>回滚 = 把某个已发布版本重新置为 current（不改历史快照，历史不可变）；
 *   <li>每个 bot 同时只有一个 published 版本（新发布自动把旧 published 归档）。
 * </ul>
 */
@Service
public class BotService {

  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final BotMapper botMapper;
  private final BotVersionMapper versionMapper;
  private final ObjectMapper objectMapper;

  public BotService(
      BotMapper botMapper, BotVersionMapper versionMapper, ObjectMapper objectMapper) {
    this.botMapper = botMapper;
    this.versionMapper = versionMapper;
    this.objectMapper = objectMapper;
  }

  private Bot requireBot(long botId) {
    Bot bot = botMapper.selectById(botId);
    if (bot == null) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "bot not found: " + botId);
    }
    return bot;
  }

  private BotVersion requireVersion(long botId, long versionId) {
    BotVersion v = versionMapper.selectById(versionId);
    if (v == null || !Objects.equals(v.getBotId(), botId)) {
      throw new BizException(ErrorCode.REQ_NOT_FOUND, "bot version not found: " + versionId);
    }
    return v;
  }

  public List<BotDto> listBots() {
    List<Bot> bots = botMapper.selectList(Wrappers.<Bot>lambdaQuery().orderByAsc(Bot::getId));
    return bots.stream()
        .map(
            b -> {
              BotVersion current =
                  b.getCurrentVersionId() == null
                      ? null
                      : versionMapper.selectById(b.getCurrentVersionId());
              return new BotDto(
                  b.getId(),
                  b.getCode(),
                  b.getName(),
                  b.getStatus() == null ? 0 : b.getStatus(),
                  b.getCurrentVersionId(),
                  current == null ? null : current.getVersion(),
                  current == null ? null : fmt(current.getCreatedAt()));
            })
        .toList();
  }

  public List<BotDto.BotVersionDto> listVersions(long botId) {
    requireBot(botId);
    return versionMapper
        .selectList(
            Wrappers.<BotVersion>lambdaQuery()
                .eq(BotVersion::getBotId, botId)
                .orderByDesc(BotVersion::getVersion))
        .stream()
        .map(this::toDto)
        .toList();
  }

  public BotDto.BotVersionDto getVersion(long botId, long versionId) {
    return toDto(requireVersion(botId, versionId));
  }

  /** 新建草稿版本：version 自动取当前最大值 +1。 */
  @Transactional
  public BotDto.BotVersionDto createVersion(long botId, BotVersionDraft draft, String createdBy) {
    requireBot(botId);
    Integer maxVersion =
        versionMapper
            .selectList(
                Wrappers.<BotVersion>lambdaQuery()
                    .eq(BotVersion::getBotId, botId)
                    .orderByDesc(BotVersion::getVersion)
                    .last("LIMIT 1"))
            .stream()
            .findFirst()
            .map(BotVersion::getVersion)
            .orElse(0);

    BotVersion v = new BotVersion();
    v.setBotId(botId);
    v.setVersion(maxVersion + 1);
    v.setFlowRef(draft.flowRef());
    v.setPromptSetRef(draft.promptSetRef());
    v.setModelPolicyJson(draft.modelPolicy().toString());
    v.setThresholdsJson(draft.thresholds().toString());
    v.setToolsJson(draft.tools().toString());
    v.setHandoffRuleSetRef(draft.handoffRuleSetRef());
    v.setSnapshotJson("{}");
    v.setStatus("draft");
    v.setCreatedBy(createdBy);
    versionMapper.insert(v);
    return toDto(versionMapper.selectById(v.getId()));
  }

  /** 发布：冻结快照、归档旧 published 版本、bot.current_version_id 指向新版本。 */
  @Transactional
  public BotDto.BotVersionDto publish(long botId, long versionId, String operator) {
    Bot bot = requireBot(botId);
    BotVersion v = requireVersion(botId, versionId);
    if ("published".equals(v.getStatus()) && Objects.equals(bot.getCurrentVersionId(), v.getId())) {
      return toDto(v);
    }
    // 同一 bot 仅一个 published：旧的降为 archived
    versionMapper
        .selectList(
            Wrappers.<BotVersion>lambdaQuery()
                .eq(BotVersion::getBotId, botId)
                .eq(BotVersion::getStatus, "published"))
        .forEach(
            old -> {
              old.setStatus("archived");
              versionMapper.updateById(old);
            });

    v.setStatus("published");
    v.setPublishedAt(LocalDateTime.now(ZoneOffset.UTC));
    v.setSnapshotJson(buildSnapshot(v, bot, operator));
    versionMapper.updateById(v);

    bot.setCurrentVersionId(v.getId());
    botMapper.updateById(bot);
    return toDto(versionMapper.selectById(v.getId()));
  }

  /** 回滚：把历史已发布版本重新置为 current（快照与内容保持不可变）。 */
  @Transactional
  public BotDto.BotVersionDto rollback(long botId, long versionId, String operator) {
    Bot bot = requireBot(botId);
    BotVersion target = requireVersion(botId, versionId);
    if (target.getSnapshotJson() == null || "{}".equals(target.getSnapshotJson())) {
      throw new BizException(
          ErrorCode.REQ_BAD_REQUEST, "cannot roll back to a never-published version");
    }
    versionMapper
        .selectList(
            Wrappers.<BotVersion>lambdaQuery()
                .eq(BotVersion::getBotId, botId)
                .ne(BotVersion::getId, versionId)
                .eq(BotVersion::getStatus, "published"))
        .forEach(
            old -> {
              old.setStatus("archived");
              versionMapper.updateById(old);
            });
    target.setStatus("published");
    versionMapper.updateById(target);
    bot.setCurrentVersionId(target.getId());
    botMapper.updateById(bot);
    return toDto(versionMapper.selectById(target.getId()));
  }

  /** 两版本字段级 diff（bot_version 维度，不含 snapshot）。 */
  public BotDto.VersionDiff diff(long botId, long fromId, long toId) {
    BotVersion from = requireVersion(botId, fromId);
    BotVersion to = requireVersion(botId, toId);
    List<BotDto.DiffEntry> fields = new ArrayList<>();
    addDiff(fields, "flowRef", from.getFlowRef(), to.getFlowRef());
    addDiff(fields, "promptSetRef", from.getPromptSetRef(), to.getPromptSetRef());
    addDiffJson(fields, "modelPolicy", from.getModelPolicyJson(), to.getModelPolicyJson());
    addDiffJson(fields, "thresholds", from.getThresholdsJson(), to.getThresholdsJson());
    addDiffJson(fields, "tools", from.getToolsJson(), to.getToolsJson());
    addDiff(fields, "handoffRuleSetRef", from.getHandoffRuleSetRef(), to.getHandoffRuleSetRef());
    return new BotDto.VersionDiff(botId, toDto(from), toDto(to), fields);
  }

  /** 发布时冻结的全量快照：版本内容 + 发布者/时间，供会话回溯。 */
  private String buildSnapshot(BotVersion v, Bot bot, String operator) {
    ObjectNode node = objectMapper.createObjectNode();
    node.put("botCode", bot.getCode());
    node.put("versionId", v.getId());
    node.put("version", v.getVersion());
    node.put("publishedBy", operator);
    node.put("publishedAt", LocalDateTime.now(ZoneOffset.UTC).format(TS));
    node.set("flowRef", objectMapper.valueToTree(v.getFlowRef()));
    node.set("promptSetRef", objectMapper.valueToTree(v.getPromptSetRef()));
    node.set("modelPolicy", readTree(v.getModelPolicyJson()));
    node.set("thresholds", readTree(v.getThresholdsJson()));
    node.set("tools", readTree(v.getToolsJson()));
    node.set("handoffRuleSetRef", objectMapper.valueToTree(v.getHandoffRuleSetRef()));
    try {
      return objectMapper.writeValueAsString(node);
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "failed to build snapshot");
    }
  }

  private BotDto.BotVersionDto toDto(BotVersion v) {
    return new BotDto.BotVersionDto(
        v.getId(),
        v.getBotId(),
        v.getVersion(),
        v.getFlowRef(),
        v.getPromptSetRef(),
        readTree(v.getModelPolicyJson()),
        readTree(v.getThresholdsJson()),
        readTree(v.getToolsJson()),
        v.getHandoffRuleSetRef(),
        readTree(v.getSnapshotJson()),
        v.getStatus(),
        fmt(v.getPublishedAt()),
        v.getCreatedBy(),
        fmt(v.getCreatedAt()));
  }

  private JsonNode readTree(String json) {
    if (json == null || json.isBlank()) {
      return objectMapper.createObjectNode();
    }
    try {
      return objectMapper.readTree(json);
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "stored JSON is invalid");
    }
  }

  private static String fmt(LocalDateTime t) {
    return t == null ? null : t.format(TS);
  }

  private void addDiff(List<BotDto.DiffEntry> out, String field, String from, String to) {
    boolean changed = !Objects.equals(from, to);
    out.add(
        new BotDto.DiffEntry(
            field,
            from == null ? null : objectMapper.valueToTree(from),
            to == null ? null : objectMapper.valueToTree(to),
            changed));
  }

  private void addDiffJson(
      List<BotDto.DiffEntry> out, String field, String fromJson, String toJson) {
    JsonNode from = readTree(fromJson);
    JsonNode to = readTree(toJson);
    out.add(new BotDto.DiffEntry(field, from, to, !from.equals(to)));
  }

  /** 新建草稿的入参（由 Controller 校验非空）。 */
  public record BotVersionDraft(
      String flowRef,
      String promptSetRef,
      JsonNode modelPolicy,
      JsonNode thresholds,
      JsonNode tools,
      String handoffRuleSetRef) {}
}
