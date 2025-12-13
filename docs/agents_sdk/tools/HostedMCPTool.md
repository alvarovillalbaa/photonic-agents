HostedMCPTool dataclass
A tool that allows the LLM to use a remote MCP server. The LLM will automatically list and call tools, without requiring a round trip back to your code. If you want to run MCP servers locally via stdio, in a VPC or other non-publicly-accessible environment, or you just prefer to run tool calls locally, then you can instead use the servers in agents.mcp and pass Agent(mcp_servers=[...]) to the agent.

Source code in src/agents/tool.py

@dataclass
class HostedMCPTool:
    """A tool that allows the LLM to use a remote MCP server. The LLM will automatically list and
    call tools, without requiring a round trip back to your code.
    If you want to run MCP servers locally via stdio, in a VPC or other non-publicly-accessible
    environment, or you just prefer to run tool calls locally, then you can instead use the servers
    in `agents.mcp` and pass `Agent(mcp_servers=[...])` to the agent."""

    tool_config: Mcp
    """The MCP tool config, which includes the server URL and other settings."""

    on_approval_request: MCPToolApprovalFunction | None = None
    """An optional function that will be called if approval is requested for an MCP tool. If not
    provided, you will need to manually add approvals/rejections to the input and call
    `Runner.run(...)` again."""

    @property
    def name(self):
        return "hosted_mcp"
tool_config instance-attribute

tool_config: Mcp
The MCP tool config, which includes the server URL and other settings.

on_approval_request class-attribute instance-attribute

on_approval_request: MCPToolApprovalFunction | None = None
An optional function that will be called if approval is requested for an MCP tool. If not provided, you will need to manually add approvals/rejections to the input and call Runner.run(...) again.

MCPToolApprovalRequest dataclass
A request to approve a tool call.

Source code in src/agents/tool.py
ctx_wrapper instance-attribute

ctx_wrapper: RunContextWrapper[Any]
The run context.

data instance-attribute

data: McpApprovalRequest
The data from the MCP tool approval request.

MCPToolApprovalFunctionResult
Bases: TypedDict

The result of an MCP tool approval function.

Source code in src/agents/tool.py
approve instance-attribute

approve: bool
Whether to approve the tool call.

reason instance-attribute

reason: NotRequired[str]
An optional reason, if rejected.