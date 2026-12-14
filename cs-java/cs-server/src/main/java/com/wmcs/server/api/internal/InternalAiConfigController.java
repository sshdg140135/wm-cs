package com.wmcs.server.api.internal;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.wmcs.server.config.AiConfigService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * AI 依赖配置内部接口（M3-T3.11）：Python 启动 / 运行期读取。
 *
 * <p>GET /internal/ai/config —— 明文下发四组配置 + fingerprint（指纹变化时 Python 热重建依赖）。
 */
@RestController
@RequestMapping("/internal/ai")
public class InternalAiConfigController {

  public record AiConfigView(ObjectNode config, String fingerprint) {}

  private final AiConfigService aiConfigService;

  public InternalAiConfigController(AiConfigService aiConfigService) {
    this.aiConfigService = aiConfigService;
  }

  @GetMapping("/config")
  public AiConfigView config() {
    return new AiConfigView(aiConfigService.rawAll(), aiConfigService.fingerprint());
  }
}
