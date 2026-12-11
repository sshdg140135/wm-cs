package com.wmcs.server.infra.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Python AI 服务流式客户端（M3-T3.2，方案 §9.1）：调 {@code POST /internal/ai/respond} 逐事件读取 SSE。
 *
 * <p>超时口径（方案 §9.1 降级）：连接 3s、总时长 60s；JDK HttpClient 显式钉 HTTP/1.1（uvicorn 拒绝 h2c 升级， 见台账 §5 T1.6 备注）。
 */
@Component
public class AiRespondClient {

  /** 解析后的单个 SSE 事件。 */
  public record TurnEvent(String name, JsonNode data) {}

  /** 流句柄：调用方负责 close。 */
  public interface TurnStream extends AutoCloseable {
    /** 下一个事件；流结束返回 null。 */
    TurnEvent next() throws IOException;

    @Override
    void close();
  }

  private final HttpClient http;
  private final ObjectMapper objectMapper;
  private final String baseUrl;
  private final String internalToken;
  private final Duration connectTimeout;
  private final Duration turnTimeout;

  public AiRespondClient(
      ObjectMapper objectMapper,
      @Value("${wmcs.ai.base-url:http://localhost:8000}") String baseUrl,
      @Value("${wmcs.ai.internal-token:dev-internal-token}") String internalToken,
      @Value("${wmcs.ai.connect-timeout:3s}") Duration connectTimeout,
      @Value("${wmcs.ai.turn-timeout:60s}") Duration turnTimeout) {
    this.objectMapper = objectMapper;
    this.baseUrl = baseUrl;
    this.internalToken = internalToken;
    this.connectTimeout = connectTimeout;
    this.turnTimeout = turnTimeout;
    this.http =
        HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(connectTimeout)
            .build();
  }

  public TurnStream openTurn(JsonNode payload) throws IOException, InterruptedException {
    HttpRequest request =
        HttpRequest.newBuilder(URI.create(baseUrl + "/internal/ai/respond"))
            .timeout(turnTimeout)
            .header("Content-Type", "application/json")
            .header("Accept", "text/event-stream")
            .header("X-Internal-Token", internalToken)
            .POST(HttpRequest.BodyPublishers.ofString(payload.toString(), StandardCharsets.UTF_8))
            .build();
    HttpResponse<InputStream> response =
        http.send(request, HttpResponse.BodyHandlers.ofInputStream());
    if (response.statusCode() / 100 != 2) {
      response.body().close();
      throw new IOException("ai respond http status " + response.statusCode());
    }
    return new BufferedReaderStream(
        new BufferedReader(new InputStreamReader(response.body(), StandardCharsets.UTF_8)));
  }

  private final class BufferedReaderStream implements TurnStream {
    private final BufferedReader reader;
    private boolean closed;

    BufferedReaderStream(BufferedReader reader) {
      this.reader = reader;
    }

    @Override
    public TurnEvent next() throws IOException {
      String name = null;
      StringBuilder data = new StringBuilder();
      String line;
      while ((line = reader.readLine()) != null) {
        if (line.startsWith("event:")) {
          name = line.substring("event:".length()).trim();
        } else if (line.startsWith("data:")) {
          if (data.length() > 0) {
            data.append('\n');
          }
          data.append(line.substring("data:".length()).trim());
        } else if (line.isEmpty()) {
          if (name != null) {
            JsonNode node;
            try {
              node =
                  data.isEmpty()
                      ? objectMapper.createObjectNode()
                      : objectMapper.readTree(data.toString());
            } catch (IOException e) {
              node = objectMapper.createObjectNode();
            }
            return new TurnEvent(name, node);
          }
          // 无 event 名的空块：继续读
        }
      }
      return null;
    }

    @Override
    public void close() {
      if (closed) {
        return;
      }
      closed = true;
      try {
        reader.close();
      } catch (IOException ignored) {
        // 流已断开
      }
    }
  }
}
