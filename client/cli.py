from __future__ import annotations

import argparse
import logging
import threading
from pathlib import Path

from werkzeug.serving import make_server

from client.adb import AdbCapture
from client.cards import detect_cards
from client.collector import Collector
from client.confidence import FieldConfidenceScorer
from client.config import Config
from client.dictionary import HttpDictionary
from client.icons import OpenCvIconMatcher
from client.navigator import TapNavigator
from client.ocr import PaddleOcrEngine
from client.parsers.attack import AttackParser
from client.review import MemoryReviewQueue, create_app
from client.store import SqliteLocalStore
from client.templates import load_template
from client.upload import HttpUploader, HmacSigner

logger = logging.getLogger("shuaitu")


class NullEndDetector:
    def is_end(self, frame, marker) -> bool:
        return False


def build_collector(config: Config, board: str) -> tuple[Collector, MemoryReviewQueue]:
    template = load_template(config.boards_dir / f"{board}.json")
    capture = AdbCapture(config.adb_serial)
    queue = MemoryReviewQueue()
    parser = AttackParser(template, PaddleOcrEngine(), OpenCvIconMatcher())
    collector = Collector(
        capture=capture,
        navigator=TapNavigator(capture, {}, NullEndDetector()),
        cards=detect_cards,
        parser=parser,
        dictionary=HttpDictionary(config.knowledge_url),
        scorer=FieldConfidenceScorer(),
        queue=queue,
        template=template,
        threshold=config.confidence_threshold,
        max_cards=config.max_cards_per_board,
        jitter_ms=config.jitter_ms,
    )
    return collector, queue


def serve_review(queue: MemoryReviewQueue, port: int, timeout: float) -> None:
    server = make_server("127.0.0.1", port, create_app(queue))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    queue.wait_finished(timeout)
    server.shutdown()
    worker.join()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(prog="shuaitu-collect")
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--board", default="attack")
    args = ap.parse_args(argv)
    config = Config.load(args.config)
    collector, queue = build_collector(config, args.board)
    collector.sync_dictionary(None)
    collected = collector.collect(args.board)
    logger.info("采集完成，%d 条，待校对 %d 条", len(collected), len(queue.pending()))

    try:
        serve_review(queue, config.review_port, config.review_timeout_seconds)
    except KeyboardInterrupt:
        logger.warning("校对被中断，保存当前已采集数据")
    final = queue.merge(collected)
    store = SqliteLocalStore(config.store_path)
    try:
        batch_id = store.save_batch(final)
        logger.info("已入库批次 %s，%d 条", batch_id, len(final))
        if final:
            signer = HmacSigner(config.hmac_secret)
            uploader = HttpUploader(config.upload_url, config.upload_key, signer)
            try:
                uploader.upload(batch_id, final)
                store.mark_uploaded(batch_id)
                logger.info("已上传批次 %s", batch_id)
            finally:
                uploader.close()
    finally:
        store.close()
    return 0
