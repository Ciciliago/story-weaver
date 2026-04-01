from __future__ import annotations

import os
import socket
import traceback

import gradio as gr

from storyweaver_system.adapters import BACKEND_REGISTRY, BackendSnapshot, create_backend


def _format_options(snapshot: BackendSnapshot) -> str:
    if not snapshot.options:
        return "No actions available."
    labels = ["A", "B", "C", "D", "E"]
    return "\n".join(
        f"{labels[idx] if idx < len(labels) else idx + 1}. {option}"
        for idx, option in enumerate(snapshot.options)
    )


def _render(snapshot: BackendSnapshot, backend):
    role_choices = backend.get_role_choices() if backend else []
    role_visible = bool(role_choices) or (backend.role_required() if backend else False)
    option_updates = []
    button_labels = ["A", "B", "C"]
    for idx in range(3):
        if idx < len(snapshot.options):
            option_updates.append(
                gr.Button(
                    value=f"{button_labels[idx]}. {snapshot.options[idx]}",
                    interactive=True,
                    visible=True,
                )
            )
        else:
            option_updates.append(
                gr.Button(
                    value=f"{button_labels[idx]}. Unavailable",
                    interactive=False,
                    visible=False,
                )
            )

    return (
        backend,
        snapshot.title,
        snapshot.story,
        _format_options(snapshot),
        snapshot.summary,
        snapshot.metrics,
        snapshot.status,
        gr.update(choices=role_choices, value=role_choices[0] if role_choices else None, visible=role_visible),
        gr.update(visible=role_visible),
        *option_updates,
    )


def initialize_backend(backend_id: str):
    try:
        backend = create_backend(backend_id)
        snapshot = backend.start()
        return _render(snapshot, backend)
    except Exception as exc:
        error_text = f"{type(exc).__name__}: {exc}\n\n{traceback.format_exc(limit=3)}"
        return (
            None,
            "Initialization Failed",
            "",
            "No actions available.",
            "",
            "",
            error_text,
            gr.update(choices=[], value=None, visible=False),
            gr.update(visible=False),
            gr.update(interactive=False, visible=False),
            gr.update(interactive=False, visible=False),
            gr.update(interactive=False, visible=False),
        )


def start_with_role(backend, role_name: str):
    if backend is None:
        return _render(
            BackendSnapshot(
                title="No Backend",
                story="",
                options=[],
                summary="",
                metrics="",
                role_choices=[],
                role_required=False,
                status="Initialize a backend first.",
            ),
            None,
        )
    snapshot = backend.start(role=role_name)
    return _render(snapshot, backend)


def submit_text_action(backend, text: str):
    if backend is None:
        return _render(
            BackendSnapshot(
                title="No Backend",
                story="",
                options=[],
                summary="",
                metrics="",
                role_choices=[],
                role_required=False,
                status="Initialize a backend first.",
            ),
            None,
        )
    try:
        snapshot = backend.submit_text(text)
        return _render(snapshot, backend)
    except Exception as exc:
        snapshot = BackendSnapshot(
            title=getattr(backend, "display_name", "Backend Error"),
            story="",
            options=[],
            summary="",
            metrics="",
            role_choices=[],
            role_required=False,
            status=f"Action failed: {exc}",
        )
        return _render(snapshot, backend)


def choose_option(backend, option_index: int):
    if backend is None:
        return _render(
            BackendSnapshot(
                title="No Backend",
                story="",
                options=[],
                summary="",
                metrics="",
                role_choices=[],
                role_required=False,
                status="Initialize a backend first.",
            ),
            None,
        )
    try:
        snapshot = backend.choose_option(option_index)
        return _render(snapshot, backend)
    except Exception as exc:
        snapshot = BackendSnapshot(
            title=getattr(backend, "display_name", "Backend Error"),
            story="",
            options=[],
            summary="",
            metrics="",
            role_choices=[],
            role_required=False,
            status=f"Option failed: {exc}",
        )
        return _render(snapshot, backend)


def restart_backend(backend):
    if backend is None:
        return initialize_backend("offline_demo")
    snapshot = backend.restart()
    return _render(snapshot, backend)


backend_choices = [
    (cls.display_name, backend_id)
    for backend_id, cls in BACKEND_REGISTRY.items()
]

with gr.Blocks(title="StoryWeaver Unified System") as demo:
    gr.Markdown(
        """
        # StoryWeaver Unified System
        A unified system-development layer for the COMP5423 group project.

        This app keeps the two algorithm repositories intact and adds one shared interface for:
        - backend switching
        - session control
        - action submission
        - live demo fallback
        """
    )

    backend_state = gr.State(value=None)

    with gr.Row():
        backend_selector = gr.Dropdown(
            label="Algorithm Backend",
            choices=backend_choices,
            value="offline_demo",
        )
        init_button = gr.Button("Initialize Backend", variant="primary")
        restart_button = gr.Button("Restart Session")

    session_title = gr.Textbox(label="Current Backend", interactive=False, value="Not initialized")
    status_box = gr.Textbox(label="System Status", interactive=False)

    with gr.Row():
        role_selector = gr.Dropdown(label="Character Role", choices=[], visible=False)
        role_button = gr.Button("Start With Role", visible=False)

    with gr.Row():
        story_box = gr.Textbox(label="Story Output", lines=20, interactive=False)
        with gr.Column():
            options_box = gr.Textbox(label="Available Actions", lines=8, interactive=False)
            summary_box = gr.Textbox(label="State Summary", lines=14, interactive=False)
            metrics_box = gr.Textbox(label="Metrics", lines=10, interactive=False)

    player_input = gr.Textbox(
        label="Free-Text Player Action",
        placeholder="Type what the player wants to do, then click Submit Action.",
    )
    submit_button = gr.Button("Submit Action", variant="primary")

    with gr.Row():
        option_a = gr.Button("Option 1", visible=False)
        option_b = gr.Button("Option 2", visible=False)
        option_c = gr.Button("Option 3", visible=False)

    render_outputs = [
        backend_state,
        session_title,
        story_box,
        options_box,
        summary_box,
        metrics_box,
        status_box,
        role_selector,
        role_button,
        option_a,
        option_b,
        option_c,
    ]

    init_button.click(initialize_backend, inputs=[backend_selector], outputs=render_outputs)
    role_button.click(start_with_role, inputs=[backend_state, role_selector], outputs=render_outputs)
    submit_button.click(submit_text_action, inputs=[backend_state, player_input], outputs=render_outputs)
    restart_button.click(restart_backend, inputs=[backend_state], outputs=render_outputs)
    option_a.click(lambda backend: choose_option(backend, 0), inputs=[backend_state], outputs=render_outputs)
    option_b.click(lambda backend: choose_option(backend, 1), inputs=[backend_state], outputs=render_outputs)
    option_c.click(lambda backend: choose_option(backend, 2), inputs=[backend_state], outputs=render_outputs)


def _pick_port() -> int:
    explicit = os.getenv("STORYWEAVER_PORT")
    if explicit:
        return int(explicit)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


if __name__ == "__main__":
    port = _pick_port()
    os.environ["GRADIO_SERVER_PORT"] = str(port)
    demo.launch(server_port=port, share=False)
