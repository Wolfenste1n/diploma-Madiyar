"""Command line: `leadagent <command>` (or `python -m leadagent <command>`)."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
import os
import signal
import sys
from pathlib import Path
from typing import Any

from leadagent.config import get_settings


def _setup_logging(level: str) -> None:
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)


def _install_stop(stop: Any) -> None:
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):  # Windows has no signal handlers in asyncio
            loop.add_signal_handler(sig, stop)


# --------------------------------------------------------------------------- commands


def cmd_api(_: argparse.Namespace) -> None:
    import uvicorn

    s = get_settings()
    uvicorn.run("leadagent.api:create_app", factory=True, host=s.api_host, port=s.api_port,
                log_level=s.log_level.lower())


async def _worker() -> None:
    from leadagent.container import build_container
    from leadagent.db.session import create_all
    from leadagent.worker import Worker

    s = get_settings()
    c = build_container(s)
    if s.is_sqlite():
        await create_all(c.db_engine)
    w = Worker(c)
    _install_stop(w.stop)
    try:
        await w.run()
    finally:
        await c.close()


async def _telegram() -> None:
    from leadagent.channels.base import InboundMessage, OutboundMessage
    from leadagent.channels.telegram import TelegramClient, TelegramPoller
    from leadagent.container import build_container
    from leadagent.core.customer_commands import MENU as CUSTOMER_MENU
    from leadagent.core.customer_commands import handle_customer_command
    from leadagent.core.manager_access import LoginAlarm, ManagerAccess
    from leadagent.core.manager_commands import HELP as MANAGER_HELP
    from leadagent.core.manager_commands import MENU as MANAGER_MENU
    from leadagent.core.manager_commands import handle_command
    from leadagent.core.service import accept_inbound
    from leadagent.db.session import create_all

    s = get_settings()
    if not s.telegram_bot_token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set")
    c = build_container(s)
    if s.is_sqlite():
        await create_all(c.db_engine)
    client: TelegramClient = c.extra["telegram_client"]
    me = await client.get_me()
    logging.getLogger(__name__).info("bot @%s is ready", me.get("username"))

    log = logging.getLogger("leadagent.telegram")

    access = ManagerAccess(s.manager_telegram_chat_id, os.environ.get("MANAGER_LOGIN_CODE", "").strip(),
                           Path(os.environ.get("MANAGERS_FILE", "/app/data/telegram_managers.txt")))
    company = str(c.rules.company.get("name") or "компании")
    alarm = LoginAlarm()

    async def manager_menu(chat_id: str) -> None:
        try:
            await client.call("setMyCommands", {"commands": [{"command": k, "description": d} for k, d in MANAGER_MENU],
                                                "scope": {"type": "chat", "chat_id": int(chat_id)}})
        except Exception as exc:
            logging.getLogger(__name__).warning("setMyCommands failed: %s", exc)

    try:  # command menus: customers see their commands, managers see theirs
        await client.call("setMyCommands", {"commands": [{"command": k, "description": d} for k, d in CUSTOMER_MENU]})
    except Exception as exc:
        logging.getLogger(__name__).warning("setMyCommands failed: %s", exc)
    for m in access.ids:
        await manager_menu(m)

    async def tell(msg: OutboundMessage) -> None:
        """The answer to a command. The command is already done, so a lost answer must not repeat it:
        "/r" would reach the customer a second time."""
        try:
            await c.senders["telegram"].send(msg)
        except Exception as exc:
            log.warning("answer to a command was not sent: %s", exc)

    async def handle(inbound: InboundMessage) -> None:
        words = (inbound.text or "").strip().split()
        chat = inbound.chat_id
        if words[:1] == ["/login"] and chat not in access.ids:
            if access.login(chat, words[1] if len(words) > 1 else ""):
                others = [i for i in access.ids if i != chat]
                await manager_menu(chat)
                await tell(OutboundMessage(
                    chat_id=chat, text=f"Готово, вы менеджер {company}: сюда будут приходить заявки.\n" + MANAGER_HELP))
                for other in others:  # a stranger with the code must not stay unnoticed
                    await tell(OutboundMessage(chat_id=other, text=(
                        f"В бота вошёл новый менеджер: {inbound.name or 'без имени'} (***{chat[-4:]}). "
                        f"Если это не ваш сотрудник, отключите его: /kick {chat[-4:]}")))
            else:
                await tell(OutboundMessage(chat_id=chat, text="Не получилось войти. Проверьте код или спросите администратора."))
                if access.code and (count := alarm.failed()):
                    await c.notifier.notify(f"Неудачные попытки войти в бота как менеджер: {count} за час, последняя из чата ***{chat[-4:]}. "
                                            "Если это не ваш сотрудник, смените код MANAGER_LOGIN_CODE на сервере.")
            return
        if words[:1] == ["/logout"] and chat in access.ids:
            left = access.logout(chat)
            await tell(OutboundMessage(chat_id=chat, text=(
                "Вы вышли из режима менеджера. Теперь вы пишете боту как клиент." if left
                else "Ваш аккаунт задан в настройках сервера, выйти можно только там.")))
            return
        if chat in access.ids:
            if words[:1] == ["/managers"]:
                await tell(OutboundMessage(chat_id=chat, text=access.listing()))
                return
            if words[:1] == ["/kick"]:
                await tell(OutboundMessage(chat_id=chat, text=access.kick(words[1] if len(words) > 1 else "")))
                return
            if inbound.text.strip().split()[:1] == ["/start"]:
                answer = f"Вы вошли как менеджер {company}.\n" + MANAGER_HELP
            else:
                answer = await handle_command(inbound.text, c.sessionmaker, c.engine)
            await tell(OutboundMessage(chat_id=inbound.chat_id, text=answer))
            return
        reply = await handle_customer_command(inbound, c.sessionmaker, c.engine)
        if reply is not None:
            if reply:
                await tell(OutboundMessage(chat_id=inbound.chat_id, text=reply))
            return
        if await accept_inbound(c.sessionmaker, c.queue, inbound):
            log.info("message from chat_id=%s", inbound.chat_id)  # helps to find MANAGER_TELEGRAM_CHAT_ID
            await c.senders["telegram"].typing(inbound.chat_id)

    poller = TelegramPoller(client, handle, poll_timeout=s.telegram_poll_timeout)
    _install_stop(poller.stop)
    try:
        await poller.run()
    finally:
        await c.close()


async def _dev() -> None:
    """API, worker and Telegram poller in one process with an in-memory queue (for a laptop)."""
    import uvicorn

    from leadagent.api import create_app
    from leadagent.channels.base import InboundMessage, OutboundMessage
    from leadagent.container import build_container
    from leadagent.core.manager_commands import handle_command
    from leadagent.core.service import accept_inbound
    from leadagent.db.session import create_all
    from leadagent.queue import MemoryQueue
    from leadagent.worker import Worker

    s = get_settings()
    c = build_container(s, queue=MemoryQueue())
    if s.is_sqlite():
        await create_all(c.db_engine)
    app = create_app(s, container=c)
    server = uvicorn.Server(uvicorn.Config(app, host=s.api_host, port=s.api_port, log_level=s.log_level.lower()))
    worker = Worker(c)
    tasks = [asyncio.create_task(server.serve()), asyncio.create_task(worker.run())]
    if s.telegram_bot_token:
        from leadagent.channels.telegram import TelegramPoller

        async def handle(inbound: InboundMessage) -> None:
            if s.manager_telegram_chat_id and inbound.chat_id == str(s.manager_telegram_chat_id):
                answer = await handle_command(inbound.text, c.sessionmaker, c.engine)
                await c.senders["telegram"].send(OutboundMessage(chat_id=inbound.chat_id, text=answer))
                return
            await accept_inbound(c.sessionmaker, c.queue, inbound)

        poller = TelegramPoller(c.extra["telegram_client"], handle, poll_timeout=s.telegram_poll_timeout)
        tasks.append(asyncio.create_task(poller.run()))
    try:
        await asyncio.gather(*tasks)
    finally:
        worker.stop()
        await c.close()


async def _ingest(args: argparse.Namespace) -> int:
    from leadagent.container import build_container
    from leadagent.db.models import KbDocument
    from leadagent.db.session import create_all
    from leadagent.retrieval.ingest import ingest

    s = get_settings()
    c = build_container(s)
    try:
        if s.is_sqlite():
            await create_all(c.db_engine)
        report = await ingest(args.dir or s.kb_dir, c.store, c.embedder, alias=s.kb_alias,
                              categories=c.rules.categories, top_k=s.top_k, min_pass_rate=args.min_pass_rate)
        if report.ok:
            async with c.sessionmaker() as session:
                for src in report.sources:
                    session.add(KbDocument(source=src["source"], version=report.collection or "",
                                           checksum=src["checksum"], collection=report.collection or "",
                                           chunks=report.products + report.faq))
                await session.commit()
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
        return 0 if report.ok else 1
    finally:
        await c.close()


async def _jobs(name: str) -> None:
    from leadagent.container import build_container
    from leadagent.jobs.followup import run_followups
    from leadagent.jobs.retention import run_retention

    c = build_container(get_settings())
    try:
        result = await (run_followups(c) if name == "followup" else run_retention(c))
        print(json.dumps(result, ensure_ascii=False))
    finally:
        await c.close()


async def _check() -> int:
    from leadagent.container import build_container

    s = get_settings()
    c = build_container(s)
    try:
        report: dict[str, Any] = {
            "model": s.model_name, "llm_base_url": s.llm_base_url, "embed_model": s.embed_model,
            "embed_on_cpu": s.embed_on_cpu, "crm": s.crm_adapter,
            "telegram": bool(s.telegram_bot_token), "whatsapp": bool(s.whatsapp_token),
            "llm": await c.llm.health(), "knowledge_base": await c.retriever.health(),
            "queue": "ok" if await c.queue.ping() else "down",
            "crm_health": await c.crm.health(),
        }
        try:
            await c.embedder.embed(["проверка"])
            report["embeddings"] = "ok"
        except Exception as exc:
            report["embeddings"] = f"down: {exc}"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["llm"].get("status") == "ok" else 1
    finally:
        await c.close()


async def _redeliver(channel: str, chat_id: str) -> int:
    """Send the last stored customer message of a chat through the intake again (duplicate check)."""
    from leadagent.container import build_container
    from leadagent.core.service import redeliver_last

    c = build_container(get_settings())
    try:
        report = await redeliver_last(c.sessionmaker, c.queue, channel, chat_id)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report.get("ignored") else 1
    finally:
        await c.close()

async def _bitrix_setup(stages: bool = True) -> int:
    from leadagent.container import build_crm
    from leadagent.crm.bitrix24 import Bitrix24CRM
    from leadagent.crm.bitrix24_setup import setup_portal

    crm = build_crm(get_settings())
    if not isinstance(crm, Bitrix24CRM):
        print("CRM_ADAPTER is not bitrix24: nothing to set up")
        return 1
    try:
        done = await setup_portal(crm, stages=stages)
    finally:
        await crm.close()
    print("\n".join(done) if done else "уже настроено")
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="leadagent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("api", help="HTTP API (FastAPI)")
    sub.add_parser("worker", help="queue worker and periodic jobs")
    sub.add_parser("telegram", help="Telegram long polling")
    sub.add_parser("dev", help="API + worker + Telegram in one process (in-memory queue)")
    sub.add_parser("migrate", help="apply database migrations")
    p_ing = sub.add_parser("ingest", help="load price list and FAQ into the knowledge base")
    p_ing.add_argument("dir", nargs="?", help="folder with .csv/.xlsx/.md files (default KB_DIR)")
    p_ing.add_argument("--min-pass-rate", type=float, default=0.8)
    sub.add_parser("followup", help="send reminders and close silent chats once")
    sub.add_parser("retention", help="delete old messages once")
    sub.add_parser("check", help="show configuration and check the model, embeddings and knowledge base")
    p_portal = sub.add_parser("bitrix-setup", help="fields, stages and card layout for the deals of the agent in Bitrix24")
    p_portal.add_argument("--keep-stages", action="store_true", help="do not rename the stages (a portal that is already in use)")
    p_red = sub.add_parser("redeliver", help="deliver the last customer message of a chat again (duplicate check)")
    p_red.add_argument("channel", choices=["telegram", "whatsapp", "test"])
    p_red.add_argument("chat_id")
    p_eval = sub.add_parser("eval", help="run the evaluation harness")
    p_eval.add_argument("config", help="eval/configs/*.yaml")
    p_eval.add_argument("--limit", type=int, default=None)
    p_eval.add_argument("--dataset", action="append", help="use this dataset instead of the config's (can repeat)")
    p_ret = sub.add_parser("eval-retrieval", help="measure the search in the knowledge base without the language model (E3)")
    p_ret.add_argument("questions", help="eval/datasets/retrieval_questions.yaml")
    p_ret.add_argument("--out", required=True, help="folder for retrieval.md and retrieval.json")
    args = parser.parse_args(argv)

    s = get_settings()
    _setup_logging(s.log_level)
    if args.cmd == "api":
        cmd_api(args)
    elif args.cmd == "worker":
        asyncio.run(_worker())
    elif args.cmd == "telegram":
        asyncio.run(_telegram())
    elif args.cmd == "dev":
        asyncio.run(_dev())
    elif args.cmd == "migrate":
        from leadagent.db.migrate import upgrade

        upgrade(database_url=s.database_url)
        print("database is up to date")
    elif args.cmd == "ingest":
        sys.exit(asyncio.run(_ingest(args)))
    elif args.cmd in {"followup", "retention"}:
        asyncio.run(_jobs(args.cmd))
    elif args.cmd == "check":
        sys.exit(asyncio.run(_check()))
    elif args.cmd == "bitrix-setup":
        sys.exit(asyncio.run(_bitrix_setup(stages=not args.keep_stages)))
    elif args.cmd == "redeliver":
        sys.exit(asyncio.run(_redeliver(args.channel, args.chat_id)))
    elif args.cmd == "eval":
        from leadagent.eval.run import main as eval_main

        sys.exit(asyncio.run(eval_main(args.config, limit=args.limit, datasets=args.dataset)))
    elif args.cmd == "eval-retrieval":
        from leadagent.eval.retrieval import report_md, run
        from leadagent.retrieval.embed import OllamaEmbedder

        embedder = OllamaEmbedder(s.embed_base_url, s.embed_model, on_cpu=s.embed_on_cpu, timeout_s=s.embed_timeout_s)
        print(report_md(asyncio.run(run(Path(args.questions), Path.cwd(), embedder, Path(args.out)))))


if __name__ == "__main__":
    main()
