"""``jarvis channel`` -- channel management commands."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import time

import click
from rich.console import Console
from rich.table import Table

_CHANNEL_TYPE_HELP = (
    "Channel type (sendblue, telegram, discord, slack, webhook, email, "
    "whatsapp, whatsapp_baileys, signal, google_chat, irc, webchat, teams, "
    "matrix, mattermost, feishu, bluebubbles)."
)


def _get_channel(
    channel_type: str | None,
    config: Any,
) -> Any:
    """Resolve a channel backend by type.

    Resolution order: ``--channel-type`` flag >
    ``config.channel.default_channel`` > error.
    """
    import openjarvis.channels  # noqa: F401 -- trigger registration
    from openjarvis.core.registry import ChannelRegistry

    key = channel_type or config.channel.default_channel
    if not key:
        raise click.ClickException(
            "No channel type specified. Use --channel-type or set "
            "default_channel in [channel] config."
        )

    kwargs: Dict[str, Any] = {}
    if key == "telegram":
        tc = config.channel.telegram
        if tc.bot_token:
            kwargs["bot_token"] = tc.bot_token
    elif key == "discord":
        dc = config.channel.discord
        if dc.bot_token:
            kwargs["bot_token"] = dc.bot_token
    elif key == "slack":
        sc = config.channel.slack
        if sc.bot_token:
            kwargs["bot_token"] = sc.bot_token
        if sc.app_token:
            kwargs["app_token"] = sc.app_token
    elif key == "webhook":
        wc = config.channel.webhook
        if wc.url:
            kwargs["url"] = wc.url
        if wc.secret:
            kwargs["secret"] = wc.secret
        if wc.method:
            kwargs["method"] = wc.method
    elif key == "email":
        ec = config.channel.email
        if ec.smtp_host:
            kwargs["smtp_host"] = ec.smtp_host
        kwargs["smtp_port"] = ec.smtp_port
        if ec.username:
            kwargs["username"] = ec.username
        if ec.password:
            kwargs["password"] = ec.password
        kwargs["use_tls"] = ec.use_tls
    elif key == "whatsapp":
        wac = config.channel.whatsapp
        if wac.access_token:
            kwargs["access_token"] = wac.access_token
        if wac.phone_number_id:
            kwargs["phone_number_id"] = wac.phone_number_id
    elif key == "signal":
        sgc = config.channel.signal
        if sgc.api_url:
            kwargs["api_url"] = sgc.api_url
        if sgc.phone_number:
            kwargs["phone_number"] = sgc.phone_number
    elif key == "google_chat":
        gcc = config.channel.google_chat
        if gcc.webhook_url:
            kwargs["webhook_url"] = gcc.webhook_url
    elif key == "irc":
        ic = config.channel.irc
        if ic.server:
            kwargs["server"] = ic.server
        kwargs["port"] = ic.port
        if ic.nick:
            kwargs["nick"] = ic.nick
        if ic.password:
            kwargs["password"] = ic.password
        kwargs["use_tls"] = ic.use_tls
    elif key == "webchat":
        pass  # no config needed
    elif key == "teams":
        tmc = config.channel.teams
        if tmc.app_id:
            kwargs["app_id"] = tmc.app_id
        if tmc.app_password:
            kwargs["app_password"] = tmc.app_password
        if tmc.service_url:
            kwargs["service_url"] = tmc.service_url
    elif key == "matrix":
        mc = config.channel.matrix
        if mc.homeserver:
            kwargs["homeserver"] = mc.homeserver
        if mc.access_token:
            kwargs["access_token"] = mc.access_token
    elif key == "mattermost":
        mmc = config.channel.mattermost
        if mmc.url:
            kwargs["url"] = mmc.url
        if mmc.token:
            kwargs["token"] = mmc.token
    elif key == "feishu":
        fc = config.channel.feishu
        if fc.app_id:
            kwargs["app_id"] = fc.app_id
        if fc.app_secret:
            kwargs["app_secret"] = fc.app_secret
    elif key == "bluebubbles":
        bbc = config.channel.bluebubbles
        if bbc.url:
            kwargs["url"] = bbc.url
        if bbc.password:
            kwargs["password"] = bbc.password
    elif key == "whatsapp_baileys":
        wbc = config.channel.whatsapp_baileys
        if wbc.auth_dir:
            kwargs["auth_dir"] = wbc.auth_dir
        if wbc.assistant_name:
            kwargs["assistant_name"] = wbc.assistant_name
        kwargs["assistant_has_own_number"] = wbc.assistant_has_own_number
    elif key == "sendblue":
        import os

        kwargs["api_key_id"] = os.environ.get("SENDBLUE_API_KEY_ID", "")
        kwargs["api_secret_key"] = os.environ.get("SENDBLUE_API_SECRET_KEY", "")
        kwargs["from_number"] = os.environ.get("SENDBLUE_FROM_NUMBER", "")
        sbc = getattr(config.channel, "sendblue", None)
        if sbc:
            if getattr(sbc, "api_key_id", ""):
                kwargs["api_key_id"] = sbc.api_key_id
            if getattr(sbc, "api_secret_key", ""):
                kwargs["api_secret_key"] = sbc.api_secret_key
            if getattr(sbc, "from_number", ""):
                kwargs["from_number"] = sbc.from_number

    if not ChannelRegistry.contains(key):
        raise click.ClickException(f"Unknown channel type: {key}")

    return ChannelRegistry.create(key, **kwargs)


@click.group()
def channel() -> None:
    """Manage messaging channels."""


@channel.command("list")
@click.option(
    "--channel-type",
    default=None,
    help=_CHANNEL_TYPE_HELP,
)
def channel_list(
    channel_type: Optional[str],
) -> None:
    """List available channels."""
    console = Console()
    from openjarvis.core.config import load_config

    config = load_config()

    try:
        ch = _get_channel(channel_type, config)
    except click.ClickException as exc:
        console.print(f"[red]{exc.message}[/red]")
        return

    try:
        channels = ch.list_channels()
    except Exception as exc:
        console.print(f"[red]Failed to list channels: {exc}[/red]")
        return

    if not channels:
        console.print("[yellow]No channels available[/yellow]")
        return

    table = Table(title="Available Channels")
    table.add_column("Channel", style="cyan")
    for name in channels:
        table.add_row(name)
    console.print(table)


@channel.command("send")
@click.argument("target")
@click.argument("message")
@click.option(
    "--channel-type",
    default=None,
    help=_CHANNEL_TYPE_HELP,
)
def channel_send(
    target: str,
    message: str,
    channel_type: Optional[str],
) -> None:
    """Send a message to a channel."""
    console = Console()
    from openjarvis.core.config import load_config

    config = load_config()

    try:
        ch = _get_channel(channel_type, config)
    except click.ClickException as exc:
        console.print(f"[red]{exc.message}[/red]")
        return

    ok = ch.send(target, message)
    if ok:
        console.print(f"[green]Message sent to {target}[/green]")
    else:
        console.print(
            f"[red]Failed to send message to {target}[/red]",
        )


def _resolve_engine_model(config: Any) -> Any:
    """Resolve an ``(engine, model)`` pair from config for task extraction.

    Mirrors the resolution chain used by ``jarvis ask``.  Returns ``None`` when
    no engine is reachable or no model can be determined.
    """
    from openjarvis.engine import discover_engines, discover_models, get_engine
    from openjarvis.intelligence import register_builtin_models

    register_builtin_models()

    resolved = get_engine(config, config.intelligence.preferred_engine or None)
    if resolved is None:
        return None
    engine_name, engine = resolved

    all_models = discover_models(discover_engines(config))
    model_name = config.intelligence.default_model
    if not model_name:
        engine_models = all_models.get(engine_name, [])
        model_name = engine_models[0] if engine_models else ""
    if not model_name:
        model_name = config.intelligence.fallback_model
    if not model_name:
        return None
    return engine, model_name


@channel.command("connect")
@click.option(
    "--channel-type",
    default=None,
    help=_CHANNEL_TYPE_HELP,
)
@click.option(
    "--extract-tasks/--no-extract-tasks",
    default=False,
    help="Extract tasks/meetings from incoming messages with the LLM and save "
    "them to ~/.openjarvis/extracted_tasks.jsonl.",
)
@click.option(
    "--to-reminders/--no-to-reminders",
    default=False,
    help="Also create macOS Reminders for extracted items (implies "
    "--extract-tasks; no-op off macOS).",
)
@click.option(
    "--reminders-list",
    default="WhatsApp",
    help="Reminders.app list for --to-reminders (default: WhatsApp).",
)
@click.option(
    "--to-obsidian/--no-to-obsidian",
    default=False,
    help="Also append extracted tasks as checkboxes to an Obsidian note "
    "(implies --extract-tasks). Meetings are not written here.",
)
@click.option(
    "--obsidian-note",
    default="Bandeja de WhatsApp.md",
    help="Note (relative to the vault) for --to-obsidian.",
)
@click.option(
    "--vault",
    default="",
    help="Obsidian vault path for --to-obsidian (falls back to $VAULT, then "
    "the standard iCloud location).",
)
@click.option(
    "--to-calendar/--no-to-calendar",
    default=False,
    help="Also create macOS Calendar events for extracted meetings "
    "(implies --extract-tasks; no-op off macOS).",
)
@click.option(
    "--calendar",
    default="Calendario",
    help="Calendar.app calendar for --to-calendar (falls back to the first "
    "calendar if it doesn't exist).",
)
@click.option(
    "--model",
    default="",
    help="Model to use for task extraction (e.g. qwen3:8b for speed). "
    "Defaults to the configured default model.",
)
@click.option(
    "--allow",
    default="",
    envvar="JARVIS_WA_ALLOW",
    help="Comma-separated phone numbers (digits) allowed to talk to the "
    "channel. Messages from anyone else are ignored. Empty = everyone.",
)
@click.option(
    "--outbox",
    default="",
    envvar="JARVIS_WA_OUTBOX",
    help="Directory polled for *.txt files to send (then moved to sent/).",
)
@click.option(
    "--outbox-to",
    default="",
    envvar="JARVIS_WA_TO",
    help="Recipient (JID or phone digits) for --outbox messages.",
)
def channel_connect(
    channel_type: Optional[str],
    extract_tasks: bool,
    to_reminders: bool,
    reminders_list: str,
    to_obsidian: bool,
    obsidian_note: str,
    vault: str,
    to_calendar: bool,
    calendar: str,
    model: str,
    allow: str,
    outbox: str,
    outbox_to: str,
) -> None:
    """Connect a live channel and stream incoming messages.

    Spawns the channel backend (for ``whatsapp_baileys`` this pairs your
    personal WhatsApp account by QR code), prints the QR to scan, and then
    prints each incoming message until interrupted with Ctrl+C.

    With ``--extract-tasks`` each incoming message is run through the LLM to
    detect actionable tasks and meetings, which are saved for later review
    (see ``jarvis channel inbox``).  Route them where you want:
    ``--to-reminders`` (Reminders.app), ``--to-obsidian`` (tasks as checkboxes
    in an Obsidian note), ``--to-calendar`` (meetings as Calendar.app events).
    Tasks go to Reminders and/or Obsidian; meetings go to Calendar when
    ``--to-calendar`` is set, otherwise to Reminders.

    Example::

        jarvis channel connect --channel-type whatsapp_baileys \\
            --to-reminders --to-obsidian
    """
    import time

    console = Console()
    from openjarvis.core.config import load_config

    config = load_config()

    try:
        ch = _get_channel(channel_type, config)
    except click.ClickException as exc:
        console.print(f"[red]{exc.message}[/red]")
        return

    key = (
        channel_type
        or config.channel.default_channel
        or getattr(ch, "channel_id", "unknown")
    )

    if not (hasattr(ch, "connect") and hasattr(ch, "on_message")):
        console.print(f"[red]Channel '{key}' does not support live connections.[/red]")
        return

    # Surface first-run bridge setup (otherwise-silent npm install + build).
    if hasattr(ch, "set_progress_handler"):
        ch.set_progress_handler(lambda msg: console.print(f"[dim]{msg}[/dim]"))

    # Surface the pairing QR.  Bridge-based channels (e.g. whatsapp_baileys)
    # render a scannable ASCII QR to their subprocess stderr; forward it
    # verbatim so it stays scannable.
    if hasattr(ch, "set_stderr_handler"):
        ch.set_stderr_handler(lambda line: click.echo(line))
    if hasattr(ch, "on_qr"):
        ch.on_qr(
            lambda _data: console.print(
                "\n[bold cyan]Scan this QR in WhatsApp → Settings → "
                "Linked Devices → Link a Device:[/bold cyan]\n"
            )
        )

    # Build the task/meeting extractor when requested.
    extractor = None
    if extract_tasks or to_reminders or to_obsidian or to_calendar:
        resolved = _resolve_engine_model(config)
        if resolved is None:
            console.print(
                "[yellow]Task extraction requested but no inference engine/model "
                "is available — streaming messages only. Start Ollama or set a "
                "cloud API key.[/yellow]"
            )
        else:
            engine, resolved_model = resolved
            model_to_use = model or resolved_model
            from openjarvis.channels.task_sinks import combine_sinks

            sinks = []
            if to_reminders:
                from openjarvis.channels.task_sinks import AppleRemindersSink

                # Meetings go to Calendar when that's enabled, so keep Reminders
                # to tasks only in that case; otherwise it handles both kinds.
                rem_kinds = ("task",) if to_calendar else None
                rem = AppleRemindersSink(list_name=reminders_list, kinds=rem_kinds)
                sinks.append(rem)
                if not rem.available:
                    console.print(
                        "[yellow]--to-reminders is macOS-only; extracted items "
                        "will be saved but not pushed to Reminders.app.[/yellow]"
                    )
            if to_obsidian:
                from openjarvis.channels.task_sinks import ObsidianTasksSink

                obs = ObsidianTasksSink(vault or None, note=obsidian_note)
                sinks.append(obs)
                if not obs.available:
                    console.print(
                        "[yellow]--to-obsidian: vault not found (set --vault or "
                        "$VAULT); tasks will be saved but not written to a "
                        "note.[/yellow]"
                    )
            if to_calendar:
                from openjarvis.channels.task_sinks import AppleCalendarSink

                cal = AppleCalendarSink(calendar_name=calendar)
                sinks.append(cal)
                if not cal.available:
                    console.print(
                        "[yellow]--to-calendar is macOS-only; meetings will be "
                        "saved but not added to Calendar.app.[/yellow]"
                    )

            from openjarvis.channels.task_extraction import (
                MessageTaskExtractor,
                default_store_path,
            )

            extractor = MessageTaskExtractor(
                engine, model=model_to_use, sink=combine_sinks(*sinks)
            )
            console.print(
                f"[cyan]Task extraction on[/cyan] (model: {model_to_use}) → "
                f"{default_store_path()}"
            )

    allowed = {_digits(a) for a in allow.split(",") if _digits(a)}

    def _on_message(msg: Any) -> None:
        sender = getattr(msg, "sender", "") or getattr(msg, "conversation_id", "")
        content = getattr(msg, "content", "")
        if allowed and not _sender_allowed(sender, allowed):
            # Número aparte: cualquiera que lo tenga podría escribir. Sólo el
            # dueño crea recordatorios/eventos; lo demás ni se registra.
            console.print("[dim]mensaje de un número no autorizado: ignorado[/dim]")
            return
        console.print(f"[green]{sender}[/green]: {content}")
        if extractor is not None:
            try:
                items = extractor.process(msg)
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]  extraction failed: {exc}[/red]")
                return
            for it in items:
                due = f" [dim](vence {it.due})[/dim]" if it.due else ""
                icon = "📅" if it.kind == "meeting" else "✅"
                console.print(f"  {icon} [bold]{it.title}[/bold]{due}")

    ch.on_message(_on_message)

    console.print(f"[cyan]Connecting channel:[/cyan] {key}")
    ch.connect()

    out_dir = Path(outbox).expanduser() if outbox else None
    out_jid = _to_jid(outbox_to) if outbox_to else ""
    if out_dir is not None:
        if not out_jid:
            raise click.UsageError("--outbox requiere --outbox-to")
        (out_dir / "sent").mkdir(parents=True, exist_ok=True)
        console.print(f"[cyan]Bandeja de salida:[/cyan] {out_dir}")
    next_poll = 0.0

    last_status: Any = None
    try:
        while True:
            if (out_dir is not None and ch.status().value == "connected"
                    and time.time() >= next_poll):
                next_poll = time.time() + 5
                _drain_outbox(ch, out_dir, out_jid)
            st = ch.status()
            if st != last_status:
                if st.value == "connected":
                    console.print(
                        "[green]✓ Connected. Listening for messages "
                        "(press Ctrl+C to stop)…[/green]"
                    )
                elif st.value == "error":
                    console.print(
                        "[red]Channel entered an error state. "
                        "Run with logging enabled for details.[/red]"
                    )
                    # El bridge ya agotó sus reintentos internos; salir con
                    # código != 0 para que launchd (KeepAlive) nos relance
                    # y el canal reconecte con las credenciales guardadas.
                    time.sleep(30)
                    if ch.status().value == "error":
                        console.print(
                            "[red]Error persistente — saliendo para que el "
                            "supervisor relance el canal.[/red]"
                        )
                        try:
                            ch.disconnect()
                        except Exception:  # noqa: BLE001
                            pass
                        raise SystemExit(1)
                last_status = st
            time.sleep(0.5)
    except KeyboardInterrupt:
        console.print("\n[yellow]Disconnecting…[/yellow]")
    finally:
        try:
            ch.disconnect()
        except Exception:  # noqa: BLE001
            pass
        console.print("[dim]Channel disconnected.[/dim]")


def _digits(s: str) -> str:
    return "".join(c for c in (s or "") if c.isdigit())


def _to_jid(to: str) -> str:
    return to if "@" in to else f"{_digits(to)}@s.whatsapp.net"


def _sender_allowed(sender: str, allowed: set) -> bool:
    """El JID viene como 52XXXXXXXXXX@s.whatsapp.net o 521XXXXXXXXXX@... (México
    trae o no el «1»): comparar por los últimos 10 dígitos. Un JID @lid
    (privacidad) no trae el número: se rechaza."""
    d = _digits(sender.split("@")[0].split(":")[0])
    if not d or sender.endswith("@lid"):
        return False
    return any(d[-10:] == a[-10:] for a in allowed)


OUTBOX_MAX_AGE = 6 * 3600   # un brief de hace más de 6 h ya no sirve


def _drain_outbox(ch: Any, out_dir: "Path", jid: str) -> None:
    """Manda cada *.txt de la bandeja; sólo lo mueve a sent/ si se envió.
    Los viejos (> 6 h, p. ej. acumulados con el canal caído) se archivan sin
    mandar para no recibir una ráfaga de briefs atrasados."""
    console = Console()
    for f in sorted(out_dir.glob("*.txt")):
        try:
            if time.time() - f.stat().st_mtime > OUTBOX_MAX_AGE:
                f.rename(out_dir / "sent" / f"viejo-{f.name}")
                continue
            if ch.send(jid, f.read_text()):
                f.rename(out_dir / "sent" / f.name)
                console.print(f"[green]→ enviado {f.name}[/green]")
            else:
                return   # canal no listo: reintentar en la siguiente vuelta
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]bandeja: {f.name}: {exc}[/red]")
            return


@channel.command("status")
@click.option(
    "--channel-type",
    default=None,
    help=_CHANNEL_TYPE_HELP,
)
def channel_status(
    channel_type: Optional[str],
) -> None:
    """Show channel connection status."""
    console = Console()
    from openjarvis.core.config import load_config

    config = load_config()

    try:
        ch = _get_channel(channel_type, config)
    except click.ClickException as exc:
        console.print(f"[red]{exc.message}[/red]")
        return

    st = ch.status()
    color = {
        "connected": "green",
        "disconnected": "yellow",
        "connecting": "blue",
        "error": "red",
    }.get(st.value, "white")

    key = channel_type or config.channel.default_channel or "unknown"
    console.print(f"Channel: [cyan]{key}[/cyan]")
    console.print(f"Status: [{color}]{st.value}[/{color}]")


@channel.command("inbox")
@click.option(
    "--limit",
    default=20,
    show_default=True,
    help="Maximum number of most-recent items to show.",
)
@click.option(
    "--kind",
    type=click.Choice(["all", "task", "meeting"]),
    default="all",
    show_default=True,
    help="Filter by item kind.",
)
def channel_inbox(limit: int, kind: str) -> None:
    """List tasks/meetings extracted from incoming messages.

    Reads ``~/.openjarvis/extracted_tasks.jsonl`` populated by
    ``jarvis channel connect --extract-tasks``.
    """
    console = Console()
    from openjarvis.channels.task_extraction import default_store_path, load_items

    items = load_items()
    if kind != "all":
        items = [it for it in items if it.kind == kind]

    if not items:
        console.print(
            "[yellow]No extracted items yet.[/yellow]\n"
            "[dim]Populate with: jarvis channel connect "
            "--channel-type whatsapp_baileys --extract-tasks[/dim]"
        )
        return

    items = items[-limit:][::-1]  # most recent first

    table = Table(title=f"Extracted items ({default_store_path()})")
    table.add_column("Kind", style="magenta")
    table.add_column("Title", style="bold")
    table.add_column("Due", style="cyan")
    table.add_column("From", style="green")
    table.add_column("Extracted", style="dim")
    for it in items:
        icon = "📅 meeting" if it.kind == "meeting" else "✅ task"
        table.add_row(
            icon,
            it.title,
            it.due or "—",
            it.source_sender or "—",
            (it.created_at or "")[:16].replace("T", " "),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# Background service (macOS launchd)
# ---------------------------------------------------------------------------

_SERVICE_LABEL = "com.openjarvis.whatsapp"


def _service_paths() -> Dict[str, Any]:
    """Resolve the wrapper/plist/log paths for the background service."""
    from pathlib import Path

    home = Path.home()
    return {
        "label": _SERVICE_LABEL,
        "wrapper": home / ".openjarvis" / "whatsapp-service.sh",
        "plist": home / "Library" / "LaunchAgents" / f"{_SERVICE_LABEL}.plist",
        "log": home / ".openjarvis" / "whatsapp-service.log",
    }


def _service_connect_args(
    channel_type: str,
    *,
    extract_tasks: bool,
    to_reminders: bool,
    to_obsidian: bool,
    reminders_list: str,
    obsidian_note: str,
    to_calendar: bool = False,
    calendar: str = "Calendario",
    model: str = "",
) -> list:
    """Build the ``jarvis`` argv the service should run on each launch."""
    args = ["channel", "connect", "--channel-type", channel_type]
    if to_reminders:
        args.append("--to-reminders")
    if to_obsidian:
        args.append("--to-obsidian")
    if to_calendar:
        args.append("--to-calendar")
    if extract_tasks and not (to_reminders or to_obsidian or to_calendar):
        args.append("--extract-tasks")
    if reminders_list and reminders_list != "WhatsApp":
        args += ["--reminders-list", reminders_list]
    if obsidian_note and obsidian_note != "Bandeja de WhatsApp.md":
        args += ["--obsidian-note", obsidian_note]
    if to_calendar and calendar and calendar != "Calendario":
        args += ["--calendar", calendar]
    if model:
        args += ["--model", model]
    return args


def _service_wrapper_script(
    repo: str, vault: str, args: list, path_dirs: Optional[list] = None
) -> str:
    """Render the zsh wrapper the LaunchAgent executes.

    Sources the user's login profile, then prepends *path_dirs* (the resolved
    locations of ``node``/``npm``/``uv`` detected at install time) to PATH so
    the background service finds them even when ``~/.zshrc`` bails out early for
    non-interactive shells (a very common ``[[ $- != *i* ]] && return`` guard).
    Exports VAULT and re-runs ``uv run jarvis channel connect …`` in the repo.
    """
    import shlex

    lines = [
        "#!/bin/zsh",
        '[ -f "$HOME/.zprofile" ] && source "$HOME/.zprofile"',
        '[ -f "$HOME/.zshrc" ] && source "$HOME/.zshrc"',
    ]
    if path_dirs:
        prefix = ":".join(path_dirs)
        lines.append(f'export PATH="{prefix}:$PATH"')
    if vault:
        lines.append(f"export VAULT={shlex.quote(vault)}")
    lines.append(f"cd {shlex.quote(repo)} || exit 1")
    lines.append("exec uv run jarvis " + " ".join(shlex.quote(a) for a in args))
    return "\n".join(lines) + "\n"


@channel.command("service")
@click.argument(
    "action",
    type=click.Choice(["install", "uninstall", "status"]),
)
@click.option("--channel-type", default="whatsapp_baileys", help=_CHANNEL_TYPE_HELP)
@click.option("--extract-tasks/--no-extract-tasks", default=True)
@click.option("--to-reminders/--no-to-reminders", default=True)
@click.option("--to-obsidian/--no-to-obsidian", default=True)
@click.option("--to-calendar/--no-to-calendar", default=False)
@click.option("--reminders-list", default="WhatsApp")
@click.option("--obsidian-note", default="Bandeja de WhatsApp.md")
@click.option("--calendar", default="Calendario")
@click.option(
    "--vault",
    default="",
    help="Obsidian vault path baked into the service (falls back to $VAULT).",
)
@click.option(
    "--model",
    default="",
    help="Model for task extraction (e.g. qwen3:8b for speed).",
)
def channel_service(
    action: str,
    channel_type: str,
    extract_tasks: bool,
    to_reminders: bool,
    to_obsidian: bool,
    to_calendar: bool,
    reminders_list: str,
    obsidian_note: str,
    calendar: str,
    vault: str,
    model: str,
) -> None:
    """Install/uninstall an always-on background service (macOS).

    ``install`` sets up a launchd agent that runs ``jarvis channel connect`` in
    the background, starts at login, and restarts on failure — no terminal
    needed. Run it from your repo directory. ``uninstall`` removes it;
    ``status`` shows whether it is running.
    """
    import os
    import platform
    import subprocess

    console = Console()

    if platform.system() != "Darwin":
        console.print(
            "[red]The background service is macOS-only (uses launchd).[/red]\n"
            "[dim]On Linux use systemd --user or a supervisor of your choice.[/dim]"
        )
        return

    paths = _service_paths()
    plist = paths["plist"]
    label = paths["label"]

    if action == "status":
        result = subprocess.run(
            ["launchctl", "list", label], capture_output=True, text=True
        )
        if result.returncode == 0:
            console.print(f"[green]● Running[/green] ({label})")
            console.print(f"[dim]Logs: tail -f {paths['log']}[/dim]")
        else:
            console.print(f"[yellow]○ Not running[/yellow] ({label})")
            if not plist.exists():
                console.print(
                    "[dim]Not installed. Run: jarvis channel service install[/dim]"
                )
        return

    if action == "uninstall":
        subprocess.run(
            ["launchctl", "unload", str(plist)], capture_output=True, text=True
        )
        for p in (plist, paths["wrapper"]):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                console.print(f"[yellow]Could not remove {p}: {exc}[/yellow]")
        console.print("[green]Service uninstalled.[/green]")
        return

    # action == "install"
    import plistlib
    import shutil
    import stat

    repo = os.getcwd()
    if not (os.path.isdir(os.path.join(repo, ".git")) or "openjarvis" in repo.lower()):
        console.print(
            f"[yellow]Note:[/yellow] installing with repo dir = {repo}. "
            "Run this from your OpenJarvis checkout if that looks wrong."
        )

    # Detect where node/npm/uv live now (interactive PATH) and bake those dirs
    # into the wrapper — launchd starts with a minimal PATH and ~/.zshrc often
    # bails out for non-interactive shells, so the service can't find them.
    path_dirs: list = []
    for tool in ("node", "npm", "uv"):
        found = shutil.which(tool)
        if found:
            d = os.path.dirname(found)
            if d and d not in path_dirs:
                path_dirs.append(d)
    if not shutil.which("node"):
        console.print(
            "[yellow]Warning:[/yellow] 'node' was not found on your PATH now. "
            "The WhatsApp bridge needs Node.js 18+; install it before the "
            "service can connect."
        )

    vault_resolved = vault or os.environ.get("VAULT", "")
    args = _service_connect_args(
        channel_type,
        extract_tasks=extract_tasks,
        to_reminders=to_reminders,
        to_obsidian=to_obsidian,
        reminders_list=reminders_list,
        obsidian_note=obsidian_note,
        to_calendar=to_calendar,
        calendar=calendar,
        model=model,
    )
    wrapper_body = _service_wrapper_script(repo, vault_resolved, args, path_dirs)

    paths["wrapper"].parent.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    paths["wrapper"].write_text(wrapper_body, encoding="utf-8")
    paths["wrapper"].chmod(paths["wrapper"].stat().st_mode | stat.S_IXUSR)

    plist_data = {
        "Label": label,
        "ProgramArguments": [str(paths["wrapper"])],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 30,
        "StandardOutPath": str(paths["log"]),
        "StandardErrorPath": str(paths["log"]),
    }
    with open(plist, "wb") as fh:
        plistlib.dump(plist_data, fh)

    # Reload (unload first in case it was already installed).
    subprocess.run(["launchctl", "unload", str(plist)], capture_output=True, text=True)
    load = subprocess.run(
        ["launchctl", "load", "-w", str(plist)], capture_output=True, text=True
    )
    if load.returncode != 0:
        console.print(
            f"[red]launchctl load failed:[/red] {(load.stderr or '').strip()}\n"
            f"[dim]Try manually: launchctl load -w {plist}[/dim]"
        )
        return

    console.print("[green]✅ Service installed and started.[/green]")
    console.print(f"[dim]Runs at login, restarts on failure. Repo: {repo}[/dim]")
    console.print(f"[dim]Logs:   tail -f {paths['log']}[/dim]")
    console.print("[dim]Status: jarvis channel service status[/dim]")
    console.print("[dim]Remove: jarvis channel service uninstall[/dim]")
    if to_reminders or to_obsidian or extract_tasks:
        console.print(
            "\n[yellow]Task extraction needs an AI engine in the background:[/yellow] "
            "run Ollama, or set a cloud key (e.g. ANTHROPIC_API_KEY) in your "
            "~/.zshrc so the service inherits it."
        )
    console.print(
        "[yellow]Don't run 'channel connect' manually while the service is "
        "on[/yellow] — two listeners share one WhatsApp session and conflict."
    )
