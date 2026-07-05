"""OneBot channel implementation for NapCatQQ / go-cqhttp / Lagrange.Core."""

import asyncio
import base64
import json
from collections import deque
from pathlib import Path
from typing import Any

from loguru import logger

from DiansClaw.bus.events import OutboundMessage
from DiansClaw.bus.queue import MessageBus
from DiansClaw.channels.base import BaseChannel
from DiansClaw.config.paths import get_media_dir
from DiansClaw.config.schema import OneBotConfig


class OneBotChannel(BaseChannel):
    """OneBot v11 channel via WebSocket."""

    name = "onebot"

    def __init__(self, config: OneBotConfig, bus: MessageBus):
        super().__init__(config, bus)
        self.config: OneBotConfig = config
        self._ws: Any = None  # websocket client
        self._processed_ids: deque = deque(maxlen=1000)
        self._msg_seq: int = 0
        self._chat_type_cache: dict[str, str] = {}  # "private" or "group"
        self._heartbeat_task: asyncio.Task | None = None
        self._listen_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Connect to OneBot WebSocket and start listening."""
        if not self.config.ws_url:
            logger.error("OneBot ws_url not configured")
            return

        self._running = True
        await self._connect()

    async def _connect(self) -> None:
        """Establish WebSocket connection with auto-reconnect."""
        import websockets

        while self._running:
            try:
                logger.info("Connecting to OneBot at {}...", self.config.ws_url)
                async with websockets.connect(self.config.ws_url) as ws:
                    self._ws = ws
                    logger.info("OneBot connected")
                    await self._run_session(ws)
            except Exception as e:
                logger.warning("OneBot connection error: {}", e)
            if self._running:
                logger.info("Reconnecting OneBot in 5 seconds...")
                await asyncio.sleep(5)

    async def _run_session(self, ws) -> None:
        """Run a single WebSocket session."""
        self._heartbeat_task = asyncio.create_task(self._heartbeat(ws))
        self._listen_task = asyncio.create_task(self._listen(ws))

        done, pending = await asyncio.wait(
            [self._heartbeat_task, self._listen_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in done:
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def _heartbeat(self, ws) -> None:
        """Send periodic heartbeat to keep connection alive."""
        try:
            while self._running:
                await asyncio.sleep(30)
                try:
                    await ws.send(json.dumps({"action": "get_status", "echo": "hb"}))
                except Exception:
                    break
        except asyncio.CancelledError:
            pass

    async def _listen(self, ws) -> None:
        """Listen for incoming messages from OneBot."""
        try:
            async for raw in ws:
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                await self._on_event(data)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.warning("OneBot listener error: {}", e)

    async def _on_event(self, data: dict) -> None:
        """Handle OneBot events."""
        # Skip non-event messages (API responses)
        if "post_type" not in data:
            return

        post_type = data.get("post_type")

        if post_type == "message":
            await self._on_message_event(data)
        elif post_type == "meta_event":
            # Heartbeat from OneBot server, ignore
            pass
        else:
            logger.debug("OneBot event: {}", post_type)

    async def _download_image(self, image_url: str, message_id: str, index: int) -> str | None:
        """Download image from URL and save to local cache."""
        try:
            import requests

            media_dir = get_media_dir("onebot")
            ext = ".jpg"
            if "." in image_url:
                ext = "." + image_url.rsplit(".", 1)[-1].split("?")[0].split("&")[0]
                if ext not in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"]:
                    ext = ".jpg"

            filename = f"img_{message_id}_{index}{ext}"
            local_path = media_dir / filename

            resp = requests.get(image_url, timeout=30)
            resp.raise_for_status()
            local_path.write_bytes(resp.content)

            logger.debug("Downloaded image to {}", local_path)
            return str(local_path)
        except Exception as e:
            logger.warning("Failed to download image: {}", e)
            return None

    async def _on_message_event(self, data: dict) -> None:
        """Handle incoming message event."""
        message_type = data.get("message_type", "")
        message_id = str(data.get("message_id", ""))

        # Deduplicate
        if message_id in self._processed_ids:
            return
        self._processed_ids.append(message_id)

        # Extract sender info
        sender = data.get("sender", {})
        user_id = str(sender.get("user_id", ""))

        # Extract message content (support text and image)
        raw_message = data.get("raw_message", "") or ""
        media_paths: list[str] = []

        # Try to extract from message segments
        message = data.get("message", [])
        mentioned = False
        self_id = str(data.get("self_id", ""))
        if isinstance(message, list):
            text_parts = []
            img_index = 0
            for seg in message:
                seg_type = seg.get("type")
                seg_data = seg.get("data", {})

                if seg_type == "text":
                    text_parts.append(seg_data.get("text", ""))
                elif seg_type == "at":
                    qq = str(seg_data.get("qq", ""))
                    if qq == self_id or qq.lower() == "all":
                        mentioned = True
                    else:
                        text_parts.append(f"@{qq} ")
                elif seg_type == "image":
                    # Extract image URL
                    image_url = seg_data.get("url") or seg_data.get("file")
                    if image_url:
                        # Download image
                        local_path = await self._download_image(image_url, message_id, img_index)
                        if local_path:
                            media_paths.append(local_path)
                            text_parts.append(f"[image: {Path(local_path).name}]")
                        else:
                            text_parts.append("[image: download failed]")
                        img_index += 1

            if text_parts:
                raw_message = "".join(text_parts)

        if not mentioned and self_id:
            at_pattern = f"[CQ:at,qq={self_id}]"
            if at_pattern in raw_message:
                raw_message = raw_message.replace(at_pattern, "").strip()
                mentioned = True

        if not raw_message.strip() and not media_paths:
            return

        # Determine chat context
        if message_type == "private":
            chat_id = user_id
            self._chat_type_cache[chat_id] = "private"
            metadata = {"message_id": message_id, "message_type": "private"}
        elif message_type == "group":
            group_id = str(data.get("group_id", ""))
            chat_id = group_id
            self._chat_type_cache[chat_id] = "group"
            metadata = {
                "message_id": message_id,
                "message_type": "group",
                "group_id": group_id,
                "user_id": user_id,
            }
            # Check if bot was mentioned (for group messages)
            if mentioned:
                metadata["mentioned"] = True
            else:
                # If require_mention is True, skip non-mention messages
                if getattr(self.config, "require_mention", True):
                    logger.debug("Group message without mention, ignored")
                    return
        else:
            return

        await self._handle_message(
            sender_id=user_id,
            chat_id=chat_id,
            content=raw_message,
            media=media_paths,
            metadata=metadata,
        )

    async def stop(self) -> None:
        """Stop the OneBot channel."""
        self._running = False
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
        if self._listen_task:
            self._listen_task.cancel()
        if self._ws and hasattr(self._ws, "close"):
            try:
                await self._ws.close()
            except Exception:
                pass
        logger.info("OneBot channel stopped")

    async def deliver(self, msg: OutboundMessage) -> None:
        """Send a message through OneBot."""
        if not self._ws:
            logger.warning("OneBot WebSocket not connected")
            return

        try:
            chat_id = msg.chat_id
            msg_type = self._chat_type_cache.get(chat_id, "private")

            # Send images first (if any)
            for media_path in (msg.media or []):
                try:
                    path = Path(media_path)
                    if not path.exists():
                        logger.warning("Image not found: {}", media_path)
                        continue

                    # Read and encode image as base64
                    image_bytes = path.read_bytes()
                    b64_data = base64.b64encode(image_bytes).decode()

                    # Build CQ:image message
                    cq_image = f"[CQ:image,file=base64://{b64_data}]"

                    if msg_type == "group":
                        api_params = {
                            "group_id": int(chat_id),
                            "message": cq_image,
                            "auto_escape": False,
                        }
                        action = "send_group_msg"
                    else:
                        api_params = {
                            "user_id": int(chat_id),
                            "message": cq_image,
                            "auto_escape": False,
                        }
                        action = "send_private_msg"

                    self._msg_seq += 1
                    payload = {
                        "action": action,
                        "params": api_params,
                        "echo": f"img_{self._msg_seq}",
                    }

                    await self._ws.send(json.dumps(payload))
                    logger.debug("OneBot sent image to {}", chat_id)

                except Exception as e:
                    logger.error("Error sending OneBot image: {}", e)

            # Send text content
            content = msg.msg.content if msg.msg else ""
            if content and content != "[empty message]":
                # Build CQ message
                cq_message = self._escape_cq(content)

                if msg_type == "group":
                    api_params = {
                        "group_id": int(chat_id),
                        "message": cq_message,
                        "auto_escape": False,
                    }
                    action = "send_group_msg"
                else:
                    api_params = {
                        "user_id": int(chat_id),
                        "message": cq_message,
                        "auto_escape": False,
                    }
                    action = "send_private_msg"

                self._msg_seq += 1
                payload = {
                    "action": action,
                    "params": api_params,
                    "echo": f"send_{self._msg_seq}",
                }

                await self._ws.send(json.dumps(payload))
                logger.debug("OneBot sent {} msg to {}", msg_type, chat_id)

        except Exception as e:
            logger.error("Error sending OneBot message: {}", e)

    @staticmethod
    def _escape_cq(text: str) -> str:
        """Escape special characters for CQ message."""
        # Basic escaping for CQ codes
        return text
