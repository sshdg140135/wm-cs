package com.wmcs.server.api.internal;

import com.wmcs.server.bot.RuntimeConfigService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Bot 版本运行时配置内部接口（M2-T2.15，方案 §7.4）。
 *
 * <p>GET /internal/bots/versions/{id}/runtime-config?locale= —— Python 每回合读取（带 5min 缓存）。
 */
@RestController
@RequestMapping("/internal/bots")
public class InternalBotConfigController {

  private final RuntimeConfigService runtimeConfigService;

  public InternalBotConfigController(RuntimeConfigService runtimeConfigService) {
    this.runtimeConfigService = runtimeConfigService;
  }

  @GetMapping("/versions/{botVersionId}/runtime-config")
  public RuntimeConfigService.RuntimeConfig runtimeConfig(
      @PathVariable long botVersionId, @RequestParam(defaultValue = "en_US") String locale) {
    return runtimeConfigService.get(botVersionId, locale);
  }
}
