RealtimeAgent
Bases: AgentBase, Generic[TContext]

A specialized agent instance that is meant to be used within a RealtimeSession to build voice agents. Due to the nature of this agent, some configuration options are not supported that are supported by regular Agent instances. For example: - model choice is not supported, as all RealtimeAgents will be handled by the same model within a RealtimeSession. - modelSettings is not supported, as all RealtimeAgents will be handled by the same model within a RealtimeSession. - outputType is not supported, as RealtimeAgents do not support structured outputs. - toolUseBehavior is not supported, as all RealtimeAgents will be handled by the same model within a RealtimeSession. - voice can be configured on an Agent level; however, it cannot be changed after the first agent within a RealtimeSession has spoken.

See AgentBase for base parameters that are shared with Agents.

Source code in src/agents/realtime/agent.py
instructions class-attribute instance-attribute

instructions: (
    str
    | Callable[
        [
            RunContextWrapper[TContext],
            RealtimeAgent[TContext],
        ],
        MaybeAwaitable[str],
    ]
    | None
) = None
The instructions for the agent. Will be used as the "system prompt" when this agent is invoked. Describes what the agent should do, and how it responds.

Can either be a string, or a function that dynamically generates instructions for the agent. If you provide a function, it will be called with the context and the agent instance. It must return a string.

prompt class-attribute instance-attribute

prompt: Prompt | None = None
A prompt object. Prompts allow you to dynamically configure the instructions, tools and other config for an agent outside of your code. Only usable with OpenAI models.

handoffs class-attribute instance-attribute

handoffs: list[
    RealtimeAgent[Any]
    | Handoff[TContext, RealtimeAgent[Any]]
] = field(default_factory=list)
Handoffs are sub-agents that the agent can delegate to. You can provide a list of handoffs, and the agent can choose to delegate to them if relevant. Allows for separation of concerns and modularity.

output_guardrails class-attribute instance-attribute

output_guardrails: list[OutputGuardrail[TContext]] = field(
    default_factory=list
)
A list of checks that run on the final output of the agent, after generating a response. Runs only if the agent produces a final output.

hooks class-attribute instance-attribute

hooks: RealtimeAgentHooks | None = None
A class that receives callbacks on various lifecycle events for this agent.

name instance-attribute

name: str
The name of the agent.

handoff_description class-attribute instance-attribute

handoff_description: str | None = None
A description of the agent. This is used when the agent is used as a handoff, so that an LLM knows what it does and when to invoke it.

tools class-attribute instance-attribute

tools: list[Tool] = field(default_factory=list)
A list of tools that the agent can use.

mcp_servers class-attribute instance-attribute

mcp_servers: list[MCPServer] = field(default_factory=list)
A list of Model Context Protocol servers that the agent can use. Every time the agent runs, it will include tools from these servers in the list of available tools.

NOTE: You are expected to manage the lifecycle of these servers. Specifically, you must call server.connect() before passing it to the agent, and server.cleanup() when the server is no longer needed.

mcp_config class-attribute instance-attribute

mcp_config: MCPConfig = field(
    default_factory=lambda: MCPConfig()
)
Configuration for MCP servers.

clone

clone(**kwargs: Any) -> RealtimeAgent[TContext]
Make a copy of the agent, with the given arguments changed. For example, you could do:


new_agent = agent.clone(instructions="New instructions")
Source code in src/agents/realtime/agent.py
get_system_prompt async

get_system_prompt(
    run_context: RunContextWrapper[TContext],
) -> str | None
Get the system prompt for the agent.

Source code in src/agents/realtime/agent.py
get_mcp_tools async

get_mcp_tools(
    run_context: RunContextWrapper[TContext],
) -> list[Tool]
Fetches the available tools from the MCP servers.

Source code in src/agents/agent.py
get_all_tools async

get_all_tools(
    run_context: RunContextWrapper[TContext],
) -> list[Tool]
All agent tools, including MCP tools and function tools.

Source code in src/agents/agent.py

async def get_all_tools(self, run_context: RunContextWrapper[TContext]) -> list[Tool]:
    """All agent tools, including MCP tools and function tools."""
    mcp_tools = await self.get_mcp_tools(run_context)

    async def _check_tool_enabled(tool: Tool) -> bool:
        if not isinstance(tool, FunctionTool):
            return True

        attr = tool.is_enabled
        if isinstance(attr, bool):
            return attr
        res = attr(run_context, self)
        if inspect.isawaitable(res):
            return bool(await res)
        return bool(res)

    results = await asyncio.gather(*(_check_tool_enabled(t) for t in self.tools))
    enabled: list[Tool] = [t for t, ok in zip(self.tools, results) if ok]
    return [*mcp_tools, *enabled]

RealtimeRunner
A RealtimeRunner is the equivalent of Runner for realtime agents. It automatically handles multiple turns by maintaining a persistent connection with the underlying model layer.

The session manages the local history copy, executes tools, runs guardrails and facilitates handoffs between agents.

Since this code runs on your server, it uses WebSockets by default. You can optionally create your own custom model layer by implementing the RealtimeModel interface.

Source code in src/agents/realtime/runner.py
__init__

__init__(
    starting_agent: RealtimeAgent,
    *,
    model: RealtimeModel | None = None,
    config: RealtimeRunConfig | None = None,
) -> None
Initialize the realtime runner.

Parameters:

Name	Type	Description	Default
starting_agent	RealtimeAgent	The agent to start the session with.	required
context		The context to use for the session.	required
model	RealtimeModel | None	The model to use. If not provided, will use a default OpenAI realtime model.	None
config	RealtimeRunConfig | None	Override parameters to use for the entire run.	None
Source code in src/agents/realtime/runner.py
run async

run(
    *,
    context: TContext | None = None,
    model_config: RealtimeModelConfig | None = None,
) -> RealtimeSession
Start and returns a realtime session.

Returns:

Name	Type	Description
RealtimeSession	RealtimeSession	A session object that allows bidirectional communication with the
RealtimeSession	realtime model.
Example

runner = RealtimeRunner(agent)
async with await runner.run() as session:
    await session.send_message("Hello")
    async for event in session:
        print(event)
Source code in src/agents/realtime/runner.py

async def run(
    self, *, context: TContext | None = None, model_config: RealtimeModelConfig | None = None
) -> RealtimeSession:
    """Start and returns a realtime session.

    Returns:
        RealtimeSession: A session object that allows bidirectional communication with the
        realtime model.

    Example:
        ```python
        runner = RealtimeRunner(agent)
        async with await runner.run() as session:
            await session.send_message("Hello")
            async for event in session:
                print(event)
        ```
    """
    # Create and return the connection
    session = RealtimeSession(
        model=self._model,
        agent=self._starting_agent,
        context=context,
        model_config=model_config,
        run_config=self._config,
    )

    return session

RealtimeSession
Bases: RealtimeModelListener

A connection to a realtime model. It streams events from the model to you, and allows you to send messages and audio to the model.

Example

runner = RealtimeRunner(agent)
async with await runner.run() as session:
    # Send messages
    await session.send_message("Hello")
    await session.send_audio(audio_bytes)

    # Stream events
    async for event in session:
        if event.type == "audio":
            # Handle audio event
            pass
Source code in src/agents/realtime/session.py
model property

model: RealtimeModel
Access the underlying model for adding listeners or other direct interaction.

__init__

__init__(
    model: RealtimeModel,
    agent: RealtimeAgent,
    context: TContext | None,
    model_config: RealtimeModelConfig | None = None,
    run_config: RealtimeRunConfig | None = None,
) -> None
Initialize the session.

Parameters:

Name	Type	Description	Default
model	RealtimeModel	The model to use.	required
agent	RealtimeAgent	The current agent.	required
context	TContext | None	The context object.	required
model_config	RealtimeModelConfig | None	Model configuration.	None
run_config	RealtimeRunConfig | None	Runtime configuration including guardrails.	None
Source code in src/agents/realtime/session.py
__aenter__ async

__aenter__() -> RealtimeSession
Start the session by connecting to the model. After this, you will be able to stream events from the model and send messages and audio to the model.

Source code in src/agents/realtime/session.py
enter async

enter() -> RealtimeSession
Enter the async context manager. We strongly recommend using the async context manager pattern instead of this method. If you use this, you need to manually call close() when you are done.

Source code in src/agents/realtime/session.py
__aexit__ async

__aexit__(
    _exc_type: Any, _exc_val: Any, _exc_tb: Any
) -> None
End the session.

Source code in src/agents/realtime/session.py
__aiter__ async

__aiter__() -> AsyncIterator[RealtimeSessionEvent]
Iterate over events from the session.

Source code in src/agents/realtime/session.py
close async

close() -> None
Close the session.

Source code in src/agents/realtime/session.py
send_message async

send_message(message: RealtimeUserInput) -> None
Send a message to the model.

Source code in src/agents/realtime/session.py
send_audio async

send_audio(audio: bytes, *, commit: bool = False) -> None
Send a raw audio chunk to the model.

Source code in src/agents/realtime/session.py
interrupt async

interrupt() -> None
Interrupt the model.

Source code in src/agents/realtime/session.py
update_agent async

update_agent(agent: RealtimeAgent) -> None
Update the active agent for this session and apply its settings to the model.

Source code in src/agents/realtime/session.py

async def update_agent(self, agent: RealtimeAgent) -> None:
    """Update the active agent for this session and apply its settings to the model."""
    self._current_agent = agent

    updated_settings = await self._get_updated_model_settings_from_agent(
        starting_settings=None,
        agent=self._current_agent,
    )

    await self._model.send_event(
        RealtimeModelSendSessionUpdate(session_settings=updated_settings)
    )

Realtime Events
Session Events
An event emitted by the realtime session.

Event Types
Agent Events
A new agent has started.

Source code in src/agents/realtime/events.py
agent instance-attribute

agent: RealtimeAgent
The new agent.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

An agent has ended.

Source code in src/agents/realtime/events.py
agent instance-attribute

agent: RealtimeAgent
The agent that ended.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Audio Events
Triggered when the agent generates new audio to be played.

Source code in src/agents/realtime/events.py
audio instance-attribute

audio: RealtimeModelAudioEvent
The audio event from the model layer.

item_id instance-attribute

item_id: str
The ID of the item containing audio.

content_index instance-attribute

content_index: int
The index of the audio content in item.content

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Triggered when the agent stops generating audio.

Source code in src/agents/realtime/events.py
info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

item_id instance-attribute

item_id: str
The ID of the item containing audio.

content_index instance-attribute

content_index: int
The index of the audio content in item.content

Triggered when the agent is interrupted. Can be listened to by the user to stop audio playback or give visual indicators to the user.

Source code in src/agents/realtime/events.py
info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

item_id instance-attribute

item_id: str
The ID of the item containing audio.

content_index instance-attribute

content_index: int
The index of the audio content in item.content

Tool Events
An agent is starting a tool call.

Source code in src/agents/realtime/events.py
agent instance-attribute

agent: RealtimeAgent
The agent that updated.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

An agent has ended a tool call.

Source code in src/agents/realtime/events.py
agent instance-attribute

agent: RealtimeAgent
The agent that ended the tool call.

tool instance-attribute

tool: Tool
The tool that was called.

output instance-attribute

output: Any
The output of the tool call.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Handoff Events
An agent has handed off to another agent.

Source code in src/agents/realtime/events.py
from_agent instance-attribute

from_agent: RealtimeAgent
The agent that handed off.

to_agent instance-attribute

to_agent: RealtimeAgent
The agent that was handed off to.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Guardrail Events
A guardrail has been tripped and the agent has been interrupted.

Source code in src/agents/realtime/events.py
guardrail_results instance-attribute

guardrail_results: list[OutputGuardrailResult]
The results from all triggered guardrails.

message instance-attribute

message: str
The message that was being generated when the guardrail was triggered.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

History Events
A new item has been added to the history.

Source code in src/agents/realtime/events.py
item instance-attribute

item: RealtimeItem
The new item that was added to the history.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

The history has been updated. Contains the full history of the session.

Source code in src/agents/realtime/events.py
history instance-attribute

history: list[RealtimeItem]
The full history of the session.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Error Events
An error has occurred.

Source code in src/agents/realtime/events.py
error instance-attribute

error: Any
The error that occurred.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Raw Model Events
Forwards raw events from the model layer.

Source code in src/agents/realtime/events.py
data instance-attribute

data: RealtimeModelEvent
The raw data from the model layer.

info instance-attribute

info: RealtimeEventInfo
Common info for all events, such as the context.

Realtime Configuration
Run Configuration
Bases: TypedDict

Configuration for running a realtime agent session.

Source code in src/agents/realtime/config.py
model_settings instance-attribute

model_settings: NotRequired[RealtimeSessionModelSettings]
Settings for the realtime model session.

output_guardrails instance-attribute

output_guardrails: NotRequired[list[OutputGuardrail[Any]]]
List of output guardrails to run on the agent's responses.

guardrails_settings instance-attribute

guardrails_settings: NotRequired[RealtimeGuardrailsSettings]
Settings for guardrail execution.

tracing_disabled instance-attribute

tracing_disabled: NotRequired[bool]
Whether tracing is disabled for this run.

Model Settings
Bases: TypedDict

Model settings for a realtime model session.

Source code in src/agents/realtime/config.py
model_name instance-attribute

model_name: NotRequired[RealtimeModelName]
The name of the realtime model to use.

instructions instance-attribute

instructions: NotRequired[str]
System instructions for the model.

prompt instance-attribute

prompt: NotRequired[Prompt]
The prompt to use for the model.

modalities instance-attribute

modalities: NotRequired[list[Literal['text', 'audio']]]
The modalities the model should support.

voice instance-attribute

voice: NotRequired[str]
The voice to use for audio output.

speed instance-attribute

speed: NotRequired[float]
The speed of the model's responses.

input_audio_format instance-attribute

input_audio_format: NotRequired[
    RealtimeAudioFormat | RealtimeAudioFormats
]
The format for input audio streams.

output_audio_format instance-attribute

output_audio_format: NotRequired[
    RealtimeAudioFormat | RealtimeAudioFormats
]
The format for output audio streams.

input_audio_transcription instance-attribute

input_audio_transcription: NotRequired[
    RealtimeInputAudioTranscriptionConfig
]
Configuration for transcribing input audio.

input_audio_noise_reduction instance-attribute

input_audio_noise_reduction: NotRequired[
    RealtimeInputAudioNoiseReductionConfig | None
]
Noise reduction configuration for input audio.

turn_detection instance-attribute

turn_detection: NotRequired[RealtimeTurnDetectionConfig]
Configuration for detecting conversation turns.

tool_choice instance-attribute

tool_choice: NotRequired[ToolChoice]
How the model should choose which tools to call.

tools instance-attribute

tools: NotRequired[list[Tool]]
List of tools available to the model.

handoffs instance-attribute

handoffs: NotRequired[list[Handoff]]
List of handoff configurations.

tracing instance-attribute

tracing: NotRequired[RealtimeModelTracingConfig | None]
Configuration for request tracing.

Audio Configuration
Bases: TypedDict

Configuration for audio transcription in realtime sessions.

Source code in src/agents/realtime/config.py
language instance-attribute

language: NotRequired[str]
The language code for transcription.

model instance-attribute

model: NotRequired[
    Literal[
        "gpt-4o-transcribe",
        "gpt-4o-mini-transcribe",
        "whisper-1",
    ]
    | str
]
The transcription model to use.

prompt instance-attribute

prompt: NotRequired[str]
An optional prompt to guide transcription.

Bases: TypedDict

Noise reduction configuration for input audio.

Source code in src/agents/realtime/config.py
type instance-attribute

type: NotRequired[Literal['near_field', 'far_field']]
Noise reduction mode to apply to input audio.

Bases: TypedDict

Turn detection config. Allows extra vendor keys if needed.

Source code in src/agents/realtime/config.py
type instance-attribute

type: NotRequired[Literal['semantic_vad', 'server_vad']]
The type of voice activity detection to use.

create_response instance-attribute

create_response: NotRequired[bool]
Whether to create a response when a turn is detected.

eagerness instance-attribute

eagerness: NotRequired[
    Literal["auto", "low", "medium", "high"]
]
How eagerly to detect turn boundaries.

interrupt_response instance-attribute

interrupt_response: NotRequired[bool]
Whether to allow interrupting the assistant's response.

prefix_padding_ms instance-attribute

prefix_padding_ms: NotRequired[int]
Padding time in milliseconds before turn detection.

silence_duration_ms instance-attribute

silence_duration_ms: NotRequired[int]
Duration of silence in milliseconds to trigger turn detection.

threshold instance-attribute

threshold: NotRequired[float]
The threshold for voice activity detection.

idle_timeout_ms instance-attribute

idle_timeout_ms: NotRequired[int]
Threshold for server-vad to trigger a response if the user is idle for this duration.

Guardrails Settings
Bases: TypedDict

Settings for output guardrails in realtime sessions.

Source code in src/agents/realtime/config.py
debounce_text_length instance-attribute

debounce_text_length: NotRequired[int]
The minimum number of characters to accumulate before running guardrails on transcript deltas. Defaults to 100. Guardrails run every time the accumulated text reaches 1x, 2x, 3x, etc. times this threshold.

Model Configuration
Bases: TypedDict

Options for connecting to a realtime model.

Source code in src/agents/realtime/model.py
api_key instance-attribute

api_key: NotRequired[
    str | Callable[[], MaybeAwaitable[str]]
]
The API key (or function that returns a key) to use when connecting. If unset, the model will try to use a sane default. For example, the OpenAI Realtime model will try to use the OPENAI_API_KEY environment variable.

url instance-attribute

url: NotRequired[str]
The URL to use when connecting. If unset, the model will use a sane default. For example, the OpenAI Realtime model will use the default OpenAI WebSocket URL.

headers instance-attribute

headers: NotRequired[dict[str, str]]
The headers to use when connecting. If unset, the model will use a sane default. Note that, when you set this, authorization header won't be set under the hood. e.g., {"api-key": "your api key here"} for Azure OpenAI Realtime WebSocket connections.

initial_model_settings instance-attribute

initial_model_settings: NotRequired[
    RealtimeSessionModelSettings
]
The initial model settings to use when connecting.

playback_tracker instance-attribute

playback_tracker: NotRequired[RealtimePlaybackTracker]
The playback tracker to use when tracking audio playback progress. If not set, the model will use a default implementation that assumes audio is played immediately, at realtime speed.

A playback tracker is useful for interruptions. The model generates audio much faster than realtime playback speed. So if there's an interruption, its useful for the model to know how much of the audio has been played by the user. In low-latency scenarios, it's fine to assume that audio is played back immediately at realtime speed. But in scenarios like phone calls or other remote interactions, you can set a playback tracker that lets the model know when audio is played to the user.

Tracing Configuration
Bases: TypedDict

Configuration for tracing in realtime model sessions.

Source code in src/agents/realtime/config.py
workflow_name instance-attribute

workflow_name: NotRequired[str]
The workflow name to use for tracing.

group_id instance-attribute

group_id: NotRequired[str]
A group identifier to use for tracing, to link multiple traces together.

metadata instance-attribute

metadata: NotRequired[dict[str, Any]]
Additional metadata to include with the trace.

User Input Types
User input that can be a string or structured message.

Bases: TypedDict

A text input from the user.

Source code in src/agents/realtime/config.py
type instance-attribute

type: Literal['input_text']
The type identifier for text input.

text instance-attribute

text: str
The text content from the user.

Bases: TypedDict

A message input from the user.

Source code in src/agents/realtime/config.py
type instance-attribute

type: Literal['message']
The type identifier for message inputs.

role instance-attribute

role: Literal['user']
The role identifier for user messages.

content instance-attribute

content: list[
    RealtimeUserInputText | RealtimeUserInputImage
]
List of content items (text and image) in the message.

Client Messages
Bases: TypedDict

A raw message to be sent to the model.

Source code in src/agents/realtime/config.py
type instance-attribute

type: str
The type of the message.

other_data instance-attribute

other_data: NotRequired[dict[str, Any]]
Merged into the message body.

Type Aliases
The name of a realtime model.

The audio format for realtime audio streams.

Model
RealtimePlaybackState
Bases: TypedDict

Source code in src/agents/realtime/model.py
current_item_id instance-attribute

current_item_id: str | None
The item ID of the current item being played.

current_item_content_index instance-attribute

current_item_content_index: int | None
The index of the current item content being played.

elapsed_ms instance-attribute

elapsed_ms: float | None
The number of milliseconds of audio that have been played.

RealtimePlaybackTracker
If you have custom playback logic or expect that audio is played with delays or at different speeds, create an instance of RealtimePlaybackTracker and pass it to the session. You are responsible for tracking the audio playback progress and calling on_play_bytes or on_play_ms when the user has played some audio.

Source code in src/agents/realtime/model.py
on_play_bytes

on_play_bytes(
    item_id: str, item_content_index: int, bytes: bytes
) -> None
Called by you when you have played some audio.

Parameters:

Name	Type	Description	Default
item_id	str	The item ID of the audio being played.	required
item_content_index	int	The index of the audio content in item.content	required
bytes	bytes	The audio bytes that have been fully played.	required
Source code in src/agents/realtime/model.py
on_play_ms

on_play_ms(
    item_id: str, item_content_index: int, ms: float
) -> None
Called by you when you have played some audio.

Parameters:

Name	Type	Description	Default
item_id	str	The item ID of the audio being played.	required
item_content_index	int	The index of the audio content in item.content	required
ms	float	The number of milliseconds of audio that have been played.	required
Source code in src/agents/realtime/model.py
on_interrupted

on_interrupted() -> None
Called by the model when the audio playback has been interrupted.

Source code in src/agents/realtime/model.py
set_audio_format

set_audio_format(format: RealtimeAudioFormat) -> None
Will be called by the model to set the audio format.

Parameters:

Name	Type	Description	Default
format	RealtimeAudioFormat	The audio format to use.	required
Source code in src/agents/realtime/model.py
get_state

get_state() -> RealtimePlaybackState
Will be called by the model to get the current playback state.

Source code in src/agents/realtime/model.py
RealtimeModelListener
Bases: ABC

A listener for realtime transport events.

Source code in src/agents/realtime/model.py
on_event abstractmethod async

on_event(event: RealtimeModelEvent) -> None
Called when an event is emitted by the realtime transport.

Source code in src/agents/realtime/model.py
RealtimeModelConfig
Bases: TypedDict

Options for connecting to a realtime model.

Source code in src/agents/realtime/model.py
api_key instance-attribute

api_key: NotRequired[
    str | Callable[[], MaybeAwaitable[str]]
]
The API key (or function that returns a key) to use when connecting. If unset, the model will try to use a sane default. For example, the OpenAI Realtime model will try to use the OPENAI_API_KEY environment variable.

url instance-attribute

url: NotRequired[str]
The URL to use when connecting. If unset, the model will use a sane default. For example, the OpenAI Realtime model will use the default OpenAI WebSocket URL.

headers instance-attribute

headers: NotRequired[dict[str, str]]
The headers to use when connecting. If unset, the model will use a sane default. Note that, when you set this, authorization header won't be set under the hood. e.g., {"api-key": "your api key here"} for Azure OpenAI Realtime WebSocket connections.

initial_model_settings instance-attribute

initial_model_settings: NotRequired[
    RealtimeSessionModelSettings
]
The initial model settings to use when connecting.

playback_tracker instance-attribute

playback_tracker: NotRequired[RealtimePlaybackTracker]
The playback tracker to use when tracking audio playback progress. If not set, the model will use a default implementation that assumes audio is played immediately, at realtime speed.

A playback tracker is useful for interruptions. The model generates audio much faster than realtime playback speed. So if there's an interruption, its useful for the model to know how much of the audio has been played by the user. In low-latency scenarios, it's fine to assume that audio is played back immediately at realtime speed. But in scenarios like phone calls or other remote interactions, you can set a playback tracker that lets the model know when audio is played to the user.

RealtimeModel
Bases: ABC

Interface for connecting to a realtime model and sending/receiving events.

Source code in src/agents/realtime/model.py
connect abstractmethod async

connect(options: RealtimeModelConfig) -> None
Establish a connection to the model and keep it alive.

Source code in src/agents/realtime/model.py
add_listener abstractmethod

add_listener(listener: RealtimeModelListener) -> None
Add a listener to the model.

Source code in src/agents/realtime/model.py
remove_listener abstractmethod

remove_listener(listener: RealtimeModelListener) -> None
Remove a listener from the model.

Source code in src/agents/realtime/model.py
send_event abstractmethod async

send_event(event: RealtimeModelSendEvent) -> None
Send an event to the model.

Source code in src/agents/realtime/model.py
close abstractmethod async

close() -> None
Close the session.

Source code in src/agents/realtime/model.py

@abc.abstractmethod
async def close(self) -> None:
    """Close the session."""
    pass