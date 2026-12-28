"""Read-only CLI discovery for agents, derived from the live argument parser."""
import argparse
from contextlib import redirect_stdout
from contextvars import ContextVar
import io
import json
import re
import sys

from pixelai import __version__
from pixelai.finished import with_files


_JSON_PARSE_ERRORS = ContextVar("pixelai_json_parse_errors", default=False)


def json_error(*, error_code: str, command: str, message: str, exit_code: int,
               error_type: str | None = None) -> dict[str, object]:
    """Build the stable machine-readable error envelope used by the CLI."""
    payload: dict[str, object] = {
        "ok": False,
        "schema_version": 1,
        "error_code": error_code,
        "command": command,
        "message": message,
        # Keep the historical key while agents migrate to ``message``.
        "error": message,
        "exit_code": exit_code,
    }
    if error_type is not None:
        payload["error_type"] = error_type
    return payload


class AgentArgumentParser(argparse.ArgumentParser):
    """Preserve argparse's exit status while allowing explicit JSON diagnostics."""

    def error(self, message):
        if not _JSON_PARSE_ERRORS.get():
            return super().error(message)
        print(json.dumps(json_error(
            error_code="invalid_arguments",
            command=self.prog,
            message=message,
            exit_code=2,
            error_type="ArgumentError",
        ), ensure_ascii=True), file=sys.stderr)
        self.exit(2)

    def _get_option_tuples(self, option_string):
        """``--out`` means the output, also in a command that has an ``--outline`` or an ``--output-colors``."""
        found = super()._get_option_tuples(option_string)
        output = [one for one in found if one[0].dest in ("output", "out_dir")]
        return output if output and option_string.partition("=")[0] == "--out" else found


def parse_args(parser, argv=None):
    argv = with_files(list(sys.argv[1:] if argv is None else argv))
    # A literal filename after the end-of-options marker isn't a JSON opt-in.
    options = argv[:argv.index("--")] if "--" in argv else argv
    token = _JSON_PARSE_ERRORS.set("--json" in options)
    try:
        return parser.parse_args(argv)
    finally:
        _JSON_PARSE_ERRORS.reset(token)


# argparse has no public introspection interface. Keep the use of its private
# action metadata in this adapter; never call an action or command handler.
def _children(parser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            summaries = {item.dest: item.help for item in action._get_subactions()}
            canonical = {}
            for name, child in action.choices.items():
                canonical.setdefault(id(child), name)
                primary = canonical[id(child)]
                yield name, child, primary, summaries.get(primary) or child.description or ""


def _visible(action):
    return action.help != argparse.SUPPRESS and not isinstance(action, argparse._SubParsersAction)


def _serializable(value):
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError):
        return None
    return value


def _argument(action):
    class_name = type(action).__name__.strip("_").removesuffix("Action")
    kind = re.sub(r"(?<!^)(?=[A-Z])", "_", class_name).lower()
    flags = list(action.option_strings)
    converter = action.type
    return {
        "name": action.dest if action.dest != argparse.SUPPRESS else flags[-1],
        "kind": "option" if flags else "positional",
        "flags": flags,
        "required": bool(action.required),
        "arity": 1 if action.nargs is None else action.nargs,
        "action": kind,
        "repeatable": kind in {"append", "appendconst", "count", "extend"},
        "value_type": (getattr(converter, "__name__", None) or "custom") if converter else (
            "string" if action.nargs != 0 else None
        ),
        "choices": list(action.choices) if action.choices is not None else None,
        "default": _serializable(action.default) if action.default != argparse.SUPPRESS else None,
        "metavar": action.metavar,
        "help": action.help or "",
    }


def _describe(parser, path, summary, *, recursive):
    arguments = [_argument(action) for action in parser._actions if _visible(action)]
    mutex = []
    for group in parser._mutually_exclusive_groups:
        members = [a.dest for a in group._group_actions if _visible(a)]
        if len(members) > 1:
            mutex.append({"arguments": members, "required": bool(group.required)})
    commands = []
    for name, child, primary, brief in _children(parser):
        entry = {"name": name, "summary": brief}
        if name != primary:
            entry["alias_for"] = primary
        elif recursive:
            entry["command"] = _describe(child, [*path, name], brief, recursive=True)
        commands.append(entry)
    return {
        "path": path,
        "summary": summary or parser.description or "",
        "usage": " ".join(parser.format_usage().split()),
        "runnable": callable(parser.get_default("func")),
        "supports_json_flag": any("--json" in arg["flags"] for arg in arguments),
        "arguments": arguments,
        "mutually_exclusive": mutex,
        "commands": commands,
    }


def catalog(parser, path, *, recursive=False):
    node = parser
    summary = None
    traversed = []
    for token in path:
        children = {key: (child, brief) for key, child, _, brief in _children(node)}
        if token not in children:
            available = ", ".join(children) or "none"
            location = " ".join(["pixelai", *traversed])
            raise ValueError(f"Unknown subcommand {token!r} after {location}; available: {available}")
        node, summary = children[token]
        traversed.append(token)
    return {
        "ok": True,
        "schema_version": 1,
        "program": "pixelai",
        "version": __version__,
        "contract": {
            "success_stdout": "json when the command's --json flag is supplied",
            "error_stderr": "json when --json is supplied, human-readable otherwise",
            "exit_codes": {
                "success": 0,
                "execution_error": 1,
                "invalid_arguments": 2,
            },
        },
        "command": _describe(node, traversed, summary, recursive=recursive),
    }


def register(sub, root):
    command = sub.add_parser("commands", help="Discover the installed CLI as versioned JSON without executing commands.")
    command.add_argument("path", nargs="*", help="Exact command path, e.g. workflow preview. Omit to list top-level commands.")
    command.add_argument("--recursive", action="store_true", help="Expand descendants instead of listing summaries only.")
    command.add_argument("--json", action="store_true", help="Use JSON for errors; successful catalogs are always JSON.")

    def emit(args):
        print(json.dumps(catalog(root, args.path, recursive=args.recursive), ensure_ascii=True, allow_nan=False))
        return 0

    command.set_defaults(func=emit)


def add_universal_json(parser):
    """Give every runnable command ``--json`` so agents never have to guess which have it."""
    for _, child, _, _ in _children(parser):
        add_universal_json(child)
    if parser.get_default("func") and "--json" not in parser._option_string_actions:
        parser.add_argument("--json", action="store_true",
                            help="Print a JSON result on stdout and JSON errors on stderr.")
        parser.set_defaults(wrap_json=True)


def run_command(args):
    """Run a handler; wrap plain-text output when ``--json`` was added generically."""
    if not (getattr(args, "wrap_json", False) and args.json):
        return args.func(args)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = args.func(args)
    text = buffer.getvalue()
    try:
        json.loads(text)
    except ValueError:
        text = json.dumps({"ok": code == 0, "schema_version": 1, "command": args.command,
                           "exit_code": code, "output": text}, ensure_ascii=True) + "\n"
    sys.stdout.write(text)
    return code
