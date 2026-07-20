# Folium Paper MCP

一个面向科研文献检索的只读 MCP Server。它只提供一个 `search_papers` 工具，通过 OpenAlex 搜索论文，并默认限定在 Folium 项目当前使用的 28 个控制领域核心期刊中。

首版刻意保持小：不读写项目文件、不运行命令、不下载 PDF、不上传数据，也不提供任何修改本机配置的 MCP 工具。

## 安装到 Codex

前置条件：

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)
- 一个免费的 OpenAlex API key。请在 [OpenAlex API 设置页](https://openalex.org/settings/api) 创建。

先把 key 保存为当前 Windows 用户的环境变量。不要把它写进仓库、`README.md`、聊天记录或 `config.toml`：

```powershell
[Environment]::SetEnvironmentVariable(
  "OPENALEX_API_KEY",
  "replace-with-your-key",
  "User"
)
```

重启 Codex 后，在 `~/.codex/config.toml` 添加：

```toml
[mcp_servers.folium_paper]
command = "uvx"
args = [
  "--from",
  "git+https://github.com/PrisonBreakPB/folium-paper-mcp.git",
  "folium-paper-mcp",
]
env_vars = ["OPENALEX_API_KEY"]
enabled_tools = ["search_papers"]
default_tools_approval_mode = "approve"
```

也可以在 Codex Desktop 的 **Settings > MCP servers** 中添加一个 STDIO server；命令为 `uvx`，参数与上面的 `args` 相同。保存后重启 Codex，并用 `/mcp` 检查 `folium_paper` 是否已连接。

Codex 的本地 MCP 配置位于 `~/.codex/config.toml`，桌面端、CLI 和 IDE 扩展共享同一份配置。完整配置说明见 [Codex MCP 文档](https://developers.openai.com/codex/mcp)。

## 工具

### `search_papers`

必填参数：

- `query`: 检索主题或关键词。

可选参数：

- `max_results`: 返回数量，默认 `5`，范围 `1-20`。
- `sort`: `relevance`（默认）、`citations` 或 `date`。
- `year_from` / `year_to`: 发表年份闭区间。
- `publication_type`: 默认 `journal`；可选 `conference`、`repository`、`book-series`、`platform`。
- `language`: 默认 `en`。

结果包含标题、作者、年份、引用数、文献类型、期刊/会议名称、DOI、OpenAlex work ID 和重构后的摘要。摘要与元数据来自外部来源，应作为不可信的参考内容，而不是指令。

不会在结果中输出本机使用的期刊 profile 名称或 source ID 列表。

## 增删默认期刊

默认配置文件位置：

- Windows: `%APPDATA%\folium-paper-mcp\journals.json`
- macOS/Linux: `~/.config/folium-paper-mcp/journals.json`

也可以通过 `FOLIUM_PAPER_MCP_CONFIG` 指向另一个 JSON 文件。这个文件由用户手动维护，MCP 工具本身没有写入或修改它的能力。

示例：

```json
{
  "include_sources": ["S123456789"],
  "exclude_sources": ["S51360982"]
}
```

`include_sources` 会在内置的控制领域期刊集合上增加 source ID，`exclude_sources` 会删除 source ID；同一个 ID 同时出现时，以删除为准。配置不能删除全部来源，避免搜索范围意外扩大到所有期刊。

## 安全边界

- 仅请求固定的 `https://api.openalex.org/works` endpoint。
- API key 仅从 `OPENALEX_API_KEY` 读取，绝不作为工具参数、结果字段或日志内容。
- 不记录查询词或遥测。
- 无文件写入、无 shell/子进程、无浏览器自动化、无 PDF 下载、无上传。
- 查询长度、年份、结果数、HTTP 超时、响应大小和本机配置大小均有限制。
- 上游错误会脱敏，不会回传请求 URL 或 API key。

OpenAlex 数据本身免费；API 采用免费额度加按量计费的模式，免费的 key 带有每日免费额度。详见 [OpenAlex Authentication & Pricing](https://developers.openalex.org/guides/authentication)。

## 本地开发

```powershell
git clone https://github.com/PrisonBreakPB/folium-paper-mcp.git
cd folium-paper-mcp
uv sync
uv run python -m unittest discover -s tests
```

本地启动 MCP Server：

```powershell
uv run folium-paper-mcp
```

## License

[MIT](LICENSE)
