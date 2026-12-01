"""Offline-only local HTTP server (127.0.0.1) for `pixelai studio`."""

from __future__ import annotations

import json
import mimetypes
import webbrowser
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from pixelai.studio.api import (
    StudioState,
    export_studio_payload,
    generate_ramp_payload,
    get_palettes_payload,
    pick_voxel_at_pixel,
    render_studio_payload,
)
from pixelai.studio.suite_api import SuiteState
from pixelai.studio.documents import preview, export_document
from pixelai.studio.workbench import edit_workbench
from pixelai.schema import OP_SPECS, POST_OP_SPECS

STATIC_DIR = Path(__file__).parent / "static"


def make_handler(state: StudioState, suite: SuiteState | None = None) -> type[BaseHTTPRequestHandler]:
    suite_state = suite or SuiteState()
    suite_lock = threading.RLock()
    class StudioHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # keep CLI output clean

        def _send_json(self, data: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/api/document/operations":
                operations = dict(OP_SPECS)
                for name, metadata in POST_OP_SPECS.items():
                    operations["post/" + name] = {**metadata, "summary": "Post-processing: " + name,
                        "example": {"op": name, **{key: ("#211b29" if key == "color" else 1) for key in metadata["required"]}}}
                self._send_json({"operations": operations})
                return
            if path == "/api/diagnostics":
                from pixelai.doctor_cli import run_doctor
                from pixelai.cli import build_parser
                import argparse
                parser = build_parser()
                commands = {}
                for action in parser._actions:
                    if isinstance(action, argparse._SubParsersAction):
                        commands = {name: command.format_help() for name, command in action.choices.items()}
                self._send_json({"doctor": run_doctor(), "commands": commands})
                return
            if path == "/api/project":
                self._send_json({
                    "file_path": str(state.file_path) if state.file_path else None,
                    "spec": state.spec,
                })
                return
            if path == "/api/palettes":
                self._send_json(get_palettes_payload())
                return
            if path == "/api/suite/library":
                self._send_json(suite_state.get_library_payload())
                return
            if path == "/api/suite/state":
                self._send_json(suite_state.get_state_payload())
                return

            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            file_path = (STATIC_DIR / rel).resolve()
            if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return
            ctype, _ = mimetypes.guess_type(str(file_path))
            raw = file_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            with suite_lock:
                self._post_locked()

        def _post_locked(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
                if path == "/api/suite/workbench":
                    self._send_json(edit_workbench(suite_state, body))
                    return
                if path == "/api/suite/undo":
                    self._send_json(suite_state.undo(bool(body.get("redo"))))
                    return
                if path == "/api/suite/project":
                    if "project" in body:
                        suite_state.checkpoint()
                        self._send_json(suite_state.restore(body["project"]))
                    else:
                        self._send_json(suite_state.snapshot())
                    return
                if path in {"/api/suite/load-body", "/api/suite/equip-item", "/api/suite/load-anim", "/api/suite/edit-voxel", "/api/suite/keyframe"}:
                    suite_state.checkpoint()
                if path == "/api/document/preview":
                    self._send_json(preview(body))
                    return
                if path == "/api/document/export":
                    self._send_json(export_document(body))
                    return
                if path == "/api/suite/load-body":
                    self._send_json(suite_state.load_body(str(body["name"])))
                    return
                if path == "/api/suite/equip-item":
                    self._send_json(
                        suite_state.equip_item(
                            body.get("name"),
                            socket=body.get("socket"),
                            remove=bool(body.get("remove", False)),
                        )
                    )
                    return
                if path == "/api/suite/load-anim":
                    self._send_json(suite_state.load_animation(str(body["name"])))
                    return
                if path == "/api/suite/render-frame":
                    self._send_json(suite_state.render_frame(body))
                    return
                if path == "/api/suite/edit-voxel":
                    self._send_json(suite_state.edit_voxel(body))
                    return
                if path == "/api/suite/keyframe":
                    self._send_json(suite_state.update_keyframe(body))
                    return
                if path == "/api/suite/save-asset":
                    self._send_json(suite_state.save_asset(body))
                    return
                if path == "/api/suite/export":
                    self._send_json(suite_state.export_asset(body))
                    return
                if path == "/api/render":
                    self._send_json(render_studio_payload(body))
                    return
                if path == "/api/pick":
                    self._send_json(pick_voxel_at_pixel(body))
                    return
                if path == "/api/export":
                    self._send_json(export_studio_payload(body))
                    return
                if path == "/api/ramp":
                    self._send_json(generate_ramp_payload(body))
                    return
                if path == "/api/save":
                    if "spec" in body:
                        state.spec = body["spec"]
                    saved = state.save(body.get("path"))
                    self._send_json({"saved": str(saved)})
                    return
                self.send_error(HTTPStatus.NOT_FOUND, "Unknown API endpoint")
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    return StudioHandler


def run_studio_server(
    file_path: str | Path | None = None,
    *,
    port: int = 5190,
    open_browser: bool = True,
) -> None:
    """Start the offline local Studio server bound strictly to 127.0.0.1."""
    state = StudioState.load(file_path)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    url = f"http://127.0.0.1:{port}"
    print(f"PixelAI Studio (offline) running at {url} — Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
